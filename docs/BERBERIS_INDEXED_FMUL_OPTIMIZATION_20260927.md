# 原神索引 FMUL 与位测试分支优化（2026-09-27）

## 实现和范围

19:43:30 部署新的 Berberis 单库覆盖，SHA-256
`8064a78a1a2861ffda076e62c0e11b7a25aee9e76fb523c3944dfc63d7145d7f`，
build ID `322a803d0762a46f5887b72effc4c08a`。此前库为 `445f72c16a7186b4…`。
基础 system/vendor 镜像仍是 9 月 26 日版本，没有构建或发布新镜像。

本次针对原神 B 服 `com.miHoYo.ys.bilibili` 的实际指令采样：19:02 的主线程 JIT
样本中，约 19.50% 落在含索引 FMUL 的区域。这是区域占比，不能当作该指令独占时间。
典型 51 条 guest 指令区域含 9 条索引 FMUL，旧版生成约 24 KiB 宿主代码。
采样、活进程代码匹配和反汇编证据分别在
`logs/genshin-load-20260927-1901/` 和 `logs/genshin-instructions-20260927-1910/`。

生产修改集中在 `lite_translator/arm64_to_loongarch64/lite_translate_region.cc`：

- 索引 `FMUL V.2S/V.4S,V.2S/V.4S,V.S[index]` 的普通有限输入改用 LSX
  分量广播和 `VFMUL.S`，读取安全的 SIMD 缓存源，结果仍通过 `StoreV` 写穿。
- 复用已有的 FPCR 舍入模式、FPSR 异常标志和宿主 FCSR 保存/恢复规则。
  非规格化数、NaN、无穷大以及需要精确处理的下溢边界仍走区域内共享的精确慢路径。
  2S 运算先清零不参与运算的高半部；没有把乘法替换成 FMA，也没有放宽浮点语义。
- `TBZ/TBNZ` 直接读取缓存源，用一条 `BSTRPICK.D` 提取所测位，再条件跳转。
  去掉原来的缓存搬运、右移、构造常数 1 和 AND；支持位 0–63 及零寄存器。

没有改变 GPR/SIMD 写穿规则、缓存限额/默认值、区域入口状态装载或缓存写盘策略。
64 位双精度和标量索引 FMUL 保持原路径。

## 同机性能对照

旧实现与候选使用相同的新基准程序，CPU 0 绑核，五轮交替 A/B，每次 100 万轮、
每轮 64 条 guest 指令。原神已关闭；测试进程单独禁用持久缓存和采样，不修改应用属性。
表中为五轮中位数；生成字节包括区域入口、快速路径、慢路径和出口。

| 构造基准 | 旧 ns/guest | 新 ns/guest | 耗时变化 | 旧/新生成字节 |
| --- | ---: | ---: | ---: | ---: |
| 索引 FMUL 2S，四种索引 | 42.3168 | 11.1792 | −73.58% | 85,024 / 24,256 |
| 索引 FMUL 4S，四种索引 | 92.9757 | 10.9792 | −88.19% | 164,384 / 28,960 |
| TBZ/TBNZ 与 ADD 交替、分支不跳转 | 0.3396 | 0.2379 | −29.95% | 1,084 / 700 |

两种乘法基准使用固定普通数值，避免累计依赖把循环变成下溢测试。八项未针对修改的
对照基准耗时变化为 −0.50% 至 +1.01%，生成代码大小均不变，所有校验值一致。
新乘法基准的代码体积分别减少约 71.47% 和 82.38%。
**这些不是原神同场景 FPS、整场景代码体积或完整 Geekbench 新成绩。**

## 正确性验证

- `m -j8` 构建库、设备测试和微基准成功。
- 307 项浮点/位测试专项通过。浮点使用既有 GNU/LLVM 编码及独立 QEMU ARM 参考结果，
  覆盖所有索引、2S/4S、寄存器重叠、四种舍入及 FZ/DN 组合、特殊值和宿主 FCSR 恢复。
- 共享慢路径测试加入八种索引 FMUL；比较单条/组合区域、缓存开关和两个安装地址，
  检查完整寄存器、FPSR 和返回位置。
- 新增分支测试枚举 64 个位、TBZ/TBNZ、X0/X20/XZR、缓存开关及五种位分布，
  同时检查原寄存器、SP 和 NZCV 没被破坏。
- 最终完整套件 **3,626 项通过、2 项 opt-in 跳过**；独立跨 exec 用例另外通过，
  子进程 guest/host 地址均改变，hits=3、queued=0、written=0。
- 23 项标准微基准及配套 `perf stat` 完成；专项五轮 A/B 的 11 项均无超过 3% 的退化。
- 旧/新实际安装库分别执行同一个独立 ARM FP oracle，303 种形式、909 个编码、
  1,861,632 次运算的输出均与留存 QEMU 参考逐字节相等。部署后另有八类 ARM workload
  checksum 通过，八份独立 profile 无 opcode/build 缺口记录、dropped=0。

初次完整套件的 `PrefixKeepsFullAnalysisWindowDependency` 读缓存失败一次。
旧版 100 次、候选 30 次专项重复未复现；当时没有记录入队计数，不能断言其具体调度次序。
该测试未确认非阻塞 Store 是否入队。已按同一 fixture 的 Save 合同补上等待、
只对明确计数的 admission drop 有界重试，以及 written=1 断言；拒绝或磁盘错误不会被重试掩盖。
修改后专项 100/100 和完整套件通过。仅调整测试，不改变生产缓存策略。

## 原神运行复查

重新启动 B 服，依次看到加载进度、进入游戏的门和剧情画面；没有跳过剧情或进行战斗操作。
Android PID 2725 / host PID 113409、starttime_ticks=3808494，实际映射库的文件哈希、
inode 和本 build 的计数器符号偏移均已核对。19:54:43 累计 `jit_fallbacks=0`，
普通冷入口解释 3,242,358 次，区域安装 344,902 次；后两项不是缺失指令回退。
19:54:44 最终 crash buffer 为空，zygote/system_server/SurfaceFlinger 仍为 206/482/252，
21 项运行属性回读通过。游戏保留在运行状态供继续体验。

本轮只是启动、加载及剧情画面的短时验收，没有同场景帧时间 A/B 或长时间游戏稳定性结论。
第一次诊断脚本按名字比较框架进程时断言，未保存中间身份，不能重建其具体原因；
部署和之后的快照中真实框架 PID 相同，日志没有相应死亡记录。已改为核对 init/zygote
父子关系并逐次落盘，随后各窗口通过。详情在 `smoke-instrument-note.md`；
不把首次诊断脚本退出记作游戏崩溃，也不把该次不完整检查算作通过。

## 部署和回滚

唯一覆盖文件为
`/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so`。
已验证 boot_completed=1、59 个挂载文件哈希、30 个第三方包/UID 和宿主 boot ID 保持。
memory=64 MiB、disk=128 MiB，ahead/cache/prewarm/monitor/IR/bundles=1，
mode=lite-translate-or-interpret，均已回读。这些运行属性仍不跨 Waydroid 重启持久保存。

备份 `/var/lib/waydroid/deploy-backups/20260927-194324-indexed-mul/` 保存上一版 **445f**
覆盖库和 55 份回退 profile，已下载并逐文件校验。原始数据、持久缓存、profile 和旧备份均保留。
GPU、Helper、Mesa、ART/runtime APEX 与镜像不变。

回滚本次更新时，先以 noctis 停止图形会话，再以 root 执行该备份中的
`rollback-library.py`，恢复 445f 覆盖库；然后按 DEVICE.md 以 noctis 重启会话，并恢复
`saved-runtime-properties.json` 的属性。不要使用上一轮撤销到 ff75 的脚本代替本次回滚。

## 源码和证据

`logs/genshin-indexed-mul-20260927-1925/` 保存 `source-before/`、`source-after/`、
五文件 `task.patch`、源码及产物 SHA 清单、冻结的旧/新库和基准、专项/完整测试、跨 exec、
五轮 A/B、部署备份校验及运行检查。HEAD 不能重现当前脏工作区，未提交或推送任何源码。
本机缺少 GNU AArch64 汇编器，重新生成 FP oracle 的尝试未完成；设备验证使用留存的
独立 ARM oracle 和已生成参考数据，没有把该次尝试计为成功验证。

原神此前提前安装 warm-start 崩溃和 Instagram 子进程 FD 生命周期告警仍是未解决历史问题，
本次不宣称修复。新 build 使用自己的持久缓存身份，首次启动会重新积累相应代码记录。
