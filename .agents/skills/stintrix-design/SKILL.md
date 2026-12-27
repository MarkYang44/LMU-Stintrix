---
name: stintrix-design
description: 为 LMU-Stintrix 新建、修改或审查控制中心、离线指南、遥测与对比报告页面时，先读设计规范，再用真实渲染和多宽度截图修复布局。纯数据层任务无需触发。
---

# Stintrix 页面开发

1. 在仓库根执行 `.venv/Scripts/python.exe tools/visual_review.py --brief`，读完 DESIGN.md 和 src/design_tokens.py 才改页面。识别目标页面、共享控件、交互状态与数据保护边界。macOS 用 .venv/bin/python。
2. 用真实 Tk 控件或离线模板实现，优先复用共享 token。保留终末地亮黄色主色和橄榄色选中态，蓝色仅用于数据语义或原有素材。保留中英文、深浅主题、键盘、过滤、选择、滚动、离线资源与数据精度。没有接口的设备不要伪造功能。
3. 开发依赖只用于验收。若缺包，执行 `python -m pip install --target _local/design-tools playwright`。默认使用系统 Edge 或 Chrome，缺少浏览器时在开发环境安装 Playwright Chromium。Tk 需要桌面会话和 Pillow。按 AGENTS.md 对相关用例先 --plan 再串行运行。
4. 执行 `.venv/Scripts/python.exe tools/visual_review.py`。默认串行跑控制中心与离线页面。局部修复用 `--only native` 或 `--only web`。新增页面先为它添加真实入口和代表性合成数据。桌面程序验实际支持的桌面、窄窗口，浏览器以 1440×900、820×1024、390×844 三档验收。只测浏览器不代表原生移动应用。
5. 打开 _local/visual-review 下本轮报告和 PNG，看桌面、手机、平板，核对长文字、焦点、图像、数值、图表、层级、对齐、节奏和留白。自动检查通过不代替看图。禁止上传私人数据或覆盖用户报告。
6. 遇到溢出、按钮错位、空白、层次或遮挡问题，直接修复源组件或 token，重新渲染受影响场景并打开新图复审。不要为过检查放宽断言或只改截图。连续两轮未解决先定位布局约束或环境，再尝试其他方案。不能渲染或仍有问题时明确标记未通过。交付说明验证范围、证据路径和遗留限制。
