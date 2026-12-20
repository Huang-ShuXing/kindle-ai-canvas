# Kindle 8 AI 万能墨水屏画册（5 页翻页画报 · A 股看板 · 触控翻页 · 0 元云端自动更新）

> **语言 / Language**：🇨🇳 **中文** | [🇺🇸 English](README.en.md)

把一台闲置的 **Kindle 第 8 代（`600×800` / 固件 `5.16.2.1.1`）** 改造成一台**脱离电脑、0 元云端自动更新、本地离线缓存多页画报、支持屏幕直接左右点按翻页与手机网页遥控**的 AI 墨水屏艺术画册与《今日墨报》桌面看板！

---

## 🖼️ 真实渲染效果展示（每小时云端实时更新）

以下 5 张图片均为本项目通过 **2x Headless Chrome Bento 排版引擎 + 16 级灰阶 Floyd-Steinberg 抖动**直接渲染出的 `600×800` 8-bit 灰度实机画报（已针对 Kindle 顶部原生状态栏预留 40px 安全区，并优化了 167ppi 墨水屏防黑墨扩散对比度）：

| P1 · 今日墨报封面 (`deck_1.png`) | P2 · 深度续刊 (`deck_2.png`) | P3 · AI 每日画框 (`deck_3.png`) | P4 · AI 文学时钟 (`deck_4.png`) | P5 · A 股行情看板 (`deck_5.png`) |
| :---: | :---: | :---: | :---: | :---: |
| ![Page 1 Daily Brief](docs/deck_1.png) | ![Page 2 Deep Dive](docs/deck_2.png) | ![Page 3 AI Art Frame](docs/deck_3.png) | ![Page 4 Literary Clock](docs/deck_4.png) | ![Page 5 A-Share Board](docs/deck_5.png) |
| 浅灰护眼天气卡 + AI 精选热点 Top 5 | AI 趋势雷达 + 延伸热点 `#06–#10` | 免费 FLUX 实时水墨/版画 + AI 题诗 | 杂志风大字时钟 + 实时氛围微散文 | 上证20日走势 + 宽基指数 + 自选股 + 行业风向 + AI 复盘 |

<details>
<summary>🎨 点击展开：AI 艺术工坊照片精修 & 5 套探索版式预览</summary>

| 照片精修工坊 (`photo_studio.png`) | 瑞士网格风 (`style_A`) | 复古纽约时报 (`style_B`) | 新中式画报 (`style_D`) | 极简分栏 (`style_E`) |
| :---: | :---: | :---: | :---: | :---: |
| ![Photo Studio](docs/showcase/photo_studio.png) | ![Style A](docs/showcase/style_A_swiss.png) | ![Style B](docs/showcase/style_B_nyt.png) | ![Style D](docs/showcase/style_D_oriental.png) | ![Style E](docs/showcase/style_E_splitnoir.png) |

</details>

---

## ✨ 核心特性（v3.0）

* **📖 全能多页电子画册 + 3 大深度连载专栏（各动态 1～5 页）**：云端每次生成 5 页常驻画报（今日墨报、深度续刊、AI 画框、文学时钟、A 股看板）+ **3 套可翻页长文专栏**：① **热点深度专题**（`deep_*.png`）、② **GitHub AI 热门项目解读**（`gh_*.png`）、③ **AI 商业产品拆解与国人落地方案**（`biz_*.png`）。每套专栏独立持久化——**有新爆点自动换新，无新内容则完整维持上一期**；Kindle 按 `deck.txt` 定时批量下载到本地离线翻页。
* **👆 独占式屏幕触控翻页（零误触底层主页）**：内置专为 Kindle 8（`armel` 软浮点 / Linux 3.0.35）编译的 36 KB 静态 C 程序 `touch_flip`，通过 `EVIOCGRAB` 独占触摸屏，彻底阻止点击穿透到 `lab126_gui` 误触主页，同时不影响侧边物理电源键。
* **⏯ 手动触发本地离线轮播**：默认停在第 1 张，轻点屏幕正中间（或手机遥控点一下）即可随时开启/暂停本地 4 页自动循环播放（默认每 5 分钟切一页，全程不开 Wi-Fi）。
* **📱 8888 端口手机/机内遥控后台**：内嵌静态 ARM `busybox httpd` + 纯 POSIX CGI，自动放行 Kindle `iptables` 8888 端口；同一 Wi-Fi 下用手机浏览器即可**上下翻页、直达 1/2/3/4 页、开关轮播、一键同步云端新图、修改配置**。
* **☁️ 永久 0 元无服务器运行**：GitHub Actions（北京时间 `06:00–00:00` 每小时自动生成，`01:00–05:59` 夜间静默）+ GitHub Pages 托管 + 免费 Open-Meteo 天气 + 免费多源 RSS + 免费 Gemini 2.5 Flash + 免费 Pollinations FLUX。

### 👆 Kindle 屏幕触控手势速查

启动 **KUAL → AI Canvas → `Start 4-Page Deck (Battery + Touch Flip)`** 后：

| 手势操作 | 功能效果 |
| :--- | :--- |
| **点屏幕右半边** / **向左滑动** | 下一页（`1 → 2 → 3 → 4 → 1` 离线秒切） |
| **点屏幕左半边** / **向右滑动** | 上一页 |
| **点屏幕正中间** | 开启 / 暂停**本地离线自动轮播**（底部弹出状态提示） |
| **点屏幕最顶部（状态栏区域）** | 安全退出画册模式并释放触控，立即恢复正常 Kindle 操作 |

---

## 📚 完整保姆级教程目录

按顺序阅读下面 4 篇专题文档，从零到完全体一步步照做即可（所有真实踩过的坑都已标注避雷）：

1. **[第 1 篇：Kindle 8（5.16.2.1.1）离线越狱与 KUAL 安装保姆级指南](guides/01-kindle-jailbreak.md)** ([English](guides/en/01-kindle-jailbreak.md))  
   *涵盖 `armel` 软浮点版本避坑、`LanguageBreak` 离线越狱、防弹窗静音文件、`Universal Hotfix` + `PEKI` 装 KUAL、40 秒硬重启自救法。*
2. **[第 2 篇：给 Kindle 装上「4 页翻页画册」、触控翻页与 8888 手机遥控后台](guides/02-kindle-web-control.md)** ([English](guides/en/02-kindle-web-control.md))  
   *涵盖本地缓存多页翻页架构、`touch_flip` 触控独占原理、离线轮播、KUAL 新版菜单、静态 ARM `busybox` 搭建 8888 手机遥控器与 0 白屏省电机制。*
3. **[第 3 篇：0 元 GitHub 云端部署 — 关掉电脑也能自动更新 4 页 AI 画报](guides/03-github-cloud-auto.md)** ([English](guides/en/03-github-cloud-auto.md))  
   *涵盖免费 GitHub Actions + GitHub Pages 自动生成 4 页画报、夜间静默策略、免费 Gemini（`AQ.` 新版 Key）+ 免费 FLUX 组合、ARM 触控工具自动编译、加速与自有服务器部署。*
4. **[番外篇：Kindle 8 AI 墨水屏艺术工坊（照片美化 / AI 看图配台词 / AI 风格重绘）](guides/04-ai-photo-studio.md)** ([English](guides/en/04-ai-photo-studio.md))  
   *涵盖 6 大墨水屏大师滤镜 × 6 套海报模板、AI 看图写王家卫台词、8 大流派 AI 风格重绘、一句话 AI 绘图与批量相册转换。*

---

## ⚡ 项目目录一览

```text
kindle-ai-canvas/
├── README.md / README.en.md           # 中英双语主页与实时渲染效果展示
├── guides/                            # 4 篇中文保姆级教程文档
│   └── en/                            # 4 篇完整英文版教程文档
├── kindle-extension/aicanvas/         # Kindle 端 KUAL 插件（直接拷入 extensions/）
│   ├── bin/
│   │   ├── aicanvas.sh                # 同步缓存 / 离线翻页 / 轮播 / 网页服务核心脚本
│   │   ├── touch_flip                 # 36KB 静态 armel 独占触控翻页程序
│   │   └── busybox                    # 静态 ARM BusyBox（内置 httpd）
│   ├── src/touch_flip.c               # 触控翻页程序 C 源码（EVIOCGRAB）
│   └── web/cgi-bin/config.cgi         # 8888 端口手机/机内遥控器 + 配置中心
├── generator/                         # 模块化 AI 内容与 2x Chrome 渲染引擎
│   └── scenes/                        # dashboard / news_more / art_frame / literary_clock
├── .github/workflows/
│   ├── update-kindle.yml              # 白天每小时云端自动生成 4 页画报（夜间静默）
│   └── build-kindle-helper.yml        # 自动交叉编译 Kindle 8 armel 触控程序
├── docs/                              # GitHub Pages 托管目录（deck_1~4.png + deck.txt）
├── convert_photo.py                   # 照片转 600×800 墨水屏艺术 PNG 引擎
├── local_server.py                    # 本地测试服务器 + /studio AI 艺术工坊网页
└── deploy_vps.sh                      # 自有 Linux 云服务器一键部署脚本
```
