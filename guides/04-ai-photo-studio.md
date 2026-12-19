# 番外篇：Kindle 8 AI 墨水屏艺术工坊（照片美化 / AI 看图配台词 / AI 风格重绘）

> **语言 / Language**：🇨🇳 **中文** | [🇺🇸 English](en/04-ai-photo-studio.md) | [🏠 返回主页](../README.md)

除了云端自动更新 4 页画报，本项目还内置了一个**本地可视化 AI 艺术工坊（`/studio`）**，支持电脑和手机同一 Wi-Fi 下直接打开，把任意照片变成艺术版画、电影剧照，或者输入一句话让 AI 实时画到 Kindle 上！

<p align="center">
  <img src="../docs/showcase/photo_studio.png" alt="Kindle AI Photo Studio Preview" width="320" />
</p>

---

## 一、 启动艺术工坊

在电脑终端运行：
```powershell
python C:\Users\Administrator\.gemini\antigravity\scratch\kindle-ai-canvas\local_server.py
```

* **电脑打开**：`http://127.0.0.1:8000/studio`
* **手机打开**（同一 Wi-Fi 下直接从手机相册选图！）：`http://<电脑192.168局域网IP>:8000/studio`

---

## 二、 核心玩法一览

### 1. 📷 照片本地精修（0 API 消耗，毫秒出图）
普通在线 JPG 转 PNG 工具导出的彩图无法被 Kindle `eips -g` 完美显示。工作台会自动修正手机照片 EXIF 旋转、精准缩放到 `600×800`、做 16 级灰度 Floyd-Steinberg 抖动，并提供：
* **6 套墨水屏大师滤镜**：自然抖动 · 徕卡胶片 · 日漫素描 · 木刻版画 · 复古网点 · 水墨留白
* **6 套设计师海报模板**：美术馆画框 · 电影宽银幕 · 复古拍立得 · 杂志封面 · 全屏无边 · 完整留白
* **实时亮度 / 对比度滑块**

### 2. ✨ AI 双核魔法引擎（点右上角 `⚙️` 一键填 Key 解锁）
* **✨ AI 看图写标题与台词**：上传任意照片，选气质（王家卫电影独白 / 宋词水墨题跋 / 赛博科幻 / 日系治愈 / 冷幽默梗），免费 Gemini 视觉模型看懂照片细节后自动写标题 + 电影字幕并套入海报！
* **🪄 AI 风格重绘**：把你的宠物/人像/风景照一键重绘成 **8 大史诗黑白艺术流派**（浮世绘版画 / 吉卜力钢笔 / 赛博黑白漫 / 宋代禅意水墨 / 暗黑铜版画 / 1-bit 像素 / 黑色电影海报 / 北欧木刻童话）。重绘完还可**零消耗自由切换下方 6 套海报模板**！
* **🎨 一句话 AI 实时绘图**：切到第二个标签，输入任意脑洞（如“戴墨镜在月球喝奶茶的胖橘猫”），15 秒直出黑白艺术海报 + 自动配诗！

### 3. 📂 命令行批量转换整本相册
```powershell
# 单张转换并直接设为 display.png
python convert_photo.py "照片.jpg" --template cinema --filter leica --title "冬日碎片" --caption "有些瞬间，值得被时间温柔定格"

# 整文件夹批量转换为 600x800 Kindle PNG
python convert_photo.py "D:\我的旅行相册" --template gallery --filter natural
```
