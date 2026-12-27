"""Explicit session retention with verified outputs and atomic directory replacement."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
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
    key=folder.relative_to(root).as_posix()
    token=hashlib.sha256(key.encode('utf-8')).hexdigest()
    store=root/'SessionRetention'/token
    for path in (root/'SessionRetention',store):
        if path.is_symlink() or path.is_junction():
            raise ValueError('记录包含链接，不能瘦身')
    return folder,store


def retained(folder):
    try:
        folder,store=location(folder)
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
    return store/name if retained(folder) and name in SIDECARS else folder/name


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


def validate_record(path,summary):
    from json_store import load
    value=load(path)
    try:
        lap=value.get('lap',{})
        time=lap.get('time_s')
        if (value.get('format')!='inputscope.fastest-lap' or lap.get('validity')!='verified'
            or lap.get('lap_invalidated') or lap.get('in_pits')
            or not isinstance(time,(int,float)) or not math.isfinite(time) or time<=0
            or lap.get('number')!=summary.get('lap',{}).get('number')
            or time!=summary.get('lap',{}).get('time_s')
            or len(value.get('data',[]))<3):
            raise ValueError('最快圈文件无法核验，已保留原始记录')
    finally:
        close=getattr(value.get('data'),'close',None)
        if close:
            close()


def prepare(root,key):
    root=Path(root).resolve()
    recover(root)
    key=str(key).replace(chr(92),'/')
    from session_archive import _safe_path
    rel=_safe_path(key)
    if len(rel.parts)!=2 or rel.parts[0] not in COLLECTIONS:
        raise ValueError('记录路径无效')
    folder,store=location(root/Path(*rel.parts))
    previous=retained(folder)
    if previous:
        remaining=previous.get('retired')
        if remaining and (Path(remaining).name!=remaining or not remaining.startswith('retired-')):
            raise ValueError('瘦身事务路径无效')
        size=sum(s[0] for s in files_snapshot(store/remaining).values()) if remaining else 0
        return dict(key=key,folder=str(folder),already=not bool(remaining),cleanup=True,best=None,
                    bytes_before=size,bytes_after=0,saved_bytes=size)
    from race_model import read_json
    meta=read_json(folder/'session.json',None)
    from simulators import accepts
    if not isinstance(meta,dict) or not accepts(root,meta):
        raise ValueError('赛事不在当前游戏目录')
    if meta.get('status') not in ('complete','completed','finished','imported','recovered'):
        raise ValueError('请等记录完整保存后再操作')
    if (folder/'.storage_compression.pending').exists() or (folder/'report_pending.json').exists():
        raise ValueError('请等待当前记录任务完成')
    files_snapshot(folder)
    if any(not (folder/name).is_file() for name in IMAGES):
        from race_report import generate
        generate(folder)
    for name in IMAGES:
        for path in image_pages(folder,name):
            verified_png(path)
    # Derive a missing fastest lap before any deletion, using the current game rules.
    from personal_records import summary_for
    from telemetry_file import Path as DataPath
    summary,base=summary_for(DataPath(root),DataPath(folder),meta)
    lap=summary.get('lap',{})
    keep=[];best=None
    if summary.get('status')=='saved':
        if lap.get('validity')!='verified' or lap.get('lap_invalidated') or lap.get('in_pits'):
            # A saved but disputed candidate is excluded by the existing record policy.
            summary=dict(status='no_complete_lap')
        else:
            name=summary.get('file')
            if not isinstance(name,str) or Path(name).name!=name:
                raise ValueError('最快圈文件路径无效')
            path=Path(base)/name
            if path.is_symlink() or path.is_junction() or not path.resolve().is_relative_to(root):
                raise ValueError('最快圈文件路径无效')
            validate_record(path,summary)
            best=dict(source=str(path),name=name,stamp=[path.stat().st_size,path.stat().st_mtime_ns],csv=None)
            keep.append(name)
            if meta.get('simulator_id')=='ac_evo':
                from evo_comparison import selected
                from evo_laps import index
                exported,record=selected(folder,lap['number'],index(folder),meta)
                close=getattr(record.get('data'),'close',None)
                if close:close()
                best['csv']=exported['csv']
            elif Path(base).resolve()==folder and (folder/'fastest_lap.csv').is_file():
                best['csv']=str(folder/'fastest_lap.csv')
            if best['csv']:keep.append('fastest_lap.csv')
    # Keep small list/record metadata outside the user's slim event directory.
    from event_catalog import build
    facets=build(DataPath(folder))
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
    # Planning must observe the final source state after optional derivation.
    before=files_snapshot(folder)
    size=sum(stamp[0] for stamp in before.values())
    after=sum((folder/name).stat().st_size for name in IMAGES)
    after+=sum((Path(best['source']) if name==best['name'] else Path(best['csv'])).stat().st_size for name in keep) if best else 0
    for name in IMAGES:
        after+=sum(p.stat().st_size for p in image_pages(folder,name)[1:])
    return dict(key=key,folder=str(folder),store=str(store),snapshot=before,best=best,
                payload=payload,bytes_before=size,bytes_after=after,saved_bytes=max(0,size-after))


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


@serialized
def apply(root,plan):
    root=Path(root).resolve()
    folder,store=location(root/plan['key'])
    if folder.parent.parent!=root:raise ValueError('记录路径无效')
    from runtime_activity import busy
    if busy():raise ValueError('请先停止 HUD，并等待当前记录任务完成')
    with _locks:
        previous=retained(folder)
        if previous:
            _cleanup(previous,store)
            return dict(folder=str(folder),saved_bytes=plan.get('saved_bytes',0),already=True)
        if plan.get('already'):
            raise ValueError('赛事已变化，请重新预览瘦身')
        if str(folder)!=plan['folder'] or files_snapshot(folder)!=plan['snapshot']:
            raise ValueError('赛事文件已变化，请重新预览瘦身')
        store.mkdir(parents=True,exist_ok=True)
        lock=store/'active.lock'
        try:
            lock.mkdir()
        except FileExistsError:
            raise ValueError('这场赛事正在瘦身，请等待任务完成')
        atomic_json(lock/'owner.json',dict(pid=os.getpid()))
        stage=store/('prepared-'+uuid.uuid4().hex)
        retired=store/('retired-'+uuid.uuid4().hex)
        moved=False;published=False
        try:
            stage.mkdir()
            for name in IMAGES:
                combine_images(folder,name,stage/name)
            for name in plan['payload']['keep']:
                if name in IMAGES:
                    continue
                best=plan['best']
                source=Path(best['source']) if name==best['name'] else Path(best['csv'])
                if source.is_symlink() or source.is_junction() or not source.resolve().is_relative_to(root):
                    raise ValueError('最快圈文件路径无效')
                if name==best['name'] and [source.stat().st_size,source.stat().st_mtime_ns]!=best['stamp']:
                    raise ValueError('最快圈文件已变化，请重新预览瘦身')
                shutil.copy2(source,stage/name)
                with source.open('rb') as original,(stage/name).open('rb') as copied:
                    if hashlib.file_digest(original,'sha256').digest()!=hashlib.file_digest(copied,'sha256').digest():
                        raise OSError('保留文件校验失败，原始记录已保留')
            if files_snapshot(folder)!=plan['snapshot']:
                raise OSError('赛事文件已变化，请重新预览瘦身')
            if plan['best']:
                validate_record(stage/plan['best']['name'],plan['payload']['metadata']['fastest_lap_summary.json'])
            value=dict(plan['payload'],retired=retired.name,prepared=stage.name)
            for name,payload in value['metadata'].items():
                atomic_json(store/name,payload)
            atomic_json(store/'retention.json',value)
            folder.rename(retired);moved=True
            stage.rename(folder);published=True
            _cleanup(value,store)
            after=sum(s[0] for s in files_snapshot(folder).values())
            return dict(folder=str(folder),saved_bytes=max(0,plan['bytes_before']-after),already=False)
        except BaseException:
            if moved and not published:
                retired.rename(folder)
            raise
        finally:
            if stage.exists():
                shutil.rmtree(stage)
            (lock/'owner.json').unlink(missing_ok=True)
            lock.rmdir()


def plans(root,keys):
    result=dict(plans=[],failed=[])
    for key in dict.fromkeys(keys):
        try:
            result['plans'].append(prepare(root,key))
        except (OSError,ValueError) as error:
            result['failed'].append((str(key),str(error)))
    return result


def apply_many(root,items):
    result=dict(items=[],failed=[])
    for plan in items:
        try:
            result['items'].append(apply(root,plan))
        except (OSError,ValueError) as error:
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
        validate_record(folder/name,summary);keep.append(name)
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


@serialized
def recover(root):
    """Restore a whole source directory after a process died during the swap."""
    root=Path(root).resolve()
    for path in (root/'SessionRetention').glob('*/retention.json'):
        try:
            if path.is_symlink() or path.stat().st_size>2*1024*1024:
                continue
            value=json.loads(path.read_text(encoding='utf-8'))
            key=value.get('key')
            from session_archive import _safe_path
            rel=_safe_path(key)
            if len(rel.parts)!=2 or rel.parts[0] not in COLLECTIONS:
                continue
            folder,store=location(root/str(rel))
            if store!=path.parent:
                continue
            lock=store/'active.lock'
            if not lock.is_dir():
                continue
            if lock.is_symlink() or lock.is_junction():
                continue
            owner=json.loads((lock/'owner.json').read_text(encoding='utf-8'))
            pid=owner.get('pid')
            if type(pid) is not int or pid<=0:
                continue
            from storage import process_alive
            alive=process_alive(pid) if os.name=='nt' else _unix_alive(pid)
            if alive:
                continue
            retired=value.get('retired');prepared=value.get('prepared')
            if any(not isinstance(name,str) or Path(name).name!=name or not name.startswith(prefix)
                   for name,prefix in ((retired,'retired-'),(prepared,'prepared-'))):
                continue
            if not folder.exists() and (store/retired/'session.json').is_file():
                files_snapshot(store/retired)
                (store/retired).rename(folder)
            if (store/prepared).is_dir():
                files_snapshot(store/prepared)
                shutil.rmtree(store/prepared)
            (lock/'owner.json').unlink()
            lock.rmdir()
        except (OSError,ValueError,TypeError):
            continue


def _unix_alive(pid):
    try:
        os.kill(pid,0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
