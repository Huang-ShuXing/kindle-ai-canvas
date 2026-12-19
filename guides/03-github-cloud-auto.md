# 第 3 篇：0 元 GitHub 云端部署 — 关掉电脑也能自动更新 4 页 AI 画报

> **语言 / Language**：🇨🇳 **中文** | [🇺🇸 English](en/03-github-cloud-auto.md) | [🏠 返回主页](../README.md)

利用 **GitHub Actions（免费云端定时算力）+ GitHub Pages（免费静态托管）+ 免费 Gemini & FLUX**，无需买服务器、无需开电脑，Kindle 每天白天每小时自动同步最新 **4 页杂志级墨水屏画报**，夜间自动静默省电！

---

## 一、 云端全自动运转流程

```mermaid
flowchart TD
    T["⏰ 白天每小时整点触发<br/>(北京时间 06:00–00:00，夜间 01:00–05:59 静默)"] --> F1["抓取实时天气<br/>(Open-Meteo 免费免Key)"]
    T --> F2["抓取多源实时热点新闻<br/>(36氪 / 少数派 / BBC中文 / IT之家 / HN 交错抓取)"]
    F1 & F2 --> AI["🧠 免费 Gemini 2.5 Flash + 免费 FLUX<br/>策展 10 条热点 + AI 趋势雷达 + 水墨/版画 + 文学微散文"]
    AI --> R["🖼️ 2x Headless Chrome + E-Ink 灰度抖动<br/>输出 deck_1.png ~ deck_4.png + deck.txt 清单"]
    R --> P["☁️ 自动提交至 docs/ 发布到 GitHub Pages"]
    P --> K["📖 Kindle 8 定时批量下载到本地 cache/ 并展示第 1 页"]
```

### 云端自动产出的 4 页画报一览

| 页面 | 文件名 | 视觉引擎 & 内容说明 |
| :--- | :--- | :--- |
| **第 1 页（默认封面）** | `deck_1.png` / `dashboard.png` / `display.png` | 2x Chrome Bento 卡片排版：40px 顶部状态栏安全区 + 日期卡 + 浅纸灰护眼天气卡 + AI 精选热点 Top 5 + 今日一言 |
| **第 2 页（深度续刊）** | `deck_2.png` / `news2.png` | 2x Chrome Bento 续刊：AI 趋势雷达关键词卡片 + 非重复延伸热点 `#06–#10` + 延伸思考 |
| **第 3 页（AI 画框）** | `deck_3.png` / `art.png` | 免费 Pollinations FLUX 结合当前天气与时分实时作画 + 16 级灰阶抖动 + AI 诗意题跋（内置水墨山水兜底） |
| **第 4 页（文学时钟）** | `deck_4.png` / `clock.png` | 2x Chrome 杂志风大字时钟 + 实时氛围标签 + AI 散文诗片段 + 时间格言 |

---

## 二、 4 步极简上线清单（全程 5 分钟）

### 第 1 步：准备免费 AI API Key（无需绑结算账号）
1. 打开 **[Google AI Studio](https://aistudio.google.com/apikey)**，用 Google 账号登录，点击 **Create API Key**。
   > 💡 2026 年起 Google AI Studio 新生成的 Key 为 **`AQ.` 开头**（不再是旧的 `AIza`），完全正常，直接配合 `https://generativelanguage.googleapis.com/v1beta` 使用即可。
2. **零元免费组合说明**：
   * **文字策展 / 视觉看图 / 文学时钟**：免费 **`gemini-2.5-flash`**（已内置 `gemini-2.5-flash-lite` / `gemini-2.0-flash` 自动降级防限流）。
   * **AI 绘画**：默认使用免 Key 免费的 **`pollinations`（FLUX / Turbo 双模型自动重试）**，不会触发 Gemini 生图付费限额。

---

### 第 2 步：Fork 或推送代码到你的 GitHub 公开仓库
1. 在 GitHub 上直接 Fork 本仓库，或新建公开仓库 `kindle-ai-canvas` 并推送代码。
2. 项目根目录 `.gitignore` 已忽略本地 `.env`，**切勿提交任何私密 API Key**。

---

### 第 3 步：配置 GitHub Secrets 与开启 Pages
1. 进入仓库 **`Settings → Secrets and variables → Actions → New repository secret`**，添加：
   | Secret 名称 | 填写内容 | 是否必填 |
   | :--- | :--- | :--- |
   | `AI_API_KEY` | 你的 Gemini Key（`AQ....`） | ✅ 必填（不填则自动降级为原始新闻直出） |
   | `CITY` | 你所在的城市（如 `广州`、`上海`、`北京`） | ✅ 建议填（默认上海） |
   | `SCENE` | `dashboard`（默认封面为今日墨报）或 `auto`（按时段自动切换） | 可选（默认 `dashboard`） |
   | `ART_STYLE` | 自定义第 3 页 AI 画框的艺术风格偏好 | 可选 |

2. **开启 GitHub Pages**：
   进入仓库 **`Settings → Pages`** → Branch 选 **`main`**、目录选 **`/docs`** → 点 **Save**。
   生效后你的云端 4 页清单与图片地址为：
   * 4 页画册清单：`https://<你的用户名>.github.io/kindle-ai-canvas/deck.txt`
   * 第 1~4 页画报：`https://<你的用户名>.github.io/kindle-ai-canvas/deck_1.png` ～ `deck_4.png`

3. **手动触发首次运行验证**：
   进入仓库顶部 **`Actions`** → 点 **`Update Kindle AI Weather & Hot News`** → 点 **`Run workflow`**。
   约 40~60 秒变绿 ✅ 后，4 页画报即刻上线！

   > 💡 附带工作流 **`Build Kindle ARM Touch Helper (armel)`**：当你修改了 `kindle-extension/aicanvas/src/touch_flip.c` 并推送时，GitHub Actions 会自动用 `ziglang` 交叉编译出新的 36 KB Kindle 8 触控程序并提交回 `bin/touch_flip`，本地无需安装任何 C 交叉编译环境！

---

### 第 4 步：在 Kindle 上开启 4 页云端画册
1. 打开 Kindle 的 8888 网页控制台（`http://<KindleIP>:8888/cgi-bin/config.cgi`）：
   * **图片来源模式**：选 **`GitHub Pages (免费云端 4 页画册)`**
   * **GitHub 用户名**：填你的用户名，**仓库名** 填 `kindle-ai-canvas`
   * **云端同步间隔**：填 `60` 分钟 → 点 **「保存并立刻同步4张图」**
2. 回到 Kindle KUAL 点 **`Start 4-Page Deck (Battery + Touch Flip)`**，**关掉电脑，尽情享受全自动离线翻页 AI 画报！**

---

## 三、 进阶扩展：自定义更新频率 / 自有云服务器 / 新增页面

* **调整更新时段**：编辑 `.github/workflows/update-kindle.yml` 中的 `cron` 表达式即可（当前为 `0 0-16,22,23 * * *`，对应北京时间 `06:00–00:00` 每小时一次，`01:00–05:59` 夜间静默）。
* **自有 Linux 云服务器部署**：运行项目附带的 `chmod +x deploy_vps.sh && ./deploy_vps.sh`，自动配好每小时 `crontab` 和静态 HTTP 服务。
* **5 分钟增加第 5 页新玩法**（如每日单词 / 倒数日 / 股票看板 / 四格漫画）：
  1. 在 `generator/scenes/` 下新建场景渲染文件，返回 `600×800` 的 `PIL.Image`；
  2. 在 `generator/scenes/__init__.py` 的 `SCENES` 和 `generator/main.py` 的 `DECK_ORDER` 中注册一行，`git push` 后云端与 Kindle 端自动识别并加入翻页队列！
