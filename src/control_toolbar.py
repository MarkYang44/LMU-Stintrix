"""Fixed page actions, with unavailable operations clearly disabled."""
import tkinter as tk
from control_theme import T
from i18n import tr
from control_widgets import px
from control_motion import keyboard_action
from simulator_profiles import profile


def install(app):
    old=getattr(app,'form_bar',None)
    if old and old.winfo_exists():old.destroy()
    app.form_bar=None
    host=app.shell.action_host
    host.pack_propagate(True)
    previous=getattr(app,'toolbar_layout_binding',None)
    if previous:
        widget,token=previous
        if widget.winfo_exists():widget.unbind('<Configure>',token)
        app.toolbar_layout_binding=None
    if app.page==0:
        from control_recent_session import install
        install(app)
    elif profile(getattr(app,'simulator','lmu')).catalogue=='official' and app.page in (1,4,5):
        from evo_control import toolbar
        toolbar(app)
    elif app.page==1:
        host.pack(fill='x',before=app.shell.scroll.master,pady=(0,8))
        app.review_actions={'open':app.button(host,'打开赛事复盘',lambda:app.report('review.html'),True,100,compact=True),
            'laps':app.button(host,'圈速单',lambda:app.report('圈速单.png'),False,88,compact=True),
            'journal':app.button(host,'比赛日志',lambda:app.report('比赛日志.png'),False,88,compact=True),
            'compare':app.button(host,'圈 A / 圈 B',app.selected_laps,False,100,compact=True)}
        # Compact buttons hug their labels (small minimums), so the row fits the
        # minimum window in either language instead of wrapping its menu.
        from control_action_menu import ActionMenu,MenuAction
        from control_event_filters import edit_note
        from control_split_checks import show as split_checks
        from control_delete import remove
        from control_retention import slim,ready,open_directory
        from control_participation import edit as edit_mode,eligible
        count=lambda:len(app.tree.selection()) if app.tree and not getattr(app.tree,'preview',False) else 0
        single=lambda:count()==1;any_selected=lambda:count()>0
        button=app.button(host,'更多操作 ▾',lambda:menu.toggle(),False,96,compact=True)
        from control_danger import Danger
        delete=Danger(host,'删除选中记录',lambda:remove(app),120);delete.configure(height=px(delete,38));delete.pack(side='left',padx=(0,6))
        app.review_actions['delete']=delete
        # Delete on the list asks the same confirmation as the button.
        import sys
        for sequence in ('<Delete>',)+(('<Command-BackSpace>',) if sys.platform=='darwin' else ()):
            app.tree.viewport.bind(sequence,lambda _:(delete.invoke() if delete.winfo_exists() else None,'break')[1])
        actions=[
            MenuAction('copy-cell','复制此单元格',lambda:app.tree.copy_cell(),'复制',any_selected,'Ctrl+Shift+C；复制当前单元格的完整文字',visible=any_selected),
            MenuAction('copy-rows','复制选中行',lambda:app.tree.copy_rows(),'复制',any_selected,'Ctrl+C；复制显示列，可粘贴到表格',visible=any_selected),
            MenuAction('fastest','查看最快圈',lambda:app.report('fastest_lap.html'),'查看与对比',single,'选择 1 场赛事，查看最快完整圈'),
            MenuAction('compare','跨场最快圈对比',app.compare_sessions,'查看与对比',lambda:count()==2,'选择 2 场同布局赛事进行对比'),
            MenuAction('folder','赛事目录',lambda:open_directory(app),'查看与对比',single,'打开选中赛事所在目录'),
            MenuAction('export','导出赛事包',app.export_package,'整理与管理',any_selected,'可批量导出已选赛事，保留原始记录'),
            MenuAction('slim','赛事包瘦身',lambda:slim(app),'整理与管理',lambda:any_selected() and ready(app),'仅保留两张报告图片及有效最快圈；先预览并确认',True),
            MenuAction('note','收藏与标签',lambda:app.with_selection(lambda v:edit_note(app,v[0],app.refresh)),'整理与管理',single,'选择 1 场赛事，编辑收藏、标签与备注'),
            MenuAction('mode','更正参赛方式',lambda:app.with_selection(lambda v:edit_mode(app,v,app.refresh),None),'整理与管理',lambda:any_selected() and all(eligible(app,app.items[int(i)]) for i in app.tree.selection()),'支持多选；默认仅更正未知记录'),
            MenuAction('split','检查疑似拆分',lambda:split_checks(app),'整理与管理',hint='检查是否存在同场拆分记录'),
            MenuAction('library','完整记录管理',app.library,'整理与管理',hint='打开完整记录管理窗口'),
            MenuAction('all','全选当前列表',lambda:app.tree.selection_set(app.tree.get_children()),'整理与管理',lambda:bool(app.tree and app.tree.get_children())),
            MenuAction('clear','清除选择',lambda:app.tree.selection_set(()),'整理与管理',any_selected),
            MenuAction('reference','选择参考圈文件…',lambda:app.hud_action('select_reference'),'参考圈',app.active,'启动 HUD 后可选择实时参考圈',visible=app.active),
            MenuAction('toggle','显示 / 隐藏参考圈差',app.toggle_reference,'参考圈',app.active,'启动 HUD 后可切换参考状态',visible=app.active),
            MenuAction('delete','删除选中赛事',lambda:remove(app),'删除',any_selected,'仅处理已选赛事，执行前仍需确认',True)]
        from platform_runtime import offline_only
        if offline_only():
            from control_offline import import_folder
            actions[0:0]=[MenuAction('import','导入赛事包',app.import_package,'导入'),
                MenuAction('import-folder','导入 Windows 赛事文件夹',lambda:import_folder(app),'导入')]
        from control_table_layouts import actions as column_actions
        layouts=column_actions(app.tree)
        for action in layouts:action.group='整理与管理'
        index=next(i for i,a in enumerate(actions) if a.key=='all');actions[index:index]=layouts
        menu=ActionMenu(button,actions,'赛事操作',lambda:app.selected_count.get());app.review_menu=menu
        split_row(app,host,[value for key,value in app.review_actions.items() if key!='delete'],[button,delete])
        from control_list_context import install as context_actions
        context_actions(app.tree,menu,app.update_selection_count)
        update(app)
    elif app.page==3:
        browser=getattr(app,'data_browser',None)
        if browser is not None and browser.alive():browser.install_actions(host)
    elif app.page in (4,5) and app.guide_page is not None:
        app.guide_page.install_actions(host)
    elif app.page==6:
        # Every records view keeps its record actions in this fixed row.
        loader=getattr(app,'record_loaders',{}).get(getattr(app,'personal_record_view','best'))
        if loader is not None and loader.page is not None and loader.page.alive():loader.page.install_actions(host)
    elif app.page==2:
        from platform_runtime import offline_only
        if offline_only():return
        from control_form_bar import FormBar
        app.form_bar=FormBar(app)
        host.pack(fill='x',before=app.shell.scroll.master,pady=(0,8))
        from control_settings_search import Search
        app.settings_search=Search(app,host)
        from control_video_widgets import TabBar,Tab
        anchors=TabBar(host);anchors.pack(anchor='w',pady=(px(host,2),0));tabs=[]
        # Section jumps are also how the HUD's menu, panels and F10 open one
        # part of Settings (ControlCenter.open_settings), so there is one editor.
        app.settings_jumps={}
        for label,target in getattr(app,'settings_anchors',[]):
            def jump(body=target):
                module=getattr(body,'form_module',None)
                if module:app.form_bar.select(module)
                reveal=getattr(body,'reveal_anchor',None)
                if reveal:reveal()
                app.root.update_idletasks();y=body.winfo_rooty()-app.content.winfo_rooty()-20
                app.scroll.yview_moveto(max(0,y)/max(1,app.content.winfo_height()))
                app.settings_spy.show(body)
            tabs.append((Tab(anchors,label,jump,110),target));app.settings_jumps[label]=jump
        # The section buttons double as tabs that follow the reading position.
        from control_feedback import TabIndicator
        from control_sections import ScrollSpy
        indicator=TabIndicator(host)  # the selected segment carries the mark
        app.settings_spy=ScrollSpy(app,tabs,indicator,anchors)
        def step(index):
            if 0<=index<len(tabs):
                target=tabs[index][0];keyboard_action(target,target.invoke);target.focus_set()
            return 'break'
        for index,(button,_) in enumerate(tabs):
            button.bind('<Left>',lambda _,i=index-1:step(i));button.bind('<Right>',lambda _,i=index+1:step(i))


def split_row(app,host,lead,tail):
    """Everyday commands read from the left; the menu and the destructive action
    close the row at its far end, apart from them. Lines wrap at natural widths."""
    def layout(event):
        if event.widget is not host or not all(child.winfo_exists() for child in lead+tail):return
        width=event.width;gap=px(host,6);x=y=height=0
        for child in lead+tail:child.pack_forget()
        for child in lead:
            w=child.winfo_reqwidth();h=child.winfo_reqheight()
            if x and x+w>width:y+=height+gap;x=height=0
            child.place(x=x,y=y,width=min(width,w),height=h);x+=w+gap;height=max(height,h)
        room=sum(child.winfo_reqwidth() for child in tail)+gap*(len(tail)-1)
        if x and x+gap*3+room>width:y+=height+gap;x=height=0
        x=max(0,width-room)
        for child in tail:
            w=child.winfo_reqwidth();h=child.winfo_reqheight()
            child.place(x=x,y=y,width=min(width,w),height=h);x+=w+gap;height=max(height,h)
        host.pack_propagate(False);host.configure(height=y+height)
    app.toolbar_layout_binding=(host,host.bind('<Configure>',layout))


def update(app):
    from control_maintenance import update as update_maintenance,busy as maintenance_busy
    update_maintenance(app)
    if app.page==3:
        browser=getattr(app,'data_browser',None)
        if browser is not None:browser.sync()
    for key,button in getattr(app,'review_actions',{}).items():
        if not button.winfo_exists():continue
        if getattr(app.tree,'preview',False):
            if button.cget('state')!='disabled':button.configure(state='disabled')
            continue
        if key=='compare' and getattr(app,'simulator','lmu')=='ac_evo':
            from evo_control import update_compare
            update_compare(app,button);continue
        ready=bool(app.tree and len(app.tree.selection())==1) if key in ('open','laps','journal') else bool(app.tree and app.tree.selection()) if key=='delete' else bool(getattr(app,'items',[]))
        state='normal' if ready else 'disabled'
        if button.cget('state')!=state:button.configure(state=state)
    if app.page==0:
        from control_hud_stop import saving
        pending=saving(app)
        labels=[('start_button','▶  重新启动记录' if getattr(app,'hud_stopped',False) and not pending else '▶  启动记录'),('stop_button','正在保存…' if pending else '停止并保存')]
        for name,title in labels:
            button=getattr(app,name,None)
            if button is not None and button.winfo_exists() and button.label!=title:
                button.configure(text=title,width=max(px(button,160 if name=='start_button' else 140),button.font.measure(tr(title))+px(button,36)));button.master.event_generate('<Configure>',width=button.master.winfo_width())
        for name,ready in [('start_button',not app.active() and not pending and not maintenance_busy(app)),('stop_button',app.active()),('demo_button',not app.active() and not pending and not maintenance_busy(app))]:
            button=getattr(app,name,None)
            if button is not None and button.winfo_exists() and button.enabled!=ready:button.configure(state='normal' if ready else 'disabled')
        for button in getattr(app,'live_actions',[]):
            if button.winfo_exists() and button.enabled!=app.active():button.configure(state='normal' if app.active() else 'disabled')
        # The primary fill follows the one action that matters now: start while
        # idle, stop-and-save while a HUD records.
        active=app.active()
        for name,primary in (('start_button',not active),('stop_button',active)):
            button=getattr(app,name,None)
            if button is not None and button.winfo_exists() and button.primary!=primary:button.primary=primary;button.paint()
        # Start and stop share one place: only the action that applies now is
        # shown, and saving keeps the stop control visible as its progress.
        arrange_run_commands(app)
        # Live HUD controls join the tools row only while a HUD runs.
        row=getattr(app,'run_tools_row',None)
        if row is not None and row.winfo_exists():
            changed=False
            for button in getattr(app,'live_actions',[]):
                if button.winfo_exists() and getattr(button,'flow_hidden',False)==active:button.flow_hidden=not active;changed=True
            if changed:row.event_generate('<Configure>',width=row.winfo_width())


def arrange_run_commands(app):
    """Demo and start while idle; stop-and-save alone while a HUD records or saves."""
    from control_hud_stop import saving
    frame=getattr(app,'run_commands',None)
    if frame is None or not frame.winfo_exists():return
    live=app.active() or saving(app)
    order=((getattr(app,'demo_button',None),not live),(getattr(app,'start_button',None),not live),(getattr(app,'stop_button',None),live))
    wanted=[button for button,visible in order if button is not None and button.winfo_exists() and visible]
    if frame.pack_slaves()==wanted:return
    for button in frame.pack_slaves():button.pack_forget()
    for index,button in enumerate(wanted):button.pack(side='left',padx=(px(frame,8) if index else 0,0),pady=2)
    frame.master.event_generate('<Configure>',width=frame.master.winfo_width())
