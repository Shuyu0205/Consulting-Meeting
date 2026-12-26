"""Chromium -> FastAPI routing -> mocked provider -> HTML.
No real network, secret or online model. Marker strings deliberately identify contract tests.
"""
from contract_flow import *
from urllib.parse import urlsplit
import re

class InterfaceContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime=sync_playwright().start()
        cls.browser=cls.runtime.chromium.launch(executable_path='/usr/bin/chromium',
            args=['--no-sandbox','--disable-background-networking'])
        DispatchTests.setUpClass()
    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.runtime.stop()
    def execute(self,m,inject=False):
        svc=DispatchTests()
        svc.setUp()
        self.addCleanup(svc.doCleanups)
        page=self.browser.new_page(viewport={"width":1310,"height":820},accept_downloads=True)
        self.addCleanup(page.close)
        errors=[];network=[]
        def intercept(route):
            req=route.request
            if not req.url.startswith(ORIGIN+'/'):
                network.append('blocked');return route.abort()
            path=urlsplit(req.url).path
            values={'headers':{'X-Contra':'6'}}
            if req.method=='POST':values['json']=req.post_data_json
            res=svc.client.request(req.method,path,**values)
            headers={k:v for k,v in res.headers.items()if k not in ['content-encoding','content-length']}
            route.fulfill(status=res.status_code,headers=headers,body=res.content)
        page.route('**/*',intercept)
        page.set_default_timeout(3900)
        page.on('pageerror',lambda x:errors.append(str(x)))
        page.goto(ORIGIN)
        L=page.locator
        def press(code):L('[data-act="'+code+'"]:visible').first.click()
        def submit(txt):
            L('#draft').fill(txt)
            with page.expect_response('**/v6-api/respond')as e:press('send')
            page.wait_for_function('document.querySelector("#progress").hidden')
            return e.value
        def allow():
            L('#consent-send').check()
            press('confirm')
        L('#toSandbox').wait_for()
        self.assertEqual(svc.calls,[])
        press("settings")
        press('engine:'+m['provider'])
        L('#api-model').fill(m['model'])
        self.assertEqual(L('#api-base').input_value(),m['base'])
        press('probe')
        L('#probe-info').filter(has_text=SNAP).wait_for()
        press('apply-engine')
        press('step:1')
        L('#consent-send').wait_for()
        self.assertEqual(svc.calls,['probe'])
        allow()
        if inject:
            L('#enterMeeting').wait_for()
            press("propose-table")
            L('#allow-table').check()
            press('confirm')
            L('[data-act="accept-table"]').wait_for()
            self.assertNotIn("board",svc.traces[-1])
            self.assertIn('暂不移交',L('.role-suggestion').first.inner_text())
            press('close')
            self.assertIn("陆衡",L('#main').inner_text())
            press("propose-table")
            L('#allow-table').check()
            press("confirm");press("accept-table")
            self.assertNotIn("陆衡",L('#main').inner_text())
            self.assertIn('已采用模型',L('#team-tag').inner_text())
            press('review-table');press('close')
        path=['probe','agenda']+(['stakeholders','stakeholders'] if inject else [])
        L('#enterMeeting').click()
        L('#consent-send').wait_for()
        self.assertEqual(svc.calls,path)
        allow()
        L('#draft').wait_for()
        self.assertIn(SNAP,L('#model').inner_text())
        self.assertEqual(svc.calls,path+['opening'])
        self.assertEqual(svc.traces[-1]['pages'][1]['p'],2)
        if inject:
            svc.opts['badquote']=True
            fail=submit('资料暂未核实，我要保留意见。')
            self.assertEqual(fail.status,502)
            self.assertIn('原句',L('#status-msg').inner_text())
            self.assertIn('保留意见',L('#draft').input_value())
            self.assertTrue(L('#finish').is_disabled())
            self.assertEqual(svc.calls.count('turn'),1)
            svc.opts.clear()
        press('hint')
        self.assertIn('合成提示',L('.hint').inner_text())
        press('basis')
        self.assertIn('暂不移交',L('.annotation blockquote').inner_text())
        press('close')
        press('clarify')
        first=submit('先验证，暂时不交账。')
        self.assertTrue(first.ok)
        self.assertEqual(svc.traces[-1]['intent'],'clarify')
        self.assertEqual(first.json()['decision']['code'],'local')
        if inject:
            # A local checkpoint must not carry permission into a different visit,
            # transmit the draft to the service or attempt an automatic retry.
            expected=list(svc.calls)
            L('#draft').fill('尚未发言的假设，留到下次再核。')
            press('save')
            L('#toast').filter(has_text='已保存在当前浏览器').wait_for()
            page.reload()
            L('#toSandbox').wait_for();press('library')
            L('[data-act^="load:"]').first.click()
            self.assertIn('尚未发言',L('#draft').input_value())
            self.assertEqual(svc.calls,expected)
            press('finish')
            self.assertFalse(L('#consent-send').is_checked())
            press('close')
            self.assertEqual(svc.calls,expected)
            self.assertIn(SNAP,L('#model').inner_text())
            svc.opts['error']=True
            press('finish')
            with page.expect_response('**/v6-api/minutes') as ev:allow()
            self.assertEqual(ev.value.status,502)
            self.assertNotIn('尚未发言',json.dumps(svc.traces[-1],ensure_ascii=False))
            self.assertIn('尚未发言',L('#draft').input_value())
            L('#status-msg [data-act="export-record"]').wait_for()
            with page.expect_download()as got:press('export-record')
            self.assertIn('暂时不交账',got.value.path().read_text())
            self.assertEqual(svc.calls.count('review'),1)
            svc.opts.clear()
        press('finish')
        L('#download').wait_for()
        self.assertIn("离线合同测试",L('#main').inner_text())
        self.assertIn(SNAP,L('.metadata').inner_text())
        self.assertNotIn(ENV['OPENAI_API_KEY'],page.content())
        self.assertIn('愿意推进',L('.issuegrid').inner_text())
        self.assertEqual(errors+network,[])
        print(m['provider'],'MOCK',svc.calls,'out-of-process requests:',len(network))
    def test_mocked_responses_full_flow_and_recovery(self):self.execute(MODEL,True)
    def test_mocked_compatible_full_flow(self):self.execute(ALT)
if __name__=='__main__':
    # Importing the contract module brings in its unit tests. Only run UI here.
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(InterfaceContract))
    sys.exit(not r.wasSuccessful())
