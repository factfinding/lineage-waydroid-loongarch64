from pathlib import Path
import json,collections,re,datetime
b=Path(__file__).resolve().parent;e=b/'evidence'
c=json.loads((e/'foundation2-costs.json').read_text());h=json.loads((e/'foundation2-hotbench.json').read_text())['summary']
a=collections.Counter((x['result'],x['instructions']) for r in c['rows'] for x in r['attempts'])
final=(e/'foundation2-full.log').read_text();assert (e/'foundation2-full.exit').read_text().strip()=='0'
passed=int(re.findall(r'\[  PASSED  \] (\d+) tests?\.',final)[-1]);skipped=int(re.findall(r'\[  SKIPPED \] (\d+) tests?, listed below:',final)[-1])
for n in ['cross-exec','large-aot']:assert (e/(n+'.exit')).read_text().strip()=='0'
assert (e/'build-product.exit').read_text().strip()=='0'
raw=json.loads((e/'runtime-unchanged.json').read_text())['mounted_library']
assert raw=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098'
areas='\n'.join(f'  {k:12} {v:8d} bytes  {v/c["bytes"]*100:6.2f}%' for k,v in c['areas'].items())
costs='\n'.join(f'  {k:24} {v:8d} bytes  {v/c["bytes"]*100:6.2f}%' for k,v in c['costs'].items())
bench='\n'.join(f'  {name:24} {h[str(i)]["instructions_per_call"]:12.5f} host instructions/call; {h[str(i)]["code_bytes"]:5d} bytes' for i,name in enumerate(['e8ecc / 19 ARM','search / 1544 dynamic ARM','FCVTZU / 32 ARM','NOP / 1 ARM','FMA / 32 ARM']))
stamp=datetime.datetime.now().astimezone().isoformat(timespec='seconds')
s=f'''热点成本、优化拒绝原因及统一 IR / 恢复基础实现
更新时间：{stamp}

本轮完成了可复现成本统计、优化拒绝分类，以及独立可测试的统一 IR 和恢复映射基础。
生产游戏仍使用 83d22a0a；新 IR 尚未接入原生发码、游戏调度或 AOT 加载。
因此本轮没有“游戏帧率提升”的结论，也没有把整个新优化后端宣称为已完成。

1. 统计范围与可靠性

使用 2026-10-30 捕获、当时逐块核对源字节的 38 个历史热点片段，来自
libyuanshen.so / libMmoron.so。原始索引见 corpus.json，逐块源指令见
source/runtime/arm64/backend_hot_corpus.inc。此次用当前源码重新编译，共 1,023 条 ARM
指令全部翻译，合计 100,976 字节。没有执行这些任意游戏片段，也没有新采集全游戏热点权重。

这是一组历史选出的热点样本，不是全游戏的所有代码，不是当前场景每帧加权成本。
合计静态膨胀为 {c['bytes']/(c['translated_instructions']*4):.4f} 倍，不能与此前“19 倍动态执行”混为一谈。

38 个片段逐个开启/关闭统计，比较翻译终点、成功状态、生成大小和所有机器码字节，全部一致。
统计仅在编译阶段记录；分析用的寄存器扫描不记账。每个发码单元有独立编号及完成标记，
不同 bundle 子单元的局部偏移不会混淆，未完成单元也不会伪装成安装成功的代码。
统计字段不进入代码生成参数语义或缓存 key。仍应只用已完成单元分析安装体积。

2. 生成代码成本

按位置分区，互不重叠且精确覆盖全部生成字节：
{areas}

entry 是入口代码，body 是主体；body 也含条件分支与不会每次执行的内联检查，不能简单称作
“每次必执行路径”。fp_cold 是延后生成的浮点兼容尾部，recovery 是故障恢复尾部，control 是
延后生成的回边/出口。38.90% 浮点冷路径与 8.09% 恢复尾部提供明确体积优化方向，
但没有测得它们占 38.90% 或 8.09% 的 CPU 时间。

按发码用途的第二维统计，同样互斥：
{costs}

state_access_and_moves 包含状态读写、缓存搬运和相关状态维护，并非只有内存 load/store。
FP 输入/结果检查与 arithmetic 标注目前针对 S 型向量乘法/FMA 的相应路径；其他未标注
浮点系列仍计入 other。other 达 68.80%，不能把 268 字节理解为所有实际算术的总量。
这两个维度可以交叉，不可将它们相加后再算百分比。

具体的 libMmoron.so+0xe8ecc（含末尾 BL，共 20 ARM）：
  总计 6,216 bytes；主体 1,828；FP 冷尾部 3,900；恢复 464；入口 24。
  主体中输入检查 544，结果检查 740，FP 环境 124，状态搬运 136，已标注算术 20。
  检查字节多，并不能证明检查动态开销恰好按这些比例分布；下一阶段要结合执行路径。

最大样本 libyuanshen.so+0x5d50eb0：26 ARM -> 12,892 bytes，其中 FP 冷路径 6,848。
详尽逐块数据与全部尝试记录见 evidence/foundation2-costs.json。

3. 优化为何拒绝

记录的是现有 Value / ExtendedValue 优化入口的尝试，含截短与回退重试，合计 371 次：
  too_short             308：44 次 0 指令；148 次 1 条；82 次 2 条；34 次 3 条。
  insufficient_savings   32：现有收益估计器认为不值得，不代表实测证明没有收益。
  control_shape         14：当前 plan 不支持该分支/回边/合流形状。
  external_entry         9：候选内部有其他入口，不能在没有入口状态协议的情况下吞并。
  register_pressure      1：当前寄存器分配失败。
  accepted               7：发生在 5 个不同片段。

32/38 个片段有这些尝试。仅看长度 >= 4 的候选共 59 次：接受 7、收益拒绝 32、
控制形状拒绝 14、外部入口 5、压力 1。短窗口次数受到前端切分方式与重试次数影响，
不能算成“优化失败率”，更不能算成运行时故障或 ARM 指令覆盖率。
没有记录到某种拒绝原因，不代表整个游戏不存在它；尚未覆盖翻译器的所有前置预筛选。

压力实例很具体：5d50eb0 偏移 48 的 11 条指令分配失败，随后截成 5 条和 6 条均接受。
所以该样本不是完全退回逐条翻译，而是丢失了跨片段的联合优化机会。

e8ecc 中的混合向量/访存序列只留下 1～2 条短 Value 候选。这和当前多套局部表示在
混合指令边界切开的结构一致；是优先建立统一表示的证据。它不代表现有浮点片段共享、
缓存、地址折叠等独立优化都没有运行。

新分类修正了“控制结构拒绝看起来像寄存器压力”的诊断歧义，保留旧 plan 的空值与
重试行为。原有性能计数器没有被重新定义；新统计另列，避免历史数据失去可比性。

4. 动态退休指令复核

龙芯 CPU2 固定输入微基准，每项 7 轮、每轮 20,000 次；使用真实退休指令 PMU，
要求计数器没有复用。包含相同的调用/循环壳开销，不能视为纯翻译指令净值：
{bench}

本轮最终 foundation2 与上一部署版对应基准的指令数、生成大小相同。
19 ARM 向量热点仍约 361.01 host instructions/call，即约 19.00 倍原始口径。
NOP 壳约 77.01 条，简单相减只能用作参考，不等同于严格分离全部包装开销。
当前数据没有全游戏每帧指令数，也没有各分类动态执行次数；没有据此外推 FPS。
最终 foundation2 的诊断开启/关闭也通过全部 38 个机器码逐字节对照。

5. 已落地的统一 IR

新增 optimizing_translator/ 独立静态模块，仅测试目标链接。
  • Region 拥有 ARM 源字节副本和源范围，外部输入数组改写不改变已构建副本。
  • 有类型的 ValueId、基本块参数、边参数、显式分支和状态快照。
  • X0..30、SP、V0..31、NZCV、FPCR、FPSR 共 67 个架构槽，以及内存效果 token。
  • 人工入口块与首个真实块分开，回到根块的循环不会重新读初始参数。
  • 边参数按并行赋值处理，支持菱形合流、根回边、嵌套循环及多个出口。
  • 显式 W 零扩展；按指令上下文区分 SP 与 ZR。
  • Load/Store 串联内存效果 token；每个访存绑定执行前快照。
  • Verify 拒绝未定义引用、跨块绕过参数、错误类型、错误访存顺序、不可用恢复值等。
  • 有可执行的参考模型用于语义验证及故障注入，预算用尽时发布下一块入口状态。

当前指令子集：MOVN/Z/K、不改标志的 ADD/SUB 立即数、无移位 ADD/SUB 寄存器、
普通非索引整数 load/store（8/16/32/64 位，含 unscaled）、B、CBZ/CBNZ。
未支持的指令明确拒绝整个候选。SIMD/FP 运算、标志生成、原子/屏障、helper/系统调用
尚未纳入优化；这些效果不能假装成纯节点。向量/标志/FP 状态目前只负责跨块携带和恢复。
块参数暂未做活跃性裁剪，所以这是正确性基础，不是已经高效的物理寄存器分配方案。

6. 已落地的恢复映射

虚拟 Snapshot 的 ValueId 在分配后通过 LowerRecovery 映射到：
  architectural home / host GPR / host vector / activation spill / constant。
每个架构值必须有类型匹配、边界合法的位置，缺少任何值就不能生成有效映射。

RecoveryRecord 包含格式版本、代码所属版本、宿主半开偏移范围、重试 guest PC。
表发布前检查有序、不重叠、范围与代码归属；查找用二分。
Restore 先验证全部位置，再用栈上临时 GuestState 收集所有来源，最后写入目标。
目标与 home 可以重叠，寄存器交换不会因为顺序写入破坏来源。
它不分配内存、不记录日志、不使用共享暂存区；spill 是当前 activation 私有的。
这里“全部成功才写目标”指验证失败不部分提交，不宣称对并发观察者原子发布整个结构。

测试覆盖：成功 store 后 load 故障不撤销旧 store、不提交失败 load 的目标；保留此前
脏状态与 FP/向量值；错误版本、PC、类型、溢出偏移和缺失分配拒绝；双线程独立 spill。

尚未完成的接线边界必须保持明确：
  • 没有新 LoongArch 原生 emitter 或 spill 分配器，分配位置由测试提供。
  • 没有把新表接进现有信号处理器；尚无 ucontext 解码、信号嵌套、helper 重入、
    宿主 FP 环境恢复以及代码对象 pin/reclamation 集成。
  • LowerRecovery 只能验证位置有效，不能证明 emitter 确实把对应值放在该位置。
  • 当前 Memory 参考回调要求一次标量访问失败不提交；不能把这当成真实硬件 SIMD/
    pair store 跨页部分提交语义，原子与内存顺序也仍需单独模型。
  • 数据结构是内存模型，不是持久化格式，没有擅自改 JIT/AOT 兼容版本。

7. 验证及交付状态

新增 16 项测试：4 项诊断、7 项 IR、5 项恢复。
最终完整套件：{passed} 通过，{skipped} 条件跳过，无失败。
单独跨 exec 持久缓存复用、>64MiB AOT 窗口测试通过。
基础 IR 的算术与 CFG 对照使用现有独立 ARM 解释器；不宣称本轮新增原生 ARM 真机 oracle。
完整套件还运行原有 FP/SIMD/信号/恢复/AOT 等参考用例。
本地 ASan+UBSan 检查 20,000 组 IR / 恢复映射变异输入通过。
clang-format 和 bpfmt 已执行；增量补丁回放后 15 个文件 hash 全部匹配。
libberberis、测试、runner/AOT 工具及 systemimage/vendorimage 构建通过；镜像未安装。

首次诊断编译发现新增统计作用域使 operands/operand_count 不可见，已移回外层，随后通过；
本地 sanitizer 首次链接遇到 Xcode 与 CLT SDK 的 TAPI 版本不配，指定配套 SDK 后通过，
没有修改系统工具链选择。失败记录与后续成功记录一并保留。

开发源码叠加于已有未提交改动，未提交、未推送。当前安装库仍为：
  {raw}
本轮没有替换库、重启游戏/Waydroid、修改 GPU 身份、同步补偿、应用数据或缓存。

8. 接续实现顺序（由本轮证据决定）

第一步：在这份 SSA 上做活跃性与参数裁剪，建立显式物理寄存器/临时寄存器约束、
有 spill 的分配器与边并行拷贝；先通过整数原生 emitter 对照。恢复值必须参与活跃性。
第二步：接入代码对象归属/寿命与 LoongArch 原生故障上下文，验证真实跨页故障、
信号嵌套和 helper 重入，再允许跨访存保留未写回的值。
第三步：纳入 FP/SIMD、FPCR/FPSR 效果和慢路径，连通目前被切成短窗口的混合热点；
沿用精确兼容路径，依据实际动态成本复用检查，不贸然放宽浮点语义。
第四步：让 JIT/AOT 共用上述流水线，版本化 IR 语义/物理约束/恢复格式与缓存兼容键。

不应根据本样本仅 1 次压力拒绝就放弃 spill，也不应只扩大寄存器池后宣称解决主要问题。
体积优化可继续针对 FP 冷尾部，但帧率优先的工作应关注混合窗口连接、状态搬运和检查执行。

交付入口：
  REPORT.zh-CN.txt                          本报告
  implementation.patch / manifest.json    对本轮起点的可重放补丁与每文件 hash
  source/optimizing_translator/README.txt   模块接口约定及未接线边界
  evidence/foundation2-costs.json           最终逐热点、逐类别、逐尝试统计
  evidence/foundation2-hotbench.json       本轮动态退休指令原始轮次与汇总
  evidence/foundation2-full.log             最终完整回归
  corpus.json                              历史热点样本来源和源字节指纹

远端活跃源码：/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation
持久维护包：/home/noctis/aosp-la64/lineage-waydroid-loongarch64/tests/backend-foundation-20261031
构建记录：/home/noctis/aosp-la64/logs/backend-foundation-20261031
设备私有验证：/home/noctis/.local/share/waydroid/data/local/tmp/backend-foundation-20261031
'''
(b/'REPORT.zh-CN.txt').write_text(s)
(b/'STATUS.txt').write_text(f'FOUNDATION_VALIDATED_NOT_DEPLOYED {stamp}\n{passed} passed / {skipped} conditional skips. Runtime remains {raw}.\n')
(e/'summary.json').write_text(json.dumps({'time':stamp,'passed':passed,'skipped':skipped,'new_tests':16,'diagnostic_regions':38,'static_bytes':c['bytes'],'dynamic_vector_host_instructions':h['0']['instructions_per_call'],'runtime_sha256':raw,'production_ir_enabled':False,'product_build':'passed','cross_exec':'passed','large_aot':'passed'},indent=2)+'\n')
print('Report written:',len(s.splitlines()),'lines')
