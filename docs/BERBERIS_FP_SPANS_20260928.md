# 2026-09-28 连续浮点执行环境与向量延迟写回

本轮连续向量浮点优化 **bc7f595d** 已部署并完成验收。
64 MiB/ahead=1/monitor=0保持；实现、部署前性能与验证限制如下。

## 2026-09-28 20:53 CST 连续向量浮点优化已部署

按用户要求部署最终验证库 **bc7f595d43a62606f5779c4b41ca684c5240ccba6a81db384937769e9b0b04ce**，
build ID `e8aa681dae9b8641cacbbab2d75e0c69`，冻结产物位于
`logs/jit-fp-span-20260928/candidate-verified/`。安装时间20:51:10，验收20:53:52 CST。
部署后 **3,960常规测试通过、2个opt-in跳过**；独立跨exec通过，实际安装库8类ARM负载
校验全部正确，8份私有监控记录的build ID均对应新库。
Android boot=1，zygote64/surfaceflinger/system_server的PID 207/248/476在验收期间稳定；
zygote64/system_server已映射新库且无deleted映射，最终crash buffer为空。
58个固定运行文件、生成启动属性及30包/UID检查通过；
64 MiB/ahead=1/monitor=0、disk=128 MiB和cache/prewarm/IR/bundles=1保持。
本次替换库overlay并重启Waydroid，应用数据、持久缓存和监控记录保留，完整镜像仍为9月26日。

回滚目录 `/var/lib/waydroid/deploy-backups/20260928-205103-fp-span/`；旧0a8db1库和60份记录归档已下载并校验SHA。
停止noctis会话后以root运行该目录`rollback-library.py`可恢复 **0a8db1**；
再以noctis启动会话、及时打开UI，恢复同目录`saved-runtime-properties.json`。
宿主boot ID `4e694abe-6228-48c6-a690-9b0c80a2add3`未变。
证据 `logs/jit-fp-span-20260928/{deploy,installed-full-suite,installed-cross-exec,installed-workloads,deployment-verified}/`。
这次部署未重测游戏帧率/Geekbench；性能与语义限制见[实现报告](BERBERIS_FP_SPANS_20260928.md)。
历史提前安装崩溃及Instagram/Play启动ANR未作为本轮修复项。

## 最终实现范围

热点 IR 中至少两条相邻、同一精度、无内部入口隔断的已审计128位向量指令可形成
浮点执行区段。覆盖FMLA/FMLS、按元素FMUL、FABD、FSQRT、双精度比较/min/max及FABS/FNEG。
标量、单精度比较/min/max、普通向量FADD/FSUB/FMUL/FDIV、pair、转换、倒数和未审计路径保留原有实现。
不改变指令顺序，不做fast-math、运算重排或浮点死代码删除；不是通用SSA或全局分配器。

- 仍使用现有5个向量缓存寄存器vr4–vr8，已缓存的完整目标可留在寄存器中，出口同步。
  扩展目标缓存资格仅授予实际进入该区段的指令；冷区域及其他路径保留旧选择规则。
- a3保存宿主FCSR、a4保存客体FPCR、a5累积已提交FPSR，一段只进入/离开一次浮点环境。
  每次运算仍读取和检查自己的Cause；不把失败的试算标志并入客体FPSR。
  退出时先比较当前FCSR与保存值，相同便跳过会串行化流水线的控制寄存器写操作。
- 双精度用a6保存“缓存值已检查为正常数或零”的运行时位图。每次目标更新清对应位，
  慢路径返回清全部位，精度切换结束区段。不会因为输入正常而推断输出正常。
  单精度保留原批量检查；实测位图分支未带来收益，却增大代码。
- 快路径结果在临时寄存器中通过全部检查后才提交。每个延后生成的慢入口保存该指令
  之前的GPR/向量脏位快照，先同步已有结果/标志并恢复宿主FCSR，再调用已有精确ARM
  数学叶函数。共享恢复叶函数重建环境，快慢路径在同一个目标提交点会合。
- 非适用指令、精度切换、内部入口、分支/出口关闭环境。访存前FP环境已同步；普通
  整数访存继续使用原有寄存器故障快照。无跨区域脏状态、运行时栈帧或ABI变更。

r21、tp、s7客体PC、s8线程状态、s0–s6 GPR缓存的用途不变；a3–a6仅在这些已审计区段
保留，新增lowering不能擅用。慢叶函数不访问客体内存、不调用外部helper、不退出生成代码。
持久缓存配置key加入FP区段/检查复用开关；格式仍v3，build ID隔离旧代码。

## 独立验证与已知限制

[可重现说明和工具](../tests/fp-span/README.md)。GNU与LLVM独立编码一致，QEMU AArch64
提供6条序列、6个前缀、8种FPCR、16组输入共4,608组完整向量/FPSR结果；两种复用开关
均验证，包括有限数溢出后进入慢路径、NaN、非正规数、上下半向量异常和别名。
已有608项普通值/特殊值数学参考增加映射IR模式，共3,735,552次参考执行；用无副作用
的同精度符号指令配对，保证适用项确实进入新路径，不被孤立指令门限绕过。

测试另覆盖混合脏GPR/SIMD后进入FP慢路径、分支内部入口、MSR/MRS控制状态、真实
PROT_NONE故障、异步SIGUSR1同步回边，以及磁盘重载后guest/host地址重定位。
异步测试使用自定义宿主handler设置pending，不等于完整客体信号ABI验证。

早期实验也把普通向量加乘接入精确数学路径，但成本大幅增加，最终已移除该扩展。
现有`TranslateVectorFpBinary`未完整处理FPCR/FPSR，本轮保留原行为；这项既有语义问题
不能因没有解释器回退而认为已解决，也不能与完整检查路径直接当作等语义性能比较。
孤立指令进入新环境曾使混合FP构造负载变慢，最终以相邻适用指令门限避免该退化。
单精度比较/min/max既有路径本就主要用整数次序键，没有足够环境成本可消除，
接入共享环境反而增加开销；它们同样保留旧路径，不能声称所有浮点运算都已优化。

## 冻结候选

SHA `bc7f595d43a62606f5779c4b41ca684c5240ccba6a81db384937769e9b0b04ce`，
build ID `e8aa681dae9b8641cacbbab2d75e0c69`；匹配符号SHA
`1541193f43273cbd89d50bc5c09c23edc8b8f8dfa9eb3bb3df8059c9f01b1750`。
权威候选为 `logs/jit-fp-span-20260928/candidate-verified/`，身份为
`candidate-verified-sha256.json`。其余`candidate*`目录是历史实验，勿部署。
源码最终快照、与既有未提交状态的差异和全部原始结果保留在同任务目录。
最终冻结测试二进制 **3,960常规测试通过、2个opt-in跳过**；独立跨exec父子通过，
子进程3次命中且queued=written=0。标准23项微基准/perf完成。两轮被性能门限拒绝的
候选及其原始数据保留，只有`candidate-verified`为本轮最终结果。

## 最终性能对照

同一可执行文件开关FP区段、CPU 0、五轮交替、每轮1,000,000次，以下为中位耗时变化。
12项比较全部通过3%门限；普通加乘、孤立FP、混合负载和单精度max代码体积均与关闭
FP区段时相同，执行变化在约-0.40%～+0.97%。表内均为构造微基准，不是应用帧率/跑分。

| 测试 | 执行耗时变化 | 生成代码体积变化 |
| --- | ---: | ---: |
| 连续单精度FMA | -41.92% | -8.54% |
| 连续双精度FMA | -52.85% | +3.34% |
| 单精度向量平方根 | -76.78% | -13.79% |
| 单精度向量绝对差 | -44.98% | -10.39% |
| 双精度向量相等比较 | -28.47% | +20.44% |

这些FP构造负载编译耗时下降，具体阶段和原始耗时见`ab-verified/summary.json`。
IR节点仍136字节；双精度FMA/比较代码体积增加的代价保留，不能笼统宣称所有生成代码变小。

最终八类编译器生成ARM负载三轮校验全对，全部通过3%门限，稳态变化-1.37%～+0.66%。
其中浮点点积仍基本持平；不能把向量构造负载的提升泛化到所有浮点程序。早期候选
间接调用短测+3.70%触发门限，保持同一客体/库、20,000次/五轮复测仅+0.03%；
最终库该项三轮+0.44%。所有原始失败与复测证据保留。

最终五个开源负载三轮对照完成，35次独立进程执行产生105组结果，全部与同一源码
原生LA64参考校验一致。稳态中位耗时变化：Monte Carlo +0.15%、LU **-14.73%**、
FFT -0.54%、间接寻址double -0.10%、LZMA +0.42%；全部在3%退化门限内。
这些是指定单线程负载，不是Geekbench分数或游戏帧率。

LU的早期候选稳定退化约4.1%。仅缩小缓存选择范围未消除退化；perf统计显示执行
指令与分支减少但cycles增加，反汇编定位到两个相邻的2D按元素乘法后接普通减法。
新环境曾无条件写回FCSR，而旧路径跳过相同值；补回条件恢复后，LU三轮完整校验通过，
稳态耗时从1.146789秒降至0.975764秒（-14.91%）。最终复测已完成，见上段。
证据`lu-scoped/`、`lu-perf/`、`scimark-arm64.S`和`lu-conditional/`均保留。

没有提交/推送；候选已按上方部署记录安装，没有新Geekbench成绩或游戏帧率结论。
历史提前安装崩溃及Instagram/Play启动ANR原因未作为本轮修复项。


## 收尾与现场状态

证据目录 `logs/jit-fp-span-20260928/`：`standard-verified/`、`cross-exec-verified/`、
`ab-verified/`、`workloads-verified/`、`open-source-verified/`为最终候选验收。
`source-before/`/`source-after/`、`task.patch`和`source-sha256.json`单独保存本轮增量；
`candidate-verified-sha256.json`对应库、匹配符号、测试和微基准。其他实验目录保留用于审计。
源码、产品输出和冻结候选逐项SHA检查，两个Git项目的`diff --check`通过。
部署前验证期间仍安装0a8db1，见`final-state.json`和`validation-complete.json`历史快照。
后续用户授权后已于20:51:10安装bc7f595d，现场状态与回滚以本文顶部部署记录为准。
部署后验收为`deployment-verified/result.json`，此前冻结验证记录不作追溯改写。
