# Kindle AI Canvas（专为 Kindle 8 / 600×800 定制）

一套**前后端解耦、模块化可扩展**的 Kindle AI 墨水屏画框与智能看板系统：
- **Kindle 端**（`kindle-extension/aicanvas`）：一次性装入 KUAL，以后不管云端加什么新玩法，Kindle 端完全不用改！
- **云端/电脑端**（`generator/`）：内置 **AI 每日看板**、**AI 实时艺术画框**、**AI 文学时钟** 3 套场景，支持按时间段自动切换，随时可扩充新玩法。

---

## 1. 快速在本地跑通（3 分钟看到第一张图上屏！）

### 步骤 A：电脑生成第一张 600×800 墨水屏图
```bash
pip install -r requirements.txt
# 复制 .env.example 为 .env 并填入你的 CITY 和 AI_API_KEY（不填也能先跑演示模式）
python generator/main.py --scene art_frame
```
生成的图片在 `docs/display.png`。

### 步骤 B：启动本地局域网测试服务
```bash
python local_server.py
```
终端会打印出类似 `http://192.168.1.88:8000/display.png` 的局域网链接。

### 步骤 C：把插件拷进你的 Kindle 8
1. 连上电脑，把本项目的 `kindle-extension/aicanvas` 整个文件夹复制到 Kindle 根目录的 `extensions/` 下面（路径应为 `Kindle根目录/extensions/aicanvas/`）。
2. 用记事本打开 `extensions/aicanvas/config.txt`，把 `IMAGE_URL=` 改成上一步的局域网链接（或部署好 GitHub Pages 后的固定链接）。
3. 安全弹出拔线，打开 Kindle 的 Wi-Fi。
4. 点开书库里的 **KUAL** $\rightarrow$ **AI Canvas** $\rightarrow$ 先点 **`1. Refresh Once (Test)`** 立即体验！
5. 测试成功后：
   - 插着电源常亮用：点 **`2. Start Auto Refresh (Plugged-in)`**
   - 离线省电续航用：点 **`3. Start Battery Saver (RTC Sleep)`**
   - 想恢复正常看书：长按电源键重启 Kindle 即可回到正常阅读界面！

---

## 2. 零成本上云（电脑关机也每小时自动换画！）

1. 在 GitHub 新建一个公开仓库，把本项目推送上去。
2. 进入仓库 **Settings $\rightarrow$ Pages**，Source 选 **Deploy from a branch**，分支选 `main`，目录选 **`/docs`**，保存后即可得到固定图片地址：
   `https://你的用户名.github.io/你的仓库名/display.png`
3. 进入仓库 **Settings $\rightarrow$ Secrets and variables $\rightarrow$ Actions**，添加以下 Secrets：
   - `CITY`：你的城市（如 `北京` / `上海`）
   - `AI_API_KEY`：硅基流动（SiliconFlow）或其他 OpenAI 兼容平台的 Key
   - *(可选)* `AI_BASE_URL`、`AI_TEXT_MODEL`、`AI_IMAGE_MODEL`、`ART_STYLE`
4. 把 Kindle 里 `extensions/aicanvas/config.txt` 的 `IMAGE_URL` 改成你的 GitHub Pages 图片链接，以后电脑关机也能全天候自动更新！

---

## 3. 以后怎么加更多好玩的新玩法？

只需两步：
1. 在 `generator/scenes/` 下新建一个 Python 文件（如 `comic.py`、`countdown.py`），返回一张 `600×800` 的 `PIL.Image`；
2. 在 `generator/scenes/__init__.py` 的 `SCENES` 字典里注册一行名字即可！
