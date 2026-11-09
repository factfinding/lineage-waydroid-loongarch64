# 2026-09-25 13:09 回退与安兔兔停止测试诊断

用户运行应用后要求复查回退，并报告安兔兔两次似乎在 UI 测试返回跑分首页。
当前库 SHA-256 `7344d01db2274207f77bc5b3870cf49a19ece49a4e7ff850c577f3e777179278`，
build ID `91761299673d782e25660e8279772305`，与 11:32:56 部署一致。
本轮仅导出记录、读取日志与源码；没有修改翻译器、运行属性、清理记录或启动新跑分。
monitor/IR/code cache/prewarm 均为 1，boot completed=1，session/container RUNNING。
宿主 boot ID 仍为 `5ba34642-d7af-43a4-b858-99e1ad2e5862`，zygote 206/system_server 457 未变。

## 安兔兔退出：第二次已确认 JIT 偏移编码越界

| 时间 CST | 安兔兔主进程 | 系统退出记录 | 证据范围 |
| --- | ---: | --- | --- |
| 12:05:27 | 4844 | SIGNALED，status=6（SIGABRT） | 主进程死亡后系统启动 PID 6996 回到 MainActivity；未留存同次断言正文 |
| 13:07:26 | 6996，报错线程 9762 | SIGNALED，status=6（SIGABRT） | 明确 Berberis CHECK；主进程死亡后系统启动 PID 9767 回到 MainActivity |

第二次的直接日志：

```text
09-25 13:07:26.337  6996  9762 F berberis: frameworks/libs/binary_translation/assembler/include/berberis/assembler/loongarch64.h:1236: CHECK failed: 32772 <= 32767
09-25 13:07:26.337  6996  9762 E libc    : recursed signal handler call, aborting
09-25 13:07:26.425   206   206 I Zygote  : Process 6996 exited due to signal 6 (Aborted)
```

源码 `assembler/include/berberis/assembler/loongarch64.h:1236` 是
`EncodeScaledOffset()` 的 `CHECK_LE(scaled, max)`，scaled=offset/4。
上界 32767 对应 16 位有符号跳转偏移；实际 32772×4=131,088 字节，
上界 32767×4=131,068 字节，超出 20 字节。`EncodeOffset16()` 用于分支/JIRL，
属于宿主 JIT 代码生成的偏移范围失败，不是普通 ARM 指令缺实现后的正常解释回退。
当前实现用 CHECK 终止进程，导致测试 ActivityScoreBench 消失，系统恢复主界面；
因此用户看到“回到首页”并不表示这次测试正常结束。

第一次也明确为 SIGABRT，但现有日志没有保留其 CHECK 正文，不能直接证明两次为同一断言。
报错前具体 guest PC、生成区域和调用栈尚未捕获；不能仅凭 UI 阶段或已有浮点代码体积增长，
就将越界归因到某一条 guest 指令。应优先修复超范围分支的处理（长跳转/区域尺寸约束），
加入跨越短分支范围的前后向回归测试，再重新验证跑分。

crash buffer 只保留 Instagram 的旧 `setjmp checksum mismatch`，**单看 crash buffer 会漏掉这次错误**。
关键断言在 `logcat -b all`，主进程死亡在 ActivityManager/exit-info。
同刻有 tombstoned 请求和 crash socket short read，`/data/tombstones` 没有本次有效报告；
宿主 coredumpctl 自 11:30 的记录只有两份 Instagram UID 10140 的 core，没有这两次安兔兔 core。
这解释当前缺少栈证据，但不能据此推出具体信号处理根因。
两次主进程 exit-info 均非 LOW_MEMORY，宿主和 Android 框架没有对应重启。
3D 插件另有较早的 SIGKILL/LOW_MEMORY 记录，不能与这两次主进程 SIGABRT 混为一谈。

## 新回退结果

53 份新旧文件中筛选本 build 得 35 个留存进程、17 个包。按同进程身份扣除
`logs/jit-simd-tail-20260925/deploy/initial-records-compressed/raw/` 后：

- 解释尝试 140,328,830 次，JIT 拒绝 1,896 次，cached-entry 88,899,560，interpreter-only=0。
- 89 个增量编码，20 个助记符组；普通运算部分 79 个编码、14 组，共 123,605,543 次解释，均有 JIT 拒绝证据。
- 安兔兔主包 130,310,863 次，3D 包 6,279,163 次，两者合计占全部解释次数 97.3357%。
- dropped=0，skipped 增量 727,144,308（主动跳过，不是丢弃），无计数器下降或解析错误。
- 上批 SSRA/SLI/SDOT/REV16 的 6 个具体编码与新 build 全部记录相交为零。
- 没有新 build 原神留存进程；保留的旧 build 记录已排除，不能据此判断原神全部场景已无缺口。

| 普通指令组 | 新增解释次数 | 具体形态 |
| --- | ---: | --- |
| SQSHRN / SQSHRN2 / SQRSHRN | 85,286,676 | 有符号饱和右移缩窄，含高半部与新的 lane 宽度 |
| UMULL / UMULL2 | 18,823,880 | unsigned indexed H→S widening multiply |
| SQXTN / SQXTN2 / UQXTN / UQXTN2 | 16,982,063 | signed/unsigned 饱和缩窄与高半部 |
| FRECPE | 1,333,600 | V.2S 估算倒数 |
| TBX | 777,487 | 保留越界目的字节的多寄存器查表 |
| FCVTL / FCVTN | 376,640 | H↔S，即半精度转换 |
| FMAXV | 25,197 | S←V.4S 浮点最大值归约 |

当前分派已有部分相邻形态，但不能套用助记符认定这些编码已支持：
已有 TBL 不等于 TBX，FRECPE 4S 不覆盖 2S，S↔D 转换不等于 H↔S；
indexed widening 分派只接收 signed 形态，已支持的少量 narrowing 宽度也不覆盖这批全部形式。
79 编码和其拒绝/解释证据已保存在 `ordinary-gaps.json`，待逐项独立语义验证后补齐。

SVC 14,860,266，ISB 1,862,515，MSR 436，DC 40，IC 30 次解释，单独作为系统/同步边界；
BRK 只有拒绝，没有解释增量。本轮不能从这些计数推出 CPU 时间比例，
也不能证明缺失指令造成了偏移越界；二者是分别观察到的覆盖与正确性问题。

## 留存限制与证据

初始 10 个身份只匹配 6 个，4 个已不在当前留存文件中（QQ、Google 搜索两个、车载服务），
不能将它们后续执行计为零；另外 29 个新身份采用留存累计值。
每包最多四份文件，在线导出不是原子快照，计数是留存下界。

工作区 `logs/fallback-antutu-review-20260925-1309/`：

- `snapshot/` 原始导出、反汇编和累计报表；`analysis.json/txt` 为按进程扣基线后的结果。
- `ordinary-gaps.json` 为 79 个普通编码及应用分布。
- `logcat.txt`、`fatal-evidence.txt`、`first-stop-window.txt`、`second-stop-window.txt` 为退出日志。
- `exit-info.txt`、`exit-info-3d.txt` 区分主包与 3D 插件；`crash.txt` 是单独 crash buffer。
- `state.txt`、`processes.txt`、`kernel.txt` 为运行状态、tombstone/ANR 清单、进程和宿主日志。

本轮没有构建/测试代码变更，没有停止或重新运行安兔兔。监控继续开启。
