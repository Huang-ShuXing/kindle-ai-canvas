# 第 2 篇：给 Kindle 装上「4 页翻页画册」、触控翻页与 8888 手机遥控后台

> **语言 / Language**：🇨🇳 **中文** | [🇺🇸 English](en/02-kindle-web-control.md) | [🏠 返回主页](../README.md)

越狱并装好 KUAL 后，我们只需要把 `kindle-extension/aicanvas` 插件放进 Kindle 一次——**之后 Kindle 会自动定时把云端 4 页画报下载到本地缓存，平时默认显示第 1 张，点屏幕左右即可离线翻页、点中间开关离线轮播，也能随时用手机浏览器遥控翻页与修改配置！**

---

## 一、 v3.0 设计架构：云端批量同步 + 本地离线画册 + 触控独占翻页

```mermaid
flowchart LR
    subgraph Cloud["GitHub Pages / 本地电脑"]
        M["deck.txt 清单"]
        P1["deck_1.png (今日墨报)"]
        P2["deck_2.png (深度续刊)"]
        P3["deck_3.png (AI画框)"]
        P4["deck_4.png (文学时钟)"]
    end

    subgraph Kindle["Kindle 8 (5.16.2.1.1 armel)"]
        K["KUAL 菜单: AI Canvas"]
        W["8888 网页遥控器 (BusyBox httpd + CGI)"]
        T["touch_flip (36KB EVIOCGRAB 独占触控)"]
        S["aicanvas.sh 同步与轮播调度"]
        C["本地 cache/ 离线图库"]
        E["eips -f -g 0.5秒无残影刷屏"]
    end

    Phone["📱 手机 / 电脑浏览器"] -- "遥控翻页 / 开关轮播 / 改配置" --> W
    W --> S
    K --> S
    T -- "右=下页 / 左=上页 / 中=轮播 / 顶=退出" --> S
    Cloud -- "定时连网批量拉取 (下完即关Wi-Fi)" --> C
    C -- "完全离线秒切" --> S --> E
```

---

## 二、 安装插件到 Kindle

1. 用 USB 数据线连接 Kindle 到电脑。
2. 将本项目的 `kindle-extension/aicanvas` **整个文件夹**复制到 Kindle 根目录的 `extensions/` 下，确认路径层级**不要多套一层**：
   ```text
   Kindle 根目录/
   └── extensions/
       └── aicanvas/
           ├── config.xml          ← KUAL 扩展声明（必须在 extensions/一级目录 下！）
           ├── menu.json           ← KUAL 多级菜单配置
           ├── config.txt          ← 配置文件（由机内/网页自动持久化维护）
           ├── cache/              ← 本地缓存目录（自动存放 deck_1~4.png 与 deck.txt）
           ├── bin/
           │   ├── aicanvas.sh     ← 核心同步、离线翻页与网页服务脚本（纯 LF 换行）
           │   ├── touch_flip      ← 36KB 静态 armel 独占触控翻页程序（防误触主页）
           │   └── busybox         ← 32 位静态 ARM 完整版 BusyBox（内置 httpd）
           └── web/
               ├── index.html
               └── cgi-bin/
                   └── config.cgi  ← 8888 端口手机遥控器 + 配置中心
   ```
3. 安全弹出并拔掉数据线。
4. 打开 Kindle **书库 → KUAL**，置顶即可看到 **`AI Canvas`** 菜单！

---

## 三、 KUAL 机内快捷菜单全解析

点开 **KUAL → AI Canvas**：

| 菜单项 | 功能说明 | 使用场景 |
| :--- | :--- | :--- |
| **`Start 4-Page Deck (Battery + Touch Flip)`** | **最推荐！** 定时连网批量同步 4 张图到本地缓存，**默认停在第 1 张**，下完关 Wi-Fi 省电，并自动开启屏幕触控翻页 | 日常**不插电**放桌面当电子画报/画册 |
| **`Start 4-Page Deck (Plugged + Touch Flip)`** | 同步 4 页画报 + 触控翻页，同时保持 Wi-Fi 常在线 | 书桌上**插电常亮**，随时可连手机 `8888` 遥控 |
| **`Sync 4-Page Deck Now (Cache + Page 1)`** | 立刻同步一次最新 4 张图到本地并展示第 1 张 | 刚在云端生成新画报时手动测试 |
| **`Local Page Controls`** | 手动 `Next Page` / `Previous Page`、开关离线轮播 (`Toggle Local Slideshow`)、单独启停触控翻页 | 细粒度手动控制 |
| **`Stop All (Sync + Touch + Slideshow)`** | 一键停止定时同步、触控翻页与本地轮播，恢复默认屏保 | 想拿起来正常看电子书时点一下 |
| **`Config Portal & Phone Remote (Port 8888)`** | 启停 **8888 手机遥控器与配置后台**，或全屏查看 IP/电量/手势说明 | 用手机翻页、直达某页、改配置 |
| **`Settings`** | 一键切换图片来源（GitHub / Local）、云端同步间隔（30/60 分）、本地轮播间隔（3/5/10 分） | 免打字快速改参数 |

---

## 四、 屏幕触控翻页 & 本地离线轮播怎么玩？

启动 **`Start 4-Page Deck (Battery + Touch Flip)`** 后：
* **默认状态**：`TOUCH_FLIP=1`（触控翻页默认开启），`SLIDESHOW_ENABLED=0`（自动轮播默认关闭，同步完稳稳停在第 1 张《今日墨报》）。
* **直接点屏幕操作**：
  * **点屏幕右半边**（或向左滑）→ 离线切到**下一页**（`1 → 2 → 3 → 4 → 1`）
  * **点屏幕左半边**（或向右滑）→ 离线切回**上一页**
  * **点屏幕正中间** → **开启 / 暂停本地离线轮播**（底部提示 `Slideshow ON (Every 5m)` / `Slideshow OFF`，开启后全程不开 Wi-Fi 每 5 分钟自动翻一页）
  * **点屏幕最顶部（状态栏位置）** → **安全退出画册模式**，立刻释放触控回到 Kindle 正常界面（侧边实体电源键也随时可用）

---

## 五、 开启 8888 手机遥控器与配置中心

1. 确保 Kindle 已连上家里 Wi-Fi。
2. 点 **KUAL → AI Canvas → `Config Portal & Phone Remote (Port 8888)` → `Start Web Remote & Open Browser`**。
3. 同一 Wi-Fi 下，用手机/电脑浏览器打开 `http://<Kindle的IP>:8888/cgi-bin/config.cgi`（或 Kindle 自带浏览器打开 `http://127.0.0.1:8888/cgi-bin/config.cgi`）：
   * **顶部遥控区**：直接查看当前页码、轮播与触控状态，一键点 **`◀ 上一页` / `下一页 ▶`**、**`1 墨报 / 2 深度 / 3 画作 / 4 时钟`**、**`⏯ 开关本地轮播`**、**`🔄 同步云端4张图`**、**`✋ 开关触屏翻页`**。
   * **下方设置区**：修改图片来源、同步间隔、轮播默认开关与间隔、GitHub 用户名/仓库名、局域网 IP 等，保存即刻写入 `config.txt`。

---

## 六、 进阶排错与实测避坑总结（已全部内置修复）

1. **为什么 `touch_flip` 点屏幕不会误触 Kindle 主页？**
   * `touch_flip` 通过 Linux 内核 `ioctl(fd, EVIOCGRAB, 1)` 仅独占触摸屏设备（`/dev/input/event*`），点击事件完全不会透传到底层 `lab126_gui`，同时不碰物理电源键；且采用 `zig cc -target arm-linux-musleabi -static` 静态编译，兼容 Kindle 8 的 Linux `3.0.35` 内核与 `armel` 软浮点架构，不会触发 `FATAL: kernel too old`。
2. **为什么自带 `bin/busybox` 且运行前要复制到 `/tmp/aicanvas_bin/`？**
   * Kindle 8 原生 BusyBox 裁掉了 `httpd`，且 `/mnt/us` 是 FAT32 分区不支持 `+x` 权限。脚本会在运行时自动把 `busybox` 和 `touch_flip` 拷贝到 `/tmp/aicanvas_bin/` 并赋权 `755`（同时保持 `busybox` 原文件名确保 multicall 正常）。
3. **为什么手机连 8888 不会再“拒绝连接”？**
   * 脚本启动网页服务时会自动添加 `iptables -I INPUT -p tcp --dport 8888 -j ACCEPT` 放行局域网入站流量，停止时自动清理规则。
4. **为什么不调用 `stop lab126_gui` 和 `rtcwake -m mem`？**
   * 在 `5.16.2.1.1` 上强停 `lab126_gui` 会连带杀掉 KUAL 子进程造成白屏，直接调 `rtcwake -m mem` 会与 `powerd` 冲突导致卡死。现版本采用**保留系统进程 + 禁用屏保 + 同步完立刻关闭 Wi-Fi 射频**，做到 **0 白屏、0 卡死**。
5. **如何查看运行日志？**
   * 全部记录在 `Kindle根目录/extensions/aicanvas/aicanvas.log`（超过 300 行自动裁剪，不占存储空间），包含同步记录、检测到的触控设备名及每次手势坐标。
