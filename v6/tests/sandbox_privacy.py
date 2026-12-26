"""Offline safety checks for CONTRA 6. No server, user file, local secret or live model.

Run: python3 -B v6/tests/sandbox_privacy.py
Browser checks route every request in memory. The provider adapter sees a stub,
with network calls disabled underneath. All names and model responses are fake.
"""
import asyncio
import contextlib
import json
from pathlib import Path
import secrets
import socket
import sys
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from playwright.sync_api import sync_playwright

V6 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V6.parent))
from v6 import provider, schema, policy, app  # noqa: E402

NAME = "fixture-model"
SNAPSHOT = "fixture-model-2026-01-01"
ALIAS = "CONTRA_EXAMPLE_API_KEY"
OTHER_BASE = "https://compatible.invalid/v1"
PLACEHOLDER = secrets.token_hex(20)
STORE = {"OPENAI_API_KEY": PLACEHOLDER, ALIAS: secrets.token_hex(20),
         "CONTRA_EXAMPLE_BASE_URL": OTHER_BASE}
OPENAI = dict(provider="openai", credential="OPENAI_API_KEY", model=NAME, base=provider.OPENAI)
COMPATIBLE = dict(provider="compatible", credential=ALIAS, model=NAME, base=OTHER_BASE)
TOPICS = [dict(id=k, title=f"虚构事项{i}", refs=[1]) for i,k in enumerate(schema.IDS)]
PAGES = [dict(p=1, title="虚构标题", kind="text", text="纸桥实业先行核对共享成本。")]


def synthetic_context():
    staff = [dict(id=f"p{i}", name=f"虚构席位{i}", title=f"职务{i}", concerns="投入边界",
                  support=0, focus=["scope"], powers={k:"advise" for k in schema.IDS},
                  influence={k:1 for k in schema.IDS}) for i in (1, 2)]
    return dict(board=dict(people=staff, highest="p1", relations=[]),
                topics=TOPICS, pages=PAGES, goal="当前阶段是否值得继续",
                engine=OPENAI, turns=[], permissions=True, deckSeal="synthetic-fixture",
                notes=[dict(at=0, p=1, intent="核对", text="虚构批注")])


def completion(content, model=SNAPSHOT):
    return dict(model=model, status="completed", output=[dict(type="message",
                content=[dict(type="output_text", text=json.dumps(content))])])


class MockProviderTest(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.status = 200
        self.response = completion({"status":"ok"})
        self.failure = None
        case = self

        class InMemory:
            def __init__(self, **options):
                case.assertIs(options.get("follow_redirects"), False)
            async def __aenter__(self):
                return self
            async def __aexit__(self, *_):
                return False
            async def post(self, url, *, json, headers):
                case.calls.append((url, json, headers))
                if case.failure:
                    raise case.failure
                return self
            @property
            def status_code(self):
                return case.status
            def json(self):
                return case.response

        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        denied = AssertionError("A real network call is prohibited in these tests")
        stack.enter_context(patch.object(socket.socket, "connect", side_effect=denied))
        stack.enter_context(patch.object(socket, "getaddrinfo", side_effect=denied))
        stack.enter_context(patch.object(provider.httpx, "AsyncClient", InMemory))
        stack.enter_context(patch.object(app, "allow_source", return_value=False))
        stack.enter_context(patch.object(app, "WEB", V6/"tests"/"no-deck"))
        self.environ = stack.enter_context(patch.object(provider, "env", return_value=STORE.copy()))

    def probe(self, config=OPENAI):
        return asyncio.run(app.probe(schema.Model(**config)))

    def rejected(self, task, code):
        with self.assertRaises(HTTPException) as failure:
            task()
        self.assertEqual(failure.exception.status_code, code)
        self.assertNotIn(PLACEHOLDER, failure.exception.detail)
        self.assertNotIn("virtual-data", failure.exception.detail)

    def test_schema_keeps_all_result_fields(self):
        def check(s, t, path):
            if isinstance(s, list):
                for i,v in enumerate(s):
                    check(v, t[i], f"{path}/{i}")
            elif isinstance(s, dict):
                if s.get("type")=="object":
                    self.assertEqual(set(s["properties"]), set(t["properties"]), path)
                    self.assertEqual(set(s["properties"]), set(t["required"]), path)
                    self.assertIs(t["additionalProperties"], False)
                for k in ("$defs", "properties"):
                    for field, field_type in s.get(k, {}).items():
                        check(field_type, t[k][field], f"{path}/{field}")
                for k in ("items", "anyOf", "oneOf"):
                    if k in s:
                        check(s[k], t[k], f"{path}/{k}")
        for cls in (provider.Probe, schema.Result, schema.Report, policy.Agenda, schema.RolePlan):
            with self.subTest(model=cls.__name__):
                check(cls.model_json_schema(), provider.schema_of(cls), cls.__name__)

    def test_no_key_and_mismatched_address_stop_before_transport(self):
        self.environ.return_value={}
        self.rejected(self.probe, 409)
        self.environ.return_value=STORE.copy()
        for cfg in ({**OPENAI,"base":OTHER_BASE}, {**COMPATIBLE,"credential":"OPENAI_API_KEY"}):
            self.rejected(lambda:self.probe(cfg), 403)
        self.assertFalse(self.calls)

    def test_status_does_not_reveal_credentials(self):
        result = app.status()
        self.assertFalse(result["automaticFallback"])
        for field in ("OPENAI_API_KEY", ALIAS):
            self.assertNotIn(STORE[field], json.dumps(result))
        self.assertTrue(all(set(p) == {"credential","base","provider","configured"}
                            for p in result["providers"]))

    def test_probe_uses_synthetic_payload_only(self):
        meta = self.probe()
        self.assertEqual((meta["actual"], meta["requested"]), (SNAPSHOT, NAME))
        self.assertEqual(len(self.calls), 1)
        url, body, headers = self.calls[0]
        self.assertEqual(url, OPENAI["base"]+"/responses")
        self.assertTrue(body["text"]["format"]["strict"])
        self.assertIs(body["store"], False)
        self.assertEqual(headers["Authorization"], "Bearer "+PLACEHOLDER)
        self.assertNotIn(PLACEHOLDER, json.dumps([body, meta]))
        self.assertEqual(json.loads(body["input"]), {"check":"synthetic connectivity check"})

    def test_compatible_uses_its_own_binding_and_returns_actual_model(self):
        self.response = {"model":NAME,"choices":[{"finish_reason":"stop",
                                  "message":{"content":'{"status":"ok"}'}}]}
        self.assertEqual(self.probe(COMPATIBLE)["actual"], NAME)
        self.assertEqual(len(self.calls), 1)
        url, body, headers = self.calls[0]
        self.assertEqual(url, OTHER_BASE+"/chat/completions")
        self.assertNotIn(PLACEHOLDER, json.dumps([headers,body]))
        self.assertEqual(headers["Authorization"], "Bearer "+STORE[ALIAS])
        self.assertEqual(body["response_format"]["type"], "json_object")

    def test_no_retry_or_fallback(self):
        for status in (302, 401, 402, 429, 503):
            self.status = status
            self.calls.clear()
            self.response = dict(message="virtual-data")
            self.rejected(self.probe, 502)
            self.assertEqual(len(self.calls), 1)
        self.failure = provider.httpx.ReadTimeout("virtual-data")
        self.calls.clear()
        self.rejected(self.probe, 504)
        self.assertEqual(len(self.calls), 1)

    def test_wrong_model_or_bad_output_is_not_accepted(self):
        for output, code in ((completion({"status":"ok"}, "another-model"), 409),
                             (completion({"status":"no"}), 502),
                             (completion({"status":"ok","echo":PLACEHOLDER}), 502),
                             (dict(model=NAME,status="incomplete",output=[]), 502)):
            self.response = output
            self.calls.clear()
            self.rejected(self.probe, code)
            self.assertEqual(len(self.calls), 1)

    def test_agenda_minimizes_external_fields_and_respects_pin(self):
        ctx = synthetic_context()
        self.response = completion({"topics":TOPICS})
        model = schema.Model(**OPENAI)
        accepted = schema.Context(**ctx).model_dump(by_alias=True)
        response = asyncio.run(policy.agenda(accepted, model))
        self.assertEqual(response["topics"], TOPICS)
        body = self.calls[0][1]
        self.assertEqual(set(json.loads(body["input"])), {"goal","pages"})
        self.assertNotIn("deckSeal", json.dumps(body))
        accepted["pinned"]="fixture-model-2026-01-02"
        self.rejected(lambda:asyncio.run(policy.agenda(accepted, model)), 409)
        self.assertEqual(len(self.calls), 2)

    def test_meeting_payload_excludes_raw_or_unsubmitted_data(self):
        accepted = schema.Context(**synthetic_context()).model_dump(by_alias=True)
        for field in ("draft","images","recording","sourceFile","sha","privateMemo"):
            accepted[field] = "virtual-data"
        outgoing = policy.material(accepted)
        self.assertEqual(set(outgoing), {"board","goal","topics","pages","turns",
                                         "prompt","answer","notes","manual","openConflicts","intent","respondingTo","discussion"})
        self.assertNotIn("virtual-data", json.dumps(outgoing))
        self.assertFalse(self.calls)

    def test_document_and_user_permission_are_both_required(self):
        for granted, consent in ((False,True),(True,False)):
            ctx = schema.Context(**{**synthetic_context(),"permissions":consent})
            with patch.object(app,"document_status",return_value=(granted,granted)):
                for operation in ("agenda","respond","minutes","stakeholders"):
                    self.rejected(lambda:asyncio.run(app.dispatch(operation,ctx)),403)
        self.assertFalse(self.calls)

    def test_upload_excludes_hidden_excerpt_and_does_not_call_model(self):
        doc = json.dumps(dict(format="contra.text/1",pages=[PAGES[0],
                         dict(p=2,kind="hidden",text="virtual-data")])).encode()
        deck = app.read_deck(doc,"fixture.contra")
        self.assertTrue(deck["excerpts"])
        self.assertFalse(deck["authorized"])
        self.assertFalse(deck["synthetic"])
        self.assertNotIn("virtual-data",json.dumps(deck))
        with patch.object(app,"allow_source",return_value=True):
            self.assertEqual(app.document_status(deck), (False,False))
        self.assertFalse(self.calls)



ORIGIN = "http://127.0.0.1:3611"
WEB_FILES = ("presence.js","presence.css","index.html","app.js","ui.js","sandbox.js","sandbox.css","recap.js",
             "main.css","recap.css","mark.svg")
MIME = {".html":"text/html",".js":"text/javascript",".css":"text/css",".svg":"image/svg+xml"}


class BrowserIsolationTest(unittest.TestCase):
    """Mock every origin, both local and external. No calls to the workspace app."""
    @classmethod
    def setUpClass(cls):
        cls.files = {"/v6/"+name:(V6/"web"/name).read_bytes() for name in WEB_FILES}
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(executable_path="/usr/bin/chromium",
                            args=["--no-sandbox","--disable-background-networking"])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.seen = []
        self.errors = []
        self.failed_probe = False
        self.p = self.browser.new_page(viewport=dict(width=1360,height=820),
                                        service_workers="block")
        self.p.on("pageerror",lambda e:self.errors.append(str(e)))
        self.p.route("**/*",self.route)
        self.p.set_default_timeout(3500)
        self.p.goto(ORIGIN+"/v6/index.html")
        self.p.locator("#toSandbox").wait_for()

    def tearDown(self):
        self.p.close(run_before_unload=False)
        self.assertEqual(self.errors,[])

    def route(self, r):
        request = r.request
        url = request.url[len(ORIGIN):] if request.url.startswith(ORIGIN+"/") else ""
        if url in self.files:
            mime=MIME[Path(url).suffix]+";charset=utf-8"
            return r.fulfill(body=self.files[url],content_type=mime)
        if url=="/voice.js":
            # Keep microphone access out of scope.
            return r.fulfill(body="",content_type="text/javascript")
        if not url.startswith("/v6-api/"):
            self.errors.append("unexpected out-of-scope request")
            return r.abort()
        key=url.split("/")[-1]
        if request.method=="POST":
            if request.headers.get("x-contra")!="6":
                self.errors.append("missing application request header")
            self.seen.append((key,None if key=="upload" else request.post_data_json))
        if key=="status":
            profiles=[dict(provider=x["provider"],base=x["base"],credential=x["credential"],
                           configured=True) for x in (OPENAI,COMPATIBLE)]
            return r.fulfill(json=dict(default=NAME,providers=profiles,speech=False,
                                       version="6.0",automaticFallback=False))
        if key in ("upload","example"):
            sample=key=="example"
            deck=dict(name="外发演练样例" if sample else "限本地演练样例",
                      synthetic=sample,authorized=sample,excerpts=not sample,
                      images=[""],pages=PAGES,topics=TOPICS,deckSeal="fixture")
            return r.fulfill(json=deck)
        meta=dict(provider="openai",base=provider.OPENAI,requested=NAME,actual=SNAPSHOT,live=True)
        if key=="probe":
            if self.failed_probe:
                return r.fulfill(status=502,json=dict(detail="模拟连接失败"))
            return r.fulfill(json=meta)
        if key=="agenda":
            return r.fulfill(json=dict(topics=TOPICS,engine=meta))
        if key=="respond":
            return r.fulfill(status=502,json=dict(detail="模拟模型失败，未生成替代回应。"))
        self.errors.append(f"unexpected route {key}")
        return r.abort()

    def click(self,key):
        self.p.locator(f'[data-act="{key}"]:visible').first.click()

    def choose(self,key="openai"):
        self.p.locator("#model").click()
        self.click("engine:"+key)

    def confirm(self):
        self.p.locator("#consent-send").check()
        self.click("confirm")
        self.p.locator("#progress").wait_for(state="hidden")

    def test_probe_has_no_meeting_data_and_invalidates_old_success(self):
        self.p.locator("#goal").fill("本轮无需发送的自定义目标")
        self.choose()
        self.assertEqual(self.p.locator('input[type=password]').count(),0)
        self.assertTrue(self.p.locator("#api-base").is_editable() is False)
        self.click("probe")
        self.p.get_by_text(SNAPSHOT,exact=False).first.wait_for()
        self.assertEqual(self.seen,[("probe",OPENAI)])
        self.p.locator("#api-model").fill(NAME+"-2")
        self.assertNotIn(SNAPSHOT,self.p.locator("#probe-info").inner_text())
        self.p.locator("#api-model").fill(NAME)
        self.failed_probe=True
        self.click("probe")
        self.p.get_by_text("模拟连接失败",exact=False).wait_for()
        self.assertNotIn(SNAPSHOT,self.p.locator("#probe-info").inner_text())
        self.assertNotIn("已验证",self.p.locator("#api-alias").inner_text())
        self.assertEqual(self.seen,[("probe",OPENAI)]*2)

    def test_unpaired_compatible_service_blocked_locally(self):
        self.choose("compatible")
        self.p.locator("#api-model").fill(NAME)
        self.p.locator("#api-base").fill("https://unknown.invalid/v1")
        self.click("probe")
        self.p.locator("#operror").wait_for()
        self.assertFalse(self.seen)
        self.click("apply-engine")
        self.assertTrue(self.p.locator("#modal").is_visible())
        self.assertFalse(self.seen)

    def test_upload_blocks_remote_and_does_not_carry_people_to_other_material(self):
        self.p.set_input_files("#file",dict(name="fixture.contra",mimeType="application/json",
                               buffer=json.dumps(dict(format="contra.text/1",pages=PAGES)).encode()))
        self.p.get_by_text("限本地演练样例").wait_for()
        self.choose()
        self.click("apply-engine")
        self.p.locator("#operror").wait_for()
        self.assertEqual(self.seen,[("upload",None)])
        self.click("close")
        self.p.locator("#toSandbox").click()
        self.p.locator('[data-sd=person][data-pid=cfo]:visible').first.click()
        self.p.locator('[data-field=name]').fill("仅限本地的虚构姓名")
        self.p.locator('[data-sd=back]:visible').first.click()
        self.click("sample")
        self.p.get_by_text("外发演练样例").wait_for()
        self.p.locator("#toSandbox").click()
        self.p.locator(".sd-root").wait_for()
        self.assertNotIn("仅限本地的虚构姓名",self.p.locator(".sd-root").inner_text())
        self.assertEqual(self.seen,[("upload",None)])

    def test_consent_checked_before_agenda_and_after_board_edit(self):
        self.choose()
        self.click("apply-engine")
        self.p.locator("#toSandbox").click()
        self.p.locator("#consent-send").wait_for()
        self.click("confirm")
        self.p.locator("#operror").wait_for()
        self.assertFalse(self.seen)
        self.confirm()
        self.p.locator(".sd-root").wait_for()
        self.assertEqual([k for k,_ in self.seen],["agenda"])
        self.p.locator('[data-sd=person][data-pid=cfo]:visible').first.click()
        self.p.locator('[data-field=name]').fill("模拟财务负责人")
        self.p.locator("#enterMeeting").click()
        self.p.locator("#consent-send").wait_for()
        self.assertEqual([k for k,_ in self.seen],["agenda"])
        self.click("close")
        self.assertEqual([k for k,_ in self.seen],["agenda"])
        self.p.locator("#enterMeeting").click()
        self.confirm()
        self.p.get_by_text("模拟模型失败",exact=False).first.wait_for()
        self.assertTrue(self.p.locator(".sd-root").is_visible())
        self.assertEqual([k for k,_ in self.seen],["agenda","respond"])
        packet=self.seen[-1][1]
        self.assertEqual(packet["engine"],OPENAI)
        self.assertEqual(packet["pinned"],SNAPSHOT)
        self.assertIs(packet["permissions"],True)
        self.assertIn("模拟财务负责人",[p["name"] for p in packet["board"]["people"]])
        self.assertFalse({"images","draft","recording"} & packet.keys())

    def test_phone_permission_and_power_controls(self):
        def check_bounds():
            fits = self.p.evaluate("""() => document.documentElement.scrollWidth <= innerWidth &&
                [...document.querySelectorAll('button,dialog,.modbody,.sd-grid')].every(el=>
                 !el.offsetWidth || el.scrollWidth <= el.clientWidth+2)""")
            self.assertTrue(fits)
        self.p.set_viewport_size(dict(width=320,height=580))
        self.choose()
        check_bounds()
        self.click("apply-engine")
        self.p.locator("#toSandbox").click()
        check_bounds()
        self.confirm()
        self.p.locator(".sd-root").wait_for()
        for width in (320,390,780,960,1280):
            self.p.set_viewport_size(dict(width=width,height=760))
            self.p.wait_for_function("() => document.querySelectorAll('.sd-link').length===3")
            check_bounds()
        self.p.set_viewport_size(dict(width=390,height=844))
        self.p.locator('[data-sd=person][data-pid=cfo]:visible').first.click()
        self.p.locator('[data-sd=tab][data-tab=power]').click()
        self.p.locator('[data-param=powers][data-topic=scope]').select_option("advise")
        check_bounds()
        self.p.locator("#enterMeeting").click()
        self.p.locator("#consent-send").wait_for()
        check_bounds()
        self.assertEqual([k for k,_ in self.seen],["agenda"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
