# nq-render（NodeQuality 报告生成器）

将 [NodeQuality](https://nodequality.com/) 测评报告原始 ANSI 数据逐字符还原为高保真终端页面，支持**导出高清 PNG 图片**以及**一键上传至 [CloudFlare-ImgBed](https://github.com/MarSeventh/CloudFlare-ImgBed) 图床并自动按顺序生成可粘贴的 Markdown**。

## ✨ 功能特点

- **开箱即用**：直接下载仓库中的单文件 [`NodeQuality报告生成器.exe`](./NodeQuality报告生成器.exe) 双击即可运行，无需安装 Python 或任何依赖。
- **纯内存预览、零垃圾残留**：ZIP 原始数据在内存解包，本地 HTTP 服务从内存直接渲染预览，关闭浏览器标签页即释放，不在硬盘留下临时文件。
- **高保真对齐渲染**：逐字符解析 ANSI 转义与退格覆盖，采用等宽原生粗体字体栈，三网回程路由色块与列宽像素级对齐。
- **内置图床上传 & 一键复制 Markdown**：
  - 支持在桌面软件中配置 `CloudFlare-ImgBed` 图床（支持 `API Token` 与 `authCode` 两种鉴权）；
  - 点击「测试连接」验证连通性后，自动拉取并仅展示该图床实际启用的上传渠道（`uploadChannel`）；
  - 报告页点击「☁ 上传图床并复制 Markdown」，自动按 Tab 顺序生成高清 PNG 并逐张上传，完成后自动复制 Markdown 到剪贴板，支持「纯图片」与「带小节标题」两种格式切换。

## 🚀 快速使用（Windows）

1. 前往右侧 **[Releases 发行版](https://github.com/se-tang/nq-render/releases/latest)**（或直接在本仓库文件列表）下载 **`NodeQuality报告生成器.exe`**。
2. 双击运行，粘贴 NodeQuality 报告链接（如 `https://nodequality.com/r/xxxxxxxx`）或 32 位 Token。
3. 如需自动上传图床，点击界面上的 **「⚙ 图床设置」**：
   - 填写你的 `CloudFlare-ImgBed` 图床地址与 `API Token`（或 `authCode`）；
   - 点击 **「测试连接」**，通过后选择可用的上传渠道并保存（配置仅保存在程序同目录 `imgbed_config.json` 中）。
4. 点击 **「▶ 生成并打开报告」**，在打开的浏览器页面中点击 **「☁ 上传图床并复制 Markdown」**（或 **「下载图片」**）即可。

## 🛠 源码运行与自行打包

本项目仅依赖 Python 3.10+ 标准库（`tkinter`、`urllib`、`zipfile`、`http.server` 等），**零第三方运行时依赖**：

```bash
# 直接启动桌面界面
python nq_extract.py

# 或通过命令行导出离线 HTML
python nq_extract.py https://nodequality.com/r/xxxxxxxx --html
```

使用 PyInstaller 打包为单文件无黑框 `.exe`：

```powershell
pyinstaller --noconfirm --onefile --windowed --name "NodeQuality报告生成器" `
  --icon "app_icon.ico" `
  --add-data "image_gen.js;." `
  --add-data "app_icon.ico;." `
  --hidden-import nq_gui --exclude-module PIL --exclude-module numpy `
  nq_extract.py
```

## 📄 字体与版权说明

本项目**不包含、不分发任何商业字体文件**，仅在样式中按名称引用开源字体（`Noto Sans Mono CJK SC` / `Sarasa Mono SC` / `Source Han Mono SC`，SIL OFL-1.1）与用户操作系统本地自带字体（`Consolas`、`SF Mono`、`Menlo`、`NSimSun`、`Microsoft YaHei UI`）。
