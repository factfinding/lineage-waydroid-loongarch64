# Geekbench 整数 SIMD 补齐与部署（2026-09-25）

已于 2026-09-25T17:07:22.361055+08:00 部署，最后检查 2026-09-25T17:11:01,880065240+08:00。
本轮补齐 16:38 采集中 7 类/23 个普通缺失编码及同族合法形式：
SRI、scalar D 整数 ADD、SADDLP、SADDLV、SRSHL、UABDL/2、SABA。
来源为 [Geekbench 回退采集](GEEKBENCH_FALLBACK_20260925.md)，
23 编码测试清单在 `runtime/arm64/geekbench_coverage_loongarch64_test.cc`。

## 实现

- 直接生成 LSX：SRI 保留目的寄存器高位；scalar D ADD 清零非活动位；
  SADDLP/SADDLV 逐级有符号拓宽求和；UABDL/2 无符号拓宽后求绝对差；
  SABA 使用有符号绝对差并模加到原目的寄存器。
- SRSHL 只使用每条 lane 的有符号低 8 位移位量，屏蔽超出 lane 宽度的移位，
  正确处理舍入、负数、零和超宽移位。
- 分析寄存器缓存和生成代码共用解码判定；所有读数在目的写入前完成，
  继续使用 write-through StoreV，不占用保留寄存器。整数运算保持 NZCV/FPCR/FPSR。
- 新增 14 个 LSX 汇编封装，独立 LLVM 编码核对。保留编码拒绝测试覆盖非法形式；
  相邻编码空间中的合法 TRN1/MOVI/MVNI 保持可翻译。

## 验证

`m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests berberis_runtime_arm64_loongarch64_microbench`
构建通过；宿主 x86_64 汇编测试 37/37 通过。未构建/部署新镜像，未测跑分提升。

新增 42 项用例；GNU binutils 2.42 与 LLVM 20.1.2 编码一致，QEMU 8.2.2 独立参考：
40 种形态、272 变体、5 种寄存器重叠、264 组输入，共 1,360 编码/359,040 次 ARM 执行。
覆盖所有合法 SRI 立即数和全部 256 种 SRSHL 移位字节。
解释器、JIT 缓存关闭/开启结果均匹配，并检查混合 region 的目的缓存更新。
生成器和复现说明：`tests/geekbench-coverage/`。

最终候选部署前后均通过 2,692 项普通设备测试，加单独跨 exec 1 项，共 **2,693 项**。
跨 exec 用例验证 guest/host 地址变化后持久代码缓存复用。
候选库和实际安装库分别执行上述 ARM 探针，输出与 QEMU 一致；
1,360 个被测普通编码及本次 23 编码没有回退，dropped=0。
探针自身的 FPCR/FPSR 写入与 SVC 仍有预期解释边界，不能称所有解释次数为零。
安装库探针未设置 LD_LIBRARY_PATH 或强制 monitor 环境变量，使用实际系统库与运行属性。

## 部署、基线与回滚

SHA-256 `a81234d19e3049a40dcc58d28a720f1b658dbccf926783abcfc5bb16f0649c9a`，build ID `e08aef58933ef4dd015e23fd60dd5e05`。
实际 overlay：`/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so`。
备份：`/var/lib/waydroid/deploy-backups/20260925-170720-geekbench-coverage/`，旧库 SHA
`b54600f6da72eb100413d6aced7d56eff47c17af1322adab1a1ae2356fae3bcd`。
停止 session/container 后备份旧库与 64 份旧记录，归档下载后逐文件校验通过。
旧库也下载校验；原始记录、应用数据、持久缓存、镜像、历史备份均保留。
15:25 的 ART/runtime APEX 和回溯修复保持不变。

以 noctis 启动 session，boot completed=1，session/container RUNNING。
挂载库哈希/build ID 和 zygote/system_server 的非 deleted 映射核对通过。
最终检查时容器 135126、zygote 205、system_server 459，框架 PID 稳定；crash buffer 为空。
此窗口未重现 Instagram 旧错误，不代表已修复。
宿主 boot ID `5ba34642-d7af-43a4-b858-99e1ad2e5862` 未变。
IR/cache/prewarm/monitor 均为 1，磁盘/内存缓存 128/16 MiB；monitor 非持久，重启后须恢复。

新基线 `logs/jit-geekbench-coverage-20260925/deploy/snapshot/`：
导出 65 份新旧记录，按新 build ID 选择 10 个进程、
6 个包，dropped=0。
后续按 app/build_id/pid/uid/started_ns 比较增量，旧 build 不能算本轮未补齐。
该启动基线尚无 Geekbench/原神进程；本次没有重新运行完整 Geekbench 跑分，仍需用户复测其他场景。

证据目录 `logs/jit-geekbench-coverage-20260925/`：`before/`、`this-task.patch`、
`final-source/`、`final-source-sha256.json`、`final-candidate/sha256.json`、`oracle/`、
`final-validation/`、`release-oracle/`、`installed-oracle/` 和 `deploy/`。
源码保持未提交状态，不能仅用 HEAD 复现；本轮补丁与开始时已有改动分别保留。
回滚时核对上方精确备份的旧库哈希，再按 DEVICE.md 停止 session/container、替换库、
重启并恢复属性；不清理数据。
