"""Browser checks with scripted provider responses. No outside access or real credentials."""
import unittest
from unittest.mock import patch
import contract_ui
import contract_flow as flow


class Presence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        contract_ui.InterfaceContract.setUpClass()
        cls.addClassCleanup(contract_ui.InterfaceContract.doClassCleanups)

    def setUp(self):
        self.ui = u = contract_ui.InterfaceContract()
        self.addCleanup(u.doCleanups)
        u.setUp()
        u.open_meeting(flow.MODEL)
        self.el = u.el

    def tearDown(self):
        self.assertFalse(self.ui.errors)

    def test_independent_reactions_and_accepting_an_interjection(self):
        u = self.ui
        original = flow.council

        def script(data, options):
            out = original(data, options)
            if data['answer'] and not data['respondingTo']:
                out['reactions'] = [dict(id='service', text='等两厂确认的时候，工程师还得自己追吗？')]
                for seat in out['positions']:
                    if seat['id'] == 'service':
                        seat.update(support=1, issue='open', reason='认可一次提交，仍担心实际等待。')
            return out

        before = u.state()[-1]
        u.server.opts = dict(handoff=True, basis='员工只提交一次', update='bounded')
        with patch.object(flow, 'council', script):
            result = u.submit('员工只提交一次。两厂仍然各自确认，中心跟办。')
        expected = result['next']['text']
        after = u.state()[-1]
        self.assertEqual([r[1] for r in before], ['0','2','-1','0'])
        self.assertEqual([r[1] for r in after], ['0','2','-1','1'])
        self.assertEqual([r[2] for r in after], ['0','1','0','0'])
        self.assertNotEqual(before[1][-1], after[1][-1])
        self.assertEqual(self.el('.seat[data-id=service] .last-issue .cm-value').inner_text(), '待确认')
        self.assertEqual(self.el('.seat.talking').get_attribute('data-id'),'cto')
        self.assertIn('分摊责任', self.el('.decision-log').text_content())
        self.el('.seat[data-id=service]').hover()
        self.assertIn('实际等待', self.el('#seatConcern').text_content())
        self.el('.seat[data-id=service]').click()
        self.assertIn('实际等待', self.el('#modal').text_content())
        u.press('close')
        reply = '由中心跟办，若仍要工程师协调就先不移交。'
        self.el('#draft').fill(reply)
        u.press('pick:0')
        self.assertIn('工程师', self.el('#currentQuestion').text_content())
        self.assertEqual(self.el('[data-jump=page]').first.input_value(),'4')
        u.press('unpick')
        self.assertEqual(self.el('#currentQuestion').text_content(),expected)
        self.assertEqual(self.el('#draft').input_value(),reply)
        u.press('pick:0')
        u.server.opts = dict(handoff=True)
        u.submit(reply)
        self.assertTrue(u.server.traces[-1]['respondingTo'])
        self.assertEqual(u.server.traces[-1]['prompt']['speaker'],'service')
        self.assertEqual(u.server.traces[-1]['answer'],reply)

    def test_page_window_survives_dialog_and_resize(self):
        u = self.ui
        self.el('[data-jump=page]').first.select_option('7')
        u.page.wait_for_timeout(320)
        self.el('#draft').fill('只看两周影子结果，不提前采购。')
        u.page.wait_for_timeout(500)
        self.assertEqual(u.server.calls[-1], 'opening')
        for width, height in [(1440,900), (1024,768), (820,1080), (390,844)]:
            u.page.set_viewport_size(dict(width=width, height=height))
            u.page.wait_for_timeout(170)
            before = u.state()
            u.press('settings')
            self.el('#settings-dialog').wait_for()
            u.page.screenshot(full_page=True)
            self.el('#settings-dialog [data-dismiss]').first.click()
            u.page.wait_for_timeout(290)
            self.assertEqual(before, u.state())
            self.assertEqual(self.el('.paper-sheet[aria-current=page]').get_attribute('data-sheet'), '7')
            self.assertEqual(self.el('.paper-mini[aria-current=page]').get_attribute('data-mini'), '7')
            self.assertTrue(u.page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
            if width == 390:
                self.assertTrue(self.el('#seatScroll').is_visible())
                # After rotating to portrait the first two people may already be in view.
                if self.el('[data-act=next-seat]').is_enabled():
                    u.press('next-seat')
                    u.page.wait_for_timeout(450)
                self.assertGreater(self.el('.cm-room').evaluate('el=>el.scrollLeft'), 2)
                u.press('prev-seat')
                u.page.wait_for_timeout(450)
                self.assertLess(self.el('.cm-room').evaluate('el=>el.scrollLeft'),2)
        self.assertEqual(u.server.calls, ['catalog','probe','agenda','opening'])

    def test_same_fields_when_the_user_withdraws_and_resumes(self):
        u = self.ui
        calls = len(u.server.calls)
        self.el('#draft').fill('先保留，不扩大范围。')
        before = u.state()
        u.request('permission', lambda: self.el('#release').click())
        self.el('#speak').click()
        self.el('#consent-send').wait_for()
        self.assertFalse(self.el('#consent-send').is_checked())
        self.el('#modal [data-act=close]').first.click()
        self.assertEqual(before, u.state())
        self.assertEqual(len(u.server.calls), calls)
        u.grant()
        self.assertEqual(before, u.state())
        self.assertEqual(len(u.server.calls), calls)


if __name__ == '__main__':
    unittest.main(verbosity=2)
