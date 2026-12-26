"""Offline model discovery and isolation checks for 6.3. No sockets to providers.
Run with python -B v6/tests/models.py from the repository root.
"""
import json
from pathlib import Path
import secrets
import sys
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit

import httpx
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v6 import app, provider, schema  # noqa: E402

ORIGIN = "http://127.0.0.1:3611"
OPEN = dict(provider="openai", base=provider.OPENAI, credential="OPENAI_API_KEY")
WEST = dict(provider="compatible", base="https://west.invalid/team/v1", credential="CONTRA_WEST_API_KEY")
EAST = dict(provider="compatible", base="https://east.invalid/v1", credential="CONTRA_EAST_API_KEY")
HEADERS = {"X-Contra": "6"}


class Discovery(unittest.TestCase):
    def setUp(self):
        self.store = {x["credential"]:secrets.token_hex(24) for x in (OPEN,WEST,EAST)}
        self.store.update(CONTRA_WEST_BASE_URL=WEST["base"]+"/", CONTRA_EAST_BASE_URL=EAST["base"])
        self.calls = []
        self.status = 200
        self.payload = {"data":[{"id":"fixture/a"},{"id":"fixture/b"}]}
        client = httpx.AsyncClient
        mock = httpx.MockTransport(self.remote)
        self.enterContext(patch.object(provider,"env",return_value=self.store))
        self.enterContext(patch.object(provider.httpx,"AsyncClient",side_effect=lambda **kw:client(transport=mock,**kw)))
        self.enterContext(patch.object(app.speech,"available",return_value=False))
        self.local = self.enterContext(TestClient(app.api))

    def remote(self, request):
        self.calls.append((request.method,str(request.url)))
        cfg = next(x for x in (OPEN,WEST,EAST) if str(request.url).startswith(x["base"]+"/"))
        if request.headers.get("Authorization") != "Bearer "+self.store[cfg["credential"]]:
            raise AssertionError("mismatched provider credential")
        if request.method=="POST":
            model = json.loads(request.content)["model"]
            return httpx.Response(200,json={"model":model,"choices":[{"message":{"content":'{"status":"ok"}'}}]})
        if request.content or request.url.query:
            raise AssertionError("discovery leaked request data")
        if self.status==504:
            raise httpx.ReadTimeout("simulated")
        if self.status!=200:
            return httpx.Response(self.status, content=self.store[cfg["credential"]],
                                  headers={"Location":"https://example.invalid/"})
        return httpx.Response(200,json=self.payload)

    def query(self, cfg, expected=200):
        response = self.local.post("/v6-api/models",headers=HEADERS,json=cfg)
        self.assertEqual(response.status_code,expected)
        self.assertEqual(response.headers.get("cache-control"),"no-store")
        for item in (OPEN,WEST,EAST):
            self.assertFalse(self.store.get(item["credential"],"absent-secret") in response.text)
        return response.json()

    def test_separate_credentials_only_get_canonical_paths(self):
        for cfg in (OPEN,WEST,EAST):
            self.assertEqual(self.query(cfg),{**cfg,"models":["fixture/a","fixture/b"],"truncated":False})
        self.assertEqual(self.calls,[("GET",x["base"]+"/models") for x in (OPEN,WEST,EAST)])

    def test_wrong_pair_missing_key_duplicate_and_unsafe_bases_never_send(self):
        self.assertEqual(self.local.post("/v6-api/models",json=OPEN).status_code,403)
        for change in (dict(provider="openai"),dict(credential=OPEN["credential"]),
                       dict(credential=EAST["credential"]),dict(base=EAST["base"]),dict(base=WEST["base"]+"//")):
            self.query({**WEST,**change},403)
        for base in ("http://a.invalid","https://localhost/v1","https://127.0.0.1/v1",
                     "https://a.invalid:99999","https://a.invalid/../v1","https://a.invalid/?foo",
                     "https://a.invalid/./v1","https://a.invalid@b.invalid/v1","https://a.invalid#fragment"):
            self.store["CONTRA_WEST_BASE_URL"] = base
            self.query(dict(WEST,base=base),403)
        self.store["CONTRA_WEST_BASE_URL"]=WEST["base"]+"/"+self.store[WEST["credential"]]
        self.assertFalse(self.store[WEST["credential"]] in self.local.get("/v6-api/status").text)
        self.store["CONTRA_WEST_BASE_URL"] = WEST["base"]
        self.store[WEST["credential"]] = self.store[OPEN["credential"]]
        self.query(WEST,409)
        self.assertEqual(self.local.post("/v6-api/probe",headers=HEADERS,json=dict(WEST,model="fixture")).status_code,409)
        del self.store[WEST["credential"]]
        self.query(WEST,409)
        self.assertEqual(self.calls,[])

    def test_non_success_redirect_timeout_and_no_retry_or_body_echo(self):
        for i,code in enumerate((301,307,401,403,404,405,429,500,504),1):
            self.status = code
            message=self.query(EAST,504 if code==504 else 502)["detail"]
            if code in (404,405):
                self.assertIn("手填",message)
            self.assertEqual(len(self.calls),i)

    def test_ids_only_trim_duplicates_caps_and_no_echo(self):
        self.payload = dict(models=["alpha/v1:3","a","a",{"id":"<script>"},self.store[WEST["credential"]]])
        self.assertEqual(self.query(WEST),{**WEST,"models":["a","alpha/v1:3"],"truncated":True})
        self.payload = {"data":[]}
        self.assertEqual(self.query(WEST)["models"],[])
        self.payload = {"unexpected":True}
        self.query(WEST,502)
        self.payload = ["x"+str(k) for k in range(1002)]
        result=self.query(WEST)
        self.assertEqual(len(result["models"]),1000)
        self.assertTrue(result["truncated"])
        self.payload = ["x"*2_100_000]
        self.query(WEST,502)

    def test_browser_via_application_manual_discovery_refresh_switch_and_probe(self):
        # All requests route through the in-memory app. Only the sample and provider are fixtures.
        errors=[]
        def route(r):
            req=r.request
            if not req.url.startswith(ORIGIN+"/"):
                errors.append("unexpected origin")
                return r.abort()
            path=urlsplit(req.url).path
            if path=="/v6-api/example":
                return r.fulfill(json=dict(name="模拟演练",synthetic=True,authorized=False,excerpts=False,
                    images=[""],pages=[dict(p=1,title="演练",text="虚构",kind="text")],
                    topics=[dict(id=k,title=k,refs=[1]) for k in schema.IDS],deckSeal="virtual"))
            if req.method=="POST":
                if set(req.post_data_json)!={"provider","credential","base","model"}:
                    errors.append("unexpected field sent to application")
                if path.endswith("/models") and req.post_data_json["model"]:
                    errors.append("discovery included model choice")
                res=self.local.post(path,headers={"X-Contra":req.headers.get("x-contra","")},json=req.post_data_json)
            else:
                res=self.local.get(path)
            r.fulfill(status=res.status_code,body=res.content,content_type=res.headers.get("content-type",""))
        with sync_playwright() as pw:
            br=pw.chromium.launch(executable_path="/usr/bin/chromium",args=["--no-sandbox","--disable-background-networking"])
            try:
                p=br.new_page(service_workers="block")
                p.on("pageerror",lambda e:errors.append(str(e)))
                p.route("**/*",route)
                p.set_default_timeout(4000)
                p.goto(ORIGIN+"/")
                def click(selector):
                    p.locator(selector).click()
                click("#model")
                panel=p.locator("#settings-dialog[open]")
                panel.wait_for()
                click('[data-act="engine:openai"]')
                click("#fetch-models")
                panel.locator("#ms-search").fill("RE/A")
                self.assertEqual(p.locator("#model-list option").count(),2)
                p.select_option("#model-list","fixture/a")
                self.assertEqual(p.input_value("#api-model"),"fixture/a")
                click('[data-act="engine:compatible"]')
                self.assertFalse(p.input_value("#api-model"))
                self.assertTrue(p.is_disabled("#model-list"))
                click("#fetch-models")
                p.select_option("#model-list","fixture/b")
                self.payload={"models":["fixture/c"]}
                click("#fetch-models")
                p.locator('#model-list option[value="fixture/c"]').wait_for(state="attached")
                self.assertEqual(p.input_value("#api-model"),"fixture/b")
                self.assertNotIn("fixture/b",p.inner_text("#model-list"))
                p.select_option("#api-alias",WEST["credential"])
                self.assertEqual(p.input_value("#api-base"),WEST["base"])
                self.assertFalse(p.input_value("#api-model"))
                self.assertTrue(p.is_disabled("#model-list"))
                p.fill("#api-base","https://unbound.invalid/v1")
                self.assertFalse(p.input_value("#api-alias"))
                click("#fetch-models")
                panel.locator("#operror").wait_for()
                self.assertEqual(len(self.calls),3)
                p.fill("#api-base",WEST["base"]+"/")
                self.assertEqual(p.input_value("#api-alias"),WEST["credential"])
                self.status=404
                click("#fetch-models")
                panel.locator("#list-info").filter(has_text="手填").wait_for()
                self.assertIn("手填",p.inner_text("#list-info"))
                self.assertEqual(p.input_value("#api-base"),WEST["base"]+"/")
                p.fill("#api-model","manual/reasoning:1")
                click("#probe")
                p.get_by_text("测试成功",exact=False).first.wait_for()
                self.assertIn("manual/reasoning:1",p.inner_text("#probe-info"))
                self.assertNotIn("manual/reasoning:1",p.inner_text("#ms-actual"))
                click('[data-act="apply-engine"]')
                panel.wait_for(state="detached")
                self.assertEqual(p.get_attribute("#release","aria-checked"),"false")
                self.assertIn("manual/reasoning:1",p.inner_text("#nextModel"))
                self.assertEqual(p.locator("#actualModel").count(),0)
                click("#model")
                panel.locator(".active-engine").wait_for()
                self.assertIn("manual/reasoning:1",p.inner_text(".active-engine"))
                self.assertIn("测试成功",p.inner_text("#probe-info"))
                p.set_viewport_size({"width":360,"height":740})
                self.assertTrue(panel.locator(".modbody").evaluate("(e)=>e.scrollWidth<=e.clientWidth+1"))
                p.select_option("#api-alias",EAST["credential"])
                self.assertNotIn("测试成功",p.inner_text("#probe-info"))
                self.assertFalse(p.input_value("#api-model"))
                self.assertEqual(self.calls,[("GET",x["base"]+"/models") for x in (OPEN,EAST,EAST,WEST)]
                                 +[("POST",WEST["base"]+"/chat/completions")])
                self.assertFalse(errors)
            finally:
                br.close()


if __name__=="__main__":
    unittest.main(verbosity=2)
