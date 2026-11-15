# AOT 编译策略、控制接口与 waydroid-desktop 翻译缓存页（2026-11-15）

原始数据在工作区 `logs/aot-control-20261115/`。

## 1. 目的

每次部署新的翻译库，系统 AOT 都要把所有已安装的 ARM64 源（1435 个任务）从零重编一遍，耗时几个小时，产物 25 到 30 GB。以前没有办法按应用查看或控制，私有缓存和 JIT 缓存也看不到。用户希望：

- 能查看、清理、重建某个应用的缓存；
- 能单独开关某个应用的 AOT 编译，或者暂停编译；
- 部署后只重编关注的几个应用，并能管理磁盘占用。

## 2. Berberis 修改（`42f77864`，没有开关；不放策略文件时行为和以前一样）

- **编译策略**：保存在 `<store>/policy`，换库后仍然保留。
  - 全局模式：`all`（默认）或 `selected`（只编译设为“开”的应用）。
  - 单个应用：`on`、`off` 或跟随全局；`on` 的应用排在最前。
  - 另有暂停开关。
  - 同一个源被多个包共用时，按其中最宽松的那个包处理。
  - “关”只停止新的编译，已有产物照常使用。
  - 包名来自 `/data/system/packages.list`。
- **控制接口** `Operation::kControl`：只接受 root、system 和 shell；请求是一行命令（经管道），回复是 JSON（经 memfd）。
  - 命令行入口：`berberis_aot ctl status|mode|pause|resume|app|clear|rebuild`。
  - 以 root 运行时还会统计和清理各应用的 JIT 缓存；应用正在运行时拒绝清理，除非加 `stop` 先强制停止。
- **取消**：编译进程以 nobody 身份运行，broker 是 system 用户、没有 CAP_KILL，无法发信号。改为协作式：每个编译任务带一根管道，编译器每处理 16 个单元检查一次，broker 关闭写端后，编译器立即退出。被取消的任务不算失败，进程退出后队列会重排。
- 纯函数放在 `control.h`/`control.cc`：策略格式、`packages.list` 解析、编译决策、命令解析和 JSON 转义。

## 3. 验证

- 设备上 `*Aot*` 测试 85 项通过，2 项跳过，和以前一样。新增 `AotControlTest`（6 项）和 `ClosedCancellationPipeStopsTheBuild`（`test-aot-final.log`）。
- **端到端**（`ctl-e2e.py`，结果在 `ctl-e2e-final.log`）：
  - **测试方法**：在容器里用候选库起第二个 broker，配独立仓库和 socket，用真实的包清单完成一次例行检查，再通过 `ctl` 逐项操作。正在运行的 broker 不受影响，结束后全部清理。
  - 186/186 个应用对应到包名，35 个应用有 JIT 缓存。
  - selected 模式下不排任何任务。把 `com.example.dav1dprobe` 设为“开”后，只有它的 2 个任务排在最前；继续编译后 2 个都发布成功（137 MiB）。
  - 清理删掉这 2 个产物；重新编译后 2 个任务全部编完，其中包括被中途取消的那个。
  - 切到 all 模式后排进 1023 到 1024 个任务；暂停能停下正在运行的编译。
  - 未安装包的覆盖设置会保留；清理未知包、非法模式都会被拒绝。
- 端到端测试还发现了两个问题，已在最终版本修复：
  1. 清理或重新编译取消的任务不会再排队，导致只重编了 1 个任务；
  2. 用 `kill()` 停编译进程会因为跨 UID 而返回 EPERM。

## 4. waydroid-desktop（`8760d2d`）

- **新增“翻译缓存”页**：显示预编译策略、存储和 JIT 大小、剩余空间、当前编译任务和队列。每个应用一行，显示已编译/总数、失败和“无入口”的原因、AOT 与 JIT 大小，可以设置“跟随 / 优先 / 关闭”，也可以重新编译或清理（AOT、JIT 或全部）。
- **命令行**：`waydroid-desktop berberis ...`，功能和页面一致。
- **特权助手** `/usr/libexec/waydroid-desktop-berberis`：用 `lxc-attach` 执行 `berberis_aot ctl`，参数逐项校验，只转发 JSON。polkit 按第一个参数区分两个动作：`status` 对当前活动的桌面用户免密码，`manage ...` 需要管理员授权。
- **AOSC OS 适配**：
  - `Aosc` 适配器用 `apt-get` 安装，包名都是 AOSC 的。设备上用 `apt-cache` 逐个核对过，全部存在，只有 sway、wayvnc、weston 还没装。
  - 运行时用 ABBS 构建的同一提交的 Waydroid，安装后执行 `apt-mark hold waydroid`。
  - 环境检查能识别仓库版 Waydroid 缺少 LoongArch 支持，也会提示 16K 内核。
  - `build-deb.py --distro aosc` 生成 `waydroid-desktop_0.3.0_aosc_loongarch64.deb`（loongarch64，106 MB，内含 Electron，sha256 `2b02e439…`），`install.sh` 接受 AOSC。
  - 打包时统一修正文件权限（之前有组可写的文件）。
- **测试**：Python 73 项、Node 5 项通过，界面构建成功。

## 5. 未完成

- 新库（`eed51b80…`，同时包含 `b7ac0b1b` 的入口改进）**尚未部署**。部署后系统 AOT 会再次重建；如果先在仓库里放好 `policy`（`mode selected` 加上关注的应用），重建就只覆盖这些应用。
- waydroid-desktop 的 AOSC 包**尚未在设备上安装**。安装会从源里装上 sway、wayvnc、weston。翻译缓存页还没有在真实图形会话里看过。
- 第二期：按应用关闭 JIT 持久缓存（需要改应用进程里的运行时），以及磁盘配额和自动淘汰。
