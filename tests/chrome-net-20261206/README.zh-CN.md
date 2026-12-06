# Chrome 打不开网页：app zygote 无法 fork（2026-12-06）

Berberis `91d9bd3d`（`InZygoteProcess()`：zygote 里不起翻译器线程、不开 AOT 产物），库 `dd4000a0`。按用户要求（“编进 v0.3.0 镜像对”“编完直接换上验证”）编进 v0.3.0 镜像对，21:52 换到设备上。排查时设备运行上一版候选镜像对（system `6cff4095` / vendor `73f95b6e`，库与 `83cbb22d` 同代码）。

## 现象

Chrome 158.0.8127.107（arm64，经 Berberis 运行）地址栏一直转圈，页面全黑。同一时刻，基于本机 LA64 WebView 的“浏览器”能正常打开网页。

## 网络排除（`device-chrome-net.sh`）

主机走 Clash Meta TUN（fake-ip DNS，策略路由表 2022），默认路由是 USB 网络共享。在容器里：
- 百度和 Google 都能解析；
- 两者的 TCP 443 都能连通；
- Android 判定网络为 VALIDATED；
- 没有设私有 DNS，也没有设代理。

## 原因

Chrome 的渲染进程不是由 zygote64 直接 fork 的，而是由它的 app zygote `com.android.chrome_zygote` fork 出来。这个 app zygote 预加载 arm64 的 `libmonochrome`，所以 Berberis 在其中初始化并执行了客户代码。之后每次 fork 都会失败，`ps` 里看不到任何 `sandboxed_process`。共有两个原因，前一个会盖住后一个：

1. **后台升档线程**（`berberis.background_gear_up=1`，11-20 起常开）。预加载期间有区域达到升档阈值，于是启动了 `berberis-gearup` 线程。`Runtime::PreZygoteFork` 先等进程变成单线程，然后才调用 native bridge 的 `preZygoteFork`。所以 Berberis 自己的回调来不及处理，ART 约 4 秒后 abort：

   ```
   Failed to reach single-threaded state: wait_time = 4148
   ```

   ART 列出的另一个线程只有 `berberis-gearup`。app zygote 每次 9 秒左右死一次，然后被重启。

2. **AOT 产物描述符**。用 `device-chrome-gearup-ab.sh` 临时设 `background_gear_up=0` 后，第一个原因消失，fork 又在描述符检查里失败：

   ```
   Not allowlisted (72): /data/misc/berberis-aot/<key>.aot
   ```

   `MappedAotImage` 为每个已映射的产物长期持有两个描述符，一个是产物，一个是源库。

   Chrome 自己的 AOT 没有开：`berberis_aot ctl status` 里它的策略是 `default`，模式是 `selected`，已发布 0 个。这个产物在系统存储里，属于 guest 系统库那一部分。从 `f234193a`（11-22）起，`/system/lib64/arm64` 下的库和 guest linker 对所有 UID 都做 AOT，由策略 `system on|off` 控制，默认开，与应用自己的开关无关。当时系统部分有 59 个源，已发布 58 个，共 163.7 MB。Chrome 的 arm64 代码调用 guest libc 等库，所以 app zygote 预加载时就会查到并映射系统库的产物。具体是哪个库没有确定：`.meta` 里记的是 `FileKey` 源 ID，不是文件本身的 SHA-256，按文件哈希对不上。

运行时验证（`device-chrome-props-ab.sh`）：同时设 `background_gear_up=0` 和一个不存在的 `berberis.aot_dir`，后者让 AOT 查找在打开任何文件前就 miss。结果如下：
- app zygote 存活；
- fork 出 5 个 `sandboxed_process`；
- 百度首页正常显示；
- 没有 abort，也没有 `net::ERR`。

测完两个属性都已恢复。

## 修复（`91d9bd3d`）

`InZygoteProcess()` 按程序名判断当前进程是否为 zygote：`zygote`、`zygote64`、`webview_zygote`，以及名字以 `_zygote` 结尾的 app zygote（AppZygote 命名为 `<processName>_zygote`）。程序名由 `AndroidRuntime::setArgv0` 经 `setprogname` 设置。

在 zygote 里：
- 达到升档阈值时在当前线程同步编译，不启动 worker；
- 不创建持久 JIT 缓存，也不发布状态，每个子进程各自选择缓存；
- AOT 查找在打开任何文件前直接 miss。

fork 出的子进程在运行客户代码前已改名，所以这三项照常使用。fork 处理器原本就会在子进程里重置升档队列和 AOT pid。

## 测试

- 设备全套 `berberis_runtime_arm64_loongarch64_tests`：4508 个通过（`SUITE_END 0`），使用设备上的生产开关。

## 镜像

在 out-release 里增量重建（开发机 `logs/release-v0.3.0/rebuild-zygote.sh`，21:33–21:38，zstd 到 21:41）。

| 文件 | SHA-256 | zst SHA-256 | zst 大小 |
|---|---|---|---|
| system.img | `e96dfa65` | `8dfcc8d0` | 993,241,252 B |
| vendor.img | `73f95b6e`（不变） | `fa2d931a`（不变） | 64,373,612 B |

开发机 `logs/release-v0.3.0/check-zygote-images.sh` 的检查结果：
- 镜像里的 `libberberis_arm64.so` 就是跑过全套测试的 `dd4000a0`；
- incremental 仍是 `1796531551`，NOTICE 不变；
- 新的固定清单和上一版只差 `frameworks/libs/binary_translation` 一个项目（`3e17938f` → `91d9bd3d`）。

waydroid-desktop `161ed99` 与这对镜像配对，deb 为 AOSC `ba1a3b91`、Debian `d00a6fe0`。

## 设备验证

`device-swap-zygote.sh` 在 run-3 安装上换镜像，Android 数据保留：
- 只换了 system.img；
- 装了 AOSC deb；
- 以 noctis 身份重启 Android，92 s 后 `boot_completed`；
- 翻译库是 `dd4000a0`，生产开关不变（`background_gear_up=1`，`aot_dir` 为空）；
- crash 缓冲区为空。

备份在 `deploy-backups/20261206-215228-v0.3.0-zygote-images`。

生产设置下用 `device-chrome-props-ab.sh … fixed` 打开 Chrome：
- app zygote 只有一个线程；
- fork 出了渲染进程；
- 没有单线程 abort，也没有描述符 abort；
- 百度首页正常显示。

Google 显示 `ERR_CONNECTION_RESET`，宿主机上 `curl https://www.google.com` 同样失败（地址被解析到污染 IP，TLS 失败）。原因是此时宿主没有代理：Clash Meta TUN 已不存在，默认路由走 wlan0。这和 Waydroid 无关。

## 文件

| 脚本 | 用途 |
|---|---|
| `device-chrome-net.sh` | 只读：主机路由与 nft、容器内 DNS 和 443 连通性、Android 网络状态 |
| `device-chrome-open.sh URL SECS` | 在 Chrome 打开 URL，截图，汇总崩溃和网络错误日志 |
| `device-appzygote-threads.sh` | 只读：列出各 zygote 的线程名、状态和等待点 |
| `device-chrome-gearup-ab.sh URL VALUE SECS` | 临时改 `background_gear_up` 后重开 Chrome，再恢复 |
| `device-chrome-props-ab.sh URL SECS TAG NAME=VALUE...` | 临时改若干属性后重开 Chrome，统计两类 abort，再恢复 |
| `device-swap-zygote.sh` | 用 root 换镜像对：校验、备份、装桌面 deb、以 noctis 身份重启、检查 |
| `device-chrome-google.sh SECS` | 找出 TLS 握手被重置的进程，并在 Chrome 打开 Google |

截图和完整 logcat 没有提交。
