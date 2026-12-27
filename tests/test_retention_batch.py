"""v0.4.12: mixed selections, provenance, crash recovery and lossless backups."""
import csv
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from tests.test_session_retention import ROOT,TEMPLATE,fixture
from tests import test_selected_laps
from library import inventory
from storage import atomic_json
import session_retention as rt


class Batch(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=ROOT/'_local')
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.folder=fixture(self.root)
        self.key='Logs/race'

    def prepare(self):
        return rt.prepare(self.root,self.key)

    def test_old_import_counts_interpolated_endpoints_without_weakening_slim_checks(self):
        from session_archive import export_session,import_session
        rt.apply(self.root,self.prepare())
        _,store=rt.location(self.folder)
        marker=rt.retained(self.folder)
        summary=marker['metadata']['fastest_lap_summary.json']
        path=self.folder/summary['file']
        value=json.loads(path.read_bytes())
        lap=value['lap']
        lap.pop('lap_invalidated');lap.pop('in_pits')
        lap['sample_count']=len(value['data'])
        summary['lap']=lap
        atomic_json(path,value)
        atomic_json(store/'fastest_lap_summary.json',summary)
        atomic_json(store/'retention.json',marker)
        with self.assertRaises(ValueError):rt.validate_record(path,summary)
        out=export_session(self.root,self.key,self.root/'out')
        other=self.root/'other';other.mkdir()
        dest=Path(import_session(other,out['path'])['folder'])
        self.assertEqual(rt.retained(dest)['metadata']['fastest_lap_summary.json'],summary)
        for item in self.folder.iterdir():
            self.assertEqual((dest/item.name).read_bytes(),item.read_bytes())
        value['data'][1][1]+=.01
        atomic_json(path,value)
        with self.assertRaises(ValueError):rt.validate_record(path,summary,imported=True)

    def test_mixed_statuses_one_recovery_per_batch_and_no_mutations_on_skip(self):
        items=['Logs/old',self.key,'Logs/live','Logs/error','Logs/live']
        for name in ('old','live','error'):shutil.copytree(self.folder,self.folder.parent/name)
        rt.apply(self.root,rt.prepare(self.root,items[0]))
        frozen={}
        for name,status in (('live','recording'),('error','write_error')):
            folder=self.folder.parent/name
            atomic_json(folder/'session.json',dict(status=status))
            frozen[name]=rt.files_snapshot(folder)
        progress=[]
        with patch.object(rt,'recover',wraps=rt.recover) as recovery:
            result=rt.plans(self.root,items,progress=lambda *p:progress.append(p))
            recovery.assert_called_once()
        self.assertEqual(progress,[(1,4),(2,4),(3,4),(4,4)])
        self.assertEqual([k for k,_ in result['failed']],items[2:4])
        self.assertEqual([p['key'] for p in result['plans']],items[:2])
        self.assertTrue(result['plans'][0]['already'])
        self.assertFalse(rt.apply_many(self.root,result['plans'])['failed'])
        for name,state in frozen.items():self.assertEqual(rt.files_snapshot(self.folder.parent/name),state)
        self.assertEqual(len(inventory(self.root)),4)

    def test_interrupted_before_journal_legacy_and_current_locks(self):
        _,store=rt.location(self.folder)
        lock=store/'active.lock'
        stage=store/'prepared-abc123'
        lock.mkdir(parents=True);stage.mkdir()
        atomic_json(lock/'owner.json',dict(pid=os.getpid()))
        self.assertTrue(rt.plans(self.root,[self.key])['failed'])
        self.assertTrue(lock.exists())
        with patch('storage.process_alive',return_value=False),patch('session_retention._unix_alive',return_value=False):
            atomic_json(lock/'owner.json',dict(pid=2147483647,key=self.key,prepared=stage.name,retired='retired-abc123'))
            rt.recover(self.root)
            self.assertFalse(lock.exists());self.assertFalse(stage.exists())
            lock.mkdir();atomic_json(lock/'owner.json',dict(pid=2147483647))
            unrelated=store/'unrelated.txt';unrelated.write_bytes(b'not a staging file')
            self.assertTrue(self.prepare()['best'])
            self.assertFalse(lock.exists())
            self.assertEqual(unrelated.read_bytes(),b'not a staging file')
            lock.mkdir();atomic_json(lock/'owner.json',dict(pid=2147483647,key='Logs/someone-else',
                                                            prepared='prepared-abc123',retired='retired-abc123'))
            rt.recover(self.root)
            self.assertTrue(lock.exists())

    def test_complete_verified_backup_and_failure_isolation(self):
        from session_archive import import_session,_verify_backup
        from column_store import convert
        other=self.folder.parent/'other'
        shutil.copytree(self.folder,other)
        before=rt.files_snapshot(self.folder)
        original=(other/'inputs.csv').read_bytes()
        convert(other/'inputs.csv',replace=True)
        plans=rt.plans(self.root,[self.key,'Logs/other'])['plans']
        dest=self.root/'Backups';dest.mkdir()
        def verify(path,manifest):
            if manifest['original_key']==self.key:raise OSError('failed readback')
            _verify_backup(path,manifest)
        with patch('session_archive._verify_backup',verify),patch('library.inventory',side_effect=AssertionError('rescan')):
            result=rt.apply_many(self.root,plans,backup_dir=dest)
        self.assertEqual([key for key,_ in result['failed']],[self.key])
        self.assertEqual(rt.files_snapshot(self.folder),before)
        self.assertEqual(len(list(dest.iterdir())),1)
        item=result['items'][0]
        self.assertTrue(Path(item['backup']).is_file())
        restored=Path(import_session(self.root/'restored',item['backup'])['folder'])
        self.assertEqual((restored/'inputs.csv').read_bytes(),original)
        self.assertEqual((restored/'unrelated.txt').read_bytes(),(self.folder/'unrelated.txt').read_bytes())
        self.assertTrue(rt.retained(other))
        with self.assertRaises(ValueError):rt.apply(self.root,plans[0],backup_dir=other)
        self.assertEqual(rt.files_snapshot(self.folder),before)

    def test_false_no_lap_truncated_curve_and_corrupt_csv_recover_without_changing_source(self):
        summary=json.loads((self.folder/'fastest_lap_summary.json').read_text('utf8'))
        name=summary['file']
        good={n:(self.folder/n).read_bytes() for n in (name,'fastest_lap.csv','fastest_lap_summary.json')}
        curve=json.loads(good[name]);curve['data']=curve['data'][:3]
        for value in ({},dict(status='no_complete_lap'),dict(status='no_complete_lap',error='No usable track distance'),summary):
            with self.subTest(status=value.get('status')):
                atomic_json(self.folder/'fastest_lap_summary.json',value)
                atomic_json(self.folder/name,curve)
                (self.folder/'fastest_lap.csv').write_bytes(b'wrong')
                before=rt.files_snapshot(self.folder)
                plan=self.prepare()
                self.assertEqual(Path(plan['best']['source']).read_bytes(),good[name])
                self.assertEqual(Path(plan['best']['csv']).read_bytes(),good['fastest_lap.csv'])
                self.assertEqual(before,rt.files_snapshot(self.folder))
        rt.apply(self.root,plan)
        for n in (name,'fastest_lap.csv'):self.assertEqual((self.folder/n).read_bytes(),good[n])

    def test_mutated_cached_csv_after_preview_is_detected_even_with_unchanged_size_and_mtime(self):
        (self.folder/'fastest_lap.csv').unlink()
        plan=self.prepare();path=Path(plan['best']['csv'])
        before=rt.files_snapshot(self.folder)
        stat=path.stat()
        path.write_bytes(b'X'+path.read_bytes()[1:])
        os.utime(path,ns=(stat.st_atime_ns,stat.st_mtime_ns))
        with self.assertRaises(OSError):rt.apply(self.root,plan)
        self.assertEqual(before,rt.files_snapshot(self.folder))

    def test_missing_inputs_and_unreadable_data_never_mean_two_pngs_only(self):
        (self.folder/'inputs.csv').unlink()
        for data in (None,b'time_s,lap\n0,1\n'):
            if data:(self.folder/'inputs.csv').write_bytes(data)
            before=rt.files_snapshot(self.folder)
            result=rt.plans(self.root,[self.key])
            self.assertFalse(result['plans'])
            self.assertEqual(result['failed'][0][0],self.key)
            self.assertEqual(before,rt.files_snapshot(self.folder))

    def test_pending_official_result_and_mutated_raw_evidence_invalidate_old_winner(self):
        from personal_records import records
        from lap_comparison import valid_laps
        self.assertEqual([v['number'] for v in valid_laps(self.folder)],[1,4])
        with (self.folder/'race_events.csv').open('w',encoding='utf8',newline='') as stream:
            w=csv.writer(stream);w.writerow(['session_time_s','event','payload_json'])
            w.writerow([50,'official_lap',json.dumps(dict(num=5,telemetry_lap=4,start=39,valid=None,partial=False))])
        expected=[1]
        self.assertEqual([v['number'] for v in valid_laps(self.folder)],expected)
        self.assertEqual(inventory(self.root)[0]['time_s'],12)
        self.assertEqual(records(self.root)[0]['lap']['number'],1)
        self.assertEqual(self.prepare()['payload']['metadata']['fastest_lap_summary.json']['lap']['number'],1)
        rows=test_selected_laps.SelectedLapTests()
        fields,values=rows.load_rows(self.folder)
        for row in values:
            if row['lap']=='1':row['lap_invalidated']='1'
        rows.save_rows(self.folder,fields,values)
        self.assertIsNone(inventory(self.root)[0]['time_s'])
        self.assertFalse(records(self.root))
        self.assertIsNone(self.prepare()['best'])

    def test_unverified_faster_lap_never_displaces_a_verified_one(self):
        from laps import export_fastest
        from personal_records import records
        from sessionlab import analyze_session
        from processing_context import batch
        rows=test_selected_laps.SelectedLapTests()
        fields,values=rows.load_rows(self.folder)
        for row in values:
            if row['lap']=='4':row['lap_invalidated']=''
        rows.save_rows(self.folder,fields,values)
        self.assertEqual(inventory(self.root)[0]['lap'],1)
        self.assertEqual(records(self.root)[0]['lap']['number'],1)
        self.assertEqual(self.prepare()['payload']['metadata']['fastest_lap_summary.json']['lap']['number'],1)
        with batch(self.folder):
            analyze_session(self.folder)
            self.assertEqual(export_fastest(self.folder,TEMPLATE)[1]['lap']['number'],1)
        self.assertEqual(export_fastest(self.folder,TEMPLATE)[1]['lap']['number'],1)
        for row in values:row['lap_invalidated']=''
        rows.save_rows(self.folder,fields,values)
        self.assertRaises(ValueError,self.prepare)
        self.assertFalse(records(self.root))

    def test_recovered_preview_missing_sheet_and_official_event_without_start(self):
        # A timing event with no start must not prevent matching a later event.
        with (self.folder/'race_events.csv').open('w',encoding='utf8',newline='') as stream:
            w=csv.writer(stream);w.writerow(['session_time_s','event','payload_json'])
            w.writerow([10,'official_lap',json.dumps(dict(num=0,start=None,valid=None,partial=True,time=10))])
            w.writerow([50,'official_lap',json.dumps(dict(num=5,telemetry_lap=4,start=39,valid=True,partial=False,time=11))])
        from race_model import build_model
        model=build_model(self.folder)
        self.assertTrue(any(lap['start'] is None for lap in model['laps']))
        self.assertTrue(any(lap['start']==39 and lap['num']==5 for lap in model['laps']))
        png=self.folder/rt.IMAGES[0];png.unlink()
        original=(self.folder/rt.IMAGES[1]).read_bytes()
        before=rt.files_snapshot(self.folder)
        plan=self.prepare()
        self.assertEqual(before,rt.files_snapshot(self.folder))
        staged=Path(plan['images'][png.name])/png.name
        self.assertTrue(staged.is_file())
        rt.apply(self.root,plan)
        self.assertEqual(png.read_bytes(),staged.read_bytes())
        self.assertEqual(original,(self.folder/rt.IMAGES[1]).read_bytes())

    def test_stale_compressor_requires_dead_process_and_checkpoint(self):
        import time
        lock=self.folder/'.storage_compression.pending'
        atomic_json(lock,dict(pid=os.getpid()))
        size=(self.folder/'inputs.csv').stat().st_size
        checkpoint=self.folder/'recording_checkpoint.json'
        atomic_json(checkpoint,dict(committed_bytes=size))
        alive='storage.process_alive' if os.name=='nt' else 'session_retention._unix_alive'
        with patch(alive,return_value=False):
            self.assertTrue(rt._compression_pending(self.folder))
        old=time.time()-86460;os.utime(lock,(old,old))
        with patch(alive,return_value=True):
            self.assertTrue(rt._compression_pending(self.folder))
        with patch(alive,return_value=False):
            self.assertFalse(rt._compression_pending(self.folder))
            atomic_json(checkpoint,dict(committed_bytes=size-1))
            self.assertTrue(rt._compression_pending(self.folder))
        self.assertTrue(lock.exists())

    def test_automatic_compression_uses_logical_stamp_but_slim_rechecks(self):
        from column_store import convert
        from lap_provenance import _current
        s=json.loads((self.folder/'fastest_lap_summary.json').read_text(encoding='utf8'))
        self.assertTrue(convert(self.folder/'inputs.csv',replace=True)['converted'])
        self.assertTrue(_current(self.folder,s))
        with patch('lap_provenance._derive_lmu',side_effect=AssertionError('unexpected scan')):
            self.assertEqual(inventory(self.root)[0]['time_s'],s['lap']['time_s'])
        plan=self.prepare()
        cache=Path(plan['best']['csv']).parent
        self.assertNotEqual(cache,self.folder)
        rt.apply(self.root,plan)
        self.assertFalse(cache.exists())
        self.assertTrue((self.folder/'fastest_lap.csv').is_file())

    def test_disposable_cache_never_cleans_unexpected_files(self):
        (self.folder/'fastest_lap.csv').unlink()
        plan=self.prepare()
        cache=Path(plan['best']['csv']).parent
        private=cache/'user.txt'
        private.write_bytes(b'keep')
        rt.apply(self.root,plan)
        self.assertEqual(private.read_bytes(),b'keep')
