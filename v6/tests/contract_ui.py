"""Chromium to FastAPI to mocked provider to HTML, using only the generated BX example."""
import json
import unittest
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

import contract_flow as flow


class InterfaceContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        flow.DispatchTests.setUpClass()
        runtime = sync_playwright().start()
        cls.addClassCleanup(runtime.stop)
        cls.browser = runtime.chromium.launch(
            executable_path="/usr/bin/chromium",
            args=["--no-sandbox", "--disable-background-networking", "--disable-component-update",
                  "--host-resolver-rules=MAP * ~NOTFOUND"])
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.server = flow.DispatchTests()
        self.server.setUp()
        self.addCleanup(self.server.doCleanups)
        self.page = self.browser.new_page(viewport={"width": 1310, "height": 820},
                                          accept_downloads=True, service_workers="block")
        self.addCleanup(self.page.close)
        self.el = self.page.locator
        self.errors = []
        self.page.route("**/*", self.intercept)
        self.page.set_default_timeout(7500)
        self.page.on("pageerror", lambda _: self.errors.append("browser error"))
        self.page.goto(flow.ORIGIN + "/v6/")
        self.el("#toSandbox").wait_for()
        self.assertIn("本地", self.el("#modelState").text_content())
        self.assertEqual(self.server.calls, [])

    def intercept(self, route):
        request = route.request
        if not request.url.startswith(flow.ORIGIN + "/"):
            self.errors.append("blocked external request")
            return route.abort()
        values = {"headers": {"X-Contra": request.headers.get("x-contra", "")}}
        if request.method == "POST":
            values["json"] = request.post_data_json
            # Replay the old joint response schema on its original wire protocol.
            # New independent calls have a separate contract and mock transport.
            if request.url.endswith(("/respond","/minutes")):
                for field in ("purpose","memory","seatModels"):
                    values["json"].pop(field,None)
        res = self.server.client.request(request.method, urlsplit(request.url).path, **values)
        self.server.safe(res.text)
        headers = {k: v for k, v in res.headers.items() if k not in ("content-encoding", "content-length")}
        route.fulfill(status=res.status_code, headers=headers, body=res.content)

    def press(self, code):
        self.el('[data-act="' + code + '"]:visible').first.click()

    def request(self, operation, action, status=200):
        with self.page.expect_response("**/v6-api/" + operation) as event:
            action()
        self.assertEqual(event.value.status, status)
        self.el("#progress").wait_for(state="hidden")
        return event.value.json()

    def choose(self, model, probe=True):
        self.el("#model").click()
        self.el("#settings-dialog").wait_for()
        self.press("engine:" + model["provider"])
        self.assertEqual(self.el("#api-base").input_value(), model["base"])
        self.assertEqual(self.el("#api-alias").input_value(), model["credential"])
        self.request("models", lambda: self.press("fetch-models"))
        self.el("#model-list").select_option(flow.TITLE)
        if probe:
            self.request("probe", lambda: self.press("probe"))
            snapshot = flow.SNAP if model == flow.MODEL else flow.OTHER
            self.el("#probe-info").filter(has_text=snapshot).wait_for()
        self.press("apply-engine")
        self.el("#settings-dialog").wait_for(state="detached")
        self.assertEqual(self.el("#release").get_attribute("aria-checked"), "false")

    def allow(self):
        checkbox = self.el("#consent-send")
        self.assertFalse(checkbox.is_checked())
        checkbox.check()
        self.press("confirm")

    def grant(self):
        before = list(self.server.calls)
        self.el("#release").click()
        self.request("permission", self.allow)
        self.el("#modal").wait_for(state="hidden")
        self.assertEqual(self.el("#release").get_attribute("aria-checked"), "true")
        self.assertEqual(self.server.calls, before)

    def propose(self, accept):
        self.server.expected_purpose = "design"
        self.press("propose-table")
        self.el("#allow-table").check()
        self.request("stakeholders", lambda: self.press("confirm"))
        self.el('[data-act="accept-table"]').wait_for()
        self.assertNotIn("board", self.server.traces[-1])
        self.assertIn("费用归属", self.el(".role-suggestion").first.inner_text())
        if accept:
            self.press("accept-table")
            self.assertIn("已采用模型", self.el("#team-tag").inner_text())
            self.press("review-table")
        self.press("close")

    def open_meeting(self, model, suggest=False):
        self.choose(model)
        self.assertEqual(self.server.calls, ["catalog", "probe"])
        self.press("agenda")
        self.el("#consent-send").wait_for()
        self.assertEqual(self.server.calls, ["catalog", "probe"])
        self.request("agenda", self.allow)
        self.el("#toSandbox").click()
        self.el("#enterMeeting").wait_for()
        if suggest:
            original = self.el("#main").text_content()
            self.propose(accept=False)
            self.assertEqual(self.el("#main").text_content(), original)
            self.propose(accept=True)
            self.assertNotEqual(self.el("#main").text_content(), original)
        # Explicitly revoke, then exercise the just-in-time permission flow.
        self.request("permission", lambda: self.el("#release").click())
        self.el("#enterMeeting").click()
        self.el("#consent-send").wait_for()
        expected = ["catalog", "probe", "agenda"] + (["stakeholders"] * 2 if suggest else [])
        self.assertEqual(self.server.calls, expected)
        result = self.request("respond", self.allow)
        self.el("#draft").wait_for()
        actual = flow.SNAP if model == flow.MODEL else flow.OTHER
        self.assertIn(actual, self.el("#modelState").text_content())
        self.assertEqual(self.server.calls, expected + ["opening"])
        self.assertEqual(self.server.traces[-1]["pages"][3]["p"], 4)
        self.assertEqual(self.el(".seat.talking").get_attribute("data-id"), "cfo")
        self.assertEqual(self.el(".cm-table .seat").count(), 3 if suggest else 4)
        self.assertEqual(self.el('[data-jump="page"]').input_value(), "4")
        self.assertEqual(self.el("[data-mini]").count(), 7)
        self.assertEqual(result["next"]["track"]["target"], "R_scope")
        self.assertIn("分摊责任", self.el(".decision-log").text_content())

    def state(self):
        self.el(".seat.talking").wait_for()
        seats = self.el(".seat").evaluate_all("""es => es.map(e => [
            e.dataset.id, e.dataset.support, e.dataset.trust, e.dataset.power,
            e.dataset.influence, e.dataset.chair, e.dataset.expression])""")
        return (self.el("#draft").input_value(), self.el("#currentQuestion").text_content(),
                self.el('[data-jump="page"]').input_value(),
                self.el(".decision-log").text_content(), seats)

    def submit(self, text, status=200):
        self.el("#draft").fill(text)
        return self.request("respond", lambda: self.press("send"), status)

    def check_report(self, actual):
        self.request("minutes", lambda: self.press("finish"))
        self.el("#download").wait_for()
        self.assertIn("离线合同测试", self.el("#main").inner_text())
        self.assertIn(actual, self.el(".metadata").inner_text())
        self.assertIn("愿意推进", self.el(".issuegrid td").first.inner_text())
        self.server.safe(self.page.content())
        with self.page.expect_download() as item:
            self.el("#download").click()
        report = item.value.path().read_text()
        self.server.safe(report)
        self.assertIn("data:image/", report)
        self.assertIn(actual, report)
        self.assertEqual(self.errors, [])
        return report

    def test_responses_proposal_failure_reload_and_minutes(self):
        svc = self.server
        self.open_meeting(flow.MODEL, suggest=True)
        svc.opts["badquote"] = True
        self.submit("资料暂未核实，我要保留意见。", 502)
        self.assertIn("原句", self.el("#status-msg").inner_text())
        self.assertIn("保留意见", self.el("#draft").input_value())
        self.assertTrue(self.el("#finish").is_disabled())
        self.assertEqual(svc.calls.count("turn"), 1)
        svc.opts = dict(basis="先验证", update="bounded", choice="limited")
        self.press("hint")
        self.assertIn("合成提示", self.el(".hint").inner_text())
        self.press("basis")
        self.assertIn("费用归属", self.el(".annotation blockquote").inner_text())
        self.press("close")
        self.press("clarify")
        result = self.submit("先验证，暂时不移交确认权。")
        self.assertEqual(svc.traces[-1]["intent"], "clarify")
        self.assertEqual(result["decision"]["code"], "local")
        self.assertEqual(result["next"]["track"]["mode"], "limited")
        self.assertEqual(self.el('.seat[data-id="cfo"]').get_attribute("data-trust"), "1")

        expected = list(svc.calls)
        self.el("#draft").fill("尚未发言的假设，留到下次再核。")
        saved = self.state()
        self.press("save")
        self.el("#toast").filter(has_text="已保存在当前浏览器").wait_for()
        self.page.reload()
        self.el("#toSandbox").wait_for()
        self.press("library")
        self.el('[data-act^="load:"]').first.click()
        self.assertEqual(self.state(), saved)
        self.assertEqual(svc.calls, expected)
        self.assertEqual(self.el("#release").get_attribute("aria-checked"), "false")
        self.press("finish")
        self.assertFalse(self.el("#consent-send").is_checked())
        self.press("close")
        self.assertEqual(svc.calls, expected)
        self.assertIn(flow.SNAP, self.el("#modelState").text_content())
        svc.opts = {"error": True}
        self.press("finish")
        self.request("minutes", self.allow, 502)
        self.assertNotIn("尚未发言", json.dumps(svc.traces[-1], ensure_ascii=False))
        self.assertEqual(self.state(), saved)
        self.el('#status-msg [data-act="export-record"]').wait_for()
        with self.page.expect_download() as got:
            self.press("export-record")
        self.assertIn("暂时不移交确认权", got.value.path().read_text())
        self.assertEqual(svc.calls.count("review"), 1)
        svc.opts.clear()
        report = self.check_report(flow.SNAP)
        self.assertNotIn("尚未发言", report)
        self.assertIn("暂时不移交确认权", report)

    def test_compatible_with_automatic_handoff(self):
        self.open_meeting(flow.ALT)
        self.server.opts = dict(handoff=True, update="bounded", choice="limited")
        first = self.submit("确认权仍在两厂。")
        self.assertEqual(first["next"]["track"]["mode"], "continue")
        self.assertEqual(self.el(".seat.talking").get_attribute("data-id"), "cto")
        self.assertEqual(self.el('[data-jump="page"]').input_value(), "10")
        self.server.opts = dict(update="answered", choice="limited")
        second = self.submit("只扩展派单，作业台另报。")
        self.assertEqual(second["next"]["track"]["mode"], "limited")
        self.assertEqual(self.el(".seat.talking").get_attribute("data-id"), "president")
        self.check_report(flow.OTHER)
        self.assertEqual(set(self.server.routes), {"compatible"})
        self.assertEqual(self.server.calls, ["catalog", "probe", "agenda", "opening", "turn", "turn", "review"])

    def test_same_id_new_provider_requires_reauthorization(self):
        svc = self.server
        self.open_meeting(flow.MODEL)
        svc.opts = dict(basis="先试行")
        self.submit("先试行两厂并行确认。")
        self.el('[data-mini="6"]').click()
        self.el("#draft").fill("只核对试行边界。")
        saved = self.state()
        self.choose(flow.ALT, probe=False)
        self.assertEqual(self.state(), saved)
        self.assertIn(flow.SNAP, self.el("#modelState").text_content())
        self.assertIn("example.invalid", self.el("#inputModel").text_content())
        self.assertEqual(svc.calls[-1], "catalog")
        self.grant()
        svc.opts = {"error": True}
        attempts = len(svc.calls)
        self.request("respond", lambda: self.press("send"), 502)
        self.assertEqual(len(svc.calls), attempts + 1)
        self.assertEqual(svc.routes[-1], "compatible")
        self.assertEqual(self.state(), saved)
        self.assertIn(flow.SNAP, self.el("#modelState").text_content())
        self.assertEqual(svc.traces[-1]["turns"][0]["answer"], "先试行两厂并行确认。")
        self.assertEqual(svc.traces[-1]["meeting"]["target"], "R_scope")
        svc.opts = dict(update="bounded", choice="limited")
        self.request("respond", lambda: self.press("send"))
        self.assertEqual(svc.traces[-1], svc.traces[-2])
        self.assertIn(flow.OTHER, self.el("#modelState").text_content())
        self.assertIn(flow.SNAP, self.check_report(flow.OTHER))


if __name__ == "__main__":
    unittest.main(verbosity=2)
