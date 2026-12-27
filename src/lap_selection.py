"""LMU lap decisions shared by reports, the session list and retention."""
from bisect import bisect_left,bisect_right
from collections import Counter
import csv
import json
import math
from pathlib import Path


def verified(lap):
    if not isinstance(lap,dict):return False
    time=lap.get('time_s')
    return (lap.get('validity')=='verified' and lap.get('eligible',True) is True
            and not lap.get('lap_invalidated') and not lap.get('in_pits')
            and type(lap.get('number')) is int and type(time) in (float,int)
            and math.isfinite(time) and time>0)


def rank(lap):
    # Legacy curves remain available for inspection, but can never displace
    # a confirmed lap. Use the same recorded time for streaming and summaries.
    return not verified(lap),lap['time_s']


def winner(candidates,*,legacy=False):
    numbers=Counter(c['number'] for c in candidates)
    choices=(c for c in candidates if numbers[c['number']]==1 and c.get('eligible')
             and (verified(c) or (legacy and c.get('validity')=='unverified_legacy'
                                  and not c.get('lap_invalidated') and not c.get('in_pits'))))
    return min(choices,key=rank,default=None)


def official_laps(folder):
    """Use the same timer boundary as the LMU log, never its one-based label."""
    path=Path(folder)/'race_events.csv'
    if not path.is_file():return {}
    if path.is_symlink() or path.is_junction():raise ValueError('记录包含链接，不能瘦身')
    indexed={}
    with path.open(encoding='utf-8-sig',newline='') as stream:
        for row in csv.DictReader(stream):
            if row.get('event')!='official_lap':continue
            value=json.loads(row['payload_json'])
            if not isinstance(value,dict):raise ValueError('比赛事件记录损坏，请保留原文件')
            start=value.get('start')
            if type(start) in (int,float) and math.isfinite(start):
                indexed.setdefault(start,[]).append(value)
    return indexed


def official_match(index,starts,start):
    # The UI journal matches timer boundaries within 300 ms. Do not silently
    # promote a disputed lap when an epoch reset produces multiple matches.
    lo=bisect_right(starts,start-.3)
    hi=bisect_left(starts,start+.3)
    if hi==lo:return None
    values=index[starts[lo]]
    if hi!=lo+1 or len(values)!=1:return {'valid':None,'partial':True}
    return values[0]
