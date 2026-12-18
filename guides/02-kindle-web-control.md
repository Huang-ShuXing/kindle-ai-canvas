# 第 2 篇：给 Kindle 装上「万能画布」与手机/机内网页配置后台

越狱并装好 KUAL 后，我们只需要把 `kindle-extension/aicanvas` 插件放进 Kindle 一次——**以后换图片源、切换玩法、修改 GitHub 仓库、调整刷新间隔，全部可以在 Kindle 或手机浏览器里直接完成，彻底告别数据线！**

---

## 一、 设计架构：为什么“一次安装，终身免改”？

```mermaid
flowchart LR
    subgraph Cloud["云端 / 本地电脑"]
        A["display.png (自动/早报)"]
        B["art.png (AI艺术画框)"]
        C["dashboard.png (天气+热点)"]
        D["clock.png (文学时钟)"]
    end

    subgraph Kindle["Kindle 8 (5.16.2.1.1)"]
        K["KUAL 菜单: AI Canvas"]
        W["内置网页后台 :8888 (BusyBox httpd + CGI)"]
        S["aicanvas.sh 调度核心"]
        E["eips -f -g 全屏无残影刷屏"]
    end

    Phone["📱 手机 / 电脑浏览器"] -- "局域网改配置" --> W
    W -- "写入" --> CFG["config.txt"]
    K -- "快捷切换" --> S
    CFG --> S
    Cloud -- "HTTPS/HTTP 拉图" --> S --> E
```

---

## 二、 安装插件到 Kindle（仅需插线这一次）

1. 用 USB 数据线连接 Kindle 到电脑。
2. 将本项目的 `kindle-extension/aicanvas` **整个文件夹**复制到 Kindle 根目录的 `extensions/` 下，确认路径层级**不要多套一层**：
   ```text
   Kindle 根目录/
   └── extensions/
       └── aicanvas/
           ├── config.xml          ← KUAL 扩展声明（必须在 extensions/一级目录 下！）
           ├── menu.json           ← KUAL 多级菜单配置
           ├── config.txt          ← 配置文件（之后由机内/网页自动维护）
           ├── bin/
           │   ├── aicanvas.sh     ← 核心刷新与网页服务脚本（纯 LF 换行）
           │   └── busybox         ← 32 位静态 ARM 完整版 BusyBox（内置 httpd）
           └── web/
               ├── index.html
               └── cgi-bin/
                   └── config.cgi  ← 纯 POSIX 网页配置表单
   ```
3. 安全弹出并拔掉数据线。
4. 打开 Kindle **书库 $\rightarrow$ KUAL**，置顶即可看到 **`AI Canvas`** 菜单！

---

## 三、 KUAL 机内快捷菜单全解析

点开 **KUAL $\rightarrow$ AI Canvas**，所有功能一目了然：

| 菜单项 | 功能说明 | 使用场景 |
| :--- | :--- | :--- |
| **`Refresh Once (Test)`** | 立刻拉取当前配置的图片刷屏一次 | 刚换完图/新配好网址时 3 秒测试 |
| **`Start Auto Refresh (Plugged-in)`** | 开启自动定时刷新（保持 Wi-Fi 在线，禁屏保） | 书桌上**插着电源线**常亮用，随时可连 8888 后台 |
| **`Start Battery Saver (RTC Sleep)`** | **安全断网省电模式**：刷完立刻关 Wi-Fi，到点自动重连刷新 | **不插电**摆桌面当无线看板/画框，续航大幅提升 |
| **`Stop Auto Refresh`** | 停止后台定时刷新并恢复默认屏保 | 临时想拿起来正常看书时点一下 |
| **`Switch Source`** | 一键在 `GitHub Cloud` / `Local PC` / `Custom URL` 间切换 | 不用打字，1 秒切源 |
| **`Switch Scene`** | 一键秒切 `display.png` / `art.png` / `dashboard.png` / `clock.png` | 随时换天气早报 / 画框 / 文学时钟 |
| **`Switch Interval`** | 一键切换 `5 / 15 / 30 / 60 / 120` 分钟刷新间隔 | 灵活控制更新节奏 |
| **`Config Portal`** | 启动/关闭 **8888 网页配置后台**，或全屏查看当前配置与 IP/电量 | 在手机或 Kindle 浏览器上输入任意新网址 |

---

## 四、 开启机内 / 手机网页配置后台（最爽用法！）

1. 确保 Kindle 已连上家里 Wi-Fi。
2. 点 **KUAL $\rightarrow$ AI Canvas $\rightarrow$ `Config Portal` $\rightarrow$ `Start Web Config & Open Browser`**。
3. 等 2~3 秒后，你有两种方式打开设置页面：
   * **📱 用手机/电脑打开（推荐，粘贴网址超方便）**：
     同一 Wi-Fi 下浏览器访问 `http://<Kindle的IP>:8888/cgi-bin/config.cgi`  
     *(不知道 Kindle IP？点 `Config Portal → Show Current Config & Status` 屏幕直接显示！)*
   * **📖 在 Kindle 自带浏览器打开**：
     访问 `http://127.0.0.1:8888/cgi-bin/config.cgi`。
4. 在网页表单中可以自由修改：**图片来源模式、展示玩法、刷新间隔、GitHub 用户名/仓库名、本地电脑 IP、自定义图片 URL**，点击 **「保存并立刻刷屏」** 即刻生效！
5. 改完配置后，如果平时不用网页后台，可以点一次 `Stop Web Config Server` 关闭端口更省电。

---

## 五、 进阶排错与实测避坑总结（已全部内置修复）

这套脚本在 Kindle 8（`5.16.2.1.1`）实测过程中已经帮你绕过了 6 个极其隐蔽的系统大坑：

1. **为什么自带 `bin/busybox` 且拷贝到 `/tmp/aicanvas_bin/busybox`？**
   * Kindle 8 原生精简版 BusyBox 裁掉了 `httpd`；同时用户存储 `/mnt/us` 是 FAT32 分区不能加 `+x` 权限；更关键的是 BusyBox 靠自身文件名识别命令，**必须保持文件名叫 `busybox`**（改名会报 `applet not found`）。
2. **为什么手机一开始连 8888 会“拒绝连接”？**
   * Kindle 内置 `iptables` 防火墙默认拦截外部入站端口。脚本启动网页后台时会自动执行 `iptables -I INPUT -p tcp --dport 8888 -j ACCEPT` 放行，停止时自动撤回。
3. **为什么不调用 `stop lab126_gui` 和 `rtcwake -m mem`？**
   * 在 `5.16.2.1.1` 上，从 KUAL 启动的脚本强停 `lab126_gui` 会连带杀死自身进程并导致**纯白屏**；直接调 `rtcwake -m mem` 会与系统 `powerd` 冲突导致**卡死或唤醒跳回搜索主页**。
   * 现版本改为**保留系统 UI + 禁用屏保 + 刷新后关闭 Wi-Fi 射频**，做到 **0 白屏、0 卡死**，而且随时点一下屏幕就能回到正常界面！
4. **本地测试时拿到 `172.x.x.x` 导致超时**：
   * 开着代理/VPN 的电脑容易读到虚拟网卡 IP，局域网测试务必选家庭路由器的 **`192.168.x.x`** 网段。
5. **如何查运行日志？**
   * 所有操作与报错都自动记录在 `Kindle根目录/extensions/aicanvas/aicanvas.log`（超过 250 行自动裁剪，不占空间）。
