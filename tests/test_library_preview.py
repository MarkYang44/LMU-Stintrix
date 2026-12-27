"""Read-only first paint, stale response protection, and library isolation."""
from pathlib import Path
import shutil
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from tests.test_session_retention import ROOT,fixture
import library
import library_preview as preview
import session_retention as rt
from control_best import read_records
from personal_records import select_records


class Snapshots(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=ROOT/'_local')
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.folder=fixture(self.root)

    def test_bounded_presentation_fields_and_no_duplicate_discovery(self):
        rt.apply(self.root,rt.prepare(self.root,'Logs/race'))
        for view,reader in [('sessions',library.inventory),('best',read_records)]:
            with patch('session_retention._retained',wraps=rt._retained) as reads:
                fresh=preview.refresh(self.root,view,lambda:reader(self.root))
                reads.assert_called_once()
            with patch('session_retention.retained',side_effect=AssertionError('snapshot read a session')):
                rows=preview.load(self.root,view)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['time_s'],fresh[0]['time_s'])
            self.assertEqual(rows[0]['folder'],str(self.folder))
            self.assertTrue({'file','derived_fastest','fastest_file','data'}.isdisjoint(rows[0]))
            if view=='best':
                self.assertEqual(select_records(rows)[0]['identity'],fresh[0]['identity'])
                self.assertNotIn('settings_history',rows[0]['session'])
            path=preview._file(self.root,view)
            before=path.stat().st_mtime_ns
            preview.refresh(self.root,view,lambda:fresh)
            self.assertEqual(before,path.stat().st_mtime_ns)

    def test_corruption_other_game_and_failed_cache_writes_are_misses(self):
        rows=preview.refresh(self.root,'sessions',lambda:library.inventory(self.root))
        path=preview._file(self.root,'sessions')
        evo=self.root/'Simulators/ac_evo'
        other=preview._file(evo,'sessions')
        other.parent.mkdir(parents=True)
        shutil.copy2(path,other)
        self.assertEqual(preview.load(evo,'sessions'),[])
        raw=path.read_bytes()
        path.write_bytes(raw[:-1])
        self.assertFalse(preview.load(self.root,'sessions'))
        path.write_bytes(raw)
        with patch.object(preview,'_LIMIT',10):
            self.assertFalse(preview.load(self.root,'sessions'))
        with patch.object(preview,'_save',side_effect=PermissionError('read only')):
            self.assertIs(preview.refresh(self.root,'sessions',lambda:rows),rows)
        with self.assertRaises(OSError):
            preview.refresh(self.root,'sessions',lambda:(_ for _ in ()).throw(OSError('busy')))
        self.assertEqual(len(preview.load(self.root,'sessions')),1)
        from session_delete import remove
        remove(self.root,'Logs/race')
        self.assertFalse(preview.load(self.root,'sessions'))

    def test_newest_refresh_or_delete_wins_over_slow_result(self):
        value=library.inventory(self.root)[0]
        def newer():
            preview.refresh(self.root,'sessions',lambda:[dict(value,track='updated')])
            return [value]
        preview.refresh(self.root,'sessions',newer)
        self.assertEqual(preview.load(self.root,'sessions')[0]['track'],'updated')
        def deleted():
            preview.invalidate(self.root)
            return [value]
        preview.refresh(self.root,'sessions',deleted)
        self.assertFalse(preview.load(self.root,'sessions'))


class UI(unittest.TestCase):
    def test_preview_until_refresh_selection_and_no_actions_on_error(self):
        from control_center import ControlCenter
        with tempfile.TemporaryDirectory(dir=ROOT/'_local') as temporary:
            root=Path(temporary).resolve()
            folder=fixture(root)
            before=rt.files_snapshot(folder)
            for kind,read in [('sessions',library.inventory),('best',read_records)]:
                preview.refresh(root,kind,lambda:read(root))
            with patch('control_center.ROOT',root),patch.object(ControlCenter,'repair_windows_entry'):
                app=ControlCenter()
                gate=threading.Event()
                errors=[]
                app.root.report_callback_exception=lambda kind,e,tb:errors.append(e)
                def until(predicate):
                    end=time.monotonic()+8
                    while time.monotonic()<end:
                        app.root.update()
                        if errors:raise errors[0]
                        if predicate():return
                        time.sleep(.01)
                    self.fail(app.status.get())
                reader=library.inventory
                def delayed(root):
                    if not gate.wait(10):raise TimeoutError('test timeout')
                    return reader(root)
                try:
                    with patch('library.inventory',side_effect=delayed) as scan:
                        app.show_page(1)
                        until(lambda:app.tree and app.tree.get_children())
                        self.assertTrue(app.tree.preview)
                        app.tree.selection_set(('0',))
                        self.assertFalse(app.review_actions['delete'].enabled)
                        with self.assertRaises(ValueError):app.selection(None,allow_incomplete=True)
                        app.search.set('BMW')
                        app.populate()
                        app.show_page(6)
                        app.show_page(1)
                        until(lambda:app.tree and app.tree.get_children())
                        self.assertTrue(app.tree.preview)
                        gate.set()
                        until(lambda:not app.tree.preview and not app.tasks._callbacks)
                        scan.assert_called_once()
                        self.assertEqual(app.search.get(),'BMW')
                        self.assertEqual(app.selection()[0]['folder'],str(folder))
                    gate.clear()
                    def failure(root):
                        gate.wait(10)
                        raise OSError('fixture read failed')
                    with patch('control_best.read_records',side_effect=failure):
                        app.show_page(6)
                        until(lambda:app.record_loaders['best'].page and app.record_loaders['best'].page.preview)
                        page=app.record_loaders['best'].page
                        ident=page.identity(page.selected)
                        self.assertFalse(page.fixed['curve'].enabled)
                        gate.set()
                        until(lambda:not page.loader.running)
                        self.assertTrue(page.preview and page.load_failed)
                        self.assertFalse(page.fixed['curve'].enabled)
                    # Reopen with the actual reader. No stale job acts on the new page.
                    app.show_page(1)
                    until(lambda:app.tree and not getattr(app.tree,'preview',True))
                    app.show_page(6)
                    until(lambda:app.record_loaders['best'].page and not app.record_loaders['best'].running)
                    page=app.record_loaders['best'].page
                    self.assertEqual(page.identity(page.selected),ident)
                    self.assertFalse(page.preview)
                    self.assertTrue(page.fixed['curve'].enabled)
                    self.assertEqual(before,rt.files_snapshot(folder))
                finally:
                    gate.set()
                    app.close()
