"""Independent, cached and atomic native race report generation."""
import json
import shutil
from telemetry_file import Path
import threading
from race_art import lmu_art,select_car
from race_images import pages
from race_model import build_model,describe,elapsed,lap_status,lap_time,read_json
from reporting import serialized
from storage import atomic_json

RENDER_VERSION=13


def signature(path):
    stat=Path(path).stat();return [stat.st_size,stat.st_mtime_ns]


def write_text(path,value):
    pending=path.with_name(path.name+'.'+str(threading.get_ident())+'.pending')
    try:pending.write_text(value,encoding='utf-8');pending.replace(path)
    finally:pending.unlink(missing_ok=True)


@serialized
def generate(folder,car_directory=None,renderer=None,force=False,*,output=None):
    folder=Path(folder).resolve()
    from session_retention import report_guard
    report_guard(folder)
    meta=read_json(folder/'session.json',{})
    if meta.get('status')=='recording':raise ValueError('请等该场记录结束后再生成图片')
    from runtime_activity import busy
    if busy():
        from report_worker import ReportDeferred
        raise ReportDeferred('请先停止 HUD，再生成报告图片；原始记录已保留')
    from renderer_config import resolve
    # Synthetic demos and explicitly selected compatibility previews stay self-contained.
    mode=renderer or ('native' if meta.get('source')=='Synthetic demo' or folder.parent.name=='DemoLogs' else None)
    config=resolve(mode)
    if config['mode']=='racecom':
        from racecom_validity import prepare
        prepare(config['executable'])
    vehicle=meta.get('vehicle','')
    art=None
    if car_directory is not None:
        art=select_car(vehicle,car_directory)
    elif meta.get('simulator_id')=='ac_evo':
        from evo_art import item
        official=item('cars',vehicle)
        if official:art=(Path(official['local_image']),(0,0,1,1))
    else:
        renderer_cars=Path(config['executable']).parent/'Source/Cars' if config['mode']=='racecom' else None
        art=lmu_art(vehicle,renderer_cars=renderer_cars)
    inputs={name:signature(folder/name) for name in ('inputs.csv','session.json','race_events.csv','race_summary.json') if (folder/name).is_file()}
    fingerprint=dict(version=RENDER_VERSION,inputs=inputs,car=None,renderer=config['mode'])
    if meta.get('simulator_id')=='ac_evo':
        from evo_laps import VERSION
        fingerprint['lap_rules']=VERSION
    else:fingerprint['lmu_validity_policy']=1
    if config['mode']=='racecom':
        executable=Path(config['executable']);base=executable.parent
        fingerprint['runtime']={str(path.relative_to(base)):signature(path) for path in [executable,base/'image_generate_config.json',
            base/'_customization'/'racecom_hooks.py',base/'_customization'/'stintrix_game_validity_v1.py',base/'_customization'/'car_calibration.json',base/'Source'/'LMU Logo.png'] if path.is_file()}
        car_path=base/'Source'/'Cars'
        fingerprint['artwork']={path.name:signature(path) for path in car_path.iterdir() if path.is_file() and path.suffix.casefold() in ('.jpg','.png','.jpeg')} if car_path.is_dir() else {}
    if art:fingerprint['car']=dict(signature=signature(art[0]),bounds=art[1],path=str(art[0]),selection=1)
    # JSON turns tuples into lists; keep the same canonical representation.
    fingerprint=json.loads(json.dumps(fingerprint))
    source=folder
    if output is not None:folder=Path(output).resolve()
    receipt=read_json(folder/'race_images.json',{})
    if not force and receipt.get('fingerprint')==fingerprint and receipt.get('files') and all(
            Path(name).name==name and (folder/name).is_file() and signature(folder/name)==stamp
            for name,stamp in receipt['files'].items()):return receipt
    if output is not None and meta.get('simulator_id')=='ac_evo':
        from evo_laps import model as evo_model
        model=evo_model(source,transient=True)
    else:model=build_model(source)
    if model['summary'].get('position_display_version')!=1:
        model['events']=[e for e in model['events'] if e['event']!='class_position']
    files={}
    try:
        old_mode=receipt.get('fingerprint',{}).get('renderer') or ('racecom' if 'RaceCom' in receipt.get('generator','') else 'native')
        previous=receipt.get('fingerprint',{})
        if force or receipt.get('files') and (old_mode!=config['mode'] or any(
            previous.get(key)!=fingerprint.get(key) for key in ('version','lap_rules','lmu_validity_policy','car')
        )):
            # Explicit regeneration and renderer changes retain the prior reports.
            from uuid import uuid4
            prior=uuid4().hex[:12]
            backup=folder/'_report_history'/('renderer-'+prior)
            backup.mkdir(parents=True,exist_ok=True)
            for name in ('圈速单.png','比赛日志.png','race_log.json','race_log.txt','race_images.json'):
                if (folder/name).is_file() and not (backup/name).exists():shutil.copy2(folder/name,backup/name)
        atomic_json(folder/'race_log.json',model)
        lines=[('AC EVO' if meta.get('simulator_id')=='ac_evo' else 'LMU')+' STINTRIX · 比赛日志',f"{model['session_type']} / {meta.get('track','')} / {meta.get('track_layout','')} / {meta.get('vehicle','')}",
            f"车手：{meta.get('driver','')}  开始：{meta.get('started_utc','')}",model['note'],'','圈速单：']
        from class_positions import inline_positions
        start_text,end_text=inline_positions(model)
        if start_text:lines[3:3]=['发车：'+start_text,'完赛：'+end_text]
        lines += [f"Lap {lap['num']}  {lap_time(lap['time'])}  S1 {lap['s1']}  S2 {lap['s2']}  S3 {lap['s3']}  {lap_status(lap)}" for lap in model['laps']]
        lines += ['','时间线：']+[elapsed(e['time']-model['origin'])+'  '+describe(e) for e in model['events']]
        write_text(folder/'race_log.txt','\n'.join(lines)+'\n')
        if config['mode']=='racecom':
            from racecom_bridge import render
            # EVO uses its existing renderer setup and branding.
            report_art=art if meta.get('simulator_id','lmu')=='lmu' else None
            for name,path in render(folder,model,config['executable'],art=report_art).items():files[name]=signature(path)
        else:
            from contextlib import ExitStack
            import sys
            with ExitStack() as stack:
                if art and sys.platform=='win32' and art[0].suffix.casefold()=='.webp':
                    from tempfile import TemporaryDirectory
                    from race_art import prepare_photo
                    scratch=Path(stack.enter_context(TemporaryDirectory(prefix='.report-art-',dir=folder)))
                    prepare_photo(art,scratch/'car.png')
                    art=(scratch/'car.png',(0,0,1,1))
                for name,canvas in pages(model,art):
                    pending=folder/(name+'.'+str(threading.get_ident())+'.pending')
                    try:canvas.save(pending);pending.replace(folder/name)
                    finally:pending.unlink(missing_ok=True)
                    files[name]=signature(folder/name)
        for name in ('race_log.json','race_log.txt'):files[name]=signature(folder/name)
        receipt=dict(version=2,status='complete',generator='RaceCom original / light' if config['mode']=='racecom' else ('Stintrix compatibility / Windows GDI+' if __import__('sys').platform=='win32' else 'Stintrix native / Pillow'),fingerprint=fingerprint,
            files=files,lap_count=len(model['laps']),event_count=len(model['events']),original_files_retained=True,
            car_image='matched artwork' if art else 'unavailable')
        atomic_json(folder/'race_images.json',receipt)
        (folder/'race_images_error.txt').unlink(missing_ok=True)
        return receipt
    except Exception as error:
        write_text(folder/'race_images_error.txt',str(error));raise
