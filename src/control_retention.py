"""Preview and explicit confirmation for selected-session retention."""
from pathlib import Path
from i18n import tr
from platform_runtime import open_path
from control_confirm import notice
from control_danger import confirm
import session_retention


def ready(app):
    from control_maintenance import offline_ready
    return offline_ready(app) and getattr(app,'image_report_job',None) is None


def open_directory(app):
    def chosen(items):
        root=Path(app.data_path).resolve()
        folder=Path(items[0]['folder']).resolve()
        if not folder.is_relative_to(root) or not folder.is_dir():
            raise ValueError('赛事目录不可用或尚未完整保存')
        open_path(str(folder))
    app.with_selection(chosen)


def work(app,operation,done):
    app.maintenance_busy=True
    app.status.set(tr('正在处理…'))
    def finished(result,error):
        app.maintenance_busy=False
        if app.closing:return
        if error:
            app.status.set(str(error))
            notice(app.root,'操作未完成',str(error))
        else:done(result)
    try:app.run_background(operation,finished)
    except BaseException:
        app.maintenance_busy=False
        raise


def slim(app):
    if not ready(app):
        app.status.set(tr('请先停止 HUD，并等待当前记录任务完成'))
        return
    def selected(items):
        root=Path(app.data_path).resolve()
        keys=tuple(item['key'] for item in items)
        labels={item['key'].replace(chr(92),'/'):' · '.join((item['date'][:19],item['track'],item['vehicle'])) for item in items}
        def prepared(result):
            if app.closing:return
            if result['failed']:
                notice(app.root,'部分赛事未能瘦身','\n'.join(key+' · '+error for key,error in result['failed']))
            plans=[plan for plan in result['plans'] if not plan.get('already')]
            if not plans:
                app.status.set(tr('没有需要瘦身的赛事'))
                return
            released=sum(plan['saved_bytes'] for plan in plans)/1048576
            details=[]
            for plan in plans:
                best=plan['best']
                details.append(labels.get(plan['key'],plan['key'])+'\n'+tr('保留')+' · '+tr('圈速单.png、比赛日志.png')+' · '+
                    (tr('最快有效圈及其 CSV') if best else tr('没有有效最快圈，仅保留两张图片')))
            warning=tr('将永久删除这些赛事的整场遥测、其他圈数据、旧报告、备份和目录内其他文件，无法恢复。整场复盘及其他圈分析将不可用。赛事索引存放在目录外，保留赛事列表与个人纪录。')
            if not confirm(app.root,'赛事包瘦身',tr('预计释放 {size} MiB，处理 {count} 场赛事').format(size=f'{released:.1f}',count=len(plans)),
                           details,action='确认瘦身',warning=warning):
                return
            if not ready(app) or Path(app.data_path).resolve()!=root:
                app.status.set(tr('记录任务或游戏已变化，请重新选择赛事'))
                return
            def done(result):
                app.refresh()
                app.status.set(tr('赛事包瘦身完成 · {count} 场 · 已释放 {size} MiB').format(
                    count=len(result['items']),size=f"{sum(item['saved_bytes'] for item in result['items'])/1048576:.1f}"))
                if result['failed']:
                    notice(app.root,'部分赛事未能瘦身','\n'.join(key+' · '+error for key,error in result['failed']))
            work(app,lambda:session_retention.apply_many(root,plans),done)
        work(app,lambda:session_retention.plans(root,keys),prepared)
    app.with_selection(selected,None)
