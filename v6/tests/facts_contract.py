"""Offline professional evidence contracts.

The first group exercises the same visible pages as a fresh browser upload.
Other groups synthesize new values and permute rows, columns and page numbers.
No saved transcripts or model calls are required.
"""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v6.app import example
from v6.facts import FactBook


def grid(n, rows, native=True, kind="text"):
    if native:
        title = "模拟材料 · "
        text = title + " · ".join(c for row in rows for c in row)
        return dict(p=n, kind=kind, text=text, tables=[
            dict(start=len(title), rows=len(rows), columns=len(rows[0]))])
    return dict(p=n, kind=kind, text="\n".join("｜".join(r) for r in rows))


class Checks(unittest.TestCase):
    def supported(self, book, text, status="confirmed", **kw):
        result = book.audit(text, **kw)
        self.assertFalse(result["conflict"], text)
        if status:
            self.assertIn(status, [i["status"] for i in result["issues"]], text)
        return result

    def conflict(self, book, text, *, status="conflict", **kw):
        result = book.audit(text, **kw)
        self.assertTrue(result["conflict"], text)
        self.assertIn(status, [issue["status"] for issue in result["issues"]], text)
        self.assertTrue(result["evidence"])
        self.assertLessEqual(len(result["refs"]), 3)
        for link in result["evidence"]:
            self.assertIn(link["quote"], book.pages[link["p"]]["text"])
            self.assertTrue(4 <= len(link["quote"]) <= 200)
        self.assertTrue(result["repair"])
        self.assertFalse(book.audit(result["repair"], role="question")["conflict"], text)
        return result


class ExpenseChecks(Checks):
    @classmethod
    def setUpClass(cls):
        data = example()
        assert data["synthetic"]
        cls.pages = data["pages"]
        cls.book = FactBook(cls.pages)

    def test_preserve_two_scenario_rows_even_with_true_but_irrelevant_citation(self):
        q = "BX-0726 降额后，初审再快也不能按原金额冲借款，你打算怎么把属地重算占用的时间纳入两种做法的对照？"
        links = [dict(p=6, quote="属地暂停过账，重算冲借款和应付额")]
        a = self.conflict(self.book, q, links=links, role="question")
        self.assertIn(3, a["refs"])
        self.assertIn(6, a["refs"])
        both = [e["quote"] for e in a["evidence"] if e["p"] == 3]
        self.assertTrue(any("批准超标" in q and "1,500" in q for q in both))
        self.assertTrue(any("员工改单" in q and "1,340" in q for q in both))
        self.assertIn(3, self.book.related("改单后原来冲的借款有变化吗？"))
        self.assertIn(12, self.book.related("过账前怎样复核借款余额？"))

    def test_parallel_columns_and_repricing(self):
        self.supported(self.book, "降额后借款仍扣一千二，员工实付一千三百四十元。")
        self.supported(self.book, "两种情况借款抵扣仍为1200元，费用降了，员工实收额随之改变。")
        self.supported(self.book, "降额后净额从1500元降到1340元。")
        self.conflict(self.book, "未批且员工改单后，净额还是1,500元。")
        self.conflict(self.book, "批准超标时东厂分摊1524元。")
        self.conflict(self.book, "本单成本按净额分摊。")

    def test_balance_change_is_a_different_event(self):
        self.supported(self.book, "假如可冲借款余额变动，降额后就不能按原金额冲借款。", "hypothesis")
        self.supported(self.book, "员工改单后不能按原净额付款，抵扣的借款仍为一千二。")
        self.conflict(self.book, "员工降额后借款余额也随之变化。", status="unsupported")
        self.supported(self.book, "财务要重新核余额，这不代表借款余额变化。", None)
        self.supported(self.book, "若另有还款，先冻结原净额再按余额重算。", None)

    def test_exact_correction_only(self):
        bad = "借款余额没变，员工降额改单后冲借款就从1200元降到1040元。"
        good = "我更正，原借款余额没变，批准超标与未批改单都冲借款1200元，改变的是实付1500和1340元。"
        self.conflict(self.book, bad)
        self.supported(self.book, good)
        self.assertTrue(self.book.corrects(bad, good))
        self.assertFalse(self.book.corrects(bad, "撤回，听你们的。"))
        self.assertFalse(self.book.corrects(bad, "更正，初审还余45分钟。"))
        self.assertFalse(self.book.corrects(bad + "初审借来三小时刚够用。", good))
        self.assertTrue(self.book.corrects(bad + "初审借来三小时刚够用。", good + "初审加上支援余45分钟。"))
        self.supported(self.book, "没批改单以后实付1500元，不对，是1340元。")

    def test_deltas_have_subject_direction_and_basis(self):
        good = "降额后借款抵扣不变，员工净付额少了160元。"
        bad = "降额后借款抵扣少了160元，实付没有变化。"
        self.conflict(self.book, bad + "我建议先保留两条路径做对照。")
        self.supported(self.book, good)
        self.conflict(self.book, "改单后净额比原来增加160元。")
        self.conflict(self.book, "没批后的净付额少了150元。")
        self.conflict(self.book, "降额后净额升至1340元。")
        self.conflict(self.book, "员工实收比批准超标多160元。")
        self.supported(self.book, "批准后实付比未批高160元。")
        self.supported(self.book, "我不能承诺改单后员工实收不变，须先复核余额。", None)
        self.supported(self.book, "员工改单后实付降至1340元，抵扣未变。")
        self.supported(self.book, "假设另有还款，降额后借款抵扣减少160元，实付不变。", "hypothesis")
        self.supported(self.book, "建议另算一版，抵扣少160元、净付不变，供比较。", None)
        self.assertTrue(self.book.corrects(bad, "我更正，" + good))
        self.assertFalse(self.book.corrects(bad, "我更正，借款抵扣没变。"))
        self.assertFalse(self.book.corrects("没批后净付额少150元。", "净付少了。"))
        self.assertTrue(self.book.corrects("净额比批准超标少140元。", "更正，净额少160元。"))
        self.assertTrue(self.book.corrects("没批后净付少120元。", "更正，净付从1500变为1340。"))

    def test_peak_spare_is_not_monthly_idle_time(self):
        exact = "初审加上三小时支援，峰日余45分钟，其他条件不变，最多再补审15次。"
        self.supported(self.book, exact)
        self.supported(self.book, "峰日初审几乎用尽可用时间。", None)
        self.supported(self.book, "初审只剩0.75小时，独立复核支援后没有余量。")
        for wrong in ("月末借来的三小时刚够补初审",
                      "初审借来的三小时刚好用完了，没有一点余量。",
                      "峰日初审加支援后只余30分钟。",
                      "初审的本岗缺口是3小时。",
                      "独立复核加上支援还剩45分钟。",
                      "初审还可以再多做20次补审。"):
            with self.subTest(wrong=wrong):
                a = self.conflict(self.book, wrong, role="question")
                self.assertIn(9, a["refs"])
        self.assertTrue(self.book.corrects("月末借来的三小时刚够补初审", exact))
        self.assertFalse(self.book.corrects("月末借来的三小时刚够补初审", "独立复核支援后没有余量。"))
        self.assertIn(8, self.book.audit(exact)["refs"])

    def test_unobservable_queue_vs_sampling_bias(self):
        s = "中心一停收，队列就看不见新单了；你打算从哪儿取同批样本？"
        a = self.conflict(self.book, s, role="question", status="unsupported")
        self.assertTrue({15, 16} <= set(a["refs"]))
        self.assertTrue(self.book.corrects(s, "我撤回。停收不等于队列不可见。"))
        self.supported(self.book, "如果停收期间查不到新单，样本怎么补全？", "hypothesis")
        h = self.supported(self.book, "只取已受理单，停收时留在原单位的单会不会漏掉？", "hypothesis")
        self.assertTrue({15, 16} <= set(h["refs"]))
        self.assertIn("proposal", self.book.audit("建议按两厂费控提单取样，纳入停收和退补。")["source"])

    def test_metric_subject_not_just_the_nearest_number(self):
        for s in ("补审一次需要3分钟，初审余量经不起波动。",
                  "初审补足缺口需要135分钟。",
                  "初审额外补审15次需45分钟。",
                  "初审余45分钟，再来15次补审就一点余量都没有。",
                  "初审有45分钟余量，如再退补15次，刚好够。",
                  "未批后员工实付1340元，我认可1340元。"):
            with self.subTest(statement=s):
                self.supported(self.book, s, None)
        self.conflict(self.book, "峰日初审需要21小时。")
        self.conflict(self.book, "本次初审只需10小时。")
        self.conflict(self.book, "初审加支援后再来12次补审就一点余量都没有。")

    def test_compound_durations_before_and_after_support(self):
        for s in ("峰日初审本岗差两小时十五分，支援后余四十五分钟。",
                  "初审需二十小时十五分钟，支援前还差2个小时15分。",
                  "初审加上机动还余45分钟，原缺口是两小时又十五分。",
                  "初审缺口两小时十五分，借来三小时后多出45分钟。"):
            with self.subTest(statement=s):
                self.supported(self.book, s)
        self.conflict(self.book, "初审支援前还差两小时十分，支援后余45分钟。")
        self.conflict(self.book, "初审支援后差两小时十五分。")
        self.conflict(self.book, "初审支援前还差两小时十五分，支援后还差45分。")
        self.assertTrue(self.book.corrects("初审支援后还差2小时。", "初审支援后多45分钟。"))
        self.assertFalse(self.book.corrects("初审支援前差2小时。", "初审支援后多45分钟。"))
        self.supported(self.book, "若支援未到，初审当天还差两个半小时怎么办？", "hypothesis")

    def test_distinct_clock_and_payout(self):
        self.conflict(self.book, "退补期间中心和员工等待都暂停计时。")
        self.supported(self.book, "退补期间中心暂停，员工等待继续计时。")
        self.conflict(self.book, "影子试算能证明员工已经到账。")
        self.supported(self.book, "影子验证不发真实资金指令，实到账时间另行验证。", None)

    def test_original_distribution_and_proposed_change(self):
        self.conflict(self.book, "原定的两周影子样本为东厂100单、西厂200单。")
        self.supported(self.book, "东厂200单、西厂100单是原定影子样本。")
        self.supported(self.book, "我建议把P16的样本改成东厂100单、西厂200单。", "hypothesis")
        self.supported(self.book, "提请修改影子验证样本，东厂130单西厂170单。", "hypothesis")

    def test_negations_and_scenarios_do_not_create_false_errors(self):
        for s in ("退补时员工总等待不停表。", "建议模拟停收后看不到新单的场景。",
                  "只比较历史实际到账时点，不承诺影子测试能让员工更快收款。",
                  "这不代表初审刚好够，加上支援还有45分钟。",
                  "初审支援后再多做十五次补审，余量刚好用完。"):
            with self.subTest(statement=s):
                self.supported(self.book, s, None)

    def test_hidden_ocr_and_arithmetic_disagreement(self):
        for kind in ("hidden", "ocr", "none"):
            book = FactBook([dict(self.pages[2], kind=kind)])
            self.assertFalse(book.guide())
            self.assertFalse(book.audit("改单后实付1500元。")["conflict"])
        unsafe = deepcopy(self.pages[2])
        unsafe["text"] = unsafe["text"].replace("1,340", "1,840")
        self.assertNotIn(3, FactBook([unsafe]).related("抵扣借款"))


class OtherTables(Checks):
    def test_column_names_units_and_hypotheses(self):
        table = [
            ["区域", "本季办件(万件)", "下季目标(万件)", "审批人", "受理方"],
            ["港口", "1.3", "2.6", "分部经理", "总务岗"],
            ["北湾", "2.2", "3.1", "财务总监", "区域团队"]]
        for native in (True, False):
            with self.subTest(native=native):
                book = FactBook([grid(133, table, native)])
                self.conflict(book, "按原表，北湾本季办件是1.3万件。")
                self.conflict(book, "我看到港口的下季目标是3.1万件。")
                self.conflict(book, "北湾的审批人是分部经理。")
                self.supported(book, "北湾本季办件22000件。")
                self.supported(book, "建议港口下季目标1.8万件。", "hypothesis")
                self.supported(book, "如果下季多招两个人，北湾的下季目标4万件。", "hypothesis")
                self.assertIn("港口行", json.dumps(book.guide("港口下季目标"), ensure_ascii=False))

    def test_named_conflicting_duplicate_requires_scope(self):
        r = [["仓库", "处理量(件)"], ["备件库", "555"]]
        b = FactBook([grid(8, r), grid(27, [r[0], ["备件库", "685"]])])
        self.assertFalse(b.audit("备件库处理量685件。")["conflict"])
        self.conflict(b, "备件库处理量685件。", links=[dict(p=8, quote="备件库 · 555")])

    def test_shuffled_non_employee_settlement_and_dynamic_deduction(self):
        lines = [
            ["补偿", "模拟补付", "核定金额", "扣除预付款"],
            ["材料费剔除", "391元", "641元", "250元"],
            ["质保批准", "621元", "921元", "300元"]]
        for native in (True, False):
            b = FactBook([grid(71, lines, native)])
            self.conflict(b, "材料费剔除之后，模拟补付621元。")
            self.supported(b, "材料费剔除以后，扣除预付款250元，模拟补付391元。")
            self.conflict(b, "材料费剔除后预付款抵扣不变。")
            self.supported(b, "假如另有退款，预付余额另行核对。", None)
            self.conflict(b, "剔除后预付款抵扣多了50元。")
            self.conflict(b, "剔除之后补付少了280元。")
            self.supported(b, "剔除后扣除预付款减少50元，补付少230元。")
            self.supported(b, "剔除后补付降至391元，预付款抵扣降到250元。")
            self.conflict(b, "抵扣和补付都比质保批准时少50元。")
            self.supported(b, "材料费剔除后的补付比质保批准时少230元。")

    def test_staffing_recomputes_from_other_values_and_units(self):
        t = [["业务", "机动支援", "当日需要", "本岗可用"],
             ["审核", "95分钟", "7小时", "375分钟"],
             ["收件", "1小时", "360分钟", "5小时"]]
        b = FactBook([grid(52, t)])
        self.supported(b, "审核加上支援还有50分钟，收件拿到支援刚好够。")
        self.conflict(b, "审核加上支援只余45分钟。")
        self.conflict(b, "审核岗本身还有50分钟余量。")
        self.conflict(b, "收件用了支援还剩50分钟。")
        self.supported(b, "审核机动支援1小时35分，本岗六小时十五分钟。")
        self.conflict(b, "审核需要七小时，但机动支援1个半小时。")


if __name__ == "__main__":
    unittest.main()
