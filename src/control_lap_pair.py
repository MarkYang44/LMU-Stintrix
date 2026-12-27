"""Independent event and verified-lap selectors; scan only chosen sessions."""
from platform_runtime import open_path
import os
import sys
import tkinter as tk
from pathlib import Path
from i18n import tr,Label
from control_fields import Select
from control_theme import T
from library import inventory
from lap_comparison import valid_laps,export_pair
from paths import ASSETS

from track_names import display,layout_label
from control_video_widgets import Action
from laps import finished_metadata
from lap_identity import circuit_identity, same_layout
from control_search import SearchField
from track_names import search_text


def remember_result(app,root,page):
    root=Path(root).resolve();page=Path(page).resolve()
    if not page.is_relative_to(root) or not page.is_file():raise ValueError('对比文件不在当前游戏目录中')
    context=getattr(app,'lap_pair_context',{});app.lap_pair_context=context
    context.setdefault(str(root),{})['result']=str(page)
    window=getattr(app,'lap_pair_window',None)
    if window is not None and window.winfo_exists():
        controls=window.pair_controls
        if controls['root']==root:controls['state']['result']=str(page);controls['refresh']()


def show(app,root,initial=(),*,selected=()):
    root=Path(root).resolve()
    preferred={}
    if selected:
        selected=tuple((Path(folder).resolve(),number) for folder,number in selected)
        if len(selected)!=2 or selected[0]==selected[1] or any(not f.is_relative_to(root) or type(n) is not int or n<1 for f,n in selected):raise ValueError('请选择两个不同的有效圈')
        preferred={key:dict(folder=str(folder),number=number) for key,(folder,number) in zip(('A','B'),selected)}
        initial=tuple(folder for folder,_ in selected)
    requested=tuple(Path(p).resolve() for p in initial)
    # More than two checked rows are a pool, never an implicit A/B pair.
    pool=frozenset(requested) if len(requested)>2 else frozenset()
    existing=getattr(app,'lap_pair_window',None)
    if existing is not None and existing.winfo_exists():
        existing.lift();existing.focus_force()
        controls=existing.pair_controls
        if controls['root']==root and controls['pool']==pool:
            if requested and not pool:controls['select_initial'](requested,choices=preferred or None)
            return existing
        if controls['state']['busy']:
            controls['status'].set(tr('当前对比正在生成，请完成后再切换赛事。'))
            return existing
        existing.destroy()
    saved=getattr(app,'lap_pair_context',{}).get(str(root),{})
    remembered=tuple(Path(p).resolve() for p in saved.get('folders',()))
    restore=saved if not pool and (not requested or set(requested)==set(remembered)) else {}
    if preferred:restore={**restore,'choices':preferred}
    initial=() if pool else remembered if restore and not preferred else requested
    last=saved.get('result')
    last=last if last and Path(last).resolve().is_relative_to(root) and Path(last).is_file() else None
    from control_window import window as sheet,fit
    # The shared tool-window anatomy: heading and purpose, the selectors, then a
    # footer with the state on the left and the actions on the right; Esc closes.
    subtitle='仅显示已勾选的赛事。请为 A 和 B 分别指定赛事及有效圈。' if pool else '先选择赛道，再选择圈 A 和圈 B 的赛事及有效圈；支持跨车型，同布局。'
    window=sheet(app.root,'Stintrix · 圈 A / 圈 B',subtitle,heading='圈 A / 圈 B 对比',transient=False,feedback=True)
    app.lap_pair_window=window;body=window.body
    state={'events':{},'by_track':{},'search_terms':{},'laps':{'A':{},'B':{}},'rows':{'A':{},'B':{}},'headers':{},'generation':{'A':0,'B':0},'loading':set(),'busy':False,'reason':False,'result':last,'message':'正在读取赛事…','initial':tuple(initial),'inventory_ready':False}
    quick={};csv_button=None
    status=window.status;status.set(tr('正在读取赛事…'));events={};numbers={};lap_boxes={};event_boxes={}
    def say(message):state['message']=str(message);status.set(tr(str(message)))
    intro=window.header.subtitle
    if getattr(app,'simulator','lmu')=='ac_evo':
        Label(body,text='EVO：对比物理／仪表输入和游戏圈速；保留重复计时样本，不补造圈边界。',bg=T.BG,fg=T.MUTED,wraplength=940,justify='left').pack(fill='x',pady=(0,8))
    intro.bind('<Configure>',lambda e:intro.configure(wraplength=max(100,e.width)))
    query=tk.StringVar(window,value=restore.get('query',''));matches=tk.StringVar(window);track=tk.StringVar(window,value=restore.get('track',''))
    search_row=tk.Frame(body,bg=T.BG);search_row.pack(fill='x')
    track_box=Select(search_row,textvariable=track,values=[],state='disabled',width=29,placeholder='正在读取赛道…');track_box.pack(side='left',padx=(0,10))
    search=SearchField(search_row,query,command=lambda:filter_events(),placeholder='在当前赛道搜索日期、车型或赛事');search.pack(side='left',fill='x',expand=True)
    Label(body,textvariable=matches,bg=T.BG,fg=T.MUTED,anchor='w').pack(fill='x',pady=(4,0))
    def filter_events(*_):
        words=query.get().strip().casefold().split()
        scoped=state['by_track'].get(track.get(),()) if track.get() else ()
        values=[label for label in scoped if all(word in state['search_terms'][label] for word in words)]
        for box in event_boxes.values():box.configure(values=values)
        if pool:
            matches.set(tr('已勾选 {count} 场 · 可用 {available} 场 · 当前匹配 {shown} 场').format(count=len(pool),available=len(state['events']),shown=len(values)))
        else:
            matches.set(tr('匹配 {shown}/{total} 场 · 筛选不改变已选赛事').format(shown=len(values),total=len(scoped)) if track.get() else '')
    from simulators import root_identity
    simulator=root_identity(root)
    def circuit_key(event):
        return circuit_identity(dict(track=event.get('track'),simulator_id=simulator))[0]
    def index_events():
        state['by_track']={};state['search_terms']={}
        for label,event in state['events'].items():
            state['by_track'].setdefault(circuit_key(event),[]).append(label)
            state['search_terms'][label]=(label+' '+search_text(event.get('track',''))+' '+search_text(event.get('track_layout',''))).casefold()
    def event_labels(values):
        result={}
        for event in values:
            if event['status'] in ('recording','write_error'):continue
            if pool and Path(event['folder']).resolve() not in pool:continue
            layout=event.get('track_layout') or event['track'];length=event.get('track_length_m')
            circuit=display(event['track'])+(' / '+layout_label(event['track'],layout) if layout!=event['track'] else '')+(f' / {length:.0f} m' if isinstance(length,(int,float)) else '')
            result[f"{event['date'][:19]} · {event['session_type']} · {circuit} · {event['vehicle']} · {event['key']}"]=event
        return result
    def track_choices():
        labels={};counts={}
        for event in state['events'].values():
            key=circuit_key(event)
            if key:labels.setdefault(key,event['track']);counts[key]=counts.get(key,0)+1
        shown={key:display(value) for key,value in labels.items()}
        track_box.labels={'':'请选择赛道',**{key:(name+(' / '+labels[key] if list(shown.values()).count(name)>1 else '')+f' · {counts[key]}') for key,name in shown.items()}}
        track_box.placeholder='请选择赛道' if labels else '还没有可对比的赛事'
        track_box.configure(values=['',*sorted(labels,key=lambda k:shown[k].casefold())]);track_box.paint()
    def clear_slot(key):
        state['generation'][key]+=1;state['loading'].discard(key);state['laps'][key]={};state['rows'][key]={};state['headers'].pop(key,None)
        events[key].set('');numbers[key].set('');lap_boxes[key].configure(values=[])
    def choose_track(_=None):
        if state['busy']:return
        for key in ('A','B'):clear_slot(key)
        filter_events();say('请选择圈 A 和圈 B 的赛事；仅扫描所选记录' if track.get() else '先选择赛道；仅在选择赛事后读取有效圈');refresh()
    track_box.bind('<<ComboboxSelected>>',choose_track)
    def lap_labels(rows):
        return {f"{tr('第 ')}{v['number']}{tr(' 圈')} · {int(v['time_s']//60)}:{v['time_s']%60:06.3f}":v['number'] for v in rows}
    window.bind('<Control-f>',lambda _:(search.entry.focus_set(),'break')[1])
    if sys.platform=='darwin':window.bind('<Command-f>',lambda _:(search.entry.focus_set(),'break')[1])
    def refresh():
        ready=state['inventory_ready'] and not state['busy'] and not state['loading'] and all(numbers[k].get() in state['laps'][k] for k in ('A','B'))
        reason=''
        if ready:
            keys=[(events[k].get(),state['laps'][k][numbers[k].get()]) for k in ('A','B')]
            if keys[0]==keys[1]:reason='圈 A 和圈 B 必须选择不同圈'
            elif not same_layout(*[dict(session=state['headers'][k],lap=state['rows'][k][keys[i][1]]) for i,k in enumerate(('A','B'))]):reason='请选择同一赛道、同一布局的两圈；缺少可靠长度时无法确认布局'
        if reason:say(reason)
        elif state['reason']:say('两圈身份兼容，可以生成对比')
        state['reason']=bool(reason);ready=ready and not reason
        button.configure(state='normal' if ready else 'disabled')
        if csv_button is not None:csv_button.configure(state='normal' if ready else 'disabled')
        reopen.configure(state='normal' if state['result'] and not state['busy'] else 'disabled')
        for key in ('A','B'):
            event_boxes[key].configure(state='disabled' if state['busy'] or not state['inventory_ready'] or not track.get() else 'readonly')
            lap_boxes[key].configure(state='disabled' if state['busy'] or key in state['loading'] or not state['laps'][key] else 'readonly')
            rows=state['rows'][key]
            summary=tr('正在扫描有效圈…') if key in state['loading'] else tr('{count} 个有效圈 · 最快 {time}').format(count=len(rows),time=lap_time(min(v['time_s'] for v in rows.values()))) if rows else tr('请先选择赛事') if not events[key].get() else tr('暂无有效完整圈')
            summaries[key].set(summary)
        for key,action in quick.items():action.configure(state='normal' if state['inventory_ready'] and not state['busy'] and not state['loading'] and (all(events[k].get() for k in ('A','B')) if key=='swap' else state['laps']['A' if key=='same' else key]) else 'disabled')
        track_box.configure(state='disabled' if state['busy'] or not state['inventory_ready'] else 'readonly')
        feedback.busy('scan',bool(state['loading']) or state['busy'])
    def scan(key):
        if state['busy']:return
        label=events[key].get();event=state['events'].get(label)
        if event is None or circuit_key(event)!=track.get():return
        state['generation'][key]+=1;generation=state['generation'][key]
        state['laps'][key]={};state['rows'][key]={};numbers[key].set('');lap_boxes[key].configure(state='disabled')
        state['loading'].add(key);say('后台扫描有效完整圈…');refresh()
        def done(result,error):
            if app.closing or not window.winfo_exists() or generation!=state['generation'][key]:return
            state['loading'].discard(key)
            if error:say(error)
            else:
                state['headers'][key]=result['session'];state['rows'][key]={v['number']:v for v in result['laps']}
                values=lap_labels(result['laps'])
                state['laps'][key]=values;lap_boxes[key].configure(values=list(values),state='readonly')
                previous=restore.get('choices',{}).get(key,{})
                wanted=previous.get('number') if previous.get('folder')==str(Path(event['folder']).resolve()) else None
                restored=next((label for label,number in values.items() if number==wanted),None)
                if values:numbers[key].set(restored or ('' if wanted is not None else next(iter(values))))
                say('仅显示已验证的有效完整圈；排除无效圈、进站圈与未验证旧圈。')
                if not values:say('这场赛事没有已验证的有效完整圈')
                a=state['events'].get(events['A'].get())
                if key=='B' and wanted is None and a and a['folder']==event['folder'] and len(values)>1:numbers['B'].set(list(values)[1])
                if wanted is not None and not restored and values:say('上次圈号已不可用，请重新选择有效圈。')
            refresh()
        app.run_background(lambda:dict(laps=valid_laps(event['folder']),session=finished_metadata(event['folder'])),done)
    from control_history_chart import lap_time
    summaries={}
    for key in ('A','B'):
        area=tk.Frame(body,bg=T.CARD);area.pack(fill='x',pady=7)
        header=tk.Frame(area,bg=T.CARD);header.pack(fill='x',padx=12,pady=6)
        Label(header,text='圈 '+key,bg=T.CARD,fg=T.ACCENT,font=(T.FONT,13,'bold')).pack(side='left')
        summaries[key]=tk.StringVar(window)
        Label(header,textvariable=summaries[key],bg=T.CARD,fg=T.MUTED,font=(T.FONT,9),anchor='e').pack(side='right',fill='x',expand=True,padx=(12,0))
        events[key]=tk.StringVar(window);numbers[key]=tk.StringVar(window)
        event_boxes[key]=Select(area,textvariable=events[key],values=[],state='disabled',placeholder='选择赛事')
        event_boxes[key].pack(fill='x',padx=12,pady=5)
        event_boxes[key].bind('<<ComboboxSelected>>',lambda _,k=key:scan(k))
        lap_boxes[key]=Select(area,textvariable=numbers[key],values=[],state='disabled',placeholder='选择有效圈')
        lap_boxes[key].pack(fill='x',padx=12,pady=(5,12));lap_boxes[key].bind('<<ComboboxSelected>>',lambda _:refresh())
    actions=tk.Frame(body,bg=T.BG);actions.pack(fill='x',pady=6)
    def fastest(key):
        if state['busy'] or state['loading'] or not state['rows'][key]:return
        number=min(state['rows'][key].values(),key=lambda v:v['time_s'])['number'];numbers[key].set(next(label for label,n in state['laps'][key].items() if n==number));refresh()
    def swap():
        if state['busy'] or state['loading']:return
        a,b=events['A'].get(),events['B'].get();na,nb=numbers['A'].get(),numbers['B'].get()
        events['A'].set(b);events['B'].set(a);numbers['A'].set(nb);numbers['B'].set(na)
        for name in ('laps','rows','headers'):state[name]['A'],state[name]['B']=state[name].get('B',{}),state[name].get('A',{})
        for key in ('A','B'):lap_boxes[key].configure(values=list(state['laps'][key]))
        refresh()
    def same_session():
        if state['busy'] or state['loading'] or not state['laps']['A']:return
        selected=state['laps']['B'].get(numbers['B'].get()) if events['B'].get()==events['A'].get() else None
        a=state['laps']['A'].get(numbers['A'].get());state['generation']['B']+=1
        events['B'].set(events['A'].get())
        for name in ('laps','rows','headers'):state[name]['B']=dict(state[name]['A'])
        lap_boxes['B'].configure(values=list(state['laps']['B']))
        options=state['laps']['B'];chosen=next((label for label,n in options.items() if n==selected and n!=a),next((label for label,n in options.items() if n!=a),next(iter(options))))
        numbers['B'].set(chosen);say('圈 B 已使用圈 A 的赛事；请选择要比较的有效圈。');refresh()
    for key,label,command in [('A','A：最快有效圈',lambda:fastest('A')),('B','B：最快有效圈',lambda:fastest('B')),('same','B 使用 A 的赛事',same_session),('swap','交换 A / B',swap)]:
        quick[key]=Action(actions,label,command,120);quick[key].pack(side='left',padx=(0,8))
    from control_flow import install
    install(actions)
    def compare():
        refresh()
        if not button.enabled:return
        selections=[(state['events'][events[k].get()]['folder'],state['laps'][k][numbers[k].get()]) for k in ('A','B')]
        state['busy']=True;refresh();say('后台生成所选两圈对比；完成前锁定赛事与圈号。')
        def done(result,error):
            if app.closing or not window.winfo_exists():return
            state['busy']=False
            say(error or '对比已生成，原始记录保留')
            if not error:
                remember_result(app,root,result['comparison']);open_last()
            refresh()
        app.run_background(lambda:export_pair(root,selections,ASSETS/'compare.html'),done)
    def open_last():
        path=state['result']
        if not path:return
        if not Path(path).is_file():say('上次对比文件已移动或删除，请重新生成。');return
        try:open_path(path)
        except OSError as error:say(error)
    button=window.add_action('提取两圈并对比',compare,True,200);button.configure(state='disabled')
    reopen=window.add_action('打开上次对比',open_last,False,160);reopen.configure(state='disabled')
    if simulator=='ac_evo':
        def export_csv():
            refresh()
            if not csv_button.enabled:return
            from control_maintenance import offline_ready
            if not offline_ready(app):say('请先停止 HUD 并等待后台任务完成，再导出圈 CSV。');return
            from control_evo_exports import selected_csv
            selections=[(state['events'][events[k].get()]['folder'],state['laps'][k][numbers[k].get()]) for k in ('A','B')]
            try:job=selected_csv(app,root,selections)
            except (OSError,ValueError) as error:
                if not app.closing and window.winfo_exists():say(error)
            else:
                if job and not app.closing and window.winfo_exists():say('CSV 导出已交给批量任务；圈选择已保留。')
        csv_button=window.add_action('导出 A / B 圈 CSV',export_csv,False,200);csv_button.configure(state='disabled')
    feedback=window.footer.feedback;feedback.busy('inventory')
    def select_initial(paths,slots=('A','B'),choices=None):
        if state['busy']:say('当前对比正在生成，请完成后再切换赛事。');return False
        if choices is not None:restore['choices']=choices
        if len(paths)>2:raise ValueError('请选择圈 A 和圈 B 的赛事；仅扫描所选记录')
        state['initial']=tuple(Path(path).resolve() for path in paths)
        if not state['inventory_ready']:return True
        if any(not any(Path(event['folder']).resolve()==path for event in state['events'].values()) for path in state['initial']):
            state['inventory_ready']=False;feedback.busy('inventory');say('正在更新赛事清单…');refresh()
            app.run_background(lambda:inventory(root),loaded);return True
        first=next((event for event in state['events'].values() if state['initial'] and Path(event['folder']).resolve()==state['initial'][0]),None)
        if first is not None and track.get()!=circuit_key(first):track.set(circuit_key(first));choose_track()
        changed=False
        for index,key in enumerate(slots):
            if index>=len(state['initial']):break
            label=next((label for label,event in state['events'].items() if Path(event['folder']).resolve()==state['initial'][index]),None)
            if label is None:continue
            if circuit_key(state['events'][label])!=track.get():
                clear_slot(key);say('已按圈 A 的赛道筛选，请重新选择圈 B 的赛事');continue
            if events[key].get()!=label:events[key].set(label);scan(key);changed=True
            elif choices is not None and key not in state['loading']:
                wanted=choices.get(key,{}).get('number');numbers[key].set(next((text for text,n in state['laps'][key].items() if n==wanted),''))
        filter_events();refresh()
        return changed
    def loaded(result,error):
        if app.closing or not window.winfo_exists():return
        feedback.busy('inventory',False)
        if error:state['inventory_ready']=bool(state['events']);say(error);refresh();return
        values=event_labels(result)
        state['events']=values;index_events();state['inventory_ready']=True
        track_choices()
        if pool and len(state['by_track'])==1:
            track.set(next(iter(state['by_track'])))
            say('请选择圈 A 和圈 B 的赛事；仅扫描所选记录')
        if track.get() and track.get() not in track_box.values:track.set('');choose_track()
        filter_events()
        available=tuple(path for path in state['initial'] if any(Path(event['folder']).resolve()==Path(path).resolve() for event in values.values()))
        missing=len(available)!=len(state['initial'])
        if available and restore:
            targets=[(key,Path(value['folder']).resolve()) for key,value in restore.get('choices',{}).items()
                if key in ('A','B') and Path(value['folder']).resolve() in available]
            if targets:select_initial([path for _,path in targets],tuple(key for key,_ in targets))
        elif available:select_initial(available)
        elif not track.get():say('先选择赛道；仅在选择赛事后读取有效圈')
        if not values:say('尚无已完成的赛事记录')
        elif missing:say('所选赛事当前不可用，已保留其他选择。')
        refresh()
    app.run_background(lambda:inventory(root),loaded)
    def dispose(event):
        if event.widget is window:
            choices={key:dict(folder=str(Path(state['events'][events[key].get()]['folder']).resolve()),number=state['laps'][key].get(numbers[key].get()))
                for key in ('A','B') if events[key].get() in state['events']}
            context=getattr(app,'lap_pair_context',{});app.lap_pair_context=context
            context[str(root)]=dict(folders=[choices[k]['folder'] for k in ('A','B') if k in choices],choices=choices,
                query=query.get(),track=track.get(),result=state['result'])
            for variable in (query,matches,track,*events.values(),*numbers.values(),*summaries.values()):variable.__del__();variable._tk=None
    window.bind('<Destroy>',dispose,add='+')
    shell_translate=window.retranslate
    def translate():
        shell_translate()
        selected={key:state['events'].get(events[key].get(),{}).get('folder') for key in ('A','B')}
        state['events']=event_labels(list(state['events'].values()))
        index_events()
        for key,folder in selected.items():events[key].set(next((label for label,value in state['events'].items() if value['folder']==folder),''))
        track_choices()
        filter_events()
        status.set(tr(state['message']))
        for key in ('A','B'):
            chosen=state['laps'][key].get(numbers[key].get());values=lap_labels(state['rows'][key].values());state['laps'][key]=values
            lap_boxes[key].configure(values=list(values));numbers[key].set(next((label for label,number in values.items() if number==chosen),''))
        from control_widgets import px
        for action in [button,reopen,*([csv_button] if csv_button is not None else []),*quick.values()]:action.configure(width=max(px(action,160),action.font.measure(tr(action.label))+px(action,36)));action.paint()
        actions.event_generate('<Configure>',width=actions.winfo_width());window.footer.arrange()
        refresh()
    window.retranslate=translate
    fit(window,1000,710,minimum=(860,680),owner=app.root)
    window.pair_controls=dict(root=root,pool=pool,events=events,numbers=numbers,state=state,quick=quick,refresh=refresh,scan=scan,compare=button,csv=csv_button,status=status,query=query,search=search,matches=matches,event_boxes=event_boxes,lap_boxes=lap_boxes,select_initial=select_initial,reopen=reopen,footer=window.footer,track=track,track_box=track_box,choose_track=choose_track,summaries=summaries)
    return window
