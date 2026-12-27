"""Metadata-only personal best index, separated by layout and vehicle class."""
import json,math
from telemetry_file import Path
from json_store import load
from lap_identity import text,vehicle_class,performance_variant,circuit_identity

class CacheRecord(dict):
    __slots__=('__weakref__',)
    def copy(self):
        result=CacheRecord(self)
        from cache_budget import hold
        hold(result,Path(self['file']).parent)
        return result


def summary_for(root,folder,metadata=None):
    from race_model import read_json
    from session_retention import retained
    slim=retained(folder)
    if slim:return slim['metadata']['fastest_lap_summary.json'],folder
    meta=load(folder/'session.json') if metadata is None else metadata
    if meta.get('simulator_id')=='ac_evo':
        from evo_laps import export,stamp
        path=folder/'fastest_lap_summary.json'
        try:
            value=json.loads(path.read_text(encoding='utf-8'))
            if value.get('signature')==stamp(folder):return value,folder
        except (OSError,ValueError,AttributeError):pass
        # Historical raw data stays untouched. Only derived EVO lap artifacts
        # are created; the streaming index is reused by images and reviews.
        return export(folder),folder
    from lap_provenance import resolve
    return resolve(root,folder,meta)


def entries(root):
    """All verified session bests, also used for chronological PB history."""
    root=Path(root).resolve();result=[]
    from race_mode import overlay,apply_annotation,mode
    modes=overlay(root)
    from session_groups import folders
    from simulators import identity,root_identity
    simulator=root_identity(root)
    retained={}
    for category,source_folder in folders(root,slim_records=retained):
        if category not in ('Logs','ImportedLogs','RecoveredLogs'):continue
        for path in (source_folder/'session.json',):
            try:
                canonical=source_folder
                from race_model import read_json
                slim=retained.get(str(canonical))
                meta=slim['metadata']['session.json'] if slim else read_json(path,{})
                if isinstance(meta,dict):meta=apply_annotation(meta,modes.get(str(canonical),{}))
                if not isinstance(meta,dict):continue
                if identity(meta)!=simulator:continue
                if meta.get('status') in ('recording','write_error'):continue
                if text(meta.get('source')).startswith('synthetic demo') or meta.get('demo') is True:continue
                if slim:summary,base=slim['metadata']['fastest_lap_summary.json'],canonical
                else:summary,base=summary_for(root,canonical,meta)
                if summary.get('status')!='saved':continue
                lap=summary['lap'];duration=float(lap['time_s']);length=float(lap['track_length_m'])
                from lap_selection import verified
                if not verified(lap):continue
                if not math.isfinite(duration) or duration<=0 or not math.isfinite(length) or length<=100:continue
                file=(base/summary['file']).resolve()
                if not file.is_relative_to(root) or not file.is_file():continue
                session={**summary.get('session',{}),**meta};track=str(session.get('track') or '').strip()
                if not track:continue
                layout=str(session.get('track_layout') or '').strip()
                group=vehicle_class(session)
                # Include the recorded length even when names are identical.
                # EVO road cars do not share a performance class; keep model PBs separate.
                key=(*circuit_identity(session),round(length),text(group))
                if session.get('simulator_id')=='ac_evo':key+=('ac_evo',text(session.get('vehicle')))
                elif performance_variant(session):key+=('variant',performance_variant(session),text(session.get('vehicle')))
                entry=dict(race_mode=mode(session),session=session,lap=lap,conditions=summary.get('conditions',{}),
                    track=track,layout=layout,vehicle_class=group,file=str(file),folder=str(path.parent),
                    time_s=duration,length_m=length)
                entry['identity']=key
                if base!=path.parent:
                    from cache_budget import hold
                    entry=CacheRecord(entry);hold(entry,base)
                result.append(entry)
            except (OSError,ValueError,KeyError,TypeError):continue
    return result


def records(root,race_mode=''):
    return select_records(entries(root),race_mode)

def select_records(values,race_mode=''):
    from race_mode import mode
    winners={}
    for entry in values:
        if race_mode and mode(entry)!=race_mode:continue
        key=entry['identity']
        if key not in winners or entry['time_s']<winners[key]['time_s']:winners[key]=entry
    return sorted(winners.values(),key=lambda v:(text(v['track']),text(v['layout']),text(v['vehicle_class'])))


def detail(entry,curve=True):
    value=load(entry['file'],**({} if curve else dict(fields=('conditions',))))
    if not curve:return dict(conditions=value.get('conditions',{}))
    try:
        # Fixed-size drawing envelope retains pedal spikes; source stays full resolution.
        buckets={};length=value['lap']['track_length_m']
        for row in value['data']:
            index=min(599,int(row[0]/length*599))
            low,high=buckets.setdefault(index,([row[2],row[3]],[row[2],row[3]]))
            for i in range(2):low[i]=min(low[i],row[2+i]);high[i]=max(high[i],row[2+i])
        return dict(conditions=value.get('conditions',{}),
            vehicle_summary=(value.get('vehicle_telemetry') or {}).get('summary',{}),
            curve=[(index,low,high) for index,(low,high) in sorted(buckets.items())])
    finally:
        close=getattr(value.get('data'),'close',None)
        if close:close()
