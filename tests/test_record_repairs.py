"""Reset boundaries and confirmed same-route aliases cannot corrupt PBs."""
import json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from tests.test_selected_laps import SelectedLapTests
from tests.test_personal_records import FeatureTests

class Repairs(unittest.TestCase):
    def test_counter_jump_near_finish_is_not_a_lap_in_csv_or_packed_source(self):
        from laps import extract_best,complete_laps,export_selected_laps
        from column_store import convert
        with tempfile.TemporaryDirectory(dir=ROOT/'_local') as t:
            helper=SelectedLapTests();folder=helper.session(t);fields,rows=helper.load_rows(folder)
            # Like Watkins Glen: an almost complete fastest group ends in a
            # garage timer reset, with no observation of the intervening lap.
            for row in rows:
                if row['lap']=='5':row['lap']='6'
            helper.save_rows(folder,fields,rows);raw=(folder/'inputs.csv').read_bytes()
            for packed in (False,True):
                if packed:self.assertTrue(convert(folder/'inputs.csv',replace=True)['converted'])
                best,candidates,error=extract_best(folder/'inputs.csv')
                self.assertIsNone(error);self.assertEqual(best['number'],1)
                bad=next(row for row in candidates if row['number']==4)
                self.assertEqual(bad['exclusion'],'missing lap boundary');self.assertFalse(bad['eligible'])
                self.assertNotIn(4,[row['number'] for row in complete_laps(folder)['laps']])
                with self.assertRaisesRegex(ValueError,'圈号跳变'):export_selected_laps(folder,[4])
                from telemetry_file import Path as InputPath
                self.assertEqual(InputPath(folder/'inputs.csv').read_bytes(),raw)

    def test_spa_aliases_merge_records_without_merging_variants_or_games(self):
        from laps import export_fastest
        from personal_records import records
        from lap_identity import same_layout,circuit_identity
        with tempfile.TemporaryDirectory(dir=ROOT/'_local') as t:
            helper=FeatureTests();folders=[]
            for name,track,vehicle in [('a','Circuit de Spa-Francorchamps','Porsche 911 GT3 R LMGT3'),('b','Circuit de Spa-Francorchamps Endurance','Ferrari 296 LMGT3')]:
                f=helper.session(t,name,track=track,track_layout=track,vehicle=vehicle,vehicle_class='LMGT3',race_mode='online')
                export_fastest(f,ROOT/'src/compare.html');folders.append(f)
            before={p:p.read_bytes() for f in folders for p in f.iterdir() if p.is_file()}
            result=records(t);self.assertEqual(len(result),1)
            self.assertEqual({p:p.read_bytes() for p in before},before)
            def header(track,layout='',length=6981.601,game='lmu'):
                return dict(session=dict(track=track,track_layout=layout,simulator_id=game),lap=dict(track_length_m=length))
            a=header('Circuit de Spa-Francorchamps','Circuit de Spa-Francorchamps')
            b=header('Circuit de Spa-Francorchamps Endurance','Circuit de Spa-Francorchamps Endurance')
            self.assertTrue(same_layout(a,b))
            self.assertFalse(same_layout(a,header(b['session']['track'],length=7004)))
            self.assertFalse(same_layout(a,header(a['session']['track'],'Historic')))
            self.assertFalse(same_layout(a,header(a['session']['track'],game='ac_evo')))
            self.assertNotEqual(circuit_identity(dict(track='Spa',track_layout='Endurance',simulator_id='ac_evo')),circuit_identity(dict(track='Spa',track_layout='GP',simulator_id='ac_evo')))
