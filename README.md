<div align="center">

# ⚡ nq-render

**NodeQuality 原始数据本地渲染 · 高清出图 · 一键上传图床生成 Markdown**

[![Release](https://img.shields.io/github/v/release/se-tang/nq-render?style=flat-square&color=4ab118&label=Release)](https://github.com/se-tang/nq-render/releases/latest)
[![Platform](https://img.shields.io/badge/Platform-Windows-0078d6?style=flat-square)](https://github.com/se-tang/nq-render/releases/latest)
[![ImgBed](https://img.shields.io/badge/ImgBed-CloudFlare--ImgBed%20%7C%20NodeImage-f38020?style=flat-square)](https://github.com/MarSeventh/CloudFlare-ImgBed)

</div>

> 💡 **为什么做这个项目？**
> 因为 [NodeQuality](https://nodequality.com/) 脚本复制出来的图片链接时而失效、显示 **404**，所以做了这个小工具：直接拉取原始测试数据并在本地渲染成高清图片，彻底告别图床挂图烦恼。

---

## ✨ 核心功能

- 🔗 **粘贴即渲染**：填入 NodeQuality 测试链接，直接将原始数据在本地逐字符还原为高清终端图片。
- 📥 **本地自由下载**：渲染完成后可直接下载保存为本地 PNG 图片，随取随用。
- ☁️ **一键上传图床 & 复制 Markdown**：内置对接 **[CloudFlare-ImgBed](https://github.com/MarSeventh/CloudFlare-ImgBed)**（可在 Cloudflare 上免费部署）与 **[NodeImage](https://www.nodeimage.com/)** 图床，一键按顺序上传全部图片并自动复制 Markdown 代码（支持纯图片 / 带标题 / NodeSeek `tabs` 折叠格式），直接粘贴发布博文。
- 🧹 **零垃圾残留**：纯内存本地预览，关闭标签页即释放，不在本地堆积临时文件。

## 🚀 快速开始

1. 前往右侧 **[📦 Releases 发行版](https://github.com/se-tang/nq-render/releases/latest)** 下载 `NodeQuality-Report-win64.exe`，双击直接运行（免安装）。
2. 如需自动上传图床，点击软件内 **「⚙ 图床设置」**，选择图床类型（[CloudFlare-ImgBed](https://github.com/MarSeventh/CloudFlare-ImgBed) 或 [NodeImage](https://www.nodeimage.com/)）并填入对应地址 / API Key，点击 **「测试连接」** 后保存。
3. 粘贴 NodeQuality 测试链接 → 点击 **「▶ 生成并打开报告」** → 选择 **「下载图片」** 或 **「☁ 上传图床并复制 Markdown」** 即可发布！

## 🙏 致谢

- 💡 感谢 **[sealee](https://me.niubi.online/)** 提供的项目思路与启发
- 🌐 感谢 **[NodeQuality](https://nodequality.com/)**、**[CloudFlare-ImgBed](https://github.com/MarSeventh/CloudFlare-ImgBed)** 与 **[NodeImage](https://www.nodeimage.com/)**
