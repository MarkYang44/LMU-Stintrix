"""Streaming lap summaries and compact event-log reconciliation."""
import csv
import json
import math
from telemetry_file import Path
from library import session_label


def number(value):
    try:value=float(value)
    except (TypeError,ValueError):return None
    return value if math.isfinite(value) else None


def read_json(path, default):
    try:return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        from session_retention import metadata
        return metadata(Path(path).parent,Path(path).name,default)
    except (OSError,ValueError):return default


def lap_summaries(path):
    """O(laps) memory; keep neither input samples nor per-sample intervals."""
    result=[];current=None;seen_boundary=False;previous_et=None
    from lap_scan_index import raw_rows
    rows=raw_rows(path,columns=('session_time_s','lap','lap_start_s','lap_invalidated','in_pits'))
    try:
        for raw_et,raw_lap,raw_start,raw_invalid,raw_pits in rows:
            et=number(raw_et);lap=number(raw_lap)
            if et is None or lap is None:raise ValueError('记录包含无效时间或圈号')
            start=number(raw_start)
            timer=start is not None and 0<=start<=et+.1
            key=('timer',start) if timer else ('counter',int(lap))
            if current is None or key!=current['_key']:
                if current:
                    end=start if timer and current['_key'][0]=='timer' else et
                    duration=end-current['start']
                    current.update(time=duration if duration>0 else None,partial=current['partial'] or duration<=0,
                                   complete=duration>0)
                    if int(lap)>current['telemetry_lap']+1:
                        current.update(time=None,complete=False,partial=True,missing_lap_boundary=True)
                    result.append(current);seen_boundary=True
                current=dict(_key=key,num=int(lap),telemetry_lap=int(lap),start=start if timer else et,
                    time=None,valid=None,s1=None,s2=None,s3=None,partial=not seen_boundary and (not timer or et-start>.3),
                    complete=False,in_pits=False,timing_source='lap_start' if timer else 'counter_estimate',
                    samples=0,max_gap_s=0,observed_start=et,validity_known=True,invalidated=False)
                previous_et=None
            current['samples']+=1
            if previous_et is not None:current['max_gap_s']=max(current['max_gap_s'],et-previous_et)
            previous_et=et
            invalid=number(raw_invalid)
            current['validity_known'] &= invalid is not None
            current['invalidated'] |= (invalid or 0)>0
            current['in_pits'] |= (number(raw_pits) or 0)>0
    finally:rows.close()
    if current:result.append(current)
    for lap in result:
        lap.pop('_key')
        lap['valid']=not lap.pop('invalidated') if lap.pop('validity_known') else None
    return result


def build_model(folder):
    folder=Path(folder);meta=read_json(folder/'session.json',{})
    if meta.get('status')=='recording':raise ValueError('请等该场记录结束后再生成图片')
    if meta.get('simulator_id')=='ac_evo':
        from evo_laps import model
        return model(folder)
    laps=lap_summaries(folder/'inputs.csv');events=[]
    path=folder/'race_events.csv'
    if path.exists():
        with path.open(encoding='utf-8-sig',newline='') as stream:
            for row in csv.DictReader(stream):
                et=number(row.get('session_time_s'))
                try:payload=json.loads(row['payload_json'])
                except (ValueError,KeyError):raise ValueError('比赛事件记录损坏，请保留原文件') from None
                if et is None or not isinstance(payload,dict):raise ValueError('比赛事件时间或内容无效')
                events.append(dict(time=et,event=row['event'],data=payload))
    official=[e for e in events if e['event']=='official_lap']
    for event in official:
        value=event['data'];start=number(value.get('start'))
        matches=[lap for lap in laps if start is not None and lap['start'] is not None and abs(lap['start']-start)<.3]
        target=matches[0] if len(matches)==1 else None
        if target is None:
            target=dict(num=value['num'],telemetry_lap=value.get('telemetry_lap'),start=start,time=None,
                valid=None,s1=None,s2=None,s3=None,partial=True,complete=True,in_pits=False,
                timing_source='official',samples=0,max_gap_s=None)
            laps.append(target)
        # Official lap count is one-based even when telemetry counters start at 0.
        target.update({key:value.get(key) for key in ('num','time','valid','s1','s2','s3','in_pits')})
        target.update(complete=True,partial=bool(value.get('partial',True)),timing_source='official')
        target['missed_laps']=value.get('missed_laps',0)
    laps.sort(key=lambda lap:lap['start'] if lap['start'] is not None else float('inf'))
    from lap_validity import finish_lmu
    for lap in laps:finish_lmu(lap)
    for event in events:
        if event['event'] in ('official_lap','reconstructed_lap'):finish_lmu(event['data'])
    # Give an unfinished telemetry group its expected next official lap number.
    # The original telemetry counter remains separately available for matching.
    anchors=[e for e in official if isinstance(e['data'].get('telemetry_lap'),int)]
    if anchors:
        offset=anchors[0]['data']['num']-anchors[0]['data']['telemetry_lap']
        for lap in laps:
            if lap['timing_source']!='official':lap['num']=lap['telemetry_lap']+offset
    candidates=[lap for lap in laps if lap['complete'] and not lap['partial'] and not lap['in_pits'] and lap['valid'] is True
                and (lap['timing_source']=='official' or lap['max_gap_s']<=2.5)
                and number(lap['time']) is not None and lap['time']>0]
    fastest=min(candidates,key=lambda lap:lap['time']) if candidates else None
    for lap in laps:
        lap['best']=lap is fastest
        lap['delta']=lap['time']-fastest['time'] if fastest and lap['time'] else None
    sectors=[min((lap[key] for lap in candidates if number(lap[key]) is not None and lap[key]>0),default=None)
             for key in ('s1','s2','s3')]
    summary=read_json(folder/'race_summary.json',{})
    if summary.get('recovered'):
        summary['impact_count']=sum(e['event']=='impact' for e in events)
        summary['offtrack_estimate_count']=sum(e['event']=='offtrack_estimate' for e in events)
        first=next((e['data'] for e in events if e['event']=='recording_start' and 'class_place' in e['data']),None)
        positions=[e['data'] for e in events if e['event'] in ('class_position','recording_end') and (
            'to' in e['data'] or 'class_place' in e['data'])]
        if first:
            summary.update(start_class_place=first.get('class_place'),start_class_size=first.get('class_size'),vehicle_class=first.get('vehicle_class',''))
            if first.get('position_display_version')==1:summary['position_display_version']=1
        latest=positions[-1] if positions else first
        if latest:
            summary.update(finish_class_place=latest.get('to',latest.get('class_place')),class_size=latest.get('class_size'),
                vehicle_class=latest.get('vehicle_class',''),class_position_available=bool(latest.get('to',latest.get('class_place'))))
    # Older CSVs can recover lap boundaries and pit/invalidated markers only.
    # Missing scoring, collisions or sectors are never invented.
    if not events:
        for lap in laps:
            if lap['complete']:
                events.append(dict(time=lap['start']+(lap['time'] or 0),event='reconstructed_lap',data=lap.copy()))
    events=[e for e in events if e['event']!='lap_boundary' or not any(
        number(o['data'].get('start')) is not None and number(e['data'].get('start')) is not None
        and abs(o['data']['start']-e['data']['start'])<.3 for o in official)]
    events.sort(key=lambda e:e['time'])
    origin=min([e['time'] for e in events]+[lap['observed_start'] for lap in laps if 'observed_start' in lap],default=0)
    return dict(format='stintrix.race-report',version=1,session=meta,session_type=session_label(meta.get('session')),
        summary=summary,laps=laps,events=events,origin=origin,fastest=fastest,sector_bests=sectors,
        scoring_available=bool(summary.get('available')),lap_number_source='official' if official else 'telemetry',
        note='分段 / 名次来自游戏；缺失字段显示未知。出界仅为边界估算，非官方警告；碰撞按接触事件合并。')


def lap_time(value):
    value=number(value)
    if value is None or value<=0:return '—'
    millis=round(value*1000);minutes,remainder=divmod(millis,60000)
    return f'{minutes}:{remainder/1000:06.3f}'


def lap_status(lap):
    from lap_validity import game_valid
    flags=[]
    validity=game_valid(lap)
    if validity is False:flags.append('无效')
    elif validity is None:flags.append('待确认')
    elif lap.get('validity_disputed'):flags.append('有效（信号有分歧）')
    elif validity is True and lap['valid'] is False:flags.append('有效（历史标志待确认）')
    elif lap['partial'] or not lap['complete'] or lap['in_pits']:flags.append('有效')
    if lap['partial'] or not lap['complete']:flags.append('部分记录' if lap['complete'] else '未完成')
    if lap['in_pits']:flags.append('PIT')
    if lap.get('missed_laps'):flags.append('缺圈')
    if lap['best']:flags.append('最快圈')
    return ' / '.join(flags) or '有效'


def describe(event):
    name=event['event'];p=event['data']
    if name in ('official_lap','reconstructed_lap'):
        from lap_validity import game_valid
        validity=game_valid(p)
        flags=(' · 无效' if validity is False else ' · 待确认' if validity is None else '')+(' · 部分记录' if p.get('partial') else '')
        return f"完成第 {p.get('num','?')} 圈 · {lap_time(p.get('time'))}"+flags+(' · 期间缺圈 '+str(p['missed_laps']) if p.get('missed_laps') else '')
    if name=='position':return f"名次变化 · P{p.get('from','?')} → P{p.get('to','?')}"
    if name=='class_position':
        from lap_identity import canonical_class
        place=lambda n:'P'+str(n) if n else '未知'
        size='/'+str(p['class_size']) if p.get('class_size') else ''
        return f"{canonical_class(p.get('vehicle_class')) or '组别'} 组内名次 · {place(p.get('from'))} → {place(p.get('to'))}{size}"
    if name=='impact':return '发生碰撞 · 合并连续接触'
    if name=='offtrack_estimate':return '检测到持续越过估算边界 · 非官方警告'
    if name=='penalties':return f"待执行处罚数量变化 · {p.get('from','?')} → {p.get('to','?')}"
    if name=='pit_stop':return f"游戏进站计数变化 · {p.get('from','?')} → {p.get('to','?')}"
    if name=='pit_entry':return '进入维修区'
    if name=='pit_exit':return '驶离维修区'
    if name=='lap_invalidated':return '当前圈被游戏标记为无效'
    if name=='recording_start':return '开始记录'
    if name=='recording_end':
        result={2:'未完赛（DNF）',3:'取消资格（DQ）'}.get(p.get('finish_flag'))
        return '结束记录 · '+(result or str(p.get('reason','')))
    if name=='phase':
        phases={0:'赛前',1:'侦察圈',2:'发车格',3:'暖胎圈',4:'倒计时',5:'绿旗',6:'全场黄旗',7:'暂停比赛',8:'比赛结束',9:'暂停'}
        return '赛事阶段 · '+phases.get(p.get('to'),str(p.get('to')))
    if name=='lap_boundary':return '圈计时边界 · '+lap_time(p.get('time'))
    return str(name)


def elapsed(value):
    seconds=max(0,int(value));hours,remainder=divmod(seconds,3600);minutes,seconds=divmod(remainder,60)
    return f'{hours:02}:{minutes:02}:{seconds:02}'
