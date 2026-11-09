from pathlib import Path
import json,re,datetime
b=Path(__file__).parent;e=b/'evidence'
for n in ['native12-foundation','native12-full','cross-exec-native12','large-aot-native12','workloads-native12','perf-native12','build-product4']:
 assert (e/(n+'.exit')).read_text().strip()=='0',n
full=(e/'native12-full.log').read_text()
passed=int(re.search(r'\[  PASSED  \] (\d+) tests',full)[1]);skipped=int(re.search(r'\[  SKIPPED \] (\d+) tests',full)[1])
focus=int(re.search(r'\[  PASSED  \] (\d+) tests',(e/'native12-foundation.log').read_text())[1])
hashes=json.loads((e/'native12-hashes.json').read_text());installed=json.loads((e/'installed-state.json').read_text())
assert installed['installed_runtime_sha256']=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098'
work=json.loads((e/'workloads-native12.json').read_text());perf=json.loads((e/'perf-native12.json').read_text())
for row in perf['rows']:
 f=[line.split(',') for line in row['perf_raw'].splitlines() if ',instructions:u,' in line]
 assert len(f)==1 and float(f[0][4])==100.0
stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
summary={'time':stamp,'candidate':'native12','candidate_sha256':hashes['libberberis_arm64.so'],'full':{'passed':passed,'skipped':skipped},'focused':focus,'installed':installed,'workloads':work['summary'],'perf':perf['summary'],'deployed':False,'full_new_backend_coverage':False}
(e/'validation-native12.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
g=json.loads((b/'ACTIVATION_GATES.json').read_text())
g['private_candidate_sha256']=hashes['libberberis_arm64.so']
g['regression_tests']={'candidate':'native12','passed':passed,'skipped':skipped,'focused_tests':focus,'full_new_backend_coverage':False}
g['current_candidate_validation']={'candidate':'native12','build':'passed','full_suite':summary['full'],'focused_suite':focus,'cross_exec':'passed','large_aot':'passed','workloads':'8 correct; five alternating rounds; PMU separate five workloads x three adjacent rounds; not dynamic new-backend coverage','product_images':'product4 passed; not installed','blocker':None}
g['gates']['native_integer_cfg_memory_spills']='native12 integer/flags/conditional CFG, allocation, recovery and full regression passed; remaining integer and memory families pending'
g['gates']['all_existing_integer_and_flag_operations']='partial: flag ADD/SUB/logical, extended operands, ADC/SBC, conditional select/compare/branches added; division, long/high multiply, bit operations, remaining memory/system families pending'
g['gates']['native_fault_and_async_signal_recovery']='native12 dirty NZCV real faults, discarded load fault, pending exit, mapped-AOT recovery pass; full guest delivery, sigreturn, nesting and reentry pending'
g['gates']['cross_application_correctness_and_performance']='pending real applications and dynamic coverage. Native11 eight synthetic ARM workloads correct; full raw timing and PMU retained.'
g['last_installed_verification']=installed
(b/'ACTIVATION_GATES.json').write_text(json.dumps(g,indent=2,ensure_ascii=False)+'\n')
lines=[f'{stamp} native12：标志位、进位与条件控制流扩展；未部署、整体仍未完成','',
'本轮实现',
'NZCV 纳入统一 SSA 状态：新增 ADDS/SUBS、ANDS/BICS、ADC/SBC/ADCS/SBCS、扩展寄存器 ADD/SUB、CSEL/CSINC/CSINV/CSNEG、CCMP/CCMN、B.cond、TBZ/TBNZ。原有普通整数指令保留。条件码覆盖全部16种，TBZ/TBNZ覆盖64个位位置。',
'NZCV 在普通出口、内部边、真实页故障和异步待处理信号退出中恢复。LoongArch CPUState.flags 使用16位读写，避免改动相邻FP控制/异常字段。映射AOT直接恢复脏NZCV，所有者销毁后仍沿用既有代码映射生命周期机制。',
'新增从架构出口、分支条件与每个访存前快照反向计算的纯计算消除。被覆盖且不再可观察的运算不发码；恢复路径仍需要的旧值继续保留。即使LDR目的为ZR或结果已无用，也保留可能触发故障的访存。IR语义版本4；IR本身不序列化，仍由既有运行库build-id/参数区分代码缓存。', '',
'验证',
f'候选库 SHA256：{hashes["libberberis_arm64.so"]}。',
f'专项 {focus}/{focus} 通过；完整回归 {passed} 通过 / {skipped} 条件跳过。跨exec缓存、超过64MiB AOT另行通过。完整回归多数仍测试既有默认后端，不能当作新后端完整覆盖证明。',
'原生/IR参考执行与独立ARM解释器做三方对照，包含算术极值、进位/溢出、条件选择和比较、SP/ZR、别名、合流/循环、访存前快照、异步退出、映射AOT重定位恢复。测试还验证三次被覆盖ADDS不增加最终发码尺寸。',
'native10初轮35通过/1失败：唯一失败为旧测试仍断言ADDS不受支持。新增功能本身的专项均通过；更新拒绝测试为尚未支持的RET后，native12全部通过。native10/native11运行库相同，仅测试与说明更新；失败原始日志保留。native12另修复过早展开标志语义的发码开销，并添加禁用LBT的独立对照测试。',
'本地ASan/UBSan：20,000个变异IR/分配/恢复样本及100,000个原始ARM编码检查通过，14,030个编码被接受。systemimage/vendorimage的product4构建通过，未安装。18文件补丁回放以及源码/产品/私有候选哈希核对完成。', '',
'性能对照',
'native11功能正确，但解析指令数+99.225%、RLE+62.655%，耗时分别+138.56%/+37.46%；不能归因系统噪声。检查发现标志位在前端过早展开，错失既有LBT短序列。native12保留AddFlags/SubFlags/LogicalFlags语义，按实际/显式目标HWCAP选LBT，并提供无LBT软件路径。下列为修正后的独立测量，不覆盖旧结果。',
'同一native12库，仅修改进程开关；CPU2、禁用持久代码缓存、相邻开关交替。八种ARM合成负载5轮×20000次均校验正确。另以五种相关负载做3轮×100000次PMU，均100%计数运行；包含启动、预热及lxc包装，不能当作纯热点每条ARM指令倍率或每帧成本。']
for name,d in perf['summary'].items():
 lines.append(f'  {name}: 退休指令 {d["instructions_percent"]:+.4f}%，task-clock {d["task_percent"]:+.3f}%，elapsed {d["elapsed_percent"]:+.3f}%')
lines += ['', '尚未完成',
'全新后端尚未覆盖间接调用/返回和完整辅助函数边界、剩余整数及访存形式、FP/SIMD/原子、完整guest信号交付/sigreturn/重入，以及真实多应用与缓存失效生命周期验证。跨块分配尚未实现，当前仍在块边界发布全部脏架构状态；NZCV使用语义节点延后到目标发码，ADC/SBC仍为显式表达式；后续仍需条件融合和按需物化。',
'COVERAGE.json仅是156个既有分派方法的工作清单，不是ARM ISA比例或动态覆盖率。保留不支持的尾部导致整候选拒绝的门槛，禁止恢复以任意支持前缀拆块的已知退化。',
'按用户要求，全部实现和验证前不切换任何应用。enable_unified_native继续默认关闭；仅私有测试进程启用。实际运行库仍83d22a0a，GPU身份/copy同步补偿、应用数据缓存均保持；未提交/推送。', '']
report='\n'.join(lines)
(b/'REPORT.flags.zh-CN.txt').write_text(report)
old=(b/'REPORT.zh-CN.txt').read_text();(b/'REPORT.zh-CN.txt').write_text(report+'\n以下为先前阶段记录：\n\n'+old)
(b/'STATUS.txt').write_text(f'INCOMPLETE — NOT DEPLOYED\nNative11 flags/carry/conditional extension: {passed} passed / {skipped} skipped; {focus} focused tests passed.\nCross-exec, >64MiB AOT, product4 builds passed; 8 ARM workloads correct.\nInstalled runtime 83d22a0a; private candidate {hashes["libberberis_arm64.so"][:8]}.\nFull backend parity remains pending. Keep default OFF.\n')
print(json.dumps(summary,indent=2,ensure_ascii=False))
