from pathlib import Path
import json,re,datetime,shutil
b=Path(__file__).parent;e=b/'evidence'
for n in ['native14-foundation','native14-full','cross-exec-native14','large-aot-native14','workloads-native14','perf-native14','build-product5']:
 assert (e/(n+'.exit')).read_text().strip()=='0',n
full=(e/'native14-full.log').read_text()
passed=int(re.search(r'\[  PASSED  \] (\d+) tests',full)[1]);skipped=int(re.search(r'\[  SKIPPED \] (\d+) tests',full)[1])
focus=int(re.search(r'\[  PASSED  \] (\d+) tests',(e/'native14-foundation.log').read_text())[1])
hashes=json.loads((e/'native14-hashes.json').read_text());installed=json.loads((e/'installed-state.json').read_text())
assert installed['installed_runtime_sha256']=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098'
work=json.loads((e/'workloads-native14.json').read_text());perf=json.loads((e/'perf-native14.json').read_text())
for row in perf['rows']:
 f=[line.split(',') for line in row['perf_raw'].splitlines() if ',instructions:u,' in line]
 assert len(f)==1 and float(f[0][4])==100.0
assert json.loads((e/'source-product-verification-native14.json').read_text())['product_matches_tested_candidate']==hashes['libberberis_arm64.so']
assert json.loads((e/'patch-replay-native14.json').read_text())['files_matched']==18
stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
summary={'time':stamp,'candidate':'native14','candidate_sha256':hashes['libberberis_arm64.so'],'full':{'passed':passed,'skipped':skipped},'focused':focus,'installed':installed,'workloads':work['summary'],'perf':perf['summary'],'deployed':False,'full_new_backend_coverage':False}
(e/'validation-native14.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
if not (e/'validation-native9.json').exists():shutil.copyfile(e/'validation-summary.json',e/'validation-native9.json')
(e/'validation-summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
g=json.loads((b/'ACTIVATION_GATES.json').read_text())
g['private_candidate_sha256']=hashes['libberberis_arm64.so']
g['regression_tests']={'candidate':'native14','passed':passed,'skipped':skipped,'focused_tests':focus,'full_new_backend_coverage':False}
g['current_candidate_validation']={'candidate':'native14','build':'passed','full_suite':summary['full'],'focused_suite':focus,'cross_exec':'passed','large_aot':'passed','workloads':'8 correct; five alternating rounds; PMU five workloads x three adjacent rounds; not dynamic new-backend coverage','product_images':'product5 passed; not installed','connection_blocker':None}
g['gates']['native_integer_cfg_memory_spills']='native14 integer/flags/conditional CFG and bounded region-wide parameters with direct edge transfers passed; full integer and global interval/coalescing coverage pending'
g['gates']['all_existing_integer_and_flag_operations']='partial: flag ADD/SUB/logical, extended operands, ADC/SBC, conditional select/compare/branches added; division, long/high multiply, bit operations, remaining memory/system families pending'
g['gates']['native_fault_and_async_signal_recovery']='native14 dirty NZCV and unchanged dirty block parameters recover from real faults; pending exit, mapped-AOT pass; full guest delivery, sigreturn, nesting and reentry pending'
g['gates']['cross_application_correctness_and_performance']='pending real applications and dynamic coverage. Eight synthetic workloads correct. Native11/12 confirmed regressions and native14 retest retained; see REPORT.flags.zh-CN.txt and evidence/perf-native14.json.'
g['last_installed_verification']=installed
g['current_candidate_validation']['performance_gate']='NOT PASSED: decimal_parse +34.79% elapsed / +15.858% retired instructions; rle_expand +8.06% elapsed / +26.261% retired instructions in the controlled PMU run. Correctness pass is not rollout approval.'
(b/'ACTIVATION_GATES.json').write_text(json.dumps(g,indent=2,ensure_ascii=False)+'\n')
lines=[f'{stamp} native14：标志与条件控制流、延后目标降级、内部边直接传值；未部署，整体仍未完成','',
'本轮实现',
'新增 ADDS/SUBS、ANDS/BICS、ADC/SBC/ADCS/SBCS、扩展寄存器 ADD/SUB、CSEL/CSINC/CSINV/CSNEG、CCMP/CCMN、B.cond、TBZ/TBNZ。NZCV 是统一SSA架构状态，普通退出、访存快照和待处理信号出口均包含它；CPUState.flags 使用16位存取，不覆盖相邻FP字段。',
'新增从架构出口、分支条件与访存前快照反向计算的纯计算消除。结果被覆盖且不可观察的计算不发码；仍被恢复快照读取的旧值保留；结果无用的加载也保留故障语义。',
'AddFlags/SubFlags/LogicalFlags保留为语义节点，直到目标发码再按enable_lbt和实际/显式目标HWCAP选择短指令序列。无LBT软件路径独立对照通过；ADC/SBC仍为显式SSA计算。IR语义版本4，IR不持久化；缓存继续用既有运行库build-id和参数区分。',
'内部边通过并行复制直接传递寄存器/栈槽/必要内存位置，处理复制环；外部入口才导入ThreadState，退出、故障或待处理信号才完整发布。跨块未改写的脏参数也计入快照/退出活跃期，不能错误地使用旧ThreadState。',
'分配器按区域引用量选择一组跨块保留的参数（最多可分配寄存器的一半，目前7个），在只负责转传的中间块继续保留累加器；剩余寄存器用于局部SSA结果。这是受限跨块参数分配，仍不是完整全局区间分配、合并或压力驱动策略。', '',
'验证',
f'候选库 SHA256：{hashes["libberberis_arm64.so"]}。',
f'专项 {focus}/{focus} 通过；完整回归 {passed} 通过 / {skipped} 条件跳过；跨exec缓存与超过64MiB AOT另行通过。完整回归多数仍测试既有默认后端，不能当作新后端全覆盖证明。',
'原生发码、IR参考执行与独立ARM解释器三方对照：算术极值、进位/溢出、16种条件、64个位位置、SP/ZR、别名、合流/循环。真实页故障测试覆盖已被后续指令覆盖的旧NZCV、目的为ZR的加载、循环后未写回但在故障块保持不变的脏参数。异步待处理信号退出与映射AOT重定位恢复通过。',
'本地ASan/UBSan：20,000个变异IR/分配/恢复样本及100,000个原始ARM编码检查通过（14,030个接受）。product5的systemimage/vendorimage构建通过，未安装。18文件补丁回放和源码/产品/私有候选哈希相符。',
'native10唯一测试失败是旧断言要求拒绝ADDS；改用仍未支持的RET后native11通过36专项/完整4120。native12通过37专项/完整4121；native13内部边初版通过38专项。阶段日志均保留，没有把这些阶段称为全后端完成。', '',
'性能发现与修正',
'native11最初把标志位在前端拆成标量位运算，错失旧后端LBT短序列：解析退休指令+99.225%、RLE+62.655%，耗时分别+138.56%/+37.46%，硬件计数确认退化。native12延后目标降级后，退休指令降至+38.000%/+26.245%，耗时仍+86.17%/+10.88%。native14进一步改为直接内部边传值和区域参数保留。',
'以下为native14相对同一库关闭新后端的PMU对照：固定CPU2、禁用持久代码缓存；五负载×3轮×100000次，按负载相邻开关交替。所有PMU运行率100%。包括进程启动、预热和lxc包装，不是纯热点指令倍率、动态新后端覆盖率或游戏每帧成本。']
for name,d in perf['summary'].items():
 lines.append(f'  {name}: 退休指令 {d["instructions_percent"]:+.4f}%，task-clock {d["task_percent"]:+.3f}%，elapsed {d["elapsed_percent"]:+.3f}%')
lines += ['性能验收尚未通过：最终解析仍比旧后端慢约35%、RLE慢约8%，且仍有额外退休指令；不能宣称回归已经修复或应用会提速。两轮结构修正降低了开销，但尚未达到旧后端。下一步应优先量化条件融合、区域边界、内部轮询和参数转移各自开销，再继续优化。', '另有8种ARM合成负载×5轮×20000次全部校验正确；原始时间变化保存在workloads-native14.json。时间和指令数分开判断，不能据此承诺所有应用提速。', '',
'剩余门槛',
'间接调用/返回及辅助函数边界、其余整数/访存形式、FP/SIMD/原子、完整guest信号交付/sigreturn/重入、真实多应用与缓存失效生命周期仍未齐全。条件融合、区域形状与压力驱动的全局分配仍可继续改进。COVERAGE.json仅是156个旧分派方法工作清单，不是ISA完成比例或动态覆盖率；当前15项已实现、2项部分、139项待做。',
'不支持尾部仍拒绝整个候选，禁止恢复任意支持前缀拆块。继续保持enable_unified_native默认关闭；仅私有测试进程启用。实际应用仍用83d22a0a旧库，GPU身份/copy同步补偿、应用数据缓存未改，未提交或推送。必须完整实现并验证后才能切换任何应用。', '']
report='\n'.join(lines)
(b/'REPORT.flags.zh-CN.txt').write_text(report)
if not (b/'REPORT.validation-native9.zh-CN.txt').exists():shutil.copyfile(b/'REPORT.validation.zh-CN.txt',b/'REPORT.validation-native9.zh-CN.txt')
(b/'REPORT.validation.zh-CN.txt').write_text(report)
old=(b/'REPORT.zh-CN.txt').read_text();(b/'REPORT.zh-CN.txt').write_text(report+'\n以下为先前阶段记录：\n\n'+old)
(b/'STATUS.txt').write_text(f'INCOMPLETE — NOT DEPLOYED\nNative14: flags/conditional control, semantic flag lowering, direct edges and bounded region parameters.\n{passed} passed / {skipped} skipped; {focus} focused tests passed. Cross-exec, >64MiB AOT, product5 passed; 8 ARM workloads correct.\nInstalled runtime 83d22a0a; private candidate {hashes["libberberis_arm64.so"][:8]}. Full parity and application/performance gates remain pending. Keep default OFF.\n')
print(json.dumps(summary,indent=2,ensure_ascii=False))
