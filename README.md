# Kindle 8 AI 万能墨水屏画布（AI 天气早报 · 实时画框 · 机内网页配置）

把一台闲置的 **Kindle 第 8 代（`600×800` / 固件 `5.16.2.1.1`）** 改造成一台**脱离电脑、0 元云端 24 小时自动更新、支持手机/机内网页改配置**的 AI 墨水屏艺术画框与《今日墨报》新闻看板！

---

## 📚 完整保姆级教程目录

按顺序阅读下面 4 篇专题文档，从零到完全体一步步照做即可（所有真实踩过的坑都已标注避雷）：

1. **[第 1 篇：Kindle 8（5.16.2.1.1）离线越狱与 KUAL 安装保姆级指南](guides/01-kindle-jailbreak.md)**  
   *涵盖 `armel` 软浮点版本避坑、`LanguageBreak` 离线越狱、防弹窗静音文件、`Universal Hotfix` + `PEKI` 装 KUAL、40 秒硬重启自救法。*
2. **[第 2 篇：给 Kindle 装上「万能画布」与手机/机内网页配置后台](guides/02-kindle-web-control.md)**  
   *涵盖前后端解耦架构、KUAL 秒切源与玩法、静态 ARM `busybox` 搭建 8888 网页配置后台、0 白屏/0 卡死省电方案。*
3. **[第 3 篇：0 元 GitHub 云端部署 — 关掉电脑也能 24 小时自动换天气与 AI 热点早报](guides/03-github-cloud-auto.md)**  
   *涵盖免费 GitHub Actions + GitHub Pages 自动部署、免费 Gemini（`AQ.` 新版 Key）+ 免费 FLUX 组合、Cloudflare Pages 加速、自有 Linux 云服务器一键部署与场景扩展指南。*
4. **[番外篇：Kindle 8 AI 墨水屏艺术工坊（照片美化 / AI 看图配台词 / AI 风格重绘）](guides/04-ai-photo-studio.md)**  
   *涵盖 6 大墨水屏大师滤镜 × 6 套海报模板、AI 看图写王家卫台词、8 大流派 AI 风格重绘、一句话 AI 绘图与批量相册转换。*

---

## ⚡ 项目目录一览

```text
kindle-ai-canvas/
├── guides/                        # 4 篇完整中文保姆级教程文档
├── kindle-extension/aicanvas/     # Kindle 端 KUAL 插件 + 内置 8888 网页后台
├── generator/                     # 模块化 AI 内容引擎（天气 / 热点新闻 / 艺术画框 / 文学时钟）
├── .github/workflows/             # GitHub Actions 每小时免费云端定时任务
├── docs/                          # GitHub Pages 托管目录（自动输出 display/art/dashboard/clock.png）
├── convert_photo.py               # 照片转 600×800 墨水屏艺术 PNG 引擎
├── local_server.py                # 本地测试服务器 + /studio AI 艺术工坊网页
└── deploy_vps.sh                  # 自有 Linux 云服务器（阿里云/腾讯云）一键部署脚本
```
