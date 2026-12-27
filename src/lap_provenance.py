"""Resolve a session best without changing historical reports or raw samples."""
import hashlib
import json
from pathlib import Path
import threading

from telemetry_file import Path as DataPath
from lap_cache_versions import REVISION
from lap_exports import fastest_outputs,remember_fastest,signature
from lap_selection import verified,winner,official_laps,official_match

_LOCK=threading.RLock()
SUMMARY='fastest_lap_summary.json'
UNPROVEN='无法核验有效最快圈，原始记录已保留'


def _object(path):
    try:
        value=json.loads(path.read_text(encoding='utf-8'))
        return value if isinstance(value,dict) else {}
    except (OSError,ValueError):return {}


def _matches(summary):
    """A historical summary may list a faster flagged or unverified lap."""
    if not summary or summary.get('error'):return False
    lap=summary.get('lap')
    candidates=summary.get('candidates')
    if summary.get('status')=='saved':
        if not verified(lap):return False
        if not candidates or not all(isinstance(c,dict) and 'number' in c for c in candidates):return True
        expected=winner(candidates)
        return expected and (expected['number'],expected['time_s'])==(lap['number'],lap['time_s'])
    return (summary.get('status')=='no_complete_lap' and not lap and isinstance(candidates,list)
            and bool(candidates) and not any(verified(c) for c in candidates))


def _current(folder,summary):
    """Cheap read path. Do not read raw telemetry during a normal list refresh."""
    if not _matches(summary):return False
    name=summary.get('file')
    if name and (not isinstance(name,str) or Path(name).name!=name or not (folder/name).is_file()):return False
    receipt=_object(folder/'_fastest_source.json')
    bound_events=False
    if receipt:
        try:
            packed_transition=False
            for path,expected in receipt['signature']['source']:
                source=Path(path)
                if source.parent!=folder:continue  # imported archives have new file identities
                if source.name not in ('inputs.csv','inputs.csv.stc','race_events.csv'):continue
                if source.name=='race_events.csv':bound_events=True
                try:
                    stat=source.stat()
                    actual=[stat.st_size,stat.st_mtime_ns,stat.st_ino]
                except FileNotFoundError:actual=None
                if actual==expected:continue
                # Post-recording compression preserves the original byte count
                # and timestamp. Only a list view may trust that logical stamp.
                # Strict retention still verifies the physical source revision.
                if source.name=='inputs.csv' and actual is None and expected:
                    logical=(DataPath(folder)/source.name).stat()
                    if [logical.st_size,logical.st_mtime_ns]!=expected[:2]:return False
                    packed_transition=True
                elif not (source.name=='inputs.csv.stc' and packed_transition and expected is None):
                    return False
            if 'outputs' in receipt:
                stamp=receipt['outputs'][SUMMARY]
                stat=(folder/SUMMARY).stat()
                if [stat.st_size,stat.st_mtime_ns]!=stamp[:2]:return False
        except (KeyError,OSError,TypeError,ValueError):return False
    if not bound_events and (folder/'race_events.csv').is_file():
        start=summary.get('lap',{}).get('start_session_time_s')
        if type(start) in (int,float):
            index=official_laps(folder)
            verdict=official_match(index,sorted(index),start)
            if verdict and (verdict.get('valid') is not True or verdict.get('in_pits')
                            or verdict.get('partial',True) or verdict.get('missed_laps')):return False
    return True


def _checked(base,summary,source,strict):
    """Destructive operations require the decision and both exact output digests."""
    receipt=_object(base/'_fastest_source.json')
    if (not summary or receipt.get('signature')!=source or summary.get('error')
            or summary.get('status') not in ('saved','no_complete_lap')):return False
    if summary.get('status')=='saved' and not verified(summary.get('lap')):return False
    try:
        expected=receipt['outputs']
        stamps=fastest_outputs(base,summary,digest=strict)
        return stamps==expected if strict else all(v==expected[k][:2] for k,v in stamps.items())
    except (OSError,ValueError,TypeError,KeyError):return False


def _derive_lmu(folder,cache):
    from laps import extract_best,lap_record,write_json,write_lap_csv,safe_name,finished_metadata
    from lap_scan_index import builder,load,restore,ranges
    indexed=load(folder)
    if indexed:
        inventory=indexed['inventory']
        candidates=inventory['candidates']
        error=inventory.get('error')
        choice=winner(candidates)
        best=restore(folder,[choice['number']],indexed)[choice['number']] if choice else None
    else:
        index=builder(folder)
        best,candidates,error=extract_best(folder/'inputs.csv',_index=index)
        if best and index['monotonic']:
            group=next(g for g in index['groups'] if g['number']==best['number'] and g['start_s']==best['start_s'])
            ranges(best,*group['_range'],index)
    if error or not candidates:raise ValueError(UNPROVEN)
    summary=dict(status='no_complete_lap',candidates=candidates,revision=REVISION)
    if verified(best):
        meta=finished_metadata(folder)
        record=lap_record(folder,best,meta)
        name=f"Fastest_Lap_{best['number']}_{safe_name(meta.get('vehicle'))}_{safe_name(meta.get('track'))}.lap.json"
        write_json(cache/name,record)
        write_lap_csv(cache/'fastest_lap.csv',best,meta,folder/'inputs.csv')
        summary.update(status='saved',file=name,lap=record['lap'],session=record['session'],conditions=record['conditions'])
    write_json(cache/SUMMARY,summary)
    return summary


def _derive_evo(folder,cache):
    # Bypass an unverifiable historical index. The same EVO parser supplies
    # the original bytes and all curve samples without writing SelectedLaps.
    from evo_laps import scan,stamp,export
    key=stamp(folder)
    value=scan(folder)
    if not value.get('laps') or key!=stamp(folder):raise ValueError(UNPROVEN)
    value['signature']=key
    return export(folder,cache,verified_scan=value,keep_csv=True)


def _cache_dir(root,source):
    key=hashlib.sha256(json.dumps(source,sort_keys=True).encode()).hexdigest()[:32]
    path=root/'PersonalRecords'/'Cache'/key
    if path.resolve()!=path or not path.is_relative_to(root):raise ValueError('最快圈文件路径无效')
    return path


def _check_absence(summary):
    if summary.get('status')!='no_complete_lap' or summary.get('simulator_id')=='ac_evo':return
    candidates=summary.get('candidates')
    if (not candidates or summary.get('error') or
            any(c.get('eligible') and not (c.get('lap_invalidated') or c.get('in_pits'))
                or c.get('exclusion')=='ambiguous repeated lap number' for c in candidates)):
        raise ValueError(UNPROVEN)


def resolve(root,folder,meta,*,strict=False,summary=None):
    """Use bound products or rebuild in disposable private storage before a swap."""
    folder=Path(folder).absolute();root=Path(root).resolve()
    if not folder.is_relative_to(root) or folder.resolve()!=folder:raise ValueError('记录路径无效')
    evo=meta.get('simulator_id')=='ac_evo'
    summary=_object(folder/SUMMARY) if summary is None else summary
    if not strict and not evo and _current(folder,summary):return summary,folder
    if not (DataPath(folder)/'inputs.csv').is_file():raise ValueError(UNPROVEN)
    source=signature(folder)
    if strict and _checked(folder,summary,source,True):
        _check_absence(summary)
        return summary,folder
    cache=_cache_dir(root,source)
    with _LOCK:
        value=_object(cache/SUMMARY)
        if not _checked(cache,value,source,strict):
            cache.mkdir(parents=True,exist_ok=True)
            value=_derive_evo(folder,cache) if evo else _derive_lmu(folder,cache)
            remember_fastest(folder,value,source=source,output=cache)
            from cache_budget import enforce
            enforce(root,keep=[cache])
        else:
            from cache_budget import touch
            touch(cache)
        if strict:_check_absence(value)
        return value,cache


def retire_copy(folder,base):
    """Drop only verified, unreferenced derived copies after a committed slim."""
    from cache_budget import pinned
    from cache_management import LOCK,target
    from session_retention import retained
    from lap_exports import output_stamp
    root=folder.parent.parent
    base=Path(base)
    try:
        with _LOCK,LOCK:
            if (base.parent!=target(root,'records') or base.resolve()!=base or pinned(base)
                    or not base.is_dir() or base.is_junction() or base.is_symlink()):return 0
            files={p.name:p for p in base.iterdir()}
            if any(p.is_symlink() or p.is_junction() or not p.is_file() for p in files.values()):return 0
            receipt=_object(files['_fastest_source.json'])
            source=receipt['signature']
            if (_cache_dir(root,source)!=base or not source['source']
                    or Path(source['source'][0][0]).parent!=folder):return 0
            summary=_object(files[SUMMARY])
            slim=retained(folder)
            if not slim or slim.get('retired') or not _checked(base,summary,source,True):return 0
            saved=slim['metadata'][SUMMARY]
            if (summary.get('status'),summary.get('lap'))!=(saved.get('status'),saved.get('lap')):return 0
            if set(files)!={'_fastest_source.json',*receipt['outputs']}:return 0
            for name,stamp in receipt['outputs'].items():
                if name!=SUMMARY and (name not in slim['keep'] or output_stamp(folder/name)[2]!=stamp[2]):return 0
            size=sum(p.stat().st_size for p in files.values())
            for p in files.values():p.unlink()
            base.rmdir()
            return size
    except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError):
        # A busy cache or an unknown file must never fail a published session.
        return 0


def curve(root,folder):
    from laps import finished_metadata
    from curve_exports import save
    meta=finished_metadata(folder)
    summary,base=resolve(root,folder,meta)
    if not verified(summary.get('lap')):raise ValueError(UNPROVEN)
    return save(root,dict(folder=str(folder),file=str(base/summary['file']),session=meta,
                           lap=summary['lap'],time_s=summary['lap']['time_s']))
