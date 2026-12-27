"""Explicitly synthetic replies for the 6.15 browser and ASGI checks only.

There are no model calls. These fixtures describe alternative histories, not
a generation policy. They are not imported from any production module.
"""
import asyncio
from copy import deepcopy
from v6.tests.test_context614 import Frozen
from v6.local_room import signature


INTRO = '首站原本由合作馆讲解，现在要求我们驻场。我建议保留主馆续约专场，先谈改期。'
THANKS = '谢谢刚才把原方案讲清楚。对方没有撤回驻场条件，也没有答复改期。我把改期作为保留首站的前提。'
MAIN = '如果改期谈不成，先保护续约窗口。首站暂缓，其他合作馆的意向要另行核实。'
SUPPORT = '这点我支持顾问。以前讲解由合作馆承担，派人驻场是后来加的签约条件。'
OPPOSE = '我不同意先把首站留在计划里。合作馆还没有同意改期，主馆的专场却已经撞期。'
CHANGE = '那我接受把驻场和档期放在一起谈。巡展方向保留，首站能不能换一家？'
HOLD = '既然合作馆还没答复，原站先别列进本季。有没有必要保留这条巡展路线？'
FIRST = '我想把首站留在本季，但不能动续约专场。合作馆如果坚持原档期，这一站还去不去？'
INTERRUPT = '先确认一点，对方把派讲师列为签约条件，这一条撤回了吗？'
CAUTION = '我不赞成先把原站排进本季。讲师还得驻场，如果撞期就没法两边兼顾。'
WRAP = '那就把首站暂缓、巡展方向保留这两点写进修订意见。其他场馆的条件还要再谈。'


class Receipts(Frozen):
    def __init__(self,mode='support',delay=0):
        super().__init__()
        self.mode=mode
        self.delay=delay
        self.concurrent=self.peak=0

    def register(self, board):
        self.names={p['title']:p['id'] for p in board['people']}
        self.helper='S2' if 'S2' in self.names.values() else 'F'
        self.listener='S1' if 'S1' in self.names.values() else None
        self.lead='M'
        self.questioner='T'

    async def infer(self,key,phase,packet):
        self.concurrent+=1
        self.peak=max(self.concurrent,self.peak)
        try:
            await asyncio.sleep(self.delay)
            return await self.supply(key,phase,packet)
        finally:
            self.concurrent-=1

    async def supply(self,key,phase,packet):
        data=packet['data']
        stage=data['发言关系']['阶段']
        opening=stage=='顾问开场'
        aside=stage=='先回应插问'
        if phase=='plan':
            self.step='offer' if opening else 'reframe' if aside else 'close'
            return await super().infer(key,phase,packet)
        props=packet['schema']['properties']
        v={k:(f['enum'][0] if 'enum' in f else '保持主馆专场。') for k,f in props.items()}
        seat=self.names[data.get('席位') or data['本席']['本职']]
        self.calls.append((key,phase,seat,deepcopy(packet)))
        chair=seat==self.lead
        sponsor=seat==self.helper
        ask=seat==self.questioner
        if phase=='read':
            pool=list(data['材料原文'])
            v.update(主张='在主馆续约窗口之外安排首站。',底线='主馆专场不动。',待议='能否改期？',
                     依据='P3.3' if 'P3.3' in pool else pool[0],关联='P4.5' if 'P4.5' in pool else pool[-1])
        if phase=='seat':
            contacts=data.get('同一议题已公开原话',{})
            handle='R1-'+self.helper
            prior=contacts.get(handle,{}).get('原话')
            v.update(行为='听取',发言='',本职判断='本轮没有新增意见。',单项='未涉及',依据='P3.3',关联='P3.5',
                     接话意图='听取',接续何人='顾问',全案立场='保持',顾问信任='保持')
            if chair:
                v.update(行为='质疑',发言=FIRST,接话意图='追问',单项='待议',本职判断='续约窗口优先，首站安排待议。')
                if aside:
                    v.update(发言=CHANGE if prior==SUPPORT else HOLD,单项='保留' if prior!=SUPPORT else '接受',
                            本职判断='有条件保留首站。' if prior==SUPPORT else '不宜预列首站。',
                            接续何人=handle if prior else '顾问',接话意图='调和' if prior else '陈述',
                            依据='P4.4',关联='P4.5',顾问信任='增加')
                elif not opening:
                    v.update(发言=WRAP,行为='收束',单项='接受',接话意图='支持',本职判断='赞成修订方向，保留待证安排。')
            if sponsor and opening and self.mode!='silent':
                opposite=self.mode=='opposite'
                v.update(行为='补充',发言=OPPOSE if opposite else SUPPORT,
                         接话意图='反对' if opposite else '支持',单项='保留' if opposite else '接受',
                         本职判断='暂不列入计划。' if opposite else '支持保护主馆专场，不代表同意原定档期。',
                         依据='P4.5' if opposite else 'P2.5',关联='P3.3' if opposite else 'P4.4',
                         回应片段=props['回应片段']['enum'][-1])
            if ask and opening:
                v.update(行为='质疑',发言=INTERRUPT,接话意图='追问',单项='保留',本职判断='先核实驻场条件。',依据='P4.4',关联='P4.5')
            if ask and aside:
                v.update(行为='补充',发言=CAUTION,接话意图='反对',单项='保留',本职判断='不作未经确认的讲师安排。',
                         接续何人='R1-'+self.lead if 'R1-'+self.lead in contacts else '顾问',顾问信任='增加',全案立场='更支持',
                         依据='P3.3',关联='P3.5',回应片段=props['回应片段']['enum'][-1])
            if seat==self.listener and aside and prior:
                v.update(接续何人=handle,本职判断='继续保持续约窗口。',单项='接受' if prior==SUPPORT else '保留',
                         顾问信任='增加',依据='P1.3',关联='P3.5')
        if phase=='check':
            v.update(事实依据=data['本席所引'][0],必要前提=data['本席所引'][-1],
                     理由='主馆续约窗口。',角色='主责' if chair else '关联',推进='新障碍',
                     接话核对='指向准确',变化依据='仅局部',全案变化有据='否')
            if sponsor and opening:
                v.update(推进='独立补充',理由='原定讲解安排和签约新条件不能混淆。')
                if self.mode=='invalid':v.update(事实依据='缺证')
                if self.mode=='over':v.update(权限='越权')
                if self.mode=='misquote':v.update(接话核对='误述他人')
            if ask and opening:v.update(推进='未回应的条件',理由='签约条件是否仍然有效。')
            if chair and not opening:v['推进']='新事实改变取舍' if aside else '确认边界'
            if aside and (chair or seat==self.listener) and isinstance(data['接话依据']['对象'],dict):
                v.update(改变判断所据='先前席位原话',变化依据='新增依据')
            if ask and aside:
                v.update(推进='独立补充',理由='新合作馆的讲师条件未确认。',变化依据='新增依据',全案变化有据='是')
        assert all(a in v and ('enum' not in f or v[a] in f['enum']) for a,f in props.items())
        return dict(model=key+'-612',hash=signature(packet),result=v)
