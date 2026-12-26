"""Check what sort of inference a passage permits, independently of the vote.

A count of events is not a count of distinct cases. A shadow observation is
not a real transfer. A mandate for object X does not transfer to object Y.
Only explicit document constraints can instantiate these checks.
"""
import re
from .cells import grids
from . import constraints
from .facts import FactBook, _proof, _norm, _edited, _is_conditional


def passages(pages):
    for page in pages.values():
        for part in re.split(r'[·。\n｜|；]',page['text']):
            if 4<=len(part.strip())<=195:
                yield _norm(part),dict(p=page['p'],quote=part.strip())


def clauses(text):
    for sentence in _edited(text):
        if not sentence:continue
        yield sentence


def denied(text):
    return re.search(r'不(?:能|是|代表|动|会|涉及|意味着|做|发|付|产生|构成|足|算|可以|可|写)|并没有|没有(?:实|发|到|付)|尚未|未能|未(?:实|发|付)|未必|无法|禁止|没(?:有)?(?:动|打|到|发|付)|仍需|不能证明',text)


def unsure(text):
    return bool(_is_conditional(text) or re.search(r'有没有|会不会|能不能|未必|是否|能否|假如|待核|若只|不确定|如果|未确认|尚待|可能性',text))


class Evidence(FactBook):
    def __init__(self,pages):
        super().__init__(pages)
        self.parts=list(passages(self.pages))
        self.by_page={}
        for part in self.parts:self.by_page.setdefault(part[1]["p"],[]).append(part)
        self.duties=[]
        self.repeat=[]
        self.sim=[]
        self.suspend=[]
        self.costs=[]
        self.counts=[]
        # Relation and object must occur in the same visible passage.
        for s,e in self.parts:
            if re.search(r'多次|重复计|可反复|按次数|不去重',s) and re.search('补|退|次|返工',s):
                self.repeat.append(e)
            for match in re.finditer(r'(\d{1,8})次',s):
                self.counts.append((int(match[1]),e))
            if re.search('影子|试演|试算|模拟|测算|测试|并行',s) and re.search(r'(?:不|禁止|拦截|不得|未|隔离).{0,12}(?:支付|打款|付款|资金|实付|汇款|写账)',s):
                self.sim.append(e)
            if re.search(r'停(?:止)?(?:新增|收)|暂缓新增|暂停受理|是否能追溯|未确认可查',s):
                self.suspend.append(e)
            if re.search(r'工资未减|未减薪|现金.{0,6}(?:零|为0)|不等于节约工资',s):
                self.costs.append(e)
            for m in re.finditer(r'([\u4e00-\u9fff]{2,9})由([\u4e00-\u9fff]{2,12}?)(复核|审批|签认|批准|核准|审核)',s):
                self.duties.append((m[1],m[2],m[3],e))
        # A second line in a concrete monitoring plan can define the
        # endpoints without being in the same paragraph as the trial label.
        for p in self.pages.values():
            if re.search('模拟|测算|并行|试演|试算|影子',p['text']):
                for s,e in self.by_page.get(p['p'],()):
                    if e['p']==p['p'] and re.search('不向.{0,10}真实(?:打款|付款|转账)',s):
                        if e not in self.sim:self.sim.append(e)
        self.trial_amounts={}
        if self.sim:
            for p in self.pages.values():
                for grid in grids(p):
                    for index,title in enumerate(grid[0]):
                        if not re.search(r'(?:模拟|试算|影子|预计|测算).*(?:付|到账|收款)',title):continue
                        for row in grid[1:]:
                            amount=re.fullmatch(r'(\d+(?:\.\d+)?)元?',_norm(row[index]))
                            if not amount:continue
                            self.trial_amounts.setdefault(amount[1],[]).extend(
                                dict(p=p['p'],quote=q)for q in (title,row[index]))
        self.terms=list(constraints.statements(self.parts,self.pages))
        self.lookup={}
        for key,rows in (
            ('payments',self.sim),('counts',self.repeat),('admission',self.suspend),
            ('savings',self.costs),
            ('authority',[q[3]for q in self.duties])):
            self.lookup[key]=rows

    def relevant(self,s):
        for term in self.terms:
            if re.search(term.condition,s) and re.search(term.predicate,s):
                yield from term.links[:3]
        for key,expr in (
                ('payments',r'影子|仿真|试算|模拟|实收|到[帐账]|付现'),
                ('counts',r'追补|退补|补件|补正|返工|退回|补审'),
                ('admission',r'停收|停新增|暂缓新增|受理|可见|查不出'),
                ('savings',r'工资|现金|节约|节省'),
                ('authority',r'有权|复核|审批|核准')):
            if re.search(expr,s):yield from self.lookup[key][:2]

    def related(self,text):
        return list(dict.fromkeys(super().related(text)+[e['p']for e in self.relevant(text)]))

    def cross_check(self,text,context):
        # Infer only from the caller's assertion. History can disambiguate
        # a subject, but cannot turn a new offer into a statement of fact.
        for s in clauses(text):
            yield from constraints.inspect(self.terms, s)
            conditional=unsure(s)
            neg=denied(s)
            if self.sim:
                separate=re.search(r'(?:不|没|禁止|拦截|隔离)(?:真实|实际)?(?:发钱|动款|付款|支付|打款|出款|动资金)',s)
                if separate and re.search('影子|模拟|试验|试算|仿真|并行',s):
                    proof=self.rules.get('simulation')
                    yield 'trial.actual','confirmed','影子结果与真实支付分开核算。',proof.proof if proof else self.sim,s,''
                stage=re.search('影子|模拟|仿真|试算|并行|试演|测算',s)
                transfer=re.search('收到钱|实收|实际到[帐账]|真实支付|真的?打款|真实资金|真的?付款|到[帐账](?:更|加|变|提前|提速|改善|已)|到账了|发钱|动款|真实付',s)
                # Shadow runs may replay the *observed* historic payment time.
                historic=re.search(r'历史|现实|真实业务|属地|现行|原来|现状|回放|对照组|实际运行|留到|上线后',s)
                matches=[row for x in re.findall(r'(\d+(?:\.\d+)?)元',s)for row in self.trial_amounts.get(x,[])]
                if transfer and not historic and (stage or matches or (re.search('已经|已实|均已|实际收到',s)
                              and re.search('模拟|影子|试算|试演|测算',context))):
                    if re.search(r'更正|撤回|收回|纠正',text) and not stage:continue
                    measured=re.search(r'已|了|证明|确认|说明|必然|都|实现|就是|足以',s)
                    if neg or measured or conditional:
                        status='confirmed' if neg else 'hypothesis' if conditional else 'conflict'
                        yield 'trial.actual',status,'模拟只能核对预期行为，实际收款和到账改善要看真实交易。',self.sim[:1]+matches,s,'我赞成先拿模拟结果看风险。真要说收款更快，咱们还缺哪段实际业务的对照？'
            if self.costs and re.search('工时|小时|人月',s) and re.search('现金|工资|薪酬',s):
                if re.search(r'不能(?:换算|折算|算作|看作|当作)|不代表|不等于|不是工资',s):
                    hours=re.findall(r'(\d+(?:\.\d+)?)小时',s)
                    bound=[e for part,e in self.parts if re.search('释放|节省|节约',part)
                           and any(x+'小时' in part for x in hours) and e['p'] in {q['p'] for q in self.costs}]
                    yield 'benefit.realized','confirmed','可释放工时与可兑现的现金收益分列。',self.costs+bound,s,''
            if self.costs and re.search(r'现金|工资|薪酬|人工成本',s) and re.search(r'入账|已(?:经)?(?:节省|节约|降低|折算)|节省了|省下了|已按|兑现',s):
                yield 'benefit.realized','confirmed' if neg else 'hypothesis' if conditional else 'conflict','原页只确认可释放的产能，未据此减少现金支出。',self.costs,s,'这部分时间能腾出来我认。工资照发的情况下，我们拿什么判断这项投入值得？'
            if self.repeat and re.search('追补|退补|返工|补正|退回|补件|补审|退过',s):
                for val,src in self.counts:
                    t=re.search(r'(?<![\d.])'+str(val)+r'(?:张|人|份|件|笔|单|家)',s)
                    if not t or neg:continue
                    if any(t[0] in part and re.search('退补|退回|追补|补件',part) for part,_ in self.parts):continue
                    ev=next((e for e in self.repeat if e['p']==src['p']),None)
                    if not ev:continue
                    yield 'unit.distinct.'+str(src['p']),'hypothesis' if conditional else 'unsupported','材料记录的是次数，同一笔可重复发生。没有去重结果，无法直接推出涉及的单据数量或比例。',[src,ev],s,'同一笔可能回来好几趟。我们想先减少来回次数，还是让更少的人碰到退补？'
            for obj,owner,verb,e in self.duties:
                if verb not in s or obj not in s or owner in s or conditional or neg:continue
                for z,pr in self.parts:
                    who=re.search(r'([\u4e00-\u9fff]{2,9})(?:仅|只能|只可|仅可|无权)',z)
                    if who and who[1] in s and re.search('有权|可以|负责|能|获授权',s):
                        yield 'authority.'+obj,'conflict','原页明确由'+owner+verb+obj+'，不能把另一事项的权限移到这里。',[e,pr],s,'这两项业务的授权原来是分开的。你建议这次连同授权一起调整吗？'

    def audit(self,text,links=(),*,role='answer',context=''):
        a=super().audit(text,links,role=role,context=context)
        more=list(self.cross_check(text,context))
        for row in a['issues']:
            row['key']={'simulation.actual':'trial.actual','cash.realized':'benefit.realized'}.get(row['key'],row['key'])
        if not more:return a
        ranks={'conflict':0,'unsupported':1,'confirmed':2,'hypothesis':3}
        extra=[]
        for key,status,note,evidence,claim,repair in more:
            if any(x['key']==key and ranks[x['status']]<=ranks[status]for x in extra):continue
            extra=[x for x in extra if x['key']!=key]
            proof,_=_proof(evidence)
            if not proof:continue
            extra.append(dict(key=key,status=status,note=note,evidence=proof,claim=claim[:240]))
        if not extra:return a
        ordered=sorted(a['issues']+extra,key=lambda x:ranks[x['status']])
        issues=sorted({c['key']:c for c in reversed(ordered)}.values(),key=lambda x:ranks[x['status']])
        bad=[v for v in issues if ranks[v['status']]<2]
        used=bad or issues
        refs,nos=_proof(x for item in used for x in item['evidence'])
        fix=next((z[-1] for z in more if z[0]==used[0]['key'] and z[-1]),a['repair'])
        if a['source']=='unknown' and not bad:a['source']='material'
        a.update(issues=issues,conflict=bool(bad),note=' '.join(dict.fromkeys(z['note'] for z in used)),
                 repair=fix if bad else '',evidence=refs,refs=nos)
        return a
