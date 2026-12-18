# 第 3 篇：0 元 GitHub 云端部署 — 关掉电脑也能 24 小时自动换天气与 AI 热点早报

电脑不可能天天 24 小时开机。利用 **GitHub Actions（免费定时云端算力）+ GitHub Pages（免费静态图床）+ 免费 Gemini & FLUX**，可以实现 **永久 0 元、不用买服务器、电脑关机后 Kindle 照样每小时自动换画**！

---

## 一、 云端全自动运转流程

```mermaid
flowchart TD
    T["⏰ 每小时整点自动触发<br/>(GitHub Actions Cron)"] --> F1["抓取实时天气<br/>(Open-Meteo 免费免Key)"]
    T --> F2["抓取实时热点新闻<br/>(36氪 / 少数派 / BBC中文 / IT之家 / HN)"]
    F1 & F2 --> AI["🧠 免费 Gemini 2.5 Flash<br/>提炼 5 条今日热点 + 穿衣建议 + 今日一言"]
    AI --> R["🖼️ 渲染 4 张 600×800 8-bit 灰度 PNG<br/>display.png / dashboard.png / art.png / clock.png"]
    R --> P["☁️ 自动推送到 docs/ 发布至 GitHub Pages"]
    P --> K["📖 Kindle 8 定时自动唤醒拉图刷屏"]
```

---

## 二、 4 步极简上线清单（全程 5 分钟）

### 第 1 步：准备免费 AI API Key（无需绑结算账号）
1. 打开 **[Google AI Studio](https://aistudio.google.com/apikey)**，用 Google 账号登录，点击 **Create API Key**。
   > 💡 2026 年起 Google AI Studio 新生成的 Key 统一为 **`AQ.` 开头**（不再是旧的 `AIza`），完全正常，直接可用 `https://generativelanguage.googleapis.com/v1beta`。
2. **零元白嫖架构说明**：
   * **文字早报 / 视觉看图 / 文学时钟**：使用免费的 **`gemini-2.5-flash`**（脚本已内置 `gemini-2.5-flash-lite` / `gemini-2.0-flash` 自动降级防限流）。
   * **AI 绘画**：默认使用完全免费免 Key 的 **`pollinations`（FLUX 模型）**，不触发 Gemini 生图收费墙。

---

### 第 2 步：创建公开仓库并推送代码
1. 打开 [https://github.com/new](https://github.com/new)，仓库名填 `kindle-ai-canvas`，选 **Public（公开）**，点 **Create repository**。
2. 确认项目根目录存在 `.gitignore`（已自动忽略本地 `.env`，**绝对不会泄露你的 API Key**），然后推送代码：
   ```powershell
   cd C:\Users\Administrator\.gemini\antigravity\scratch\kindle-ai-canvas
   git init
   git add .
   git commit -m "feat: Kindle AI Weather & Hot News"
   git branch -M main
   git remote add origin https://github.com/<你的GitHub用户名>/kindle-ai-canvas.git
   git push -u origin main
   ```

---

### 第 3 步：在 GitHub 网页配置 Secrets 与 Pages
1. **添加加密环境变量**：
   进入仓库 **`Settings → Secrets and variables → Actions → New repository secret`**，添加：
   | Secret 名称 | 填写内容 | 是否必填 |
   | :--- | :--- | :--- |
   | `AI_API_KEY` | 你的 Gemini Key（`AQ....`） | ✅ 必填（不填则自动降级为原始新闻直出） |
   | `CITY` | 你所在的城市（如 `上海`、`北京`、`深圳`） | ✅ 建议填（默认上海） |
   | `SCENE` | `dashboard`（天气+热点早报）或 `auto`（按时段自动切换） | 可选（默认 `dashboard`） |
   | `ART_STYLE` | 自定义 AI 画框艺术风格偏好 | 可选 |

2. **开启 GitHub Pages 免费图床**：
   进入仓库 **`Settings → Pages`** $\rightarrow$ Branch 选 **`main`**、目录选 **`/docs`** $\rightarrow$ 点 **Save**。  
   等待 1 分钟生效，你的云端永久图片地址就是：
   * 默认首页（天气+热点早报）：`https://<你的用户名>.github.io/kindle-ai-canvas/display.png`
   * AI 艺术画框：`https://<你的用户名>.github.io/kindle-ai-canvas/art.png`
   * AI 每日看板：`https://<你的用户名>.github.io/kindle-ai-canvas/dashboard.png`
   * AI 文学时钟：`https://<你的用户名>.github.io/kindle-ai-canvas/clock.png`

3. **手动触发第一次运行验证**：
   进入仓库顶部 **`Actions`** $\rightarrow$ 点左侧 **`Update Kindle AI Weather & Hot News`** $\rightarrow$ 点 **`Run workflow`**。  
   约 30~40 秒出现绿色对勾 ✅ 后，用浏览器打开上面的 `display.png` 链接即可看到刚生成的实时《今日墨报》！

---

### 第 4 步：在 Kindle 上切到云端（零插线）
打开 Kindle 的 8888 网页配置后台（`http://<KindleIP>:8888/cgi-bin/config.cgi`）：
1. **图片来源模式**：选 **`GitHub Pages (免费云端)`**
2. **GitHub 用户名**：填你的用户名（如 `Huang-ShuXing`），**仓库名** 填 `kindle-ai-canvas`
3. **展示玩法**：选 `display.png`（想看画框或时钟可随时切 `art.png` / `clock.png`）
4. **刷新间隔**：填 `60` 分钟 $\rightarrow$ 点 **「保存并立刻刷屏」**
5. 回到 Kindle KUAL 点 **`Start Battery Saver`**，**现在可以彻底关掉电脑了！**

---

## 三、 进阶扩展：国内加速 & 自有云服务器 & 加新玩法

### 1. 国内访问 `github.io` 偶尔慢怎么办？
* **免费加速法**：注册免费的 **Cloudflare Pages**，直接绑定同一个 GitHub 仓库（输出目录填 `docs`），自动获得国内直连极快的 `https://xxx.pages.dev/display.png`，填进 Kindle 后台的 `Custom URL` 即可！
* **自有 Linux 云服务器（阿里云 / 腾讯云）**：项目已附带一键部署脚本 `deploy_vps.sh`，上传到服务器后运行 `chmod +x deploy_vps.sh && ./deploy_vps.sh`，自动配好每小时 `crontab` 和 8080 端口静态服务。

### 2. 如何 5 分钟加一个全新的 AI 玩法？
整个后端采用插件化设计，想加「每日四格漫画 / 股票监控 / 倒数日 / 每日英语单词」只需要 2 步：
1. 在 `generator/scenes/` 下新建一个 Python 文件（如 `countdown.py`），用 `eink_render.py` 画出 `600×800` 的 `PIL.Image`；
2. 在 `generator/scenes/__init__.py` 的 `SCENES` 字典里注册一行名称，`git push` 后云端自动生效！
