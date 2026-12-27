"""Cross-session selection and the standalone report, using synthetic records only."""
import base64
import gzip
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
SPA = 'Circuit de Spa-Francorchamps'


@unittest.skipUnless(sys.platform in ('win32', 'darwin'), 'Native Tk')
class Picker(unittest.TestCase):
    from tests.test_ui_efficiency import EfficiencyTests as helpers
    app, pump = helpers.app, helpers.pump

    def test_checked_pool_is_explicit_limited_and_independent_of_sort(self):
        from tests.test_ui_polish57 import records, LAPS
        from control_lap_pair import show
        app, root, errors = self.app()
        items = records(root, 5)
        for i, name in enumerate([SPA, SPA+' Endurance', SPA, SPA, 'Monza']):
            items[i].update(track=name, track_layout=name)
        checked = [entry['folder'] for entry in items[:3]]
        with patch('control_lap_pair.inventory', return_value=items), \
             patch('control_lap_pair.valid_laps', return_value=LAPS) as scans, \
             patch('control_lap_pair.finished_metadata', side_effect=lambda f:next(e for e in items if e['folder']==str(f))):
            win = show(app,root,checked)
            self.pump(app,.4)
            c = win.pair_controls
            self.assertEqual(set(checked), {v['folder'] for v in c['state']['events'].values()})
            self.assertEqual(len(c['event_boxes']['A'].values),3)
            scans.assert_not_called()
            self.assertFalse(c['compare'].enabled)
            for key,idx in [('A',2),('B',1)]:
                c['events'][key].set(next(k for k,e in c['state']['events'].items() if e['folder']==checked[idx]))
                c['scan'](key)
            self.pump(app,.4)
            self.assertTrue(c['compare'].enabled)
            self.assertIs(show(app,root,checked[::-1]),win)
            self.assertEqual([c['state']['events'][v.get()]['folder'] for v in c['events'].values()],checked[2:0:-1])
            win.destroy()
            win = show(app,root,checked[::-1])
            self.pump(app,.4)
            self.assertFalse(win.pair_controls['compare'].enabled)
            self.assertFalse(any(v.get() for v in win.pair_controls['events'].values()))
            # Return to a normal two-event selection. A foreign B must not
            # silently leave a previously selected, compatible B in its place.
            win = show(app,root,checked[:2])
            self.pump(app,.4)
            self.assertTrue(win.pair_controls['compare'].enabled)
            show(app,root,[checked[0],items[4]['folder']])
            self.assertEqual(win.pair_controls['events']['B'].get(),'')
            self.assertFalse(win.pair_controls['compare'].enabled)
            win.destroy()
        self.assertFalse(errors)


class OfflineReport(unittest.TestCase):
    def test_aliases_accessibility_and_private_roundtrip(self):
        # Optional developer tool, never a runtime or packaged dependency.
        from tools.visual_review import AUDIT
        try:
            from playwright.sync_api import sync_playwright, Error
        except ImportError:
            self.skipTest('Install the visual review tools for browser verification')
        with tempfile.TemporaryDirectory(dir=ROOT/'_local') as directory, \
             patch.dict(os.environ, LMU_STINTRIX_DATA_DIR=directory), sync_playwright() as api:
            for channel in ('msedge','chrome',None):
                try:
                    browser = api.chromium.launch(channel=channel)
                    break
                except Error:
                    if channel is None:
                        self.skipTest('No Chromium browser installed')
            try:
                self.check_report(browser,Path(directory),AUDIT)
            finally:
                browser.close()

    def check_report(self,browser,root,audit):
        from playwright.sync_api import expect
        from tests.test_personal_records import FeatureTests
        from lap_comparison import export_pair
        from laps import export_fastest
        template = ROOT/'src/compare.html'
        folders = []
        for i,track in enumerate((SPA,SPA+' Endurance')):
            folders.append(FeatureTests().session(root,str(i),track=track,track_layout=track,
                driver=('HiddenDriver','KeptDriver')[i],vehicle=('HiddenCar','KeptCar')[i],
                started_utc=f'2026-04-{20-i}T12:30:00Z'))
        result = export_pair(root,[(f,1) for f in folders],template)
        page = browser.new_page(offline=True,viewport={'width':390,'height':844},has_touch=True)
        page.set_default_timeout(6000)
        errors = []
        page.on('pageerror',lambda error:errors.append(str(error)))
        def open_page(path, count):
            page.goto(Path(path).as_uri())
            page.locator('.lap-card').first.wait_for()
            self.assertEqual(page.locator('#metrics tr').count(),count)
            self.assertNotIn('无法读取',page.locator('#message').inner_text())
            self.assertEqual(page.evaluate(audit),[])
        def save(name):
            with page.expect_download() as info:
                page.locator('#save-page').click()
            path=root/name
            info.value.save_as(path)
            text=path.read_text('utf8')
            blocks=re.findall(r'id="stintrix-laps" data-bytes="\d+">([^<]+)</script>',text)
            self.assertEqual(len(blocks),1)
            self.assertNotIn('data-stintrix-shared=',text)
            return path,text,json.loads(gzip.decompress(base64.b64decode(blocks[0])))
        open_page(result['comparison'],2)
        chart=page.locator('#chart')
        chart.focus()
        chart.press('ArrowRight')
        page.wait_for_function("Number(document.querySelector('#chart').getAttribute('aria-valuenow'))>0")
        self.assertIn('刹车',chart.get_attribute('aria-valuetext'))
        expect(chart).to_have_accessible_description(re.compile('A .*油门.*刹车.*B .*油门.*刹车'))
        chart.press('+')
        self.assertTrue(page.locator('#zoom-out').is_enabled())
        chart.press('Home')
        self.assertTrue(page.locator('#zoom-out').is_disabled())
        chart.tap(position={'x':150,'y':75})
        page.wait_for_function("Number(document.querySelector('#chart').getAttribute('aria-valuenow'))>10")
        page.locator('#zoom-in').tap()
        self.assertTrue(page.locator('#zoom-out').is_enabled())
        page.locator('[data-series=B] .set-base').click()
        expect(page.locator('[data-series=B] .base-tag')).to_be_focused()
        page.locator('[data-series=A] input').uncheck()
        expect(chart).to_have_accessible_description(re.compile('B .*基准.*刹车'))
        self.assertNotIn('A · 第 1 圈',chart.get_attribute('aria-valuetext'))
        page.locator('#channel').select_option('filtered')
        target,text,payload=save('picked.html')
        self.assertEqual(payload['series'],['B'])
        self.assertEqual([v['session']['driver'] for v in payload['laps']],['KeptDriver'])
        for private in ('HiddenDriver','HiddenCar','2026-04-20'):
            self.assertNotIn(private,text+json.dumps(payload))
        expected=json.loads(Path(result['exports'][1]['json']).read_text('utf8'))
        self.assertEqual(payload['laps'][0]['data'],expected['data'])
        open_page(target,1)
        self.assertTrue(page.locator('[data-series=B] .base-tag').is_visible())
        self.assertEqual(page.locator('#channel').input_value(),'filtered')
        self.assertEqual(page.locator('.map-navigation').count(),1)
        again,_,second=save('again.html')
        self.assertEqual(second['laps'],payload['laps'])
        open_page(again,1)
        for idx,(layout,length,compatible) in enumerate([('Endurance',1000,True),('Historic',1000,False),(SPA,1005,False)]):
            lap=json.loads(json.dumps(expected))
            lap['id']=f'extra-{idx}'
            lap['session'].update(track=SPA,track_layout=layout)
            for point in lap['data']:
                point[0]*=length/lap['lap']['track_length_m']
            lap['lap']['track_length_m']=length
            page.locator('#files').set_input_files(dict(name='test.json',mimeType='application/json',buffer=json.dumps(lap).encode()))
            page.locator('.lap-card').nth(idx+1).wait_for()
            self.assertEqual(page.locator('#metrics tr').count(),2)
            self.assertEqual('布局不符' not in page.locator('.lap-card').last.inner_text(),compatible)
        # A local page can use a linked JS resource. Saving it must create a
        # single-file report that works outside the original asset directory.
        export_fastest(folders[0],template)
        open_page(folders[0]/'fastest_lap.html',1)
        linked,_,_=save('standalone.html')
        open_page(linked,1)
        self.assertFalse(errors)
