"""Small local, display-only table snapshots. Never a source of racing results."""
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import threading

_VERSION=1
_KINDS=('sessions','best')
_LIMIT=6*1024*1024
_LOCK=threading.RLock()
_JOBS={}
_ERRORS=(OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError,RecursionError)
_COMMON=('track','time_s','race_mode','favorite','tags','traffic','note')
_REVIEW=('date','status','storage_mode','session_type','vehicle','driver','track_layout','track_length_m','source','lap')
_BEST=('layout','length_m','vehicle_class','identity','conditions')
_SESSION=('simulator_id','track','track_layout','session','started_utc','driver','vehicle',
          'vehicle_class','race_mode','race_mode_manual','status','source')


def _file(root,kind):
    if kind not in _KINDS:raise ValueError('Invalid preview kind')
    base=root/'EventCatalog'
    path=base/('preview-'+kind+'.cache')
    if (base.is_junction() or base.is_symlink() or base.resolve()!=base or
            path.is_symlink() or path.is_junction()):raise ValueError('Invalid preview path')
    return path


def _scope(root,kind):
    from simulators import root_identity
    return [_VERSION,kind,root_identity(root),hashlib.sha256(os.fsencode(root)).hexdigest()]


def _key(root,folder):
    relative=Path(folder).relative_to(root)
    if (len(relative.parts)!=2 or relative.parts[0] not in ('Logs','ImportedLogs','RecoveredLogs','DemoLogs')
            or relative.name in ('.','..') or any(ch in relative.name for ch in ('\\','/',':','\0'))):
        raise ValueError('Invalid preview key')
    return relative.as_posix()


def _pick(value,keys):
    return {key:value[key] for key in keys if key in value}


def _row(root,kind,entry):
    row=_pick(entry,_COMMON+(_REVIEW if kind=='sessions' else _BEST))
    row['key']=_key(root,entry['folder'])
    # No curve path, input samples, recording settings, or report references.
    row['_facets']={k:v for k,v in entry.get('_facets',{}).items()
                    if not k.endswith(('_file','_path')) and isinstance(v,(str,int,float,bool,type(None)))}
    for field in ('front_tyres','rear_tyres','front_indices','rear_indices'):
        values=entry.get('_facets',{}).get(field)
        if isinstance(values,(list,tuple)):row['_facets'][field]=values
    if kind=='best':
        row['session']=_pick(entry['session'],_SESSION)
        row['lap']=_pick(entry['lap'],('number','timing_source','sample_count'))
        row['conditions']={k:v for k,v in entry.get('conditions',{}).items()
                           if isinstance(v,(str,int,float,bool,type(None)))}
    return row


def _restore(root,kind,row):
    key=row['key']
    if not isinstance(key,str) or _key(root,root/key)!=key:raise ValueError('Invalid preview key')
    duration=row.get('time_s')
    if duration is not None and (type(duration) not in (float,int) or not math.isfinite(duration) or duration<=0):
        raise ValueError('Invalid time')
    if not isinstance(row.get('track'),str) or row.get('race_mode') not in ('online','single','unknown'):
        raise ValueError('Invalid entry')
    if kind=='best':
        if (duration is None or type(row['lap']['number']) is not int or not row.get('identity')
                or not isinstance(row['identity'],list) or not isinstance(row.get('session'),dict)
                or not isinstance(row['length_m'],(int,float)) or not math.isfinite(row['length_m'])):
            raise ValueError('Invalid best')
        row['identity']=tuple(row['identity'])
        hash(row['identity'])
    elif not all(isinstance(row[k],str) for k in ('vehicle','date','status','session_type')):
        raise ValueError('Invalid session')
    row['folder']=str(root/key)
    return row


def load(root,kind):
    """Read a bounded, checksummed snapshot. Bad/moved/old caches are misses."""
    try:
        root=Path(root).resolve()
        path=_file(root,kind)
        if not path.is_file() or path.stat().st_size>_LIMIT:return []
        with path.open('rb') as stream:raw=stream.read(_LIMIT+1)
        if len(raw)>_LIMIT:return []
        digest,data=raw.split(b'\n',1)
        if digest!=hashlib.sha256(data).hexdigest().encode('ascii'):return []
        value=json.loads(data)
        if value['scope']!=_scope(root,kind):return []
        return [_restore(root,kind,row) for row in value['rows']]
    except _ERRORS:
        return []


def _save(root,kind,rows,job):
    data=json.dumps(dict(scope=_scope(root,kind),rows=[_row(root,kind,e) for e in rows]),
                    separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf8')
    raw=hashlib.sha256(data).hexdigest().encode('ascii')+b'\n'+data
    with _LOCK:
        if _JOBS.get((root,kind)) is not job:return
        path=_file(root,kind)
        if not rows or len(raw)>_LIMIT:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(parents=True,exist_ok=True)
        if path.is_file() and path.stat().st_size==len(raw) and path.read_bytes()==raw:return
        pending=None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.preview-',delete=False) as f:
                pending=Path(f.name)
                f.write(raw)
            pending.replace(path)
        finally:
            if pending is not None:pending.unlink(missing_ok=True)


def refresh(root,kind,reader):
    """Run on the existing worker. A slow old read cannot supersede a newer one."""
    root=Path(root).resolve()
    key=(root,kind)
    job=object()
    with _LOCK:_JOBS[key]=job
    try:
        rows=reader()
        try:_save(root,kind,rows,job)
        except _ERRORS:pass  # Cache failure must never hide an actual result.
        return rows
    finally:
        with _LOCK:
            if _JOBS.get(key) is job:_JOBS.pop(key,None)


def invalidate(root):
    """Forget deleted sessions immediately, including any in-flight writer."""
    root=Path(root).resolve()
    with _LOCK:
        for kind in _KINDS:
            _JOBS.pop((root,kind),None)
            try:_file(root,kind).unlink(missing_ok=True)
            except _ERRORS:pass
