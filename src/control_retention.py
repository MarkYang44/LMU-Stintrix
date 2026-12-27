"""Preview and explicit confirmation for selected-session retention."""
from pathlib import Path
from queue import Empty, SimpleQueue
from tkinter import filedialog

from i18n import tr
from platform_runtime import open_path
from control_confirm import notice
from control_danger import confirm
import session_retention


def ready(app):
    from control_maintenance import offline_ready
    return (not getattr(getattr(app,'tree',None),'preview',False)
            and offline_ready(app) and getattr(app,'image_report_job',None) is None)


def open_directory(app):
    def chosen(items):
        root=Path(app.data_path).resolve()
        folder=Path(items[0]['folder']).resolve()
        if not folder.is_relative_to(root) or not folder.is_dir():
            raise ValueError('赛事目录不可用或尚未完整保存')
        open_path(str(folder))
    app.with_selection(chosen)


def work(app,phase,operation,done):
    """Coalesce progress on the Tk thread, including very large selections."""
    updates=SimpleQueue()
    app.maintenance_busy=True
    app.status.set(tr(phase))
    def report(current,total):
        updates.put((current,total))
    def poll():
        nonlocal timer
        timer=None
        if app.closing:return
        value=None
        try:
            while True:value=updates.get_nowait()
        except Empty:
            pass
        if value:app.status.set(f'{tr(phase)} · {value[0]} / {value[1]}')
        timer=app.root.after(125,poll)
    timer=app.root.after(125,poll)
    def finish():
        app.maintenance_busy=False
        if timer and not app.closing:app.root.after_cancel(timer)
    def finished(result,error):
        finish()
        if app.closing:return
        if error:
            app.status.set(tr(str(error)))
            notice(app.root,'操作未完成',tr(str(error)))
        else:done(result)
    try:app.run_background(lambda:operation(report),finished)
    except BaseException:
        finish()
        raise


def _failures(app,lines):
    # A very long, unscrollable message would put the close button off screen.
    more=tr('另有 {count} 场未处理').format(count=len(lines)-5)
    notice(app.root,'部分赛事未能瘦身','\n'.join(lines if len(lines)<=5 else [*lines[:5],more]))


def slim(app):
    if not ready(app):
        app.status.set(tr('请先停止 HUD，并等待当前记录任务完成'))
        return
    def selected(items):
        root=Path(app.data_path).resolve()
        labels={item['key'].replace(chr(92),'/'):' · '.join((str(item.get('date') or '')[:19].replace('T',' '),str(item.get('track') or ''),str(item.get('vehicle') or ''))) for item in items}
        keys=tuple(labels)
        def skipped(failures):
            return [tr('跳过')+' · '+labels.get(key,key)+' · '+tr(error) for key,error in failures]
        def prepared(result):
            if app.closing or Path(app.data_path).resolve()!=root:return
            plans=[plan for plan in result['plans'] if not plan.get('already')]
            already=len(result['plans'])-len(plans)
            details=skipped(result['failed'])
            summary=tr('选中 {total} 场 · 可处理 {count} 场 · 已瘦身 {already} 场 · 跳过 {skipped} 场').format(
                total=len(keys),count=len(plans),already=already,skipped=len(details))
            if not plans:
                app.status.set(summary)
                if details:_failures(app,details)
                return
            released=sum(plan['saved_bytes'] for plan in plans)/1048576
            summary+=' · '+tr('预计释放 {size} MiB').format(size=f'{released:.1f}')
            for plan in plans:
                if plan.get('cleanup'):
                    what=tr('清理上次瘦身残留的原目录')
                elif plan['best']:
                    lap=plan['payload']['metadata']['fastest_lap_summary.json']['lap']
                    what=tr('保留两张图片、最快有效圈和 CSV')+' · '+tr('第 {number} 圈').format(number=lap['number'])
                else:what=tr('没有有效最快圈，仅保留两张图片')
                details.append(labels.get(plan['key'],plan['key'])+'\n    '+what)
            warning=tr('将永久删除整场遥测、其他圈及目录内其余文件，无法恢复。若需整场复盘，请先备份。备份未通过校验的赛事会自动跳过。')
            choice=confirm(app.root,'赛事包瘦身',summary,details,action='确认瘦身',warning=warning,
                           backup_action='备份后瘦身')
            backup=None
            if choice=='backup':
                backup=filedialog.askdirectory(parent=app.root,title=tr('选择赛事备份目录'),mustexist=True)
            if not choice or (choice=='backup' and not backup):
                app.status.set(tr('已取消瘦身，原始记录已保留'))
                return
            if not ready(app) or Path(app.data_path).resolve()!=root:
                app.status.set(tr('记录任务或游戏已变化，请重新选择赛事'))
                return
            def done(applied):
                completed=applied['items']
                saved=sum(item['saved_bytes'] for item in completed)/1048576
                message=tr('已处理 {count} 场 · 已瘦身 {already} 场 · 跳过 {skipped} 场 · 赛事目录减少 {size} MiB').format(
                    count=len(completed),already=already,skipped=len(result['failed'])+len(applied['failed']),size=f'{saved:.1f}')
                if backup and completed:message+=' · '+tr('备份目录')+' '+str(backup)
                app.status.set(message)
                app.refresh(status_message=message)
                if applied['failed']:_failures(app,skipped(applied['failed']))
            phase='正在备份并瘦身' if backup else '正在瘦身'
            work(app,phase,lambda report:session_retention.apply_many(root,plans,backup_dir=backup,progress=report),done)
        work(app,'正在检查选中赛事',lambda report:session_retention.plans(root,keys,progress=report),prepared)
    # Only retention performs per-session validation before the destructive step.
    app.with_selection(selected,None,allow_incomplete=True)
