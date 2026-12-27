"""Explicit session retention with verified outputs and atomic directory replacement."""
from contextlib import contextmanager
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
import os
import re
import zipfile
from pathlib import Path
import shutil
import tempfile
import time
import threading
import uuid

from storage import atomic_json
from reporting import serialized

COLLECTIONS=('Logs','ImportedLogs','RecoveredLogs','DemoLogs')
IMAGES=('圈速单.png','比赛日志.png')
SIDECARS=('session.json','fastest_lap_summary.json','race_summary.json')
_locks=threading.RLock()


def location(folder):
    folder=Path(folder).absolute()
    if folder.parent.name not in COLLECTIONS:
        raise ValueError('记录路径无效')
    root=folder.parent.parent
    if folder.resolve()!=folder or root.resolve()!=root:
        raise ValueError('记录包含链接，不能瘦身')
    return folder,_store(folder)


def _store(folder):
    # Caller has already resolved and checked the session and its library.
    root=folder.parent.parent
    key=folder.relative_to(root).as_posix()
    token=hashlib.sha256(key.encode('utf-8')).hexdigest()
    store=root/'SessionRetention'/token
    for path in (root/'SessionRetention',store):
        if path.is_symlink() or path.is_junction():
            raise ValueError('记录包含链接，不能瘦身')
    return store


def discovered_record(folder):
    """Only for a canonical session from session_groups, never a mutation path."""
    try:return _retained(folder,_store(folder))
    except (OSError,ValueError):return None


def retained(folder):
    try:
        if (Path(folder)/'session.json').is_file():
            return None
        return _retained(*location(folder))
    except (OSError,ValueError,TypeError,AttributeError):
        return None


def _retained(folder,store):
    try:
        path=store/'retention.json'
        if path.is_symlink() or path.stat().st_size>2*1024*1024:
            return None
        value=json.loads(path.read_text(encoding='utf-8'))
        if value.get('format')!='stintrix.slim-session' or value.get('version')!=1:
            return None
        if value.get('key')!=folder.relative_to(folder.parent.parent).as_posix():
            return None
        if not folder.is_dir() or (folder/'session.json').exists():
            return None
        return value
    except (OSError,ValueError,TypeError,AttributeError):
        return None


def metadata(folder,name,default=None):
    if name not in SIDECARS:
        return default
    value=retained(folder)
    return value.get('metadata',{}).get(name,default) if value else default


def metadata_file(folder,name):
    folder,store=location(folder)
    return store/name if name in SIDECARS and _retained(folder,store) else folder/name


def files_snapshot(folder):
    folder=Path(folder).absolute()
    if folder.is_symlink() or folder.is_junction() or folder.resolve()!=folder:
        raise ValueError('记录包含链接，不能瘦身')
    result={}
    for path in sorted(Path(folder).rglob('*')):
        if path.is_symlink() or path.is_junction() or not path.resolve().is_relative_to(folder):
            raise ValueError('记录包含链接，不能瘦身')
        if path.is_file():
            s=path.stat()
            result[path.relative_to(folder).as_posix()]=[s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_ino]
    return result


def verified_png(path):
    from PIL import Image
    with Image.open(path,formats=('PNG',)) as image:
        image.verify()
    with Image.open(path,formats=('PNG',)) as image:
        return image.size


def image_pages(folder,name):
    from re import fullmatch
    base=Path(name).stem
    extra=sorted(p for p in folder.glob(base+'_*.png') if fullmatch(base+r'_[0-9]{3}\.png',p.name))
    return [folder/name,*extra]


class _Plan(dict):
    """Keep derived cache entries and unsaved preview images alive through confirmation."""
    __slots__=('scratch','cache','unpin','__weakref__')


def validate_record(path,summary,*,imported=False):
    from json_store import load
    from laps import DATA_COLUMNS
    from lap_selection import verified
    message='最快圈文件无法核验，已保留原始记录'
    if path.stat().st_size<=4*1024*1024:
        value=json.loads(path.read_bytes())
    else:
        value=load(path,fields={'format','lap','data','data_columns','simulator_id','session'})
    if not isinstance(value,dict):raise ValueError(message)
    data=value.get('data')
    try:
        lap=value.get('lap',{})
        if (value.get('format')!='inputscope.fastest-lap' or not verified(lap)
                or value.get('data_columns')!=DATA_COLUMNS or not data
                or any(lap.get(k)!=summary.get('lap',{}).get(k) for k in
                       ('number','time_s','track_length_m','start_session_time_s','end_session_time_s','sample_count'))
                or any(value.get('session',{}).get(k)!=val for k,val in summary.get('session',{}).items()
                       if k in ('track','vehicle','started_utc','driver'))):
            raise ValueError(message)
        count=lap.get('sample_count')
        evo=value.get('simulator_id')=='ac_evo'
        # Early LMU exporters counted the interpolated endpoints in sample_count.
        # Accept that convention only for previously slimmed imports, never when
        # deciding whether to remove the original full session.
        legacy=(imported and not evo and lap.get('boundary_interpolation') is True
                and 'lap_invalidated' not in lap and 'in_pits' not in lap
                and len(data)==count and len(data)>=3)
        if type(count) is not int or count<2 or (not legacy and
                (len(data)!=count if evo else len(data) not in (count+1,count+2))):
            raise ValueError(message)
        if not evo and (data[0][0]!=0 or data[0][1]!=0 or data[-1][0]!=lap['track_length_m']
                        or data[-1][1]!=lap['time_s']):
            raise ValueError(message)
        previous=-1
        for row in data:
            if len(row)!=len(DATA_COLUMNS) or not all(map(math.isfinite,row)):raise ValueError(message)
            if not evo and row[1]<previous:raise ValueError(message)
            previous=row[1]
        if legacy and (path.parent/'fastest_lap.csv').is_file():
            validate_csv(path.parent/'fastest_lap.csv',summary,legacy_curve=data)
    finally:
        close=getattr(data,'close',None)
        if close:close()


def validate_csv(path,summary,*,legacy_curve=None):
    lap=summary['lap']
    evo=summary.get('simulator_id')=='ac_evo'
    fields=('lap','lap_distance_m','throttle','brake','filtered_throttle','filtered_brake',
            'speed_kmh','evo_lap_time_ms' if evo else 'session_time_s')
    count=0
    expected=lap['sample_count']
    message='最快圈 CSV 不完整，原始记录已保留'
    with path.open(encoding='utf-8-sig',newline='') as stream:
        rows=csv.reader(stream,strict=True)
        header=next(rows,[])
        if not set(fields).issubset(header):raise ValueError(message)
        cols=[header.index(k) for k in fields]
        for row in rows:
            if len(row)!=len(header):raise ValueError(message)
            values=[float(row[i]) for i in cols]
            if not all(map(math.isfinite,values)) or values[0]!=lap['number']:raise ValueError(message)
            if not evo and not lap['start_session_time_s']<=values[-1]<lap['end_session_time_s']:
                raise ValueError(message)
            if legacy_curve is not None:
                if count==0:
                    offset=int(values[-1]>lap['start_session_time_s'])
                    expected=len(legacy_curve)-1-offset
                if count>=expected or legacy_curve[count+offset][1]!=round(values[-1]-lap['start_session_time_s'],6):
                    raise ValueError(message)
            count+=1
    if count!=expected:raise ValueError(message)


def prepare(root,key):
    root=Path(root).resolve()
    recover(root)
    return _prepare(root,key)


def _compression_pending(folder):
    """Never remove a lock at preview. A dead writer is safe only with committed sources."""
    path=folder/'.storage_compression.pending'
    if not path.exists():return False
    if path.is_symlink() or path.is_junction() or path.stat().st_size>1024:return True
    from storage import process_alive
    from telemetry_file import Path as DataPath
    try:
        pid=json.loads(path.read_text(encoding='utf-8'))['pid']
        if type(pid) is not int or not 0<pid<=0x7fffffff:return True
        if time.time()-path.stat().st_mtime<86400:return True
        if process_alive(pid) if os.name=='nt' else _unix_alive(pid):return True
        for name,checkpoint in (('inputs.csv','recording_checkpoint.json'),('vehicle.csv','vehicle_checkpoint.json')):
            original=DataPath(folder)/name
            if name=='vehicle.csv' and not original.is_file() and not (folder/checkpoint).is_file():continue
            if original.stat().st_size!=json.loads((folder/checkpoint).read_text(encoding='utf-8'))['committed_bytes']:
                return True
    except (OSError,ValueError,KeyError,TypeError):return True
    return False


def _prepare(root,key):
    key=str(key).replace(chr(92),'/')
    from session_archive import _safe_path
    rel=_safe_path(key)
    if len(rel.parts)!=2 or rel.parts[0] not in COLLECTIONS:
        raise ValueError('记录路径无效')
    folder,store=location(root/Path(*rel.parts))
    if (store/'active.lock').exists():
        raise ValueError('这场赛事正在瘦身，请等待任务完成')
    previous=_retained(folder,store)
    if previous:
        remaining=previous.get('retired')
        if remaining and (Path(remaining).name!=remaining or not remaining.startswith('retired-')):
            raise ValueError('瘦身事务路径无效')
        snapshot=files_snapshot(store/remaining) if remaining else {}
        size=sum(s[0] for s in snapshot.values())
        return dict(key=key,folder=str(folder),already=not bool(remaining),cleanup=True,best=None,
                    retired=remaining,snapshot=snapshot,bytes_before=size,bytes_after=0,saved_bytes=size)
    from race_model import read_json
    meta=read_json(folder/'session.json',None)
    from simulators import accepts
    if not isinstance(meta,dict) or not accepts(root,meta):
        raise ValueError('赛事不在当前游戏目录')
    if meta.get('status')=='recording':
        raise ValueError('录制中或未完成保存')
    if meta.get('status')=='write_error':
        raise ValueError('写入出错，原始记录已保留')
    if meta.get('status') not in ('complete','completed','finished','imported','recovered'):
        raise ValueError('请等记录完整保存后再操作')
    if _compression_pending(folder) or (folder/'report_pending.json').exists():
        raise ValueError('请等待当前记录任务完成')
    original=files_snapshot(folder)
    from lap_provenance import resolve
    from telemetry_file import Path as DataPath
    summary,base=resolve(root,folder,meta,strict=True)
    plan=_Plan()
    keep=[];best=None
    if base!=folder:
        from cache_budget import hold
        plan.cache=base
        plan.unpin=hold(plan,base)
    if summary['status']=='saved':
        name=summary['file']
        path=base/name
        csv_path=base/'fastest_lap.csv'
        if (base.resolve()!=base or not base.is_relative_to(root) or Path(name).name!=name
                or any(p.is_symlink() or p.is_junction() for p in (path,csv_path))):
            raise ValueError('最快圈文件路径无效')
        validate_record(path,summary)
        validate_csv(csv_path,summary)
        from lap_exports import output_stamp
        best=dict(source=str(path),name=name,stamp=output_stamp(path),csv=str(csv_path),csv_stamp=output_stamp(csv_path))
        keep.extend((name,'fastest_lap.csv'))
    images={name:folder for name in IMAGES}
    missing=[name for name in IMAGES if not (folder/name).is_file()]
    if missing:
        from race_report import generate
        plan.scratch=tempfile.TemporaryDirectory(prefix='.slim-preview-',dir=root)
        preview=Path(plan.scratch.name)
        # Native sheets can represent zero timed laps. Preserve any existing
        # report and its continuation pages verbatim, including RaceCom art.
        generate(folder,renderer='native',output=preview)
        images.update({name:preview for name in missing})
    for name in IMAGES:
        for path in image_pages(images[name],name):
            verified_png(path)
    # Keep small list/record metadata outside the user's slim event directory.
    from event_catalog import build
    facets=build(DataPath(folder),best_summary=summary)
    facets.update(has_timing=True,has_journal=True)
    small_summary={k:v for k,v in summary.items() if k not in ('candidates','signature','error')}
    if not best:
        small_summary=dict(status='no_complete_lap')
    payload=dict(format='stintrix.slim-session',version=1,key=key,
        created_utc=datetime.now(timezone.utc).isoformat(),
        metadata={'session.json':{**meta,'storage_mode':'slim'},
                  'fastest_lap_summary.json':small_summary,
                  'race_summary.json':read_json(folder/'race_summary.json',{})},
        facets=facets,keep=[*IMAGES,*keep])
    if len(json.dumps(payload,ensure_ascii=False).encode('utf-8'))>2*1024*1024-2048:
        raise ValueError('赛事索引过大，原始记录已保留')
    before=files_snapshot(folder)
    if before!=original:raise ValueError('赛事文件已变化，请重新预览瘦身')
    size=sum(stamp[0] for stamp in before.values())
    after=sum(path.stat().st_size for name in IMAGES for path in image_pages(images[name],name))
    if best:after+=best['stamp'][0]+best['csv_stamp'][0]
    plan.update(key=key,folder=str(folder),store=str(store),snapshot=before,best=best,images={k:str(v) for k,v in images.items()},
                payload=payload,bytes_before=size,bytes_after=after,saved_bytes=max(0,size-after))
    return plan


def combine_images(folder,name,target):
    from PIL import Image
    pages=image_pages(folder,name)
    if len(pages)==1:
        shutil.copy2(pages[0],target)
        return
    sizes=[verified_png(path) for path in pages]
    width=max(w for w,h in sizes);height=sum(h for w,h in sizes)
    if width*height>80_000_000:
        raise ValueError('报告图片过大，无法安全合并；原始记录已保留')
    with Image.new('RGB',(width,height),'white') as combined:
        y=0
        for path,(_,h) in zip(pages,sizes):
            with Image.open(path) as image:
                combined.paste(image.convert('RGB'),(0,y))
            y+=h
        combined.save(target,format='PNG')
    verified_png(target)


def _cleanup(value,store):
    old=value.get('retired')
    if not old:
        return
    folder=store/old
    if Path(old).name!=old or not old.startswith('retired-'):
        raise ValueError('瘦身事务路径无效')
    if folder.exists():
        files_snapshot(folder)
        shutil.rmtree(folder)
    value.pop('retired',None);value.pop('prepared',None)
    atomic_json(store/'retention.json',value)


@contextmanager
def _transaction(store,key):
    """Publish the owner and transaction paths together, before creating any stage."""
    store.mkdir(parents=True,exist_ok=True)
    token=uuid.uuid4().hex
    stage=store/('prepared-'+token)
    retired=store/('retired-'+token)
    lock=store/'active.lock'
    claim=store/('claim-'+token)
    claim.mkdir()
    try:
        atomic_json(claim/'owner.json',dict(pid=os.getpid(),key=key,prepared=stage.name,retired=retired.name))
        try:
            claim.rename(lock)
        except OSError as error:
            if lock.exists():raise ValueError('这场赛事正在瘦身，请等待任务完成') from error
            raise
        claim=lock
        yield stage,retired
    finally:
        for name in ('owner.json','owner.json.pending'):
            (claim/name).unlink(missing_ok=True)
        claim.rmdir()


def _checked_backup(root,folder,plan,destination):
    if destination is None:return None
    from session_archive import backup_session
    info=backup_session(root,folder,plan['key'],destination)
    if files_snapshot(folder)!=plan['snapshot']:
        raise ValueError('赛事文件已变化，请重新预览瘦身')
    return info['path']


@serialized
def apply(root,plan,*,backup_dir=None):
    root=Path(root).resolve()
    folder,store=location(root/plan['key'])
    if folder.parent.parent!=root:raise ValueError('记录路径无效')
    from runtime_activity import busy
    if busy():raise ValueError('请先停止 HUD，并等待当前记录任务完成')
    with _locks,_transaction(store,plan['key']) as (stage,retired):
        previous=_retained(folder,store)
        if previous:
            if not previous.get('retired'):
                return dict(folder=str(folder),saved_bytes=0,already=True)
            old=previous['retired']
            if not plan.get('cleanup') or old!=plan.get('retired') or Path(old).name!=old or not old.startswith('retired-'):
                raise ValueError('赛事已变化，请重新预览瘦身')
            if files_snapshot(store/old)!=plan['snapshot']:
                raise ValueError('赛事文件已变化，请重新预览瘦身')
            for name in IMAGES:verified_png(folder/name)
            saved=previous['metadata']['fastest_lap_summary.json']
            if saved.get('status')=='saved':
                validate_record(folder/saved['file'],saved)
            backup=_checked_backup(root,store/old,plan,backup_dir)
            _cleanup(previous,store)
            return dict(folder=str(folder),saved_bytes=plan.get('saved_bytes',0),already=True,backup=backup)
        if plan.get('cleanup') or plan.get('already'):
            raise ValueError('赛事已变化，请重新预览瘦身')
        if str(folder)!=plan['folder'] or files_snapshot(folder)!=plan['snapshot']:
            raise ValueError('赛事文件已变化，请重新预览瘦身')
        backup=_checked_backup(root,folder,plan,backup_dir)
        moved=False;published=False
        try:
            stage.mkdir()
            for name in IMAGES:
                images=Path(plan['images'][name])
                if images.resolve()!=images or not images.is_relative_to(root):raise ValueError('记录路径无效')
                combine_images(images,name,stage/name)
            for name in plan['payload']['keep']:
                if name in IMAGES:
                    continue
                best=plan['best']
                source=Path(best['source']) if name==best['name'] else Path(best['csv'])
                if source.is_symlink() or source.is_junction() or not source.resolve().is_relative_to(root):
                    raise ValueError('最快圈文件路径无效')
                stamp=best['stamp'] if name==best['name'] else best['csv_stamp']
                stat=source.stat()
                if [stat.st_size,stat.st_mtime_ns]!=stamp[:2]:
                    raise ValueError('最快圈文件已变化，请重新预览瘦身')
                shutil.copy2(source,stage/name)
                with (stage/name).open('rb') as copied:
                    if hashlib.file_digest(copied,'sha256').hexdigest()!=stamp[2]:
                        raise OSError('保留文件校验失败，原始记录已保留')
            if files_snapshot(folder)!=plan['snapshot']:
                raise OSError('赛事文件已变化，请重新预览瘦身')
            if plan['best']:
                # Hash equality above proves both files are byte-for-byte the
                # exact curve and CSV validated at preview time.
                if not (stage/'fastest_lap.csv').is_file():raise ValueError('最快圈 CSV 不完整，原始记录已保留')
            if busy() or _compression_pending(folder) or (folder/'report_pending.json').exists():
                raise ValueError('请等待当前记录任务完成')
            value=dict(plan['payload'],retired=retired.name,prepared=stage.name)
            for name,payload in value['metadata'].items():
                atomic_json(store/name,payload)
            atomic_json(store/'retention.json',value)
            folder.rename(retired);moved=True
            stage.rename(folder);published=True
            _cleanup(value,store)
            if getattr(plan,'cache',None):
                from lap_provenance import retire_copy
                plan.unpin()
                retire_copy(folder,plan.cache)
            after=sum(s[0] for s in files_snapshot(folder).values())
            return dict(folder=str(folder),saved_bytes=max(0,plan['bytes_before']-after),already=False,backup=backup)
        except BaseException:
            if moved and not published:
                retired.rename(folder)
            raise
        finally:
            if stage.exists():
                shutil.rmtree(stage)


_SESSION_ERRORS=(OSError,ValueError,TypeError,KeyError,IndexError,OverflowError,AttributeError,csv.Error,zipfile.BadZipFile,RuntimeError)


def plans(root,keys,*,progress=None):
    root=Path(root).resolve()
    recover(root)
    keys=list(dict.fromkeys(keys))
    result=dict(plans=[],failed=[])
    for i,key in enumerate(keys,1):
        if progress:progress(i,len(keys))
        try:
            result['plans'].append(_prepare(root,key))
        except _SESSION_ERRORS as error:
            result['failed'].append((str(key),str(error)))
    return result


def apply_many(root,items,*,backup_dir=None,progress=None):
    result=dict(items=[],failed=[])
    items=list(items)
    for i,plan in enumerate(items,1):
        if progress:progress(i,len(items))
        try:
            result['items'].append(apply(root,plan,backup_dir=backup_dir))
        except _SESSION_ERRORS as error:
            result['failed'].append((plan['key'],str(error)))
    return result


def curve(root,folder):
    value=retained(folder)
    summary=value['metadata']['fastest_lap_summary.json'] if value else {}
    if summary.get('status')!='saved':
        raise ValueError('这场赛事已瘦身，未保留有效最快圈')
    from curve_exports import save
    return save(root,dict(folder=str(folder),file=str(Path(folder)/summary['file']),
        session=value['metadata']['session.json'],lap=summary['lap'],time_s=summary['lap']['time_s']))


def report_guard(folder):
    if retained(folder):
        raise ValueError('这场赛事已瘦身；可查看圈速单、比赛日志和已保留的最快圈')

def compare(root,selections,template):
    """Read retained laps directly; full sessions still use their normal exporter."""
    from contextlib import ExitStack
    from lap_comparison import validate_pair
    from laps import export_selected_laps,write_compare
    from json_store import load
    from simulators import accepts
    from lap_identity import same_layout
    from paths import ASSETS
    root=Path(root).resolve()
    if len(selections)==2:
        identities=validate_pair(selections)
    else:
        identities=[(Path(folder).resolve(),number) for folder,number in selections]
        if not 2<=len(identities)<=6 or len(set(identities))!=len(identities):
            raise ValueError('请选择 2–6 个不同的有效圈')
    headers=[];records=[];exports=[]
    with ExitStack() as stack:
        for folder,number in identities:
            if not folder.is_relative_to(root):
                raise ValueError('只能对比当前游戏的赛事记录')
            slim=retained(folder)
            if slim:
                summary=slim['metadata']['fastest_lap_summary.json']
                if summary.get('status')!='saved' or summary['lap']['number']!=number:
                    raise ValueError('这场赛事已瘦身，只保留最快有效圈')
                record=load(folder/summary['file'])
                item=dict(number=number,json=str(folder/summary['file']),
                          csv=str(folder/'fastest_lap.csv') if (folder/'fastest_lap.csv').is_file() else None)
            else:
                from laps import finished_metadata
                meta=finished_metadata(folder)
                if meta.get('simulator_id')=='ac_evo':
                    from evo_comparison import selected
                    from evo_laps import index
                    item,record=selected(folder,number,index(folder),meta)
                else:
                    result=export_selected_laps(folder,[number],None)
                    item=result['exports'][0];record=load(item['json'])
            close=getattr(record.get('data'),'close',None)
            if close:stack.callback(close)
            if not accepts(root,record['session']):
                raise ValueError('只能对比当前游戏的赛事记录')
            headers.append(record)
            record['id']=hashlib.sha256(str(folder).encode()).hexdigest()[:16]+':'+str(number)
            records.append(record);exports.append(item)
        if any(not same_layout(records[0],record) for record in records[1:]):
            raise ValueError('请选择同一赛道、同一布局的有效圈')
        output=root/'LapComparisons';output.mkdir(exist_ok=True)
        if output.is_symlink() or output.is_junction():
            raise ValueError('对比输出目录包含链接')
        token=hashlib.sha256(repr(identities).encode()).hexdigest()[:20]
        page=output/('Retained_'+token+'.html')
        evo=records[0].get('simulator_id')=='ac_evo' or records[0]['session'].get('simulator_id')=='ac_evo'
        write_compare(page,ASSETS/'evo_compare.html' if evo else template,records,'retained_fastest_laps',
                      reference_id=records[0]['id'])
    return dict(folder=str(output),exports=exports,comparison=str(page))


def adopt(folder):
    """Normalize a validated imported slim pack, keeping metadata outside the event."""
    folder,store=location(folder)
    meta=json.loads((folder/'session.json').read_text(encoding='utf-8-sig'))
    if meta.get('storage_mode')!='slim':
        raise ValueError('赛事包瘦身标记无效')
    from race_model import read_json
    from event_catalog import build
    small={name:read_json(folder/name,{}) for name in SIDECARS}
    for name in IMAGES:verified_png(folder/name)
    summary=small['fastest_lap_summary.json']
    keep=list(IMAGES)
    if summary.get('status')=='saved':
        name=summary.get('file','')
        if not name or Path(name).name!=name:
            raise ValueError('最快圈文件路径无效')
        validate_record(folder/name,summary,imported=True);keep.append(name)
        if (folder/'fastest_lap.csv').is_file():keep.append('fastest_lap.csv')
    value=dict(format='stintrix.slim-session',version=1,key=folder.relative_to(folder.parent.parent).as_posix(),
               created_utc=datetime.now(timezone.utc).isoformat(),metadata=small,facets=build(folder),keep=keep)
    store.mkdir(parents=True,exist_ok=True)
    for name,payload in small.items():atomic_json(store/name,payload)
    receipt=read_json(folder/'_archive_receipt.json',{})
    if receipt:
        receipt['retained_key']=value['key']
        receipt['files']={name:[(store/name if name in SIDECARS else folder/name).stat().st_size,
                               (store/name if name in SIDECARS else folder/name).stat().st_mtime_ns]
                          for name in [*keep,*SIDECARS]}
        atomic_json(store/'_archive_receipt.json',receipt)
    atomic_json(store/'retention.json',value)
    for name in (*SIDECARS,'_archive_note.json','_archive_receipt.json'):
        (folder/name).unlink(missing_ok=True)


def _legacy_source(root,token):
    # Old locks only recorded a PID. Match the original by its exact key, never
    # by a "similar" directory name or by guessing which staged copy is newer.
    for collection in COLLECTIONS:
        parent=root/collection
        if not parent.is_dir() or parent.is_symlink() or parent.is_junction():continue
        for folder in parent.iterdir():
            key=folder.relative_to(root).as_posix()
            if hashlib.sha256(key.encode('utf-8')).hexdigest()==token and (folder/'session.json').is_file():
                return key
    return None


def _recover_lock(root,store):
    lock=store/'active.lock'
    if not lock.is_dir() or lock.is_symlink() or lock.is_junction():return
    source=lock/'owner.json'
    if source.is_symlink() or source.stat().st_size>4096:return
    raw=source.read_bytes()
    owner=json.loads(raw)
    pid=owner.get('pid')
    if type(pid) is not int or not 0<pid<=0x7fffffff:return
    from storage import process_alive
    if process_alive(pid) if os.name=='nt' else _unix_alive(pid):return
    journal=owner
    if 'key' not in owner:
        path=store/'retention.json'
        if path.is_file():
            if path.is_symlink() or path.stat().st_size>2*1024*1024:return
            journal=json.loads(path.read_text(encoding='utf-8'))
            if journal.get('format')!='stintrix.slim-session':return
        else:
            # Before v0.4.12 the interrupted stage might not have a journal.
            # Leave any unclaimed files intact. Only the stale lock can block retry.
            journal={'key':_legacy_source(root,store.name)}
    from session_archive import _safe_path
    rel=_safe_path(journal.get('key'))
    if len(rel.parts)!=2 or rel.parts[0] not in COLLECTIONS:return
    folder,expected=location(root/str(rel))
    if store!=expected:return
    retired=journal.get('retired');prepared=journal.get('prepared')
    if retired or prepared:
        if any(not isinstance(name,str) or not re.fullmatch(prefix+r'[0-9A-Za-z_-]+',name)
               for name,prefix in ((retired,'retired-'),(prepared,'prepared-'))):return
        if not folder.exists() and (store/retired/'session.json').is_file():
            files_snapshot(store/retired)
            (store/retired).rename(folder)
        if not folder.is_dir():return
        if (store/prepared).is_dir() and (folder/'session.json').is_file():
            files_snapshot(store/prepared)
            shutil.rmtree(store/prepared)
    elif not (folder/'session.json').is_file():return
    if source.read_bytes()==raw:
        source.unlink()
        lock.rmdir()


@serialized
def recover(root):
    """Only locked stores need a journal read. Never remove an unconfirmed original."""
    root=Path(root).resolve()
    parent=root/'SessionRetention'
    if not parent.is_dir() or parent.is_symlink() or parent.is_junction():return
    with os.scandir(parent) as entries:
        for entry in entries:
            try:
                if not re.fullmatch('[0-9a-f]{64}',entry.name) or not entry.is_dir(follow_symlinks=False):continue
                store=Path(entry.path)
                if store.is_junction():continue
                _recover_lock(root,store)
            except _SESSION_ERRORS:
                continue


def _unix_alive(pid):
    try:
        os.kill(pid,0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
