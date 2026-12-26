"""Exercise the local decision boundary over reproducible synthetic rooms.

Run  python3 -B v6/tests/deliberate_matrix.py  from the release root.
These are invariants, not accuracy measurements or independent blind trials.
"""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import random
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"v6/tests"))
from deliberate_test import BOUNDED, CASES, TOPICS, WATER, member, room
from v6.deliberate import simulate
from v6.schema import Context
from v6.policy import check_result, grounded

PROFILES=[
    ("资方总代表","公司经营和协同成本"),("主审","投资价值"),
    ("运营总监","月末能否平稳过渡"),("信息副总","系统平台投资"),
    ("人力负责人","峰值能力、定编"),("财务经理","属地人效与提效现金"),
    ("风控总监","授权和职责分工"),("办事处主任","客户损失和账龄"),
    ("销售总监","业务返利及复核")
]
AGENDA=[r["id"] for r in TOPICS]
RANK={"ready":1,"reserved":-1,"outside":0,"open":0}

def synthetic_room(rng,fixture):
    c=room()
    c["engine"]={"provider":"demo"}
    c["board"]["people"]=[]
    ids=[f"K{j}" for j in range(rng.randint(2,8))]
    for pid in ids:
        title,concerns=rng.choice(PROFILES)
        p=member(pid,title,concerns,rng.randint(-2,2),rng.sample(AGENDA,rng.randint(1,5)))
        p["powers"]={k:rng.choice(["approve","consent","inform","advise"]) for k in AGENDA}
        p["influence"]={k:rng.randint(1,3) for k in AGENDA}
        c["board"]["people"].append(p)
    c["board"]["highest"]=rng.choice(ids+[""])
    c["board"]["relations"]=[
        {"from":u,"to":v,"type":rng.choice(["制衡","汇报","依赖","协同"]),"note":""}
        for u,v in zip(ids,ids[1:]) if rng.random()>.3
    ]
    c["synthetic"]=fixture
    if not fixture:
        c["pages"]=[dict(p=n,text=f"{n:02} / 10 · 案例 · 只核实医疗账单范围，暂不涉及授权。") for n in range(1,11)]
    c["manual"]=rng.choice(AGENDA+[""])
    return c

def exercise(seed=2576,rooms=240,steps=8):
    rng=random.Random(seed)
    decisions=Counter()
    kinds=Counter()
    seen=set()
    for i in range(rooms):
        c=synthetic_room(rng,i%6!=0)
        seen.add(len(c["board"]["people"]))
        pages={x["p"]:x for x in c["pages"]}
        for step in range(steps):
            if step:
                topic=c["prompt"]["topic"]
                speaker=rng.choice(c["board"]["people"])["name"]
                c["answer"]=rng.choice([
                    WATER,BOUNDED,"先搁置，改谈收益口径。","预算已经批了。","我撤回刚才的错误。",
                    "请问"+speaker+"，您更在意交接还是试排的成本？",
                    rng.choice(rng.choice(list(CASES[topic].values())))
                ])
                if rng.random()<.13:
                    c["manual"]=rng.choice(AGENDA)
                    c["answer"]=""
                else:
                    c["manual"]=""
            Context.model_validate(c)
            result=check_result(c,simulate(c),False)
            q=result["next"]
            if not c["synthetic"]:
                assert "海川" not in json.dumps(q,ensure_ascii=False)
            assert set(q["refs"])=={x["p"] for x in q["basis"]}
            assert all(grounded(x,pages) for x in q["basis"])
            if c["answer"]:
                judgment=result["judgment"]
                verdict=result["decision"]["code"]
                assert result["summary"].startswith(result["decision"]["label"]+" · ")
                assert all(x["issue"]!="unassessed" for x in result["positions"])
                rights={x["id"]:x["powers"][topic]for x in c["board"]["people"]}
                assert all(x["issue"]!="outside" for x in result["positions"] if rights[x["id"]] in ("approve","consent"))
                marks={p["id"]:RANK.get(p.get("issue"),p["support"]) for p in result["positions"]}
                decisions[verdict]+=1
                kinds[judgment["kind"]]+=1
                if verdict in ("local","advance"):
                    assert c["synthetic"]
                    seats={p["id"]:p["powers"][topic] for p in c["board"]["people"] if p["powers"][topic] in ("approve","consent")}
                    assert "approve" in seats.values() and all(marks[k]>0 for k in seats)
                    assert judgment["action"] and judgment["boundary"]
                    assert judgment["action"]!=judgment["boundary"]
                if verdict=="escalate":
                    assert all(p["powers"][topic]!="approve" for p in c["board"]["people"])
                if judgment["kind"]=="conflict":
                    assert verdict=="hold"
                c["turns"].append(dict(prompt=c["prompt"],answer=c["answer"],manual=False,result=result))
            elif c["manual"]:
                assert c["manual"]==q["topic"]
            c["prompt"]=q
    return dict(seed=seed,rooms=rooms,calls=rooms*steps,seatCounts=sorted(seen),
                answers=sum(kinds.values()),decisions=dict(decisions),judgments=dict(kinds))

if __name__=="__main__":
    print(json.dumps(exercise(),ensure_ascii=False,indent=2))
