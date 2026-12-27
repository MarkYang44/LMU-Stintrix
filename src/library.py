"""Plugin-local inventory and notes. Never edits original session metadata."""
import json
from telemetry_file import Path
from storage import atomic_json


def session_label(value):
    """LMU mSession: testday/practice 0-4, qualifying 5-8, warmup 9, race 10-13."""
    if isinstance(value,str):
        try:value=int(value.strip())
        except ValueError:return 'Unknown'
    if not isinstance(value,int) or isinstance(value,bool):return 'Unknown'
    if 0<=value<=4:return 'Practice'
    if 5<=value<=8:return 'Qualify'
    if value==9:return 'Warmup'
    if 10<=value<=13:return 'Race'
    return 'Unknown'


def session_note(root,folder,notes=None):
    if notes is None:
        try:notes=json.loads((root/'library_notes.json').read_text(encoding='utf-8'))
        except FileNotFoundError:notes={}
    if not isinstance(notes,dict):raise ValueError('标记文件无法读取，原文件已保留')
    rel=folder.relative_to(root)
    note=notes.get(str(rel),notes.get(rel.as_posix()))
    if note is None:
        try:note=json.loads((folder/'_archive_note.json').read_text(encoding='utf-8'))
        except FileNotFoundError:note={}
    if not isinstance(note,dict):raise ValueError('标记文件无法读取，原文件已保留')
    return note


def inventory(root):
    root=Path(root).resolve();out=[]
    from race_mode import overlay,apply_annotation,mode
    modes=overlay(root)
    from event_catalog import snapshot
    from session_groups import folders as discover
    slim_records={}
    from simulators import identity,root_identity
    simulator=root_identity(root)
    folders=list(discover(root,slim_records=slim_records))
    catalog=snapshot(root,_folders=folders,_retained=slim_records)
    try:notes=json.loads((root/'library_notes.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):notes={}
    for name,folder in folders:
        try:
            from race_model import read_json
            slim=slim_records.get(str(folder))
            meta=slim['metadata']['session.json'] if slim else read_json(folder/'session.json',{})
            if not isinstance(meta,dict) or identity(meta)!=simulator:continue
            meta=apply_annotation(meta,modes.get(str(folder),{}));summary={}
            path=folder/'fastest_lap_summary.json'
            stored=slim['metadata']['fastest_lap_summary.json'] if slim else read_json(path,{})
            summary=stored if isinstance(stored,dict) else {}
            base=folder
            facets=catalog.get(str(folder),{})
            if (not slim and meta.get('simulator_id')!='ac_evo'
                    and meta.get('status') not in ('recording','write_error') and (summary or path.is_file())):
                from lap_provenance import _current,resolve
                try:
                    if not _current(folder,summary):
                        summary,base=resolve(root,folder,meta,summary=summary)
                        if summary.get('status')!='saved':summary={}
                except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError,OverflowError):
                    summary={}
                if summary is not stored:
                    time=summary.get('lap',{}).get('time_s')
                    facets={**facets,'time_s':time,'has_valid_lap':time is not None}
            key=str(folder.relative_to(root))
            try:note=session_note(root,folder,notes)
            except (OSError,ValueError):note={}
            lap=summary.get('lap',{})
            out.append(dict(key=key,folder=str(folder),track=meta.get('track',''),vehicle=meta.get('vehicle',''),
                track_layout=meta.get('track_layout') or meta.get('track',''),
                track_length_m=lap.get('track_length_m') or meta.get('track_length'),
                date=meta.get('started_utc',''),driver=meta.get('driver',''),status=meta.get('status',''),source=name,race_mode=mode(meta),storage_mode=meta.get('storage_mode','full'),
                session_type=session_label(meta.get('session')),
                lap=lap.get('number'),time_s=lap.get('time_s'),fastest_file=summary.get('file'),
                stable_file=catalog.get(str(folder),{}).get('stable_file'),stability_s=catalog.get(str(folder),{}).get('stability_s'),
                _facets=facets,favorite=bool(note.get('favorite')),tags=note.get('tags',[]),note=str(note.get('text','')),traffic=bool(note.get('traffic',False)),
                size_mb=(folder/'inputs.csv').stat().st_size/1048576 if not slim and (folder/'inputs.csv').exists() else 0))
            if base!=folder and summary.get('file'):
                out[-1]['derived_fastest']=str(base/summary['file'])
        except (OSError,ValueError,TypeError):continue
    return sorted(out,key=lambda x:x['date'],reverse=True)


def save_note(root,key,text,traffic=False):
    root=Path(root).resolve();path=(root/key).resolve()
    if not path.is_relative_to(root):raise ValueError('记录不在插件目录')
    from preference_error import read_object
    text=str(text)
    if len(text)>2000:raise ValueError('备注最多 2000 字，请修改后保存')
    notes=read_object(root/'library_notes.json')
    relative=path.relative_to(root);target=next((candidate for candidate in (key,str(relative),relative.as_posix()) if candidate in notes),key)
    if not isinstance(notes.get(target,{}),dict):raise ValueError('标记文件无法读取，原文件已保留')
    notes[target]={**notes.get(target,{}),**dict(text=text,traffic=bool(traffic))};atomic_json(root/'library_notes.json',notes)
