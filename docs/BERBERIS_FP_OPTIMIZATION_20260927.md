# Berberis 浮点 JIT 优化与部署（2026-09-27）

针对 [Geekbench 7 分项分析](GEEKBENCH_OPTIMIZATION_REVIEW_20260927.md) 中精确浮点执行成本和
代码体积问题，优化现有 JIT。没有放宽浮点结果、NaN 传播、舍入、FPSR 或逐条状态写回要求。
这轮没有新增指令覆盖，也没有再次运行约 122 分钟的完整 Geekbench。

## 实现

- 同一区域内相同语义的单精度向量 FMA/FMS、倒数步骤、比较及 min/max 共用一个生成的
  精确慢路径。各指令的小入口加载自己的输入，返回后提交自己的目的寄存器，再跳回正确
  的后续位置。语义键包含 lane 数、indexed 元素、absolute/zero 等参数，排除寄存器编号。
  共享代码仍是 JIT 机器码，通过区域内相对 BL 和 JIRL 返回；不进入解释器、不重新解码、
  不调用 C++ 运算辅助函数。生成代码入口已在栈帧保存宿主返回地址，叶例程使用临时 `$ra`。
- FMA 用整数范围检查区分普通有限数/正负零与 subnormal/Inf/NaN；精确异常处理仍保留。
  已有 FCSR 采样同时用于异常标志和恢复判断，省去一次重复读取。
- 新增只读 `ReadV`，在不修改输入的 FMA/minmax 和普通向量浮点二元运算中直接读取
  SIMD 缓存。会修改源操作数的步骤、比较、indexed 重排及 2S 清高位仍复制到临时寄存器。
  结果保持 `StoreV` 逐条写回 ThreadState，再更新缓存；没有延迟写回或跨指令合并 FP 状态。

浮点主体在 `lite_translator/arm64_to_loongarch64/lite_translate_region.cc`；此外补充 guest clone
与 CodePool 的锁保护，并修改四个已有测试文件。
按项目 `.clang-format` 格式化本轮变更；未提交或覆盖原有大量未提交修改。

## 同机交替 A/B

基线为当前旧镜像库 `ff75cbca2b50…` 对应源码重新构建的微基准。浮点候选先做 12 项、
各五轮完整对照；最终含 fork 修复的二进制再做下表四项和两个控制项、各三轮。
均交替次序、固定 CPU 0、每项 1,000,000 次，IR 开启，持久缓存、回退监控和 profiling 关闭。
每项核对结果 checksum，测试串行执行；表中为最终三轮中位数，负数表示耗时下降。

| 微基准 | 旧 ns/guest | 新 ns/guest | 耗时变化 | 旧 / 新生成字节 | 体积减少 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `mixed` | 7.4939 | 6.9807 | -6.85% | 62,892 / 9,324 | 85.17% |
| `simd_fmax4s` | 2.4834 | 2.3473 | -5.48% | 138,272 / 12,020 | 91.31% |
| `general_math_fma` | 24.5889 | 21.7952 | -11.36% | 193,952 / 26,216 | 86.48% |
| `general_math_steps` | 13.7079 | 11.8371 | -13.65% | 221,728 / 29,440 | 86.72% |

最终两个整数/SIMD 控制项变化在 0.5% 以内。此前 12 项五轮对照中，浮点比较几乎不变，
其他七个控制项约 -0.30% 至 +0.31%，均未越过 3% 回归门槛。代码体积是这些构造区域的
机器码字节，包含冷路径；不代表全部应用 RSS、总缓存或动态执行指令也减少同样比例。
这些微基准不能直接转换为 Geekbench 分数。共享慢路径增加局部调用/返回，正确性测试覆盖
异常结果；本表不是所有异常输入的性能保证。

开发中第一候选把最大正常指数的一段值误归入慢路径，mixed 耗时增加约 86%；数值仍正确，
但该候选未部署。范围边界修正后，浮点最终候选的五轮和发布版的三轮对照均恢复收益。
原长跳转测试因共享慢路径而从 >128 KiB 缩小到约 33 KiB；将其从 192 条扩大到 1,024 条，
保留原 `>131088` 字节断言及普通、NaN、FZ 三种执行情形，没有降低测试要求。

## 验收时发现的 fork 锁遗漏

第一版部署后，在 Instagram 冷启动验收前发现一个 PPID=1 的残留子进程。短暂 GDB 附加
后已正常 detach；主线程卡在 `InstallTranslated → CodePool::Add → mutex::lock`。
只读内存和精确 ELF 反汇编确认 futex 地址等于默认 CodePool 对象的 mutex（+56），
对象 owner PID 仍是父进程，进程本身已是子进程。缓存工作线程处于正常条件变量等待。

原 guest fork 已冻结持久缓存、监控、host-call registry 和 TranslationCache，却未冻结
实际安装机器码的 CodePool。`Add()` 在检查 owner PID 之前先加锁；子进程重置执行区域
并不能修复从已消失线程继承的锁。增加 LoongArch guest fork 的默认 CodePool 保护，
按代码安装后发布缓存的顺序获取 pool → TranslationCache，并在父、子及失败路径反向释放。
其他架构的 clone 路径、代码池结构布局、生成代码执行路径均不改变。

新增并发测试让另一线程持有默认代码池锁时执行 guest clone：未接入保护时子进程在 2 秒
alarm 超时退出，接入后约 210 ms 通过；同时检查父进程和 clone 失败后的代码安装能力。
这是验收中补上的具体 fork 缺项，不是对所有应用/所有 fork 锁问题已解决的声明。

第一次部署后全套测试另有一次提前安装 fixture 失败。原用例把一次 try_lock 的 mapping
提示当作可靠送达；源码允许忙时丢弃提示。旧/新二进制各 220 次单独重复均未复现，不能
声称捕获了原失败时的丢弃事件。测试改为最多 64 次通知重试，拒绝计数和最终发布断言仍严格；
没有改变运行库的提前安装策略。保留失败日志及重复结果，后续全套重新验收。

## 验证与产物

- 基线：3,623 常规用例及独立跨 exec 缓存复用通过。
- 最终候选：3,625 常规用例通过，两个 opt-in 用例在普通运行中跳过；独立跨 exec 另行通过。
  跨 exec 包含 NaN FMAX 冷路径、FMA、运行边界和不同客体/宿主地址，子进程复用缓存、不重新排队编译。
- 新增连续指令测试覆盖 13 种浮点形式、不同目的/源及重叠、16 种 FP 控制、32 组输入、
  映射开关和两个宿主安装地址。单条结果由已有独立 ARM oracle 测试约束，再与多条共享路径对照。
- 使用 `m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests
  berberis_runtime_arm64_loongarch64_microbench` 构建；未修改镜像或其他系统模块。

最终库 SHA-256：`445f72c16a7186b4c7c46b2965709dd11419a359f1a70b0db77d65cd72d2e522`。
Build ID：`298871ad0099c5dbc03434d78edf4374`。
测试 SHA：`feab078ffcaae8f7b364add961a529044734895e6f3379cbfbe973707e40dab3`。
微基准 SHA：`c3a5cea6edcf2d8316fa99513c73dc84fb1b55c3ca2353673f26e369d3d98fff`。

## 部署和回滚

17:23:49 CST 最终仅安装 Berberis 覆盖库，随后 boot=1、59 个挂载文件哈希、30 个第三方包/UID、
宿主 boot ID `b1822023-e5d2-40d6-9801-4422932606ec` 验证通过。其余镜像文件哈希不变；
目前唯一覆盖文件是 `/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so`。
保留 memory=64、disk=128、ahead/cache/prewarm/monitor/IR/bundles=1 及运行模式，启动后逐项回读。
这些属性仍不跨 Waydroid 重启持久保存；源默认设置和此前未定位的原神提前安装崩溃问题未改变。

最终备份：`/var/lib/waydroid/deploy-backups/20260927-172346-fp-opt/`，保存第一版 5ac1 库、
47 份回退 profile 归档和部署元数据。任务原始 ff75 库位于
`/var/lib/waydroid/deploy-backups/20260927-170752-fp-opt/`，该目录另有 37 份部署前 profile。
两次旧库和归档下载后均逐项校验 SHA，原数据、缓存、profile、旧备份、GPU 选择和镜像未清理。

原始库来自基础镜像，因此完整撤销本轮改动是移除新增覆盖文件，重新暴露 ff75 库。
先以 noctis 执行 `waydroid session stop`，再以 root 运行最终备份目录中的
`rollback-original-library.py`；它会核对当前 445f 库及原始 ff75 备份并停止容器。
随后按 DEVICE.md 启动用户会话、恢复同样属性、检查挂载哈希。不要把中间 5ac1 库或
旧的完整镜像回滚脚本当作本轮原始回滚目标。

## 部署后复核（17:33:30 CST）

- 完整 3,625 用例通过、两个 opt-in 跳过；独立跨 exec 通过，子进程 hits=3、queued=0，
  客体及宿主安装地址均变化。集成 runner 完成 23 项微基准与 23 份 perf stat。
- 八个真实安装库 ARM 工作负载的 checksum 均与独立参考相符；八份独立 profile 的实际
  opcode/build 记录对为 0、dropped=0，普通冷解释 skipped=25,231。这是探针覆盖结果，
  不是所有应用的全量缺口结论。
- Instagram 四轮主进程 PID 4645/5192/5780/6330 均持续存活，第二、四轮 Home/resume
  通过；轮间和最后 force-stop 后没有 Instagram 残留进程，没有手工清理子进程。
  第二轮截图确认首页 feed 已加载；第一轮截图受界面过渡遮挡，不声称所有轮次均有清晰视觉验收。
- **后台日志并非完全干净**：第三轮 GPU 探测子进程 6112（BloksDeviceGpuM）在
  `FallbackMonitor::Open → close → android_fdsan_close_with_tag` 触发 fd 334 归属告警，
  记录的 owner 为 Parcel。tombstone 是 signal 35 debuggerd 的告警转储，不是 SIGABRT；
  本地 bionic 源码显示此信号来自 WARN_ONCE/WARN_ALWAYS 分支。主进程未退出，后续采样
  不再看到此子进程，但不能据此推断它成功完成任务。该 FD 生命周期问题尚未定位或修复，
  也未证明由本轮浮点变化引入；不能把只检查主进程的 smoke 输出解释成所有子进程无告警。
- Geekbench 主进程 Android 6898 / host 85628（starttime_ticks=2994929）启动及主页显示正常。
  17:30:20 精确 445f ELF/映射核对后，jit_fallbacks=0，普通冷入口解释=76,123，
  region installs=4,999；这是启动采样，没有执行完整 CPU 跑分。
- 17:33:30 boot=1、属性回读、库哈希和宿主 boot ID 再次通过；zygote/system_server/
  SurfaceFlinger=208/472/265。Geekbench 留在前台，Instagram 已关闭。crash buffer 保留上述
  子进程 fdsan 转储，没有清空日志掩盖诊断。


## 后续范围与证据

完整 Geekbench 分数仍为此前的 52/213，没有宣称新成绩。当前 APK 的自动化 Activity 在
`onStart()` 直接退出，没有可用的单项自动化入口；没有修改 APK 或通过内部注入绕过该限制。
Photo Editor / Video Player 的真实阶段采样和完整跑分收益仍待新的实际运行验证。

所有本地证据在 `logs/geekbench-fp-opt-20260927/`：基线/候选/最终二进制及 SHA、
任务前源码与 `task-release.patch`、完整及跨 exec 日志、`ab-final` 五轮、`ab-release` 最终三轮逐次 JSON 和中位数、
部署备份、挂载验证、安装库探针和应用启动记录。早期候选数据保留用于审计，不作为部署结果。
