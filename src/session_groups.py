"""Hide source fragments only while a complete, provenance-linked merge exists."""
from contextlib import contextmanager
from contextvars import ContextVar
from telemetry_file import Path
from race_model import read_json


_scan=ContextVar('session_discovery',default=None)


@contextmanager
def shared_discovery():
    """One read job only. Never reuse a scan across changes or in another worker."""
    token=_scan.set({})
    try:yield
    finally:_scan.reset(token)


def folders(root,*,slim_records=None):
    root=Path(root).resolve()
    cache=_scan.get()
    if cache is None:
        yield from _discover(root,slim_records)
        return
    if root not in cache:
        records={}
        cache[root]=(tuple(_discover(root,records)),records)
    found,records=cache[root]
    if slim_records is not None:slim_records.update(records)
    yield from found


def _discover(root,slim_records):
    from session_retention import recover,discovered_record
    recover(root)
    hidden=superseded(root)
    for category in ('Logs','ImportedLogs','RecoveredLogs','DemoLogs'):
        group=root/category
        if not group.is_dir() or group.is_symlink() or group.is_junction():continue
        for candidate in group.iterdir():
            if not candidate.is_dir() or candidate.is_symlink() or candidate.is_junction():continue
            folder=candidate.resolve()
            if folder in hidden or folder.parent!=group:continue
            if not (folder/'session.json').is_file():
                record=discovered_record(folder)
                if not record:continue
                if slim_records is not None:slim_records[str(folder)]=record
            yield category,folder


def superseded(root):
    root=Path(root).resolve();value=read_json(root/'SessionGroups/index.json',{});out=set()
    if not isinstance(value,dict):return out
    links=value.get('links',{})
    if not isinstance(links,dict) or len(links)>4096:return out
    for original,merged in links.items():
        source=(root/str(original)).resolve();target=(root/str(merged)).resolve()
        if not source.is_relative_to(root) or not target.is_relative_to(root) or source==target:continue
        if len(source.relative_to(root).parts)!=2 or len(target.relative_to(root).parts)!=2:continue
        m=read_json(target/'session.json',{})
        if not isinstance(m,dict) or m.get('status')!='complete':continue
        if str(source) in m.get('recovery_sources',[]) and (target/'inputs.csv').is_file():out.add(source)
    return out
