from pathlib import Path
import json,re,datetime,collections
b=Path(__file__).parent;e=b/'evidence'
for n in ['native17-foundation','native17-full','cross-exec-native17','large-aot-native17','workloads-native17','perf-native17','perf-branches-native17','perf-branches-prelayout','build-product6']:
 assert (e/(n+'.exit')).read_text().strip()=='0',n
full=(e/'native17-full.log').read_text();focus=(e/'native17-foundation.log').read_text()
passed=int(re.search(r'\[  PASSED  \] (\d+) tests',full)[1]);skipped=int(re.search(r'\[  SKIPPED \] (\d+) tests',full)[1]);focused=int(re.search(r'\[  PASSED  \] (\d+) tests',focus)[1])
hashes=json.loads((e/'native17-hashes.json').read_text());installed=json.loads((e/'installed-state.json').read_text())
assert installed['boot_completed']=='1' and installed['installed_runtime_sha256']=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098'
assert json.loads((e/'private-native17-verification.json').read_text())==hashes
assert json.loads((e/'source-product-verification-native17.json').read_text())['product_matches_tested_candidate']==hashes['libberberis_arm64.so']
assert json.loads((e/'patch-replay-native17.json').read_text())['files_matched']==18
work=json.loads((e/'workloads-native17.json').read_text());perf=json.loads((e/'perf-native17.json').read_text());branches=json.loads((e/'branch-attribution-native17.json').read_text())
assert len(work['rows'])==80 and len(perf['rows'])==30
for row in perf['rows']:
 f=[line.split(',') for line in row['perf_raw'].splitlines() if ',instructions:u,' in line]
 assert len(f)==1 and float(f[0][4])==100
assert all(x['errors']==0 for x in work['rows']+perf['rows'])
# The final layout changes only native emitter/tests/README after the sanitizer run.
for n in ['optimizing_translator/region_ir.cc','optimizing_translator/native_allocation.cc','optimizing_translator/include/berberis/optimizing_translator/region_ir.h','optimizing_translator/include/berberis/optimizing_translator/native_allocation.h']:
 assert (b/'source'/n).read_bytes()==(b/'checkpoint-native16'/n).read_bytes(),n
assert '14030 accepted' in (e/'portable-sanitize-native16.txt').read_text()
stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
summary={'time':stamp,'candidate':'native17','candidate_sha256':hashes['libberberis_arm64.so'],'full':{'passed':passed,'skipped':skipped},'focused':focused,'installed':installed,'workloads':work['summary'],'perf':perf['summary'],'branch_attribution':branches,'deployed':False,'full_new_backend_coverage':False,'performance_gate_passed':False}
(e/'validation-native17.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n');(e/'validation-summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
g=json.loads((b/'ACTIVATION_GATES.json').read_text());g['private_candidate_sha256']=hashes['libberberis_arm64.so'];g['last_installed_verification']=installed
g['regression_tests']={'candidate':'native17','passed':passed,'skipped':skipped,'focused_tests':focused,'full_new_backend_coverage':False}
g['current_candidate_validation']={'candidate':'native17','build':'passed','full_suite':summary['full'],'focused_suite':focused,'cross_exec':'passed','large_aot':'passed','workloads':'8 correct; five alternating rounds; five-workload PMU three adjacent alternating rounds; not dynamic native coverage','product_images':'product6 passed; not installed','connection_blocker':None,'performance_gate':'NOT PASSED: decimal elapsed +5.840% with instructions -8.747%; RLE elapsed +2.025% with instructions +14.165%. Controlled synthetic workload result, not application/FPS acceptance.'}
g['gates']['native_integer_cfg_memory_spills']='native17 semantic conditions, bounded non-forward polling, fallthrough layout and out-of-line pending exits validated; full integer/global allocation still pending'
g['gates']['native_fault_and_async_signal_recovery']='native17 exact fault snapshots and bounded pending exits passed, including maximum forward chain; full guest delivery/sigreturn/nesting/reentry pending'
g['gates']['cross_application_correctness_and_performance']='pending. Native14 regressions reduced in native17 but decimal remains ~5.8% slower and RLE ~2.0%; actual apps and dynamic coverage not measured. See REPORT.control.zh-CN.txt.'
(b/'ACTIVATION_GATES.json').write_text(json.dumps(g,indent=2,ensure_ascii=False)+'\n')
coverage=json.loads((b/'COVERAGE.json').read_text());coverage['last_validation']={'candidate':'native17','scope_change':'No additional guest instruction families in native15-17; control lowering/poll/layout improvements only','full_new_backend_coverage':False}
(b/'COVERAGE.json').write_text(json.dumps(coverage,indent=2,ensure_ascii=False)+'\n');counts=collections.Counter(x['new_backend'] for x in coverage['entries'])
lines=[f'{stamp} native17：条件降级、信号轮询与热路径布局；阶段验证完成，整体未完成、未部署','',
'实现与边界',
'1. native15只在内部非前向边轮询待处理信号。每个循环必经这种边，严格前向路径最多64条guest指令就到轮询或外部出口，因此异步延迟仍有界。同步访存故障继续使用精确的指令前快照。后续增加辅助函数或扩大region预算时必须重新验证这个界限。',
'2. native16将条件保留为kCondition语义节点，IR语义版本升为5。在块内按精确SSA标志值和加减法进位约定复用LBT条件结果；块入口清空匹配，CCMP选择结果、逻辑/软件标志不会误用旧硬件状态。其他情况从canonical NZCV求值。标志生成和条件分支直接使用已分配输入，减少中转。',
'3. native17让相邻后继顺序执行，其他边复制放到独立控制代码；待处理信号的状态发布/退出移到正常路径之外。复制前捕获源位置，不依赖发码顺序。遵守现有enable_lbt_conditions/enable_lbt_flag_spans开关，HWCAP仍控制真实可用指令。没有改变guest可见的算术、访存和同步故障语义。',
'这些改动没有增加已支持的guest指令类别；现有分配器仍是局部线性扫描加受限区域参数保留，并非完整的全局区间分配/合并。', '',
'受控成本拆解',
'固定验证机CPU2，缓存关闭，同一进程配置，100000次测量加预热；各阶段3轮交替。计数包含进程启动、1100次预热、测量段和lxc包装，耗时是负载自行报告的测量段；两者范围不同。不是纯热点静态膨胀、每帧成本或真实应用覆盖率。',
'相邻阶段分支计数实验的百分比均相对native16关闭新后端的对照，不能与早先不同批次耗时逐项当作同一基线：']
for name,groups in branches['prelayout'].items():
 for tag in ['native14:1','native15:1','native16:1']:
  d=groups[tag]['percent_vs_off'];lines.append(f'  {name} {tag}: instructions {d["instructions:u"]:+.3f}%, cycles {d["cycles:u"]:+.3f}%, elapsed {d["elapsed_ns"]:+.3f}%')
lines += ['仅移除前向轮询将解析额外指令由15.859%降至1.487%，但耗时由+33.140%变成+35.593%，不能称为提速；语义条件与直接输入降级后，指令变成-8.628%、耗时+5.639%。这组干预说明条件处理是主要可消除成本之一，不能把全部延迟归咎于轮询。',
'最终native17独立PMU开关对照（五负载×3轮，所有计数运行率100%）：']
for name,d in perf['summary'].items():lines.append(f'  {name}: instructions {d["instructions_percent"]:+.4f}%, task-clock {d["task_percent"]:+.3f}%, elapsed {d["elapsed_percent"]:+.3f}%')
lines += ['8负载×5轮的第二批时间对照：']
for name,d in work['summary'].items():lines.append(f'  {name}: elapsed {d["percent"]:+.3f}%；所有校验正确')
lines += ['另外两负载×3轮的cycles/branches/branch-misses计数再次得到解析+5.810%、RLE+1.685%耗时。布局调整后branches:u相对旧后端分别-16.065%/-1.197%，分支失败次数仅+0.385%/+1.103%；目前数据不支持把剩余退化简单归因于分支预测失败。源码证明控制转移布局改变，PMU证明事件数下降；这不等于完整的流水线瓶颈归因。',
'在验证机另做1000万次固定循环校准，条件分支始终跳转与从不跳转均约2002万branches:u、3010万instructions:u，三轮一致，未将“仅已跳转分支”误当全部分支。原始汇编和事件日志保存在pmu-branch-calibration.json。Linux v6.18上游LoongArch perf映射将instructions/branches/branch-misses映射到0x01/0x02/0x03；这只作上游参考，不冒充验证机内核源码核验。来源：https://raw.githubusercontent.com/torvalds/linux/v6.18/arch/loongarch/kernel/perf_event.c 。',
'性能门槛仍未通过。解析已省指令而仍多耗时约5.8%；RLE仍有约14.2%额外指令和约2.0%额外耗时。hash/pointer/indirect近乎不变，不能视为新后端已覆盖或优化这些整个负载。', '',
'正确性与交付验证',
f'候选库SHA256：{hashes["libberberis_arm64.so"]}。专项{focused}通过；完整回归{passed}通过/{skipped}条件跳过。全套多数仍是旧后端测试，不能据此宣称新后端全覆盖。',
'新增最大64指令前向链待处理退出、真实异步信号中断前向链、标志硬件/软件写者交替、合流条件、复用开关和跨保留标志指令的差分对照。专项继续覆盖真实页故障、脏寄存器/标志、栈溢出槽、循环、映射AOT恢复。',
'跨exec缓存和超过64MiB映射AOT压力测试独立通过；product6 systemimage/vendorimage通过但未安装。IR/分配/恢复ASan+UBSan 20000变异样本和100000原始ARM编码（14030接受）通过；该sanitize记录来自native16，已逐字节确认最终IR与分配文件相同，native17发码由目标机专项和完整回归验证。',
'18文件补丁回放匹配；开发机源码、产品库、设备五个私有测试文件摘要核对一致。installed-state确认boot_completed=1，实际运行库仍83d22a0a。保留历史native14/15/16证据，没有以最终结果覆盖失败/退化过程。', '',
'下一阶段与启用门槛',
'优先把剩余延迟分解为NZCV导出/条件消费依赖、访存地址和寄存器复制依赖、区域出口成本；需要生成代码和执行频率对应后再决定融合或延迟物化，不能仅凭IPC推断。若延迟物化NZCV，故障/异步退出必须有可恢复配方，不能让硬件标志跨不受控边界。',
'继续补齐统一IR的其余整数与访存、间接调用/返回和辅助函数边界，然后FP/SIMD/原子及完整guest信号/sigreturn/重入、JIT/AOT生命周期、真实多应用验收；不因本轮性能改善提前启用。',
f'COVERAGE仍是156个旧分派方法工作清单：{dict(counts)}；不是ISA或动态覆盖百分比。',
'enable_unified_native默认OFF，仅私有测试进程设置BERBERIS_UNIFIED_NATIVE=1。用户要求完整实现并通过验证后才切换任何应用；旧后端回退不算新后端实现。GPU伪装/copy同步补偿、应用数据和缓存未改；未安装候选或镜像，未提交/推送。','']
report='\n'.join(lines)
for n in ['REPORT.control.zh-CN.txt','REPORT.validation.zh-CN.txt']:(b/n).write_text(report)
old=(b/'REPORT.zh-CN.txt').read_text()
if not old.startswith(stamp):(b/'REPORT.zh-CN.txt').write_text(report+'\n以下为先前阶段记录：\n\n'+old)
(b/'STATUS.txt').write_text(f'INCOMPLETE — NOT DEPLOYED\nNative17: semantic conditions, bounded polling, fallthrough and out-of-line pending exits.\n{passed} passed / {skipped} skipped; {focused} focused; cross-exec, >64MiB AOT, product6 passed. Eight workloads correct.\nDecimal elapsed +5.840%, instructions -8.747%; RLE elapsed +2.025%, instructions +14.165%. Performance gate NOT PASSED.\nInstalled 83d22a0a; private candidate {hashes["libberberis_arm64.so"][:8]}. Full parity/app validation pending. Keep default OFF.\n')
print(json.dumps({k:summary[k] for k in ['time','candidate','candidate_sha256','full','focused','deployed','performance_gate_passed']},indent=2))
