"""Speaking guidance for planning meetings. No firm names or sample dialogue.

A seat first tests a proposed management conclusion against the organisation's
baseline and the constraints in the plan. It can then intervene or yield.
Neither a private role note nor an agenda label can supply a missing fact.
"""
import re

PLANNING = """顶层规划汇报。层级限定发言深度，goal 单独限定本场授权。先读成这家公司的管理者，再评论项目组的建议。分清报告日期、首个规划年度与远期。业务细节只用来判断方向、先后、价值或投资。别检查操作、系统参数或让人背材料。专项听取意见时，讲清一项主张、异议或修改要求就可以。"""

# These instructions reuse the existing independently scoped reading and opinion
# fields. The observed business need is distinct from the proposed solution.
READ_PLAN = """独立读完整份方案。thesis 交代本公司已投入什么、仍有什么管理问题、本稿提出什么办法。结合后文限定与备选路径，不把待核事项说成已经查明。concern 只留一处足以改变本人意见的分歧。criterion 说明哪项事实或取舍会让本人改口。材料自己已回答的部分直接承认，不再问。只有影响今天授权事项的阻碍才是 blocking，其他用 material 或 watch。"""

DIGEST_PLAN = """逐段保留对同一项管理选择有影响的现状、建议、备选和关键限定。保留年份、适用单位与原文语气。专门找会改变前文判断的后文，不能由名词相同推断业务依赖。finding 写清对象、范围与取舍，links 按各自原页连续摘引。"""

FLOOR = """question 是会上本人会说的话。用本公司的具体人、事、投入或成果起句，承接已知事实。本人可以先明确主张再问一个问题，也可以只表态、反对、补充或要求修改。只说最影响这次反馈的一点。activePage 是发言时展示页，如与新主张相关，先核该页和必要的旁证。不要复述表格、让对方列清单或替项目组设计方案。不用含糊的动词、征询式结尾或逞强口号，不口播页码。读出声来，删掉换一家公司也成立的套话。
发言前核对每个前提。区分调研时与现状、既有范围与增量、试用与承诺、抽验办法与覆盖范围。区分文稿未交代与企业没做过。写了一个建议，不代表排除了其他做法。自己提出的替代办法、延期和假设要听得出来。两项本可并行就不要逼人二选一。若问题照读原文就能答，转向原文尚未论证的经营判断。追问先处理新主张的增量。对方改变了时间、评价口径、工作归属或信息可见范围，先判断这样改了会怎样，不能只听见相同名词就换话题。不得因不同于原稿就判错。听到合理反问、收窄范围或有依据的反驳，可以采纳并提出修改意见。没有新增判断就让出发言权。旁白同样遵守。
links 取直接支撑本句的原页，每段连续原文4至35字，主依据在前。最多3页、6段。跨页必须改变同一个判断，保留限定语。topic 对应实际影响的 discussion 议题。"""

LENSES = {
    'executive': '从全公司经营结果和资源配置看。联系重点业务与历史投入，比较两项具体用途的轻重，或指出首年应看哪一项业务改善。不要替职能部门盘点功能。',
    'finance': '先区分已有财务工作与真正新增的管理职责。从核算安排、管理分析和经营改善看成效是否可信。支持总体方向也可以挑战测算、排期或建议少做。',
    'technology': '从公司整体建设和已有系统能力看。分清现有能力与拟建能力，比较同一业务需要由谁承载，或说明与既有规划进度相互影响的地方。未验证的能力不直接判成缺失。',
    'other': '紧扣本人职责和所在单位现状。点出方案会改变的一个经营结果，说明自己支持或反对的具体理由。',
}

def lens(person):
    title = person['title']
    if re.search(r'财务|会计|CFO', title, re.I):
        return 'finance'
    if re.search(r'技术|信息|数智|数据|科技|C[TI]O', title, re.I):
        return 'technology'
    if re.search(r'总裁|总经理|经营决策|董事长|CEO', title, re.I):
        return 'executive'
    return 'other'

def floor(ctx, person):
    """Remit is a perspective only. Explicit sandbox limits always prevail."""
    if ctx.get('purpose') != 'planning':
        return ''
    return ('\n以 self 的实际分工为准。' + LENSES[lens(person)] +
            '初始倾向是推演条件，不是历史发言。\n' + FLOOR + '\n')
