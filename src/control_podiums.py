"""Championship, runner-up and third-place race browser with readable details."""
import tkinter as tk
from functools import partial
from control_record_browser import RecordPage
from control_record_details import DetailLoader
from control_widgets import px
from datetime import datetime,timezone
from pathlib import Path
from i18n import tr
from control_theme import T
from control_feedback import VictoryBadge,new_champions
from control_list import SessionList
from control_metrics import Metrics
from podium_records import index,detail,rank
from record_presentation import number,tire
from race_model import lap_time,elapsed
from track_names import display,layout
from control_record_art import RecordHeader

from race_mode import mode,LABELS as MODE_LABELS
from control_mode_filters import ModeControls
from control_event_filters import edit_note
from event_catalog import attach

LABELS={1:'冠军',2:'亚军',3:'季军'}

def date(value):
    try:
        d=datetime.fromisoformat(value.replace('Z','+00:00'))
        return (d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d).astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    except (ValueError,AttributeError,TypeError):return tr('未知')

def place(value):return 'P'+str(value) if rank(value) else tr('未知')

def span(a,b,key,unit='',digits=1):
    x=number(a.get(key),unit,digits);y=number(b.get(key),unit,digits)
    return x if x==y else x+' → '+y

def read_index(root):
    from session_groups import shared_discovery
    with shared_discovery():
        value=index(root);return dict(value,entries=attach(root,value['entries']))

def read_detail(entry):return detail(entry)


def show(app):
    state=dict(entries=[],selected=None,category=0,data=None,error=False,loading=False)
    body=app.card('领奖台记录','仅收录已确认同组完赛前三的正赛；排位、退赛、取消资格与演示不计入')
    page=RecordPage(app,'podium',body);page.identity=lambda e:(e['folder'],e['started_utc'],e['vehicle_class'],e['place']);state['category']=page.context.get('category',0);page.state=state
    if state['category'] not in (0,1,2,3):state['category']=0
    # Placings narrow the list: one tab strip, like every view switch, so the
    # primary fill stays reserved for real actions.
    from control_video_widgets import TabBar
    filters=tk.Frame(body,bg=T.CARD);filters.pack(fill='x',pady=(0,px(body,6)));category_bar=TabBar(filters);category_bar.pack(anchor='w');buttons={}
    victory=VictoryBadge(body);victory.pack(fill='x')
    query=page.query
    row=app.row(body);page.search(row)
    page.button(row,'refresh','刷新记录',lambda:refresh_records(),lambda:not page.loader.running)
    # Double-click or Enter runs the toolbar's primary action (F1 lists it); no extra hint line.
    modes=ModeControls(body,app,lambda:populate(),'podium_mode_filters');page.modes=modes
    modes.bind_query(query)
    table=SessionList(body,columns=('award','date','track','class','mode','car','start','finish','lap'),height=7,selectmode='browse')
    for key,title,width in [('award','成绩',85),('date','比赛时间 (UTC)',175),('track','赛道',180),('class','组别',75),('mode','参赛方式',90),('car','车辆',225),('start','同组发车',95),('finish','同组完赛',95),('lap','最快圈',100)]:
        table.heading(key,text=title);table.column(key,width=width*table.s,minwidth=(80 if key=='class' else 70)*table.s,stretch=key in ('track','car'))
    from control_table_preferences import install as table_preferences
    table_preferences(app,table,'podium',modes)
    table.pack(fill='x',pady=8);page.table=table
    info=app.card('赛事详情','成绩、比赛进程、赛道条件与车辆条件分区展示')
    header=RecordHeader(info,app);page.header=header;header.pack(fill='x',pady=(6,8));state['vehicle']=None
    def show_vehicle(name=''):
        if state['vehicle']!=name:header.show_vehicle(name);state['vehicle']=name
    hero=app.label(header.text,'尚无选择',20,T.ACCENT,True);hero.pack(fill='x',pady=6)
    hero.bind('<Configure>',lambda e:hero.configure(wraplength=max(100,e.width)))
    message=page.variable('message');message_label=app.label(header.text,message,9,T.MUTED);message_label.pack(fill='x',pady=5);message_label.bind('<Configure>',lambda e:message_label.configure(wraplength=max(100,e.width)))
    actions=page.row(info)
    # Retry belongs to the details themselves and appears only after a failed read.
    retry_row=tk.Frame(info,bg=T.CARD);retry_row.retry_only=True;retry_row.pack(fill='x')
    app.label(info,'赛事成绩',12,T.FG,True).pack(anchor='w',pady=(12,8))
    results=Metrics(info,[('date','比赛时间 (UTC)'),('race_time','比赛用时'),('recorded','已记录时长'),('grid','总发车名次'),('finish','总完赛名次'),('class_grid','同组发车名次'),('class_finish','同组完赛名次'),('count','同组参赛车数'),('best','个人最快圈'),('laps','已记录完整圈')]);results.pack(fill='x')
    app.label(info,'车辆身份',12,T.FG,True).pack(anchor='w',pady=(12,8))
    identity=Metrics(info,[('vehicle','使用车型'),('team','车型所在车队'),('class','车辆类别')]);identity.pack(fill='x')
    app.label(info,'赛道条件 · 记录起点 → 终点',12,T.FG,True).pack(anchor='w',pady=(12,8))
    track=Metrics(info,[('layout','赛道布局 / 长度'),('track_temp','赛道温度'),('air','气温'),('wet','路面湿度'),('rain','降雨强度'),('grip','赛道抓地状态编号')]);track.pack(fill='x')
    app.label(info,'车辆条件 · 记录起点 → 终点',12,T.FG,True).pack(anchor='w',pady=(12,8))
    car=Metrics(info,[('fuel','油量'),('front','前轮胎种'),('rear','后轮胎种'),('wear','最低轮胎余量'),('tc','牵引力控制'),('abs','ABS'),('energy','虚拟能量'),('battery','电池电量')]);car.pack(fill='x')
    app.label(info,'比赛时长与圈速曲线',12,T.FG,True).pack(anchor='w',pady=(12,8))
    pace_hint=app.label(info,'横轴为记录进程；绿色为有效圈，灰色为无效、进站或部分圈。',9,T.MUTED);page.pace_hint=pace_hint;pace_hint.pack(fill='x');pace_hint.bind('<Configure>',lambda e:pace_hint.configure(wraplength=max(100,e.width)))
    pace=tk.Canvas(info,bg=T.FIELD,height=285,highlightthickness=0);pace.pack(fill='x',pady=8)
    app.label(info,'全场油门 / 刹车曲线',12,T.FG,True).pack(anchor='w',pady=(12,8))
    inputs=tk.Canvas(info,bg=T.FIELD,height=220,highlightthickness=0);inputs.pack(fill='x',pady=8)
    page.curves=dict(pace=pace,inputs=inputs)
    hover=page.variable('hover');app.label(info,hover,9,T.MUTED).pack(fill='x')
    def alive():return page.alive()
    def draw(_=None):
        pace.delete('all');inputs.delete('all');state['dots']=[];data=state['data']
        if not data:
            text='先选择一场赛事查看曲线' if page.selected is None else '详情读取失败，可在上方重试' if state['error'] else '正在读取赛事详情…'
            for canvas in (pace,inputs):canvas.create_text(max(100,canvas.winfo_width())/2,int(canvas.cget('height'))/2,text=tr(text),fill=T.MUTED)
            return
        duration=data['recorded_s'] or max((p['time_s'] for p in data['pace']),default=1);points=data['pace'];left=78;right=max(left+50,pace.winfo_width()-25)
        times=[p['lap_s'] for p in points];lo=max(0,min(times)-2) if times else 0;hi=max(times)+2 if times else 1
        for i in range(4):
            y=22+i/3*207;v=hi-i/3*(hi-lo)
            pace.create_line(left,y,right,y,fill=T.EDGE);pace.create_text(left-8,y,text=lap_time(v),anchor='e',fill=T.MUTED)
        previous=None;state['dots']=[]
        for p in points:
            x=left+max(0,min(1,p['time_s']/duration))*(right-left);y=22+(hi-p['lap_s'])/(hi-lo)*207
            if previous:pace.create_line(*previous,x,y,fill=T.MUTED,width=1)
            color=T.ACCENT if p['best'] else T.GREEN if p['eligible'] else T.MUTED
            pace.create_oval(x-4,y-4,x+4,y+4,fill=color,outline='');previous=(x,y);state['dots'].append((x,y,p))
        if not points:pace.create_text((left+right)/2,120,text=tr('没有可用的完整圈时长数据'),fill=T.MUTED)
        for i in range(5):pace.create_text(left+i/4*(right-left),259,text=elapsed(duration*i/4),fill=T.MUTED,anchor='w' if i==0 else 'e' if i==4 else 'center')
        width=max(130,inputs.winfo_width());right=width-25
        for lane,(label,color) in enumerate(((tr('油门'),T.GREEN),(tr('刹车'),T.RED))):
            top=20+lane*90;inputs.create_text(12,top,text=label,anchor='w',fill=color);inputs.create_line(left,top+65,right,top+65,fill=T.EDGE)
            coords=[]
            for i,low,high in data['inputs']:
                x=left+i/599*(right-left);coords.extend((x,top+65*(1-low[lane]),x,top+65*(1-high[lane])))
            if len(coords)>3:inputs.create_line(*coords,fill=color,width=1.5)
        if not data['inputs']:inputs.create_text(width/2,110,text=tr('仅官方圈计时，未记录油门 / 刹车曲线' if data.get('xml_only') else '没有可用的油门 / 刹车采样'),fill=T.MUTED)
        for i in range(5):inputs.create_text(left+i/4*(right-left),207,text=elapsed(duration*i/4),fill=T.MUTED,anchor='w' if i==0 else 'e' if i==4 else 'center')
    pace.bind('<Configure>',draw);inputs.bind('<Configure>',draw)
    def inspect(event):
        dots=state.get('dots',[])
        if dots:
            _,_,p=min(dots,key=lambda v:abs(event.x-v[0]));hover.set(tr('第 ')+str(p['lap'])+tr(' 圈')+' · '+lap_time(p['lap_s'])+' · '+tr('记录进程')+' '+elapsed(p['time_s']))
    pace.bind('<Motion>',inspect)
    def render_selection():
        entry=page.selected;state['selected']=entry;state['data']=None;state['error']=False;state['loading']=False;hover.set('')
        for grid in (results,identity,track,car):grid.set()
        if not entry:
            pace_hint.configure(text='横轴为记录进程；绿色为有效圈，灰色为无效、进站或部分圈。');hero.configure(text='尚无选择');show_vehicle();message.set('');draw();page.details.select(None);return
        modes.describe(entry);pace_hint.configure(text='仅官方圈计时，尚未验证有效性；灰色不代表处罚。' if entry.get('xml_only') else '横轴为记录进程；绿色为有效圈，灰色为无效、进站或部分圈。')
        s=entry['summary'];hero.configure(text=tr(LABELS[entry['place']])+' · '+display(entry['track'])+' · '+tr(MODE_LABELS[mode(entry)]))
        show_vehicle(entry['session'].get('vehicle',''))
        results.set(dict(date=date(entry['started_utc']),grid=place(s.get('grid_place')),finish=place(s.get('finish_place')),class_grid=place(s.get('grid_class_place')),class_finish=place(entry['place']),count=str(s['class_size']) if rank(s.get('class_size')) else tr('未知'),best=lap_time(entry.get('fastest_s'))))
        identity.set(dict(vehicle=entry['session'].get('vehicle') or tr('未知'),team=entry['team'] or tr('未知'),**{'class':entry['vehicle_class']}))
        track.set();car.set();draw();hover.set('')
        page.details.select(entry)
    def detail_waiting():
        state.update(data=None,error=False,loading=True);message.set(tr('正在读取完整比赛曲线与条件…'));draw();page.sync()
    def apply_detail(data,error):
        entry=page.selected
        if entry is None:return
        state['loading']=False;state['error']=bool(error)
        if error:
            state['data']=None;message.set(tr('详情读取失败，可重试：{error}').format(error=tr(str(error))));draw();page.sync();return
        state['data']=data;a,b=data['start'],data['end']
        values={k:label.cget('text') for k,label in results.values.items()}
        values.update(race_time=elapsed(data['race_s']) if data['race_s'] is not None else tr('未知'),recorded=elapsed(data['recorded_s']) if data['recorded_s'] is not None else tr('未知'),best=lap_time(data['fastest_s']),laps=str(data['completed_laps']) if data['completed_laps'] is not None else tr('未知'));results.set(values)
        length=entry['length_m'];track.set(dict(layout=layout(entry['track'],entry['layout'],length) if length else display(entry['layout']),track_temp=span(a,b,'track_temp_c',' °C'),air=span(a,b,'ambient_temp_c',' °C'),wet=span({k:(v*100 if k=='wetness' else v) for k,v in a.items()},{k:(v*100 if k=='wetness' else v) for k,v in b.items()},'wetness',' %'),rain=span({k:(v*100 if k=='rain' else v) for k,v in a.items()},{k:(v*100 if k=='rain' else v) for k,v in b.items()},'rain',' %'),grip=span(a,b,'track_grip',digits=0)))
        def compound(axle):
            x,y=tire(a,axle),tire(b,axle);return x if x==y else x+' → '+y
        car.set(dict(fuel=span(a,b,'fuel_l',' L'),front=compound('front'),rear=compound('rear'),wear=span(a,b,'remaining',' %'),tc=span(a,b,'tc_level',digits=0),abs=span(a,b,'abs_level',digits=0),energy=span(a,b,'virtual_energy_pct',' %'),battery=span(a,b,'battery_soc_pct',' %')))
        if data.get('xml_only'):
            message.set(tr('仅官方成绩与圈计时；没有油刹、燃油或赛道条件遥测，灰色圈不代表处罚。'));draw();page.sync();return
        message.set(tr('中途开始记录：曲线仅覆盖已记录区间，缺失数据不补造。') if data['partial'] else tr('条件显示记录起点至终点；缺失值显示未知。'));draw()
        page.sync()
    page.render=render_selection;page.apply_detail=apply_detail;page.detail_waiting=detail_waiting
    readers=getattr(app,'record_detail_loaders',{});app.record_detail_loaders=readers
    reader=readers.setdefault('podium',DetailLoader(app));reader.attach(page,read_detail)
    def populate():
        if not alive():return
        candidates=modes.pairs(state['entries'],query.get());rows=[];counts={p:0 for p in (0,1,2,3)}
        for i,e in candidates:
            counts[0]+=1;counts[e['place']]+=1
            if state['category'] and state['category']!=e['place']:continue
            rows.append((str(i),e,(tr(LABELS[e['place']]),date(e['started_utc']).replace(' UTC',''),display(e['track']),e['vehicle_class'],tr(MODE_LABELS[mode(e)]),e['session'].get('vehicle',''),place(e['summary'].get('grid_class_place')),place(e['place']),lap_time(e.get('fastest_s')))))
        modes.summary.set(tr('显示 ')+str(len(rows))+tr(' / 共 ')+str(len(state['entries']))+tr(' 条；括号内为当前资料库选项数'))
        for category,button in buttons.items():
            title=tr(LABELS[category] if category else '全部')+' · '+str(counts[category])
            button.configure(text=title,selected=category==state['category'],width=max(px(button,96),button.font.measure(title)+px(button,36)))
        page.populate(rows);empty()
    def reset_all():
        state['category']=0;page.context['category']=0;modes.reset()
    def empty():
        page.show_empty(('没有匹配的领奖台记录；清空搜索后保留筛选。','当前分类或筛选下没有领奖台记录。','还没有同组领奖台：确认的同组前三正赛完赛后会自动出现在这里。'),narrowed=lambda:bool(state['category']),reset=reset_all)
    page.refresh_empty=empty
    def choose(category):
        state['category']=category;page.context['category']=category;populate()
    from control_video_widgets import Tab
    for category,label in ((0,'全部'),(1,'冠军'),(2,'亚军'),(3,'季军')):
        buttons[category]=Tab(category_bar,label,lambda p=category:choose(p),96)
    query.trace_add('write',lambda *_:populate())
    def accept(value):
        baseline,new=new_champions(value['entries'],getattr(app,'champion_baseline',None));app.champion_baseline=baseline
        if new and not getattr(app,'champion_celebrated',False):app.champion_celebrated=True;victory.celebrate()
        state['entries']=value['entries'];modes.update_options(state['entries']);populate()
        page.say('领奖台赛事 {count} · 缺少同组结果 {missing} · 冲突记录 {conflicts}',count=len(state['entries']),missing=value['missing_class_results'],conflicts=value['conflicts']);app.status.set(str(len(state['entries']))+' '+tr('场同组领奖台赛事'))
    def review_path():
        entry=page.selected;path=Path(entry['folder'])/'review.html' if entry and not entry.get('xml_only') else None
        return path if path and path.is_file() else None
    def xml_path():
        entry=page.selected;file=(entry or {}).get('official_result',{}).get('source_xml');path=Path(file) if file else None
        return path if path and path.is_file() else None
    def open_primary():
        path=review_path() or xml_path()
        if path:page.open(path)
        else:page.say('此记录没有可打开的复盘或原始 XML，可先查看详情')
    def open_report(name):
        entry=page.selected
        if not entry or entry.get('xml_only'):return
        from control_report_images import show
        show(app,entry['folder'],name)
    page.button(actions,'review','打开赛事复盘',lambda:page.open(review_path()),lambda:bool(review_path()),True)
    page.button(actions,'laps','查看圈速单',lambda:open_report('圈速单.png'),lambda:page.selected is not None and not page.selected.get('xml_only'))
    page.button(actions,'journal','查看比赛日志',lambda:open_report('比赛日志.png'),lambda:page.selected is not None and not page.selected.get('xml_only'))
    def card():
        from control_achievement import show
        show(app,page.selected)
    page.button(actions,'card','生成个人战绩卡',card,lambda:page.selected is not None)
    page.button(actions,'notes','收藏与标签',lambda:edit_note(app,page.selected,lambda:page.loader.read(True)),lambda:page.selected is not None and not page.loader.running)
    page.button(actions,'folder','打开赛事目录',lambda:page.open(page.selected['folder']),lambda:page.selected is not None)
    page.button(actions,'xml','查看原始 XML',lambda:page.open(xml_path()),lambda:bool(xml_path()))
    page.button(retry_row,'retry','重试详情',lambda:page.details.select(page.selected,True),lambda:page.selected is not None and state['error'] and not state['loading']).pack_forget()
    # The fixed toolbar carries these record actions (see RecordPage.install_actions).
    page.bar_keys=('review','laps','journal','card');page.menu_keys=(('xml','查看'),('folder','查看'),('notes','整理'));page.action_rows=(actions,)
    page.menu_context=lambda:(tr(LABELS[page.selected['place']])+' · '+display(page.selected['track'])) if page.selected else ''
    def headers():
        for key,title in [('award','成绩'),('date','比赛时间 (UTC)'),('track','赛道'),('class','组别'),('mode','参赛方式'),('car','车辆'),('start','同组发车'),('finish','同组完赛'),('lap','最快圈')]:table.heading(key,text=tr(title))
        empty()
    def refresh_records():
        if page.loader.running:return
        if state['error'] and page.selected is not None:page.details.select(page.selected,True)
        page.loader.read()
    def refresh_key(_=None):
        if page.alive():refresh_records();return 'break'
    page.refresh_records=refresh_records;page.refresh_key=refresh_key
    page.headers=headers;page.refresh_rows=populate;page.accept=accept;page.primary=open_primary;page.choose_category=choose;page.category_buttons=buttons
    page.finish(partial(read_index,app.data_path));return page
