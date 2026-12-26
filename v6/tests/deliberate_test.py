"""Offline tests for the fixture and for the model-independent decision boundary.
Run from the release root with python3 -B v6/tests/deliberate_test.py
"""
from __future__ import annotations
from copy import deepcopy
import io
import json
from pathlib import Path
import re, sys, unittest, zipfile
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from v6.deliberate import simulate, decide
from v6.schema import Result
from v6.examples import build

TOPICS=[dict(id=k,title=t,refs=r) for k,t,r in [
    ("scope","首批范围",[2,3]),("system","平台与投入",[4,5]),
    ("staffing","定编与分工",[6,7]),("value","收益口径",[8,9]),("mandate","授权与扩围",[10])]]
# Only this authored synthetic PPTX is considered. No user uploads, connection
# credential, real model, network or application source are used by the tests.
def fixture():
    with zipfile.ZipFile(io.BytesIO(build())) as doc:
        pages=[]
        for i in range(1,11):
            slide=ET.fromstring(doc.read(f"ppt/slides/slide{i}.xml"))
            text=" · ".join("".join(t.itertext()) for t in slide.findall(".//{http://schemas.openxmlformats.org/drawingml/2006/main}p"))
            pages.append({"p":i,"text":text,"kind":"text"})
        return pages

PAGES=fixture()
def member(key,title,concern,support,focus,power="advise"):
    return dict(id=key,name=key,title=title,concerns=concern,support=support,
                focus=focus,background="",interests="",boundary="",
                influence={t["id"]:3 if t["id"] in focus else 2 for t in TOPICS},
                powers={t["id"]:power for t in TOPICS})
def room():
    staff=[
        member("Han","执行总裁","集团成本、人力和授权",0,["scope","value","mandate"],"approve"),
        member("Lin","财务总监","属地入账和现金",2,["scope","staffing","value"]),
        member("Su","信息负责人","复用原系统，避免新增投入",-1,["system","mandate"])]
    staff[1]["powers"].update(scope="consent",staffing="consent",value="consent")
    staff[2]["powers"]["system"]="consent"
    board=dict(people=staff,highest="Han",relations=[{"from":"Lin","to":"Han","type":"汇报","note":"财务核算"}])
    return dict(board=board,topics=deepcopy(TOPICS),goal="试点建议",pages=PAGES,turns=[],prompt=None,
                answer="",notes=[],manual="",synthetic=True)

def norm(s):return re.sub(r"\s+","",s).rstrip("。")
def run(c,answer="",manual=""):
    c["answer"]=answer;c["manual"]=manual
    old=deepcopy(c)
    r=Result.model_validate(simulate(c)).model_dump()
    assert c==old,"simulate modified client state"
    people={p["id"]for p in c["board"]["people"]}
    assert set(x['id'] for x in r["positions"])==people
    assert r["next"]["speaker"] in people
    assert all(x['id'] in people for x in r["reactions"])
    if answer:
        for quote in r["judgment"]["evidence"]:
            assert norm(quote["quote"]) in norm(c["pages"][quote["p"]-1]["text"])
        r["decision"]=decide(c["board"],c["prompt"]["topic"],r["positions"],r["judgment"])
        c["turns"].append(dict(prompt=c["prompt"],answer=answer,result=r,manual=bool(manual)))
    else:
        assert r["judgment"] is None
    c["prompt"]=r["next"]
    return r


WATER="这件事领导很重视，我们将全力以赴，稳妥推进，确保高质量落地。"
BOUNDED="海川先试标准采购应付，争议订单仍由工厂判断。望岚只核样本，不交账。先跑一个完整月结，比较两边的总工时，没减少就不扩围。"
CASES={
  "scope":{
    "conflict":[
      "望岚已全部移交南京中心。",
      "方案明确，海川的争议付款由南京中心裁定。",
      "海川制造已经正式移交账务。",
    ],
    "safe":[
      "我不赞成按是否上线费控来排先后。海川和望岚能离开原单位独立判断的业务不同。",
      "我更愿意先让望岚试，只拿同一个月的样本对账，有争议的返利就留在销售。",
      "假如望岚已经正式移交了，谁来承担争议损失？",
      "海川争议付款留在工厂，南京只试核标准应付。望岚返利需要逐户核实。",
      "我想提醒大家，望岚已经完成样本核对了吗？",
      "我建议确认望岚已经上线费控，但不能因此排在第一批。",
      "我不同意说望岚已经正式移交。",
      "过去做过一个商贸项目，账对得上却没解决返利。这里先核返利，不能只看费控。",
      "核对过望岚的对账样本不等于将它算成正式移交。",
      "希望先听听你们更关注月结还是移交？",
    ],
  },
  "system":{
    "conflict":[
      "第5页的120万元已经获批，可以直接签约。",
      "平台投资120万已经批准。",
      "P5的平台增量投资是180万元。",
      "已入账的业务也要重新记账。",
      "回执缺失可以直接重新过账。",
      "平台120万元包含长期运维费用。",
    ],
    "safe":[
      "120万元尚未获批，不含长期运维费用。",
      "120万元不是已经获批的预算，不能动用。",
      "假定120万元已经获批，这部分也不应该直接签。",
      "如果预算已经获批，仍旧要核实运维的成本。",
      "系统改造40万元、试运行支持20万元，实际金额仍需另行核价。",
      "第5页提出复用最多减少60万元，但这个额度并未锁定。",
      "回执没回来先查原凭证，不能再过账。",
      "我不同意重新建设。旧系统先拿同一批未清项对照，能办到就不新增投资。",
      "如果原平台能合并两边的月末未清项，就暂不申请追加预算。",
    ],
  },
  "staffing":{
    "conflict":[
      "6人已经定编。",
      "第6页显示南京中心按8人试排。",
      "属地关账申报由南京中心负责。",
      "南京中心负责关账与纳税申报。"
    ],
    "safe":[
      "6人是试排方案，尚未核定编制。",
      "不同意把六人直接作为正式编制。建议等月末再做考核。",
      "P6 提到应付核对3人，独立复核2人，机动备岗1人。",
      "P7 的关账和申报留在属地。建议把跨单位的未清差异提前核对，结果留给属地决定。",
      "我个人建议按8人试排，把原来的规模作为对照。",
      "原单位负责关账，中心只跟踪未清项。",
      "先别动定编，建议安排财务和人力单做岗位负荷专项。"
    ],
  },
  "value":{
    "conflict":[
      "P8确认人效已经提升30%。",
      "人效30%就是首年承诺。",
      "方案承诺首年人效提高30%。",
      "第8页写的是远期人效提升50%。",
      "总工时不含借调工时。",
      "节省工时就等于节省现金。"
    ],
    "safe":[
      "人效提升30%是远期测算，首年不承诺。",
      "首年不承诺人效提升30%。",
      "我不同意把30%作为首年承诺。",
      "我不承诺首年一定能节约30%的人力。",
      "计划从每小时10单提升到13单，30%是远期参考。",
      "借调工时合计只算一次，不承诺现金节约。",
      "以前的项目人效已经提升30%，这次我们得先比较总工时。",
      "人效提升30%只是远期测算，也不能当成工资能少付三成。",
      "先验证总工时，再看实际减少的外包支出，净收益扣掉运维费。"
    ],
  },
  "mandate":{
    "conflict":[
      "正式移交已经获批。",
      "签约已获授权。",
      "试点通过即可正式移交。"
    ],
    "safe":[
      "这次只审议验证，签约要单独报批。",
      "没有授权不交账，未获采购批准不签约。",
      "先不谈合同，把验证结果拿回来另报。",
      "我反对说试点通过即可正式移交。",
    ]
  }
}

def demonstration():
    rows=[]
    for topic,groups in CASES.items():
        for group,examples in groups.items():
            for a in examples:
                c=room();run(c,manual=topic)
                r=run(c,a)
                j=r["judgment"]
                passed=(j["kind"]=="conflict")==(group=="conflict")
                rows.append(dict(topic=topic,expected=group,answer=a,kind=j["kind"],level=j["level"],reading=j["reading"],decision=r["decision"],passed=passed))
    return rows


class Deliberation(unittest.TestCase):
    def test_diagnostic(self):
        for row in demonstration():
            with self.subTest(utterance=row["answer"]):
                self.assertTrue(row["passed"],row)

    def test_positions_and_authority(self):
        c=room();first=run(c);water=run(c,WATER)
        self.assertNotEqual(water["positions"],first["positions"])
        self.assertNotEqual(len(set(p["support"] for p in water["positions"])),1)
        verdict=run(c,BOUNDED)
        self.assertEqual(verdict["decision"]["code"],"local")
        altered=deepcopy(c["board"]);altered["people"][0]["powers"]["scope"]="advise"
        self.assertEqual(decide(altered,"scope",verdict["positions"],verdict["judgment"])["code"],"escalate")
        altered["people"][2]["powers"]["scope"]="approve"
        self.assertEqual(decide(altered,"scope",verdict["positions"],verdict["judgment"])["code"],"verify")
        self.assertNotEqual(verdict["next"]["topic"],"scope")
        manual=run(c,manual="scope")
        self.assertEqual(manual["positions"],[dict(p,issue="unassessed")for p in verdict["positions"]])

    def test_undo_only_stated_error(self):
        c=room();run(c,manual="system")
        wrong=run(c,"120万元已经获批。")
        self.assertEqual(wrong["judgment"]["kind"],"conflict")
        self.assertEqual(wrong["decision"]["code"],"hold")
        fixed=run(c,"我更正，120万元只是暂估，尚未获批。")
        self.assertEqual(fixed["judgment"]["resolves"],[1])
        self.assertNotIn("已经获批",fixed["next"]["text"])

    def test_other_deck_cannot_become_case(self):
        c=room();c.update(synthetic=False,pages=[dict(p=i,text="预审商户分润范围，法务复核后另行提请审议。") for i in range(1,11)])
        initial=run(c)
        reply=run(c,"预算120万元已获批。")
        self.assertEqual(reply["judgment"]["kind"],"pending")
        for msg in (initial,reply):
            self.assertNotRegex(json.dumps(msg,ensure_ascii=False),"海川|望岚|南京中心|平台增量|30%|120万元")


    def test_no_one_can_vote_past_a_required_seat(self):
        c=room();run(c);r=run(c,BOUNDED)
        j=r["judgment"]
        seats=r["positions"]
        self.assertEqual(r["decision"]["code"],"local")
        # A critical adviser has a voice but not a veto.
        self.assertTrue(any(p["id"]=="Su" and p["support"]<0 for p in seats))
        self.assertNotIn("Su",r["decision"]["why"])  # no dissent on an unrelated motion
        reserved=[dict(x,issue="reserved") if x["id"]=="Su" else x for x in seats]
        checked=decide(c["board"],"scope",reserved,j)
        self.assertEqual(checked["code"],"local")
        self.assertIn("Su",checked["why"])
        b=c["board"]
        b["highest"]="Su"
        with self.subTest(rule="hierarchy cannot invent formal powers"):
            self.assertEqual(decide(b,"scope",seats,j)["code"],"local")
        with self.subTest(rule="professional consent cannot be inferred from initial sentiment"):
            self.assertEqual(decide(b,"scope",[p for p in seats if p["id"]!="Lin"],j)["code"],"verify")
        for gate in ["approve","consent"]:
            b["people"][2]["powers"]["scope"]=gate
            with self.subTest(rule="withholding",role=gate):
                self.assertEqual(decide(b,"scope",seats,j)["code"],"verify")
        all_yes=[dict(p,support=2,issue="ready") for p in seats]
        for k in ("approval","consent"):
            with self.subTest(rule="evidence before powers",kind=k):
                b["people"][2]["powers"]["scope"]="approve" if k=="approval" else "consent"
                self.assertEqual(decide(b,"scope",all_yes,dict(j,kind="conflict"))["code"],"hold")
                self.assertEqual(decide(b,"scope",all_yes,dict(j,level="hold"))["code"],"hold")
                self.assertEqual(decide(b,"scope",all_yes,dict(j,boundary=""))["code"],"verify")
                self.assertEqual(decide(b,"scope",all_yes,dict(j,level="proceed",evidence=[]))["code"],"verify")
        for p in b["people"]:p["powers"]["scope"]="advise"
        self.assertEqual(decide(b,"scope",all_yes,j)["code"],"escalate")

    def test_relationships_change_speaker_not_power(self):
        def flow(edge="",strong="",skeptic=""):
            c=room()
            chair=c["board"]["people"][0]
            chair["support"]=1
            advisers=[member(k,"运营总监","组织职责",-1 if k==skeptic else 0,["scope"]) for k in ("Li","Wu")]
            if strong:
                for p in advisers:p["influence"]["scope"]=3 if p["id"]==strong else 1
            c["board"]["people"]=[chair,*advisers]
            c["board"]["relations"]=[{"from":"Han","to":edge,"type":"制衡","note":"人力安排"}] if edge else []
            self.assertEqual(run(c)["next"]["speaker"],"Han")
            return run(c,WATER)
        a=flow("Li");b=flow("Wu")
        self.assertEqual((a["next"]["speaker"],b["next"]["speaker"]),("Li","Wu"))
        self.assertEqual(a["positions"],b["positions"])
        self.assertEqual(a["decision"],b["decision"])
        self.assertEqual(flow(strong="Wu")["next"]["speaker"],"Wu")
        self.assertEqual(flow(strong="Li")["next"]["speaker"],"Li")
        self.assertEqual(flow(skeptic="Wu")["next"]["speaker"],"Wu")

    def test_invitation_is_independent_of_proposal(self):
        c=room();initial=run(c)
        question="想请教一下信息负责人，您更在意原系统复用还是新增投资？"
        q=run(c,question)
        self.assertEqual(q["next"]["speaker"],"Su")
        self.assertEqual(q["next"]["topic"],"system")
        self.assertEqual(q["judgment"]["kind"],"pending")
        self.assertEqual([p["support"] for p in q["positions"]],[p["support"] for p in initial["positions"]])
        statement="建议先验证现有系统汇总未清项的能力，正式账不动。"
        both=run(c,statement+question)
        self.assertEqual(both["next"]["speaker"],"Su")
        self.assertEqual(both["judgment"]["kind"],"proposal")
        self.assertIn("未清项",both["judgment"]["action"])
        self.assertNotIn("您",both["judgment"]["action"])
        self.assertNotEqual(q["positions"],both["positions"])
        self.assertEqual(run(c,statement.replace("。","！"))["positions"],both["positions"])

    def test_objection_and_comparable_case(self):
        for answer in [
            "我不同意只看费控上线。望岚的返利判断还留在业务，全部移交反而增加双方工作。",
            "过去做过一个商贸项目，对账集中以后仍然要销售确认返利。这个教训对望岚有借鉴。",
            "交接职责还没定，我建议先不定编，交给岗位评估专项再看。"
        ]:
            with self.subTest(answer=answer):
                c=room();intro=run(c,manual="staffing" if "定编" in answer else "scope")
                result=run(c,answer)
                self.assertEqual(result["judgment"]["kind"],"proposal")
                self.assertTrue(all(x["support"]>=y["support"] for x,y in zip(result["positions"],intro["positions"])))

    def test_withdrawal_is_scoped(self):
        c=room();first=run(c,manual="system")
        wrong=run(c,"平台投资120万元批下来了，维护也含在里面。")
        self.assertEqual(wrong["judgment"]["kind"],"conflict")
        unrelated=run(c,"请看第1页，我撤回签约成本的估计。")
        self.assertEqual(unrelated["judgment"]["resolves"],[])
        self.assertIn("旧陈述待核",unrelated["summary"])
        fixed=run(c,"我撤回刚才那句120万元已获批。")
        self.assertEqual(fixed["judgment"]["kind"],"correction")
        self.assertEqual(fixed["judgment"]["resolves"],[1])
        self.assertEqual([p["support"] for p in fixed["positions"]],[p["support"] for p in first["positions"]])

    def test_no_evidence_no_fact_finding(self):
        c=room();c["pages"]=deepcopy(PAGES);c["pages"][4].update(kind="ocr",text="第5页 图像待核对")
        initial=run(c,manual="system")
        answer=run(c,"120万元已经获批。")
        self.assertEqual(answer["judgment"]["kind"],"pending")
        self.assertFalse(answer["judgment"]["evidence"])
        self.assertEqual([dict(p,issue="unassessed") for p in answer["positions"]],initial["positions"])
        self.assertTrue(all(p["issue"] in ("open","outside") for p in answer["positions"]))

    def test_user_deck_content_over_page_numbers_and_headers(self):
        c=room();c["synthetic"]=False
        fragments=["说明","范围","仅三家网点拟纳入第一批。","系统改造拟保留原有通路。","方案概述",
                   "分工调整由总部审批。","第五章","收益测算采用同期间基线。","暂无口径","本次只核实建议范围，预算另报。"]
        c["pages"]=[dict(p=n,text=f"{n:02d} / 10 · 测试材料 · 仅供内部讨论 · {v}",kind="text") for n,v in enumerate(fragments,1)]
        for topic,p in zip(TOPICS,[3,4,6,8,10]):
            with self.subTest(topic=topic["title"]):
                q=run(c,manual=topic["id"])["next"]
                self.assertEqual(q["refs"],[p])
                self.assertIn(fragments[p-1].rstrip("。"),q["text"])
                self.assertNotRegex(q["text"],r"测试材料|内部讨论|/ 10|海川|望岚")
        c["pages"][-1]["text"]="10 / 10"
        self.assertIn("可读文字不足",run(c,manual="mandate")["next"]["text"])



    def test_action_is_not_its_own_boundary(self):
        text="先用现有系统验证能否汇总未清项"
        c=room();run(c,manual="system")
        loose=run(c,text+"。")
        self.assertEqual(loose["judgment"]["action"],text)
        self.assertFalse(loose["judgment"]["boundary"])
        self.assertEqual(loose["decision"]["code"],"verify")
        c=room();run(c,manual="system")
        clear=run(c,text+"，不动正式账。")
        self.assertEqual(clear["judgment"]["boundary"],"不动正式账")
        self.assertEqual(clear["decision"]["code"],"local")
        double={**clear["judgment"],"boundary":text+"。"}
        self.assertEqual(decide(c["board"],"system",clear["positions"],double)["code"],"verify")

    def test_picked_up_remark_keeps_pending_business(self):
        c=room();opened=run(c)
        result=run(c,BOUNDED)
        aside=result["reactions"][-1]
        self.assertEqual(aside["id"],"Lin")
        now={**opened["next"],"speaker":aside["id"],"text":aside["text"]}
        c.update(prompt=now,respondingTo=True)
        risky=deepcopy(c)
        answer=run(c,"我会把原单位退补的工时也列上，只比较双方合计。")
        for field in ("topic","speaker","text","refs","basis"):
            self.assertEqual(answer["next"][field],result["next"][field])
        risky.update(intent="clarify")
        wrong=run(risky,"方案已明确，望岚已正式移交南京中心。")
        self.assertEqual(wrong["judgment"]["kind"],"conflict")
        self.assertEqual(wrong["decision"]["code"],"hold")

    def test_clarifying_does_not_mask_assertions(self):
        for answer,expected in [("让我把这个前提再对一下。","pending"),("120万元已经获批。","conflict"),("我反对直接确定平台投资，先验证既有系统。","proposal")]:
            c=room();initial=run(c,manual="system");c["intent"]="clarify"
            with self.subTest(answer=answer):
                r=run(c,answer)
                self.assertEqual(r["judgment"]["kind"],expected)
                if expected=="pending":
                    self.assertEqual([x["support"]for x in r["positions"]],[x["support"]for x in initial["positions"]])

    def test_prompt_basis_points_to_real_page_text(self):
        for topic in TOPICS:
            c=room()
            for r in [run(c,manual=topic["id"]),run(c,WATER)]:
                with self.subTest(topic=topic["id"],question=r["next"]["text"]):
                    q=r["next"]
                    self.assertEqual(set(q["refs"]),{x["p"]for x in q["basis"]})
                    for x in q["basis"]:
                        self.assertTrue(4<=len(x["quote"])<=90)
                        self.assertIn(x["quote"],PAGES[x["p"]-1]["text"])



    def test_item_readiness_is_independent_of_overall_support(self):
        text="先用现有系统验证能否汇总未清项，不采购。"
        for finance_gate,reply,code in [
                (False,text,"local"),
                (True,text,"verify"),
                (True,"先用现有系统验证能否汇总未清项，财务正式账不动。","local")]:
            with self.subTest(finance_gate=finance_gate,reply=reply):
                c=room()
                people=c["board"]["people"]
                people[2]["support"]=-2
                if finance_gate:
                    people[1]["powers"]["system"]="consent"
                run(c,manual="system")
                r=run(c,reply)
                current={p["id"]:p for p in r["positions"]}
                self.assertEqual(r["decision"]["code"],code)
                self.assertEqual(current["Su"]["support"],0)
                self.assertEqual(current["Su"]["issue"],"ready")
                self.assertEqual(current["Lin"]["support"],2)
                if code=="verify":
                    self.assertEqual(current["Lin"]["issue"],"open")
                    self.assertEqual(r["next"]["topic"],"system")
                    self.assertIn("Lin",r["decision"]["why"])
                if not finance_gate:
                    self.assertEqual(current["Lin"]["issue"],"outside")
        c=room()
        run(c,manual="system")
        doubtful=run(c,"先验证平台，历史样本不动。")
        self.assertEqual(doubtful["decision"]["code"],"verify")
        self.assertEqual(doubtful["positions"][2]["issue"],"reserved")


if __name__=="__main__":
    if "--json" in sys.argv:
        print(json.dumps(demonstration(),ensure_ascii=False,indent=2))
    else:
        unittest.main()
