[English](README.md) | 简体中文

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="src/branding/stx-menu.png">
  <img src="src/branding/stx-menu-light.png" alt="STINTRIX 标志" width="220">
</picture>

# LMU Stintrix

面向 **Le Mans Ultimate** 与 **Assetto Corsa EVO** 的本地遥测 HUD 与圈速分析工具。

在左上角标志下方选择 **LMU** 或 **AC EVO**。可以在 Windows 上记录和复盘，也可以将赛事导入 Mac 离线分析。两款游戏的赛事、设置与个人纪录分别保存。[适配范围与切换说明](docs/SIMULATORS.md)

驾驶时看清油刹与转向，赛后比较制动、给油与圈速变化，持续记录自己的进步。

[![Release](https://img.shields.io/github/v/release/MarkYang44/LMU-Stintrix?label=release)](https://github.com/MarkYang44/LMU-Stintrix/releases/latest)
![Windows x64](https://img.shields.io/badge/platform-Windows%20x64-0078D4)
![macOS arm64](https://img.shields.io/badge/platform-macOS%20Apple%20Silicon-555555)
[![MIT License](https://img.shields.io/badge/license-MIT-668B28)](LICENSE)

**[下载 Windows x64 · v0.4.12](https://github.com/MarkYang44/LMU-Stintrix/releases/download/v0.4.12/LMU-Stintrix-v0.4.12-windows-x64.zip)** · [macOS Apple Silicon · DMG](https://github.com/MarkYang44/LMU-Stintrix/releases/download/v0.4.12/LMU-Stintrix-v0.4.12-macos-arm64.dmg) · [Mac 使用说明](docs/MACOS.md) · [其他版本](https://github.com/MarkYang44/LMU-Stintrix/releases)

## 项目简介

**Windows 版**直接读取所选游戏的共享内存，不注入 DLL、不修改游戏文件。驾驶时通过 HUD 查看实时输入，程序自动记录圈速，赛后可打开报告复盘。

**macOS 离线版**支持在 Apple Silicon Mac 上导入 Windows 单场赛事文件夹、ZIP / 7z 赛事包和 LMU 遥测。界面省去实时采集、HUD 与游戏连接入口，资料库独立保存在应用之外。[Mac 安装与兼容说明](docs/MACOS.md)

两端共用亮黄色工业风控制中心、圈速对比、报告与个人纪录，支持简体中文和 English，可切换深浅主题。可用分析取决于游戏接口和实际记录的通道。

## 界面预览

以下为 v0.4.11 按 100% 界面缩放采集的真实 LMU 程序窗口，使用生成的示例赛事与内置 DEMO，不代表真实驾驶成绩；纯净 HUD 采用无语言文字的图形显示。[截图来源与采集说明](docs/screenshots/README.md)。

<table>
  <tr>
    <td width="50%"><strong>控制中心 · 运行与 HUD</strong><br><a href="docs/screenshots/zh-CN/control-center.webp"><img src="docs/screenshots/zh-CN/control-center.webp" alt="中文运行与 HUD 页面，包含上一场、启动记录、HUD 显示与附加面板" width="520"></a></td>
    <td width="50%"><strong>个人最快圈与条件</strong><br><a href="docs/screenshots/zh-CN/personal-best.webp"><img src="docs/screenshots/zh-CN/personal-best.webp" alt="中文个人最快圈详情，展示车型、圈速、赛道与轮胎条件" width="520"></a></td>
  </tr>
  <tr>
    <td><strong>实时输入 HUD</strong><br><a href="docs/screenshots/zh-CN/input-hud.webp"><img src="docs/screenshots/zh-CN/input-hud.webp" alt="DEMO 纯净 HUD，显示油门、刹车、转向曲线及踏板柱形图" width="520"></a></td>
    <td><strong>赛事复盘</strong><br><a href="docs/screenshots/zh-CN/session-library.webp"><img src="docs/screenshots/zh-CN/session-library.webp" alt="中文赛事复盘列表，包含生成的示例赛事、PB 差值和复盘工具栏" width="520"></a></td>
  </tr>
</table>

## 核心功能

### 驾驶时，看清输入

- 实时显示油门、刹车与转向曲线：LMU 可切换原始／游戏过滤后输入，EVO 分别保留物理／仪表输入。
- 提供紧凑 HUD、布局保存、静默记录与全局快捷键；LMU 还可按需开启轮胎、燃油、虚拟能量、进站、Stint 与天气面板。
- HUD 右键菜单按显示、附加面板、参考圈、面板尺寸与记录分组，标出当前选项并显示 F6–F11 快捷键；菜单、F10 或小面板里的所有参数都直接打开**设置**的对应分区，设置中还提供采样预设，HUD 运行时显示实测频率。
- LMU 参考圈：按 F6 实时显示与同车同赛道已记录最快圈（或固定参考圈）的差值；在**运行与 HUD → 参考圈**选择来源与圈类型。
- EVO 新增挡位／RPM 紧凑仪表条、游戏升挡与限转提示，以及 ABS／TC／ESC 实际干预灯和时间刻度。在“运行与 HUD”或 HUD 右键菜单分别开关，只影响显示；新增原生字段仍随每个采集样本完整保存，不受物理／仪表输入切换影响。
- LMU 报告中的待确认圈按无效处理，不参与最快圈评选。EVO 分别保存两个原始有效性标志，冲突时优先保留明确的有效信号。未确认或无法拆分的历史合并信号仍标为待确认。采集缺口和进站另行影响统计资格。

### 赛后，留下可复盘的记录

- 排位／计时赛与正赛自动记录，练习赛录制可按需开启，EVO 同时支持按需记录巡航。
- 无损保存遥测，支持 CSV 导出、赛事搜索与 ZIP / 7z 赛事包。
- 打开 **赛事复盘** 或 **赛道最快圈** 时，先显示上次保存的列表，同时在后台更新资料库。等待时即可搜索、筛选和选择记录，更新完成后可操作赛事文件。
- 后台报告显示分步状态，失败任务可重试；EVO 在停止采集后处理报告与压缩，减少驾驶期间的后台负载。
- 支持批量更正线上／线下分类，保留原始记录。选中一场后，点击**赛事复盘 → 更多操作 → 赛事目录**即可打开本机文件夹。两款游戏均提供红色“删除选中记录”按钮，执行前会要求确认。
- 需要释放空间时，可逐场勾选或点击表头复选框全选筛选结果，打开 **更多操作 → 赛事包瘦身** 预览可节省的空间。仍在录制或已瘦身的赛事会自动跳过。
- 选择 **备份后瘦身**，程序会逐场生成并校验独立的 ZIP 赛事包。备份校验失败的赛事保留原样。瘦身后仅保留圈速单、比赛日志两张 PNG 和经验证的最快有效圈原精度数据（JSON 和 CSV）。没有有效圈时只留两张图片，目录内其余文件将永久删除。

### 比较两圈，找到差异

- LMU 勾选三场及以上赛事后，打开**圈 A / 圈 B**，分别指定两边的赛事与有效圈。也可比较同一场的两个圈。斯帕与斯帕耐力布局的同路线记录在布局、长度匹配时可直接对比。
- LMU 按距离对齐输入、速度和累计时间差，并显示已记录的行驶轨迹。切换基准后，每圈的字母与线型保持不变。点按曲线或用方向键查看读数，按 **+ / −** 缩放，按 **Home** 复位。[圈速对比说明](docs/USAGE.md)
- EVO 提供完整输入曲线与游戏整圈时间差，支持缩放、平移和原始样本读数。
- 可直接比较已保存的最快有效圈，EVO 支持同布局 2–6 场，选中 3–6 场时顶部主按钮直接切换为跨场对比；A/B 重开保留上次赛道、赛事和圈号，两款游戏分别记忆，并重新核对当前有效圈。本次运行生成的 EVO 多圈结果可单独重开，保留 A/B 记忆。
- EVO 圈速总览显示有效圈数、最快圈、中位数与波动，支持单圈查看、A/B 及 3–6 圈叠加。选中一圈有效圈可直接与本场最快圈对比，即使最快圈被当前筛选隐藏。多选可即时查看所选可用圈的均速、最快／最慢与波动，未作条件校正。混合选择可一键“保留所选可用圈”，再继续对比或导出。可批量导出最多六圈完整遥测 CSV，或按当前筛选、排序导出圈速清单。个人纪录／履历可直达，双击或 Enter 操作所选圈；按需节奏图定位来源圈，连续圈段可预览并选择最快 3／5 圈，遇缺圈及采样断开即中断。

### 给下一次练习一个重点

- LMU 可根据已记录圈生成训练优先级，保存本次训练目标。
- EVO 可在“圈速总览 → 练习工具”设置当前窗口的目标圈速，也可直接使用所选有效圈的原始圈速作为目标，统计当前筛选及所选可用圈的达标数量；一键选中达标或未达标圈，再继续对比或导出，不作条件校正。“导出所选圈清单”支持任意数量的所选圈事实，保留无效／未知状态；不含完整遥测。
- EVO 圈速节奏图可显示当前目标虚线，悬停查看距目标差值；缺圈与无效圈保持断线，目标清除后恢复普通图。节奏图和 LMU 履历图支持方向键浏览、Home／End 定位和 Enter 选择；EVO 图表模式收起底部操作，返回列表后恢复。
- 赛事复盘保留赛道、车辆组别、车型、阶段、参赛方式、时间范围、比赛成绩和收藏八项筛选，搜索、排序和自定义视图照常可用。
- 结合车型、燃油、轮胎、天气及已知条件，观察练习进步。

### 持续积累个人纪录

- 两款游戏均支持个人最快圈与纪录履历：LMU 按布局／车辆组别区分，EVO 按布局／具体车型区分。
- EVO 纪录详情只显示已有数据，省去未知占位与重复车型名；宽窗口并排展示车辆／赛道照片，窄窗口自动纵排，下接输入曲线。
- 生成圈速单、比赛日志与个人战绩卡；LMU 另支持已确认的同组领奖台和游戏结果 XML 只读关联。
- LMU 赛道指南与车型图鉴收录 20 条赛道、36 台车型，包括印第安纳波利斯、沃金谷、IC 组 Garage 56 Camaro 和四台 GTE 赛车。
- EVO 车型图库支持品牌／类别筛选与双车并排比较，保留已选车型和浏览位置。赛道卡展示已核实布局与可用官方线路图，图片可按需下载到本机。

### 从视频回看油刹 · 实验功能

- LMU 模式下，对本地视频手动标定后提取估算油刹曲线，并可与历史圈作条件受限的对比。
- 结果与原生纪录分开保存，需要本机 FFmpeg；详见[视频分析](docs/VIDEO_ANALYSIS.md)。

## 下载安装

**Mac** · 下载 [Apple Silicon DMG](https://github.com/MarkYang44/LMU-Stintrix/releases/download/v0.4.12/LMU-Stintrix-v0.4.12-macos-arm64.dmg) 或 [应用 ZIP](https://github.com/MarkYang44/LMU-Stintrix/releases/download/v0.4.12/LMU-Stintrix-v0.4.12-macos-arm64.zip)，将 **LMU-Stintrix.app** 拖入“应用程序”。当前版本使用临时签名，未经 Apple 公证，首次打开请参阅 [Mac 使用说明](docs/MACOS.md)。

**Windows**

1. [直接下载 Windows x64 ZIP](https://github.com/MarkYang44/LMU-Stintrix/releases/download/v0.4.12/LMU-Stintrix-v0.4.12-windows-x64.zip)。
2. 将整个压缩包解压到可写文件夹。
3. 双击 **`LMU-Stintrix.exe`**。

请保留 EXE 旁的 `_internal`，移动程序时一起移动整个文件夹。更新时保留自己的 `data/` 和设置。

两个平台均无需安装 Python，可使用 [SHA256SUMS.txt](https://github.com/MarkYang44/LMU-Stintrix/releases/download/v0.4.12/SHA256SUMS.txt) 核对下载文件。

<details>
<summary>从源码运行</summary>

通过 **Code → Download ZIP** 下载源码，或克隆仓库。解压后先运行 `Setup.cmd`，再运行 `Start.cmd`。

源码环境使用带 Tcl/Tk 的 **Python 3.13 x64**。配置脚本可通过 winget 安装 Python，并准备固定依赖版本的本地环境；首次配置需要联网。配置与故障排查见[使用说明](docs/USAGE.md)。

</details>

## 快速开始

**Mac** · 选择对应游戏，在**赛事复盘**中导入 Windows 赛事包或文件夹，打开赛事查看圈速，或选取两圈进行对比。

**Windows**

1. 打开 Stintrix，在左上角标志下方选择 **LMU** 或 **AC EVO**。LMU 需在游戏中开启 **Settings → Gameplay → Enable Plugins**。
2. 点击**启动记录**；侧栏底部的 **中文 / EN** 可切换菜单语言。
3. 使用窗口或无边框窗口模式进入赛道。
4. 驾驶排位／计时赛或正赛，收到支持的驾驶数据后自动录制。练习赛默认不记录，可在**设置**中开启。
5. 结束后进入**赛事复盘**，查看记录或选择完整圈进行对比。

点击**停止并保存**会隐藏 HUD，并在后台完整保存。切换游戏时会正常关闭当前 HUD，等待待处理任务完成后打开所选模式。想先体验 LMU 界面，可使用**演示模式**或 `Demo.cmd`，无需连接游戏。

## 兼容性与数据来源

- **适用平台** · Windows 10 / 11 x64 支持实时记录和分析，搭载 Apple Silicon 的 macOS 13 及以上版本支持离线分析。Windows 上运行游戏还需满足对应游戏的系统要求。
- **LMU 实时数据** · 通过随附的 [pyLMUSharedMemory SDK](THIRD_PARTY_NOTICES.md#pylmusharedmemory) 读取原生 `LMU_Data` 共享内存。
- **EVO 实时数据** · 只读连接 `Local\acevo_pmf_*` 共享内存，物理与仪表输入分别保留；接口缺少的时钟、条件和成绩留空。
- **历史数据** · 两款游戏分别保存 Stintrix 记录与赛事包；原生 `.duckdb`、游戏结果 XML 导入属于 LMU 功能，另一游戏的赛事包需切换模式后导入。
- **字段与显示** · 可用通道取决于游戏 / SDK 版本和记录来源；位置回放需要已记录坐标。独占全屏可能遮住桌面 HUD。

EVO 个人纪录与 A/B 对比只使用已观测到完整有效边界、带游戏计时的圈；缺少证据的旧记录仍可读取，不自动补造成有效圈。**更多操作 → 完整记录管理**可按布局搜索、整理备注、管理赛事包并选择有效圈。报告任务可直接定位所选赛事，并保留报告列表原筛选。EVO 支持最快圈及 A/B 指定有效圈 CSV 直出，完整字段与采样保留。条件训练、实时参考圈、官方成绩与附加车辆面板仍属于 LMU 功能。详见[适配范围](docs/SIMULATORS.md)。

圈速单和比赛日志可使用内置兼容生成器；个人战绩卡使用所选游戏的标识和匹配图片，EVO 展示已有圈记录信息，避免套用缺失的 LMU 条件。复用 RaceCom 原版引擎需自行在本机配置，发布包不附带该第三方引擎。EVO 图片按需从游戏或赛道运营方官方来源下载，不随源码或发行包分发。详见[素材与来源声明](THIRD_PARTY_NOTICES.md#evo-official-artwork-and-svg-rendering)。

## 项目状态

项目持续开发中。EVO 已验证合成共享内存、保存往返与界面工作流，安装版本的实机驾驶验收仍待完成。视频提取仍为实验功能，输出属于估算。改动见[发布说明](docs/RELEASE_NOTES.md)，已打包版本见 [Releases](https://github.com/MarkYang44/LMU-Stintrix/releases)。

## 数据与隐私

报告在本地生成，程序不会自动上传遥测。分享导出文件前请检查姓名和日期。LMU 新保存的对比页只包含图中各圈，始终保留基准圈。文件仍含完整样本、车手、车辆与时间，请核对勾选范围。旧页面请从原始记录重新生成后再分享。详见[隐私与迁移](docs/PRIVACY.md)。

## 使用文档

详细文档目前以中文为主。

| 文档 | 内容 |
| --- | --- |
| [使用说明](docs/USAGE.md) | HUD 操作、录制、复盘与故障排查 |
| [LMU 与 AC EVO](docs/SIMULATORS.md) | 游戏切换、适配范围、数据隔离与 EVO 配置 |
| [架构说明](docs/ARCHITECTURE.md) | 模块职责与开发边界 |
| [性能说明](docs/PERFORMANCE.md) | 实测数据、测试场景与取舍 |
| [无损存储](docs/STORAGE_OPTIMIZATION.md) | 存储格式、CSV 恢复与赛事归档 |
| [数据处理](docs/DATA_PROCESSING.md) | 分析流程、训练复用、实测耗时与精度保护 |
| [视频分析](docs/VIDEO_ANALYSIS.md) | 标定、工具要求、对比方式与精度边界 |
| [隐私说明](docs/PRIVACY.md) | 本地数据、分享与迁移 |

## 开发

使用带 Tcl/Tk 的 **Windows x64 / Python 3.13** 环境，在已配置的源码目录运行：

```powershell
.\Setup.cmd -BuildTools
.venv\Scripts\python.exe tools/run_tests.py
.venv\Scripts\python.exe tools/build.py --no-checksums
```

维护与验证流程见[架构说明](docs/ARCHITECTURE.md)和[发布流程](docs/RELEASE.md)。

日常验证默认只选少量基础检查及本次改动相关用例；`--plan` 查看范围，`--tests <用例>` 精确指定，`--full` 才运行完整历史测试。详见[测试策略](docs/TESTING.md)。仅在准备发布时构建便携 ZIP。

## 许可证与致谢

项目采用 [MIT 许可证](LICENSE)，第三方代码与素材归属见[第三方声明](THIRD_PARTY_NOTICES.md)。

LMU Stintrix 是独立社区项目，与 Studio 397、Motorsport Games、KUNOS Simulazioni、505 Games 无隶属或官方背书关系。Le Mans Ultimate、Assetto Corsa EVO 及文中其他名称的权利归各自所有者。
