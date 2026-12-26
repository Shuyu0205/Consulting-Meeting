"""Local page *index*, never used as evidence that a proposal is sound.

A distinct anchor is preferred for each point of discussion. The advisor can
override every anchor. Do not infer cross-page dependencies in index mode.
"""
from collections import Counter
import re
import unicodedata

SECTIONS=(
 ('试点与范围','试点|先行|首批|先试|首期|纳入|适用范围|覆盖范围|分批|先导|试运行|取舍|优先|一期|本期|分期|暂不纳入','范围|扩围|试行|试用|上线|试点范围|暂不移交'),
 ('系统与投入','复用|系统|投资|平台|改造|新增投入|上线|建设|投产|一体化|预算|通路|门户|研发|信息化','费用|投入|增量|年费|运行|衔接|采购申请|工具'),
 ('分工与权责','分工|职能|主备岗|定编|属地|岗位|职责|编制|人力|分配|人岗|负责|权责|权限|主责|责任|决定权|牵头|专职|归口|保留|委派|承担|由[^，。；·]{1,10}(?:决定|负责|判断|复核|确认)','人员|协同|部门|分设|团队|仍由|主管|判断|分管'),
 ('收益口径','人效|价值|收益|节省|降本|节约|效益|回收期|测算|工时|少用|效率|净现值|成本降低|人员释放|回报|节约率|产能','成本|假设|口径|基线|基准|预计|小时|节拍|费用'),
 ('审议与授权','授权|审议|审定|签约|报批|决议|另行|验收条件|决策|批准|提请|审请|提报|待定|本次会议|前置条件|会议决定|审请|同意后|审议事项|请示','验收|扩大|扩围|移交|另议|试行期|达标|另报|里程碑|交接|风险|正式'),
)

def useful(s):
    return len(s)>=5 and not re.fullmatch(r'(?i)[\s\dA-Za-z/·\-–—|:年月日.第页共]+',s)

def title_for(p,common):
    parts=[s.strip() for s in re.split(r' · |\n',p['text']) if useful(s.strip())]
    options=[s for s in parts if s not in common]
    return (options or parts or ['隐藏页' if p['kind']=='hidden' else '页面预览'])[0][:75]

def name_pages(pages):
    d=Counter()
    for p in pages:
        d.update(set(s.strip() for s in re.split(r' · |\n',p['text']) if len(s.strip())>2))
    common={s for s,n in d.items() if n>=max(2, len(pages)*.55)}
    for p in pages:
        p['title']=title_for(p,common)

def rank(p,s):
    typ,major,minor=s
    def relevance(term,weight):
        a=set(re.findall(term,p['title']))
        b=set(re.findall(term,p['text']))
        return weight*(min(3,len(a))*3+min(5,len(b)))
    return relevance(major,4)+relevance(minor,1)

def locate(pages,ids):
    # At most 32 masks for the five positions. Assign strong matches before reusing a slide.
    best={0:(0,{})}
    weights=[tuple(rank(p,s)for s in SECTIONS)for p in pages]
    for p,w in zip(pages,weights):
        expanded=dict(best)
        for used,(merit,selection)in best.items():
            for k,score in enumerate(w):
                if score==0 or used&(1<<k):continue
                index=used|(1<<k); value=merit+score+1
                if index not in expanded or expanded[index][0]<value:
                    expanded[index]=(value,{**selection,k:p})
        best=expanded
    taken=max(best.values(),key=lambda b:b[0])[1]
    free=[p for p in pages if p not in taken.values()]
    topics=[]
    for k,tid in enumerate(ids):
        p=taken.get(k)
        if not p:
            p=free.pop(0) if free else max(pages,key=lambda v:rank(v,SECTIONS[k]))
        title=SECTIONS[k][0]if rank(p,SECTIONS[k])>=4 else ('核对第 '+str(p['p'])+' 页 · '+p['title'][:14])
        topics.append({'id':tid,'title':title,'refs':[p['p']]})
    return topics
