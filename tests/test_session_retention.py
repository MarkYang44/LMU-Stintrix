"""Retain only PNG reports and the exact fastest lap, with explicit deletion bounds."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
import session_retention as retention
from tests import test_personal_records as fixtures
TEMPLATE=fixtures.TEMPLATE


def fixture(root,name='race'):
    folder=fixtures.FeatureTests().session(root,name,source='fixture',vehicle_class='LMGT3')
    from laps import export_fastest
    export_fastest(folder,TEMPLATE)
    for i,label in enumerate(retention.IMAGES):
        Image.new('RGB',(120,80),(50+i*40,80,110)).save(folder/label)
    (folder/'unrelated.txt').write_text('Only remove from a confirmed event',encoding='utf-8')
    return folder


class Data(unittest.TestCase):
    def test_retained_bytes_inventory_personal_curve_and_mixed_compare(self):
        from library import inventory
        from personal_records import records,detail
        from lap_comparison import valid_laps,export_pair
        with tempfile.TemporaryDirectory(dir=ROOT/'_local') as temporary:
            root=Path(temporary);folder=fixture(root);other=fixture(root,'other')
            other_meta=json.loads((other/'session.json').read_text('utf-8'))
            other_meta['vehicle_class']='Hypercar'
            (other/'session.json').write_text(json.dumps(other_meta),encoding='utf-8')
            summary=json.loads((folder/'fastest_lap_summary.json').read_text('utf-8'))
            keep=[*retention.IMAGES,summary['file'],'fastest_lap.csv']
            expected={name:(folder/name).read_bytes() for name in keep}
            other_before=retention.files_snapshot(other)
            plan=retention.prepare(root,'Logs/race')
            result=retention.apply(root,plan)
            self.assertGreater(result['saved_bytes'],0)
            self.assertEqual({p.name for p in folder.iterdir()},set(keep))
            self.assertEqual({name:(folder/name).read_bytes() for name in keep},expected)
            self.assertEqual(retention.files_snapshot(other),other_before)
            self.assertEqual(len(inventory(root)),2)
            self.assertEqual([lap['number'] for lap in valid_laps(folder)],[summary['lap']['number']])
            record=next(e for e in records(root) if Path(e['folder'])==folder)
            self.assertTrue(detail(record)['curve'])
            self.assertTrue(Path(retention.curve(root,folder)).is_file())
            self.assertTrue(Path(export_pair(root,[(folder,4),(other,1)],TEMPLATE)['comparison']).is_file())
            self.assertEqual({p.name for p in folder.iterdir()},set(keep))
            self.assertTrue(retention.apply(root,plan)['already'])
            from session_delete import remove
            _,store=retention.location(folder)
            remove(root,'Logs/race')
            self.assertFalse(folder.exists());self.assertFalse(store.exists())
            self.assertTrue(other.exists())

    def test_no_valid_lap_keeps_two_images_and_combines_pages_losslessly(self):
        from storage import atomic_json
        from library import inventory
        with tempfile.TemporaryDirectory(dir=ROOT/'_local') as temporary:
            root=Path(temporary);folder=fixture(root)
            atomic_json(folder/'fastest_lap_summary.json',dict(status='no_complete_lap'))
            Image.new('RGB',(120,30),'#19ab36').save(folder/'圈速单_002.png')
            retention.apply(root,retention.prepare(root,'Logs/race'))
            self.assertEqual({p.name for p in folder.iterdir()},set(retention.IMAGES))
            self.assertIsNone(inventory(root)[0]['time_s'])
            with Image.open(folder/'圈速单.png') as image:
                self.assertEqual(image.size,(120,110));self.assertEqual(image.getpixel((60,100)),(25,171,54))
            self.assertEqual(retention.metadata(folder,'fastest_lap_summary.json')['status'],'no_complete_lap')

    def test_corrupt_changed_linked_and_failed_swap_preserve_source(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'_local') as temporary:
            root=Path(temporary);folder=fixture(root)
            good=(folder/retention.IMAGES[0]).read_bytes()
            (folder/retention.IMAGES[0]).write_bytes(b'corrupt')
            with self.assertRaises(OSError):retention.prepare(root,'Logs/race')
            self.assertTrue((folder/'inputs.csv').is_file())
            (folder/retention.IMAGES[0]).write_bytes(good)
            plan=retention.prepare(root,'Logs/race')
            (folder/'late.txt').write_text('changed')
            with self.assertRaises(ValueError):retention.apply(root,plan)
            plan=retention.prepare(root,'Logs/race');snapshot=retention.files_snapshot(folder)
            rename=Path.rename
            def failed_stage(path,target):
                if path.name.startswith('prepared-'):raise PermissionError('fixture swap error')
                return rename(path,target)
            with patch.object(Path,'rename',failed_stage):
                with self.assertRaises(PermissionError):retention.apply(root,plan)
            self.assertEqual(retention.files_snapshot(folder),snapshot)
            self.assertIsNone(retention.retained(folder))
            linked=folder/'inputs.csv';original=Path.is_symlink
            with patch.object(Path,'is_symlink',lambda p:p==linked or original(p)):
                with self.assertRaises(ValueError):retention.prepare(root,'Logs/race')
            for key in ('../outside','Logs/race/child','Logs/../race'):
                with self.assertRaises(ValueError):retention.prepare(root,key)

    def test_slim_archive_roundtrip_including_empty_fastest_and_repeat_import(self):
        from session_archive import export_session,import_session
        from library import inventory
        with tempfile.TemporaryDirectory(dir=ROOT/'_local') as temporary:
            root=Path(temporary);folder=fixture(root)
            retention.apply(root,retention.prepare(root,'Logs/race'))
            expected={p.name:p.read_bytes() for p in folder.iterdir()}
            package=export_session(root,'Logs/race',root/'exports')
            target=root/'target';target.mkdir()
            imported=import_session(target,package['path']);destination=Path(imported['folder'])
            self.assertEqual({p.name:p.read_bytes() for p in destination.iterdir()},expected)
            self.assertEqual(len(inventory(target)),1)
            self.assertEqual(import_session(target,package['path'])['status'],'skipped')

    def test_interrupted_swap_restores_source_and_cleanup_can_be_retried(self):
        from storage import atomic_json
        from session_groups import folders
        with tempfile.TemporaryDirectory(dir=ROOT/'_local') as temporary:
            root=Path(temporary);folder=fixture(root)
            plan=retention.prepare(root,'Logs/race')
            _,store=retention.location(folder);store.mkdir(parents=True)
            old=store/'retired-fixture';stage=store/'prepared-fixture';stage.mkdir()
            (stage/'partial.png').write_bytes(b'prepared')
            lock=store/'active.lock';lock.mkdir()
            atomic_json(lock/'owner.json',dict(pid=2147483647))
            value=dict(plan['payload'],retired=old.name,prepared=stage.name)
            atomic_json(store/'retention.json',value)
            before=retention.files_snapshot(folder)
            folder.rename(old)
            self.assertEqual([str(path) for _,path in folders(root)],[str(folder)])
            self.assertEqual(retention.files_snapshot(folder),before)
            self.assertFalse(lock.exists());self.assertFalse(stage.exists())
            plan=retention.prepare(root,'Logs/race')
            original=shutil.rmtree
            def fail_cleanup(path,*args,**kwargs):
                if Path(path).name.startswith('retired-'):
                    raise PermissionError('fixture cleanup lock')
                return original(path,*args,**kwargs)
            with patch('session_retention.shutil.rmtree',fail_cleanup):
                with self.assertRaises(PermissionError):retention.apply(root,plan)
            self.assertIsNotNone(retention.retained(folder))
            retry=retention.prepare(root,'Logs/race')
            self.assertTrue(retry['cleanup']);self.assertFalse(retry['already'])
            retention.apply(root,retry)
            self.assertNotIn('retired',retention.retained(folder))

    def test_slim_sevenzip_and_no_valid_lap_packages_roundtrip(self):
        from session_archive import export_session,import_session
        from storage import atomic_json
        with tempfile.TemporaryDirectory(dir=ROOT/'_local') as temporary:
            root=Path(temporary);folder=fixture(root)
            atomic_json(folder/'fastest_lap_summary.json',dict(status='no_complete_lap'))
            retention.apply(root,retention.prepare(root,'Logs/race'))
            package=export_session(root,'Logs/race',root/'exports',format='7z')
            target=root/'other';target.mkdir()
            result=import_session(target,package['path'])
            self.assertEqual({p.name for p in Path(result['folder']).iterdir()},set(retention.IMAGES))
            self.assertIsNone(retention.metadata(result['folder'],'fastest_lap_summary.json').get('lap'))

    def test_evo_keeps_full_precision_csv_and_personal_record(self):
        from tests.test_evo_records310 import fixture as evo_fixture
        from evo_laps import export
        from personal_records import records
        from lap_comparison import export_pair,valid_laps
        with tempfile.TemporaryDirectory(dir=ROOT/'_local') as temporary:
            root=Path(temporary)/'Simulators/ac_evo';folder=evo_fixture(root)
            export(folder)
            other=root/'Logs/other';shutil.copytree(folder,other)
            for name in retention.IMAGES:Image.new('RGB',(120,80),'#abc123').save(folder/name)
            summary=json.loads((folder/'fastest_lap_summary.json').read_text('utf-8'))
            original=(folder/summary['file']).read_bytes()
            retention.apply(root,retention.prepare(root,'Logs/evo'))
            self.assertEqual((folder/summary['file']).read_bytes(),original)
            self.assertIn(b'0.12345678901234566',(folder/'fastest_lap.csv').read_bytes())
            self.assertEqual(len(records(root)),1)
            self.assertEqual(len(valid_laps(folder)),1)
            from evo_exports import fastest_csv
            exported=fastest_csv(root,folder,root/'exports')
            self.assertEqual(Path(exported['path']).read_bytes(),(folder/'fastest_lap.csv').read_bytes())
            self.assertTrue(Path(export_pair(root,[(folder,2),(other,2)],TEMPLATE)['comparison']).exists())


@unittest.skipUnless(os.name=='nt','Windows native menu')
class UI(unittest.TestCase):
    def test_menu_selection_preview_cancel_and_directory(self):
        from control_center import ControlCenter
        import control_retention
        with tempfile.TemporaryDirectory(dir=ROOT/'_local') as temporary:
            root=Path(temporary);folder=fixture(root)
            with patch('control_center.ROOT',root):
                app=ControlCenter()
                try:
                    app.show_page(1)
                    end=time.monotonic()+5
                    while time.monotonic()<end:
                        app.root.update();time.sleep(.01)
                        if app.tree.get_children() and not app.tasks.busy:break
                    menu=app.review_menu;actions={a.key:a for a in menu.actions}
                    self.assertIn('slim',actions);self.assertIn('folder',actions)
                    app.tree.selection_set(('0',))
                    with patch('control_retention.open_path') as opened:
                        menu.invoke('folder');opened.assert_called_once_with(str(folder))
                    before=retention.files_snapshot(folder)
                    with patch('control_retention.ready',return_value=True),patch('control_retention.confirm',return_value=False) as ask:
                        control_retention.slim(app)
                        end=time.monotonic()+5
                        while time.monotonic()<end and not ask.called:
                            app.root.update();time.sleep(.01)
                        self.assertTrue(ask.called)
                        self.assertIn('无法恢复',ask.call_args.kwargs['warning'])
                    self.assertEqual(retention.files_snapshot(folder),before)
                    with patch('control_retention.ready',return_value=True),patch('control_retention.confirm',return_value=True):
                        control_retention.slim(app)
                        end=time.monotonic()+6
                        while time.monotonic()<end:
                            app.root.update();time.sleep(.01)
                            if app.items and app.items[0].get('storage_mode')=='slim' and not app.tasks.busy:
                                break
                        self.assertIsNotNone(retention.retained(folder))
                        self.assertEqual(app.items[0]['storage_mode'],'slim')
                        self.assertEqual(app.tree.selection(),('0',))
                        with patch('control_report_images.show') as shown:
                            app.report('review.html')
                            self.assertEqual(shown.call_args.args[2],'比赛日志.png')
                finally:app.close()
