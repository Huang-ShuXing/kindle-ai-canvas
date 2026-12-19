# 第 1 篇：Kindle 8（固件 5.16.2.1.1）离线越狱与 KUAL 安装保姆级指南

> **语言 / Language**：🇨🇳 **中文** | [🇺🇸 English](en/01-kindle-jailbreak.md) | [🏠 返回主页](../README.md)

> 适用机型：**Kindle 第 8 代（2016 入门版，代号 KT3，分辨率 `600 × 800`）**  
> 适用固件：**`5.14.3` – `5.16.2.1.1`**（`5.16.2.1.1` 为 Kindle 8 官方最终养老版，之后不会再收到新推送）

---

## 一、 动手前必读：核心认知与版本避坑

### 1. 为什么 `5.16.2.1.1` 选软件版本特别关键？
Kindle 固件在 `5.16.3` 发生过一次底层架构切换：

| 固件区间 | 底层架构 | 插件 / 软件怎么选？ |
| :--- | :--- | :--- |
| **`≤ 5.16.2.1.1`（你的 Kindle 8）** | 软浮点（`armel`） | 选标准版（如 `mrinstaller-1.7.N`、KOReader `kindlepw2`、PEKI） |
| `≥ 5.16.3` | 硬浮点（`armhf` / `khf`） | ❌ **千万不要选带 `khf` / `kindlehf` 字样的包**，装了会直接闪退无日志！ |

### 2. 越狱路线怎么选？
* **无外区亚马逊账号 / 原中亚账号（商店打不开）** $\rightarrow$ 选 **`LanguageBreak`**（完全离线，本文重点）。
* **已有美区 / 日区亚马逊账号（能正常进商店）** $\rightarrow$ 可直接走更简单的 [WinterBreak](https://kindlemodding.org/jailbreaking/WinterBreak/)（不清空数据，点商店图标 30 秒完成）。

### 3. 硬件与文件准备
* **电量**：充到 **80% 以上**，先开启**飞行模式**。
* **数据线**：必须使用**能传输数据的 Micro-USB 线**（插电脑后“此电脑”里弹出 `Kindle` 盘符才合格）。
* **备份**：`LanguageBreak` 会恢复出厂设置，动手前先把 `documents/` 里重要的书备份到电脑。
* **下载工具**：
  1. [LanguageBreak 官方页](https://kindlemodding.org/jailbreaking/LanguageBreak/)：下载 `LanguageBreak.tar.gz`
  2. [Universal Hotfix 发布页](https://github.com/KindleModding/Hotfix/releases/latest)：下载 `Update_hotfix_universal.bin`
  3. [PEKI 发布页](https://github.com/KindleTweaks/PEKI/releases)：下载 `PEKI.zip`（含 `KUAL.sh` 和 `KUAL.jar`）

---

## 二、 实战步骤：LanguageBreak 离线越狱

### 准备：在电脑上整理好越狱文件
1. 用 7-Zip / WinRAR 将 `LanguageBreak.tar.gz` **完整解压到电脑桌面**（Windows 可能需要解压两次：`.tar.gz` $\rightarrow$ `.tar` $\rightarrow$ 文件夹）。
2. 在 Windows 资源管理器勾选 **「查看 $\rightarrow$ 显示 $\rightarrow$ 隐藏的项目」** 和 **「文件扩展名」**。
3. 打开解压后的 `LanguageBreak` 文件夹，确认里面直接能看到 `.demo`、`documents`、`jb`、`patchedUks.sqsh` 等文件。
4. **【防弹窗大坑】** 在该文件夹内新建两个**完全空白、无任何后缀名**的文件（确认后面没有 `.txt`！）：
   * `DISABLE_CORE_DUMP`
   * `DISABLE_CORE_DUMP_ALERT`
   > 💡 作用：越狱包自带调试开关，不放这两个文件很容易疯狂弹出 `Collecting debug info / Generating Core Dumpfile` 弹窗打断操作。
5. 全选 `LanguageBreak` **里面的所有内容**（注意不是外层文件夹本身），提前按 **`Ctrl+C`** 复制备用；数据线直接插电脑机身原生 USB 口（避开扩展坞）。

---

### 第 1 阶段：进入演示模式（Demo Mode）
1. 在 Kindle 上执行 `设置 → 设备选项 → 重置`。
2. 重启后语言建议选 `English`（方便对照菜单）；到 Wi-Fi 界面点一个网络再返回/跳过，**绝对不连网**。
3. 进主页后，顶部搜索框输入 **`;enter_demo`** 回车 $\rightarrow$ 长按电源键点 **Restart（重启）**。
4. 重启后过一遍演示向导：跳过 Wi-Fi $\rightarrow$ 商店信息随便乱填 $\rightarrow$ 跳过搜索演示包 $\rightarrow$ 选 **Standard** $\rightarrow$ 到 `Sideload Content` 直接点 **Done**。
5. 屏幕停在演示报错锁定画面后，用**秘密手势**退回主页：
   > ⚠️ **手势避坑**：**两根手指（分开 1~2cm）同时轻点屏幕右下角后立刻抬起 $\rightarrow$ 紧接着单指纯水平从右往左滑**。  
   > 切勿两指拖着滑或斜向下滑，否则会触发 `Collecting debug info` 日志抓取弹窗！

---

### 第 2 阶段：首次拷入越狱文件
1. 回到带搜索框的主页，搜索 **`;demo`** 回车 $\rightarrow$ 点 **`Sideload Content`**。
2. 插电脑，打开 `Kindle` 根目录，按 **`Ctrl+V`** 将 `LanguageBreak` 内部文件粘贴进去（提示合并/替换全选是）。
3. **安全弹出并拔线**。
   > ⚠️ **弹窗/白屏避坑**：拔线后若弹出 `Application Error: The selected application could not be started`，属正常现象，点 `Close`；若点完变**白屏卡死**，直接**长按电源键 15 秒重启** $\rightarrow$ 滑手势回主页 $\rightarrow$ 搜 `;demo`，**直接跳到第 3 阶段（无需再拷一遍文件）**！

---

### 第 3 阶段：触发 `Resell Device` + 抢 3 秒窗口二次覆写
1. 在 `;demo` 菜单里，**先一手把 USB 线插头对准 Kindle 接口拿稳**，电脑端剪贴板里保持 `Ctrl+C` 状态。
2. 点 **`Resell Device`** $\rightarrow$ 点 **`Yes / Resell Now`**。
3. **盯死屏幕**：屏幕刚闪出 **“Press the Power Button”** 的 **1 秒内立刻把线插进去**！
4. 电脑弹出 `Kindle` 盘符后，立刻 **`Ctrl+V` 覆盖粘贴一次** $\rightarrow$ **安全弹出并拔线**。

---

### 第 4 阶段：选中文触发越狱
1. 拔线后按电源键重启，几秒后弹出特殊的语言选择界面。
2. 确认**右侧列表最底部出现了 `pseudot`**，点击它**正上方的「中文」**（右侧倒数第二个）。
3. 屏幕自动重启并滚出一堆英文越狱日志，重启进正常主界面即**越狱成功**！

---

### 第 5 阶段：安装 Hotfix 与 PEKI（30 秒装出 KUAL！）

> ⚠️ **关键知识点**：  
> 1. 搜索框输入 `;uzb` 回车后，**屏幕不会有任何弹窗或提示**，直接插电脑就能弹盘符！  
> 2. 老版 `update_hotfix_languagebreak.bin` 不包含现代 `.sh` Scriptlet 引擎，**必须安装新版 `Update_hotfix_universal.bin`**，书库才会识别并显示 `KUAL.sh`！

1. 正常开机进主页后连上电脑（若未弹盘符，先在搜索框搜 `;uzb` 回车再插线）。
2. 把 **`Update_hotfix_universal.bin`** 放到 **Kindle 根目录**。
3. 解压 `PEKI.zip`，把里面的 **`KUAL.sh`** 和 **`KUAL.jar`** 复制到 **`Kindle/documents/`** 文件夹。
4. 安全弹出并拔线。
5. 在 Kindle 上点 **`设置 → 右上角三个点 → 更新您的 Kindle（Update Your Kindle）`**，等它显示 `Update Successful` 并自动重启。
6. 重启后切到 **书库（Library，筛选选“全部”）**：
   * 先点一下 **`Run Hotfix`** 运行完成持久化；
   * 再点 **`KUAL`** —— 弹出黑色插件菜单，越狱底座 **100% 彻底通关！** 🎉

---

## 三、 终极自救法（绝不变砖）

无论遇到白屏、卡在“正在重启”还是触摸无响应：
1. 插上充电线；
2. **死死按住底部电源键满 40 秒不要松手**（中途约 10 秒闪屏别松手，数满 40 秒直到彻底断电重启再松开）；
3. 等待 30~60 秒即可重新出现大树开机图恢复正常。
