# Waydroid Radeon Vulkan 修复与验证 — 2026-10-25

已在 19:09:02 部署，19:15:56 完成系统核对。原生 LA64 和 ARM64→LA64 的 Vulkan 计算、Android 窗口交换链均通过。原神仍选择 OpenGL，并明确记录 `set vulkan allow: False`；没有把系统修复等同于游戏已经启用 Vulkan。

## 根因与修改

`device/waydroid/waydroid/BoardConfig.mk` 已配置 `BOARD_MESA3D_VULKAN_DRIVERS := swrast virtio amd`，Mesa 也已产出 Radeon 驱动。但 `device.mk` 的产品安装分支仅对 x86/x86_64 添加 `vulkan.radeon`，LoongArch 进入了 ARM GPU 驱动分支，实际镜像漏装 Radeon HAL。

在 `device.mk` 增加 LoongArch 产品分支，安装 `vulkan.radeon`。保留既有未提交修改。运行库、代理库、Mesa 算法和安全策略没有改动；本次修复不需要重写 Vulkan 桥接。

修复前：`ro.hardware.vulkan=radeon`，系统声明 Vulkan 1.3，`cmd gpu vkjson` 却返回空设备列表。修复后：枚举到一个硬件设备 `AMD Radeon Graphics (RADV POLARIS10)`，驱动报告 Vulkan **1.4.354 / Mesa 26.1.6**。系统原有 1.3 能力声明保持，未擅自提高声明版本。

## 验证与证据

- `m -j8 vulkan.radeon` 通过；`m -j8 systemimage vendorimage` 通过。新 vendor 安装清单包含驱动。镜像仅用于构建验证，没有部署整套镜像。
- 部署前，在测试进程私有挂载命名空间引入候选驱动；全局 `/vendor` 未改变。LA64 原生和 ARM64 经已安装 Berberis 执行的同源程序均通过。
- 每个独立程序创建实例、枚举真实 AMD GPU、经 pNext 查询属性、取得函数指针、编译 SPIR-V 计算管线、提交命令并等待 fence；8 轮各检查 4096 个 uint32 结果，再释放资源。使用真实 GPU，测试显式拒绝软件设备。
- 部署前，LA64 测试 APK 在独有应用挂载空间完成上述计算和 60 帧 Android surface/swapchain clear/present。ARM64 APK 的首次安装停滞，取消了本轮安装会话，没有关闭验证器；当时不能声称 ARM64 APK 窗口已通过。
- 部署并正常重启 Waydroid 后，两个 ABI 的独立程序各运行三次，全部通过；LA64 和 ARM64 测试 APK 也都完成计算和连续 60 帧显示，均返回 `RESULT=0`。
- ARM64 APK 映射证据包含 ARM64 Vulkan stub、`libberberis_proxy_libvulkan.so` 与 Radeon 驱动；验证的是完整应用桥接路径，原生探针没有冒充 ARM64 测试。
- 两个测试 APK 已卸载，私有 `/data/local/tmp/vulkan-20261025` 已清理。测试源码、构建命令与结果保留。

证据文件：`private-la64.log`、`private-arm64.log`、`app-la64.json`、`installed-tests.json`、`installed-app-{la64,arm64}.json`、`installed-app-arm64-maps.log`、`installed-vkjson.json`、`build.log`、`product.log`。

这些是有界功能验证，不是 Vulkan 全量一致性测试、所有扩展覆盖或游戏帧率测试。交换链测试使用 GPU 清屏并呈现，计算测试验证着色器编译和结果回读；没有宣称复杂游戏图形管线已被独立测试全部覆盖。

## 部署、备份与保留项

仅新增 `/var/lib/waydroid/overlay_rw/vendor/lib64/hw/vulkan.radeon.so`，SHA-256：

`84b759d96031412f9da6e583ff4859185c7ea9a3f1f472f60cf6a98f08110192`

停机会话后归档 overlay 与配置，完整读取校验归档，并在 Mac 下载、核对 SHA-256 后才安装。备份：`/var/lib/waydroid/deploy-backups/20261025-vulkan/`。这是受影响系统组件与配置的回滚备份，不是全量应用数据镜像。

最终核对保留 186 个原有包及 UID，未清理应用数据或缓存。所有原 overlay 摘要保持，唯一新增文件是上述驱动；三个 Waydroid 配置文件摘要完全相同。原翻译器 `7f683fc487ca3a3579c43c4d5d4166568bca6c9e1a1c4c658bf2bc9e0ab6ac00` 和 HWC `37ae5e3b927e4dbfb79e185d46a696a9ea31c44de7940b0e1bf17451a8a641a3` 保持。

SELinux 仍为 Disabled，fs-verity 仍为默认 auto，安装验证器未关闭。原 GPU 标识、多窗口、AOT/JIT、64 MiB/128 MiB 旧缓存和 monitor=0 等属性均保持。宿主机未重启；仅部署时正常重启了一次 Waydroid。boot_completed=1、AOT broker running，未发现部署后 GPU reset 或 OOM 记录。详见 `final-check.json`。

回滚：先以 noctis 正常停止 Waydroid 会话，确认 LXC STOPPED，再以 root 运行备份目录中的 `rollback.py`，随后以 noctis 启动。脚本只在摘要匹配时移除本次新增驱动，不改其他 overlay 或应用数据。回滚脚本已保存，未在当前成功部署上实际回滚。

## 原神结果与限制

19:14:46.636 和 19:15:04.182，原神记录 `set vulkan allow: False`；游戏报告 `graphicsAPI=OpenGL`、`graphicsDeviceVersion=OpenGL ES 3.2 Mesa 26.1.6`。进程有 ARM64 EGL/GLES 代理，没有观察到 ARM64 Vulkan 代理或 Radeon Vulkan 驱动映射。详见已去除无关账户字段的 `genshin-graphics-selection.txt`。

只读检查了当前已安装 APK 的 MainActivity、ComboSDKActivity、UnityPlayerActivity、UnityPlayer 四个 Java 类。当前 UnityPlayerActivity 直接构造 UnityPlayer(Context)，这四个类中没有发现 `updateUnityCommandLineArguments` 或 `getStringExtra("unity")` 的标准参数转发。ComboSDKActivity 存在热补丁分发；未还原原生引擎、服务端配置及动态热补丁，所以不能断言所有 Vulkan 开关不存在，也不能凭这一范围确定白名单具体条件。没有修改 APK、私有配置、GPU 标识或尝试把无依据的 `-force-vulkan` 当作已生效。

REA 的 JADX provider 未配置，静态检查改用已有 Android SDK `apkanalyzer dex code`。仅分析提取的代码与清单载体，原 APK 未改变；原件摘要与逐成员摘要在 `genshin-code-extraction.json`。这不是整包签名验证。

另记录到较早的游戏 PID 3231 在 19:13:08 收到 SIGKILL，来源未确定；随后 PID 4984 运行。未把空 crash 缓冲区解释为游戏完全稳定，也未声称本轮修复了此前 Unity SIGSEGV。该退出记录与渲染策略观察分开保存。

本轮完成系统驱动链路和 ARM64 桥接验证；原神的 Vulkan 选择仍受游戏自身策略控制，尚未启用。源码未提交或推送。
