from pathlib import Path
import json,re,datetime,collections
b=Path(__file__).parent;e=b/'evidence'
for n in ['native24-foundation','native24-full','cross-exec-native24','large-aot-native24','workloads-native24','build-native24','build-product7']:
 assert (e/(n+'.exit')).read_text().strip()=='0',n
full=(e/'native24-full.log').read_text();focus=(e/'native24-foundation.log').read_text()
passed=int(re.search(r'\[  PASSED  \] (\d+) tests',full)[1]);skipped=int(re.search(r'\[  SKIPPED \] (\d+) tests',full)[1]);focused=int(re.search(r'\[  PASSED  \] (\d+) tests',focus)[1])
hashes=json.loads((e/'native24-hashes.json').read_text());installed=json.loads((e/'installed-state.json').read_text())
assert installed['boot_completed']=='1' and installed['installed_runtime_sha256']=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098'
assert json.loads((e/'private-native24-verification.json').read_text())==hashes
assert json.loads((e/'source-product-verification-native24.json').read_text())['product_matches_tested_candidate']==hashes['libberberis_arm64.so']
assert json.loads((e/'patch-replay-native24.json').read_text())['files_matched']==18
# Native24 only adjusts the invalidation test, so the product7 runtime and
# native23 sanitizer still cover the final production implementation.
assert hashes['libberberis_arm64.so']==json.loads((e/'native23-hashes.json').read_text())['libberberis_arm64.so']
assert '22697 accepted' in (e/'portable-sanitize-native23.txt').read_text()
work=json.loads((e/'workloads-native24.json').read_text());assert len(work['rows'])==80 and all(x['errors']==0 for x in work['rows'])
stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
summary={'time':stamp,'candidate':'native24','candidate_sha256':hashes['libberberis_arm64.so'],'full':{'passed':passed,'skipped':skipped},'focused':focused,'installed':installed,'workloads':work['summary'],'deployed':False,'full_new_backend_coverage':False,'performance_gate_passed':False,'performance_status':'Functionality-first increment; no new PMU or real-app/FPS acceptance. Native17 performance data remains historical only.'}
(e/'validation-native24.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n');(e/'validation-summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
c=json.loads((b/'COVERAGE.json').read_text());c['last_validation']['candidate']='native24';(b/'COVERAGE.json').write_text(json.dumps(c,indent=2,ensure_ascii=False)+'\n');counts=dict(collections.Counter(x['new_backend'] for x in c['entries']))
g=json.loads((b/'ACTIVATION_GATES.json').read_text());g['private_candidate_sha256']=hashes['libberberis_arm64.so'];g['last_installed_verification']=installed
g['regression_tests']={'candidate':'native24','passed':passed,'skipped':skipped,'focused_tests':focused,'full_new_backend_coverage':False}
g['current_candidate_validation']={'candidate':'native24','build':'passed','full_suite':summary['full'],'focused_suite':focused,'cross_exec':'passed','large_aot':'passed','workloads':'8 correct; five alternating rounds; not dynamic new-backend coverage','product_images':'product7 passed; same runtime SHA as native24, not installed','connection_blocker':None,'performance_gate':summary['performance_status']}
g['gates']['native_integer_cfg_memory_spills']='native24 adds divide, long/high multiply, unary/PC addressing, scalar writeback/pair/literal accesses, direct/indirect calls/returns, NZCV system access and barrier effects; full scalar/system and global allocation still pending'
g['gates']['all_existing_integer_and_flag_operations']='partial: added divide, unary, long/high multiply, ADR/P, ordinary pair/writeback/literal, calls/returns and NZCV system access; remaining system/CRC/MTE/atomic and unsupported legacy-dispatch forms pending'
g['gates']['native_fault_and_async_signal_recovery']='native24 scalar writeback/pair/literal and native-to-native indirect-chain faults passed; pending exits and mapped AOT pass; full guest delivery/sigreturn/nesting/reentry pending'
g['gates']['atomic_ordering_exclusives_barriers']='DMB/DSB/ISB explicit ordered effects implemented and tested; atomics/exclusives/reservation state and full memory-model acceptance pending'
g['gates']['helper_syscall_indirect_call_and_return_boundaries']='direct/indirect guest calls/returns with live table dispatch and pending-signal exits passed; syscall/helper-in-region/guest-host reentry matrix pending'
g['gates']['cross_application_correctness_and_performance']='pending. Functionality prioritized this increment. Eight synthetic workloads correct; no dynamic coverage or application/FPS acceptance. Do not carry native17 percentages forward as native24 measurements.'
g['gates']['jit_aot_serialization_relocation_and_invalidation']='native24 symbolic PC-address/literal/call/indirect-table relocation, pair recovery and live-slot invalidation passed; broader FP/SIMD/effect lifecycle pending'
(b/'ACTIVATION_GATES.json').write_text(json.dumps(g,indent=2,ensure_ascii=False)+'\n')
lines=[f'{stamp} native24：补齐一批整数、访存、调用/返回与屏障功能；整体未完成，未部署','',
'用户当前要求：优先补齐新后端剩余功能，全部实现并验证后才切换任何应用。不能将旧后端回退计入新后端覆盖，也不能先部署整数子集。本轮以功能和语义验证为主。','',
'新增实现',
'整数：W/X UDIV、SDIV；SMADDL/SMSUBL/UMADDL/UMSUBL及长乘法别名；SMULH/UMULH；RBIT、REV16/REV32/REV、CLZ、CLS。除零得到0；INT_MIN/-1按ARM结果回绕，宿主除法不会触发该溢出。新指令保留为语义节点或明确的宽度扩展组合，未调用旧解释器执行它们。',
'地址和访存：ADR/ADRP在执行时根据当前guest根PC计算，ADRP在运行时取页，重定位不依赖相同页内偏移。普通整数预/后索引回写、LDP/STP/LDPSW、LDNP/STNP、W/X/LDRSW字面量加载已接入；NOP与字面量PRFM按无架构效果处理。SIMD访存、其他prefetch形式及MTE等仍未实现。',
'故障语义：单次访存成功后才发布base回写；成对加载的第二次访问失败时两个目的寄存器及base都保持指令前值。成对存储的第一次成功写入不会在第二次失败时回滚。两次访问分别有恢复入口、共享指令前架构寄存器状态，并以memory token保留顺序。约束不可预测的base/目的回写重叠、重复pair-load目的和保留编码明确拒绝，与既有支持边界一致。',
'控制流：BL/BLR通过SSA写入X30=PC+4；BR/BLR/RET有明确的动态退出目标。目标在发布新LR和其他状态之前保存到独立activation槽，覆盖BLR X30和溢出槽情况；移除当前栈帧后才进行跳转。间接跳转读取既有两级TranslationCache的实时槽，匹配其低48位键，保留完整guest目标PC；失效和待处理信号继续生效。AOT使用已有DispatchTable符号引用。这不是helper内联、guest-host重入或PAC认证的完整实现。',
'屏障与标志系统访问：DMB/DSB/ISB是带memory token、没有标量结果、不可删除的有序effect；目标分别使用保守DBAR 0/IBAR 0，与既有运行库策略相同。MRS/MSR NZCV通过canonical SSA标志读写，MSR以新值身份阻止复用旧LBT标志。IC IVAU、原子/独占预约和完整内存模型验证仍是独立待办。',
'IR语义版本9。IR本身不持久化；AOT/JIT继续使用既有build-id和参数兼容键。分配器仍不是完整全局区间分配/合并，FP/SIMD值目前仍不能算已发码。','',
'验证与过程问题',
f'候选库 SHA256：{hashes["libberberis_arm64.so"]}。专项{focused}/{focused}通过；完整回归{passed}通过、{skipped}条件跳过。全套多数仍是既有后端测试，不能据此宣称完整新后端覆盖。',
'独立ARM解释器、IR参考执行与目标机原生发码对照，覆盖整数极值、零寄存器、宽度、目的/源别名、硬件标志所有者和MSR覆盖；真实页故障覆盖单次回写、pair第一/第二访问、字面量重定位、间接原生链跨activation恢复。目标在溢出槽且与LR重叠也有专项。',
'AOT专项现在先直接调用TryUnifiedNative验证同一symbolic窗口可由新后端发码，再按相同窗口构建artifact，避免旧后端兜底伪装成新后端覆盖。分别验证不同guest映射、不同页内偏移的PC地址、字面量、链接寄存器、间接分发表引用及pair第二次故障恢复。一个MappedAotImage绑定一个load bias，测试不同映射时使用独立image对象。',
'历史失败保留：native18/19各一项旧断言仍要求拒绝已新增的地址回写，已改用仍拒绝的重叠形式；native20测试代码的uint64_t初始化列表类型不一致导致构建失败，已修正。native21的两项AOT测试错误复用已绑定image，另一个缓存测试再次发布前未清除运行时产生的特殊入口，均已修正测试生命周期。',
'native23完整套件在缓存失效测试处SIGILL，核心转储回溯确认 libc raise -> Interpreter::Undefined -> Interpreter::FinalizeInsn -> berberis_HandleInterpret：失效探针跳进受前序测试配置影响的旧解释器并越过四条测试指令。native24改为失效后发布正常stop入口，再执行未重编译caller，确认不再运行旧callee；保持对实时槽失效的检查，不依赖旧解释器状态。最终完整回归通过；生产发码与native23相同，未以删除测试或跳过该用例处理。详见native23-failure-analysis.txt及core调试日志。',
'本地ASan/UBSan：20000个变异IR/分配/恢复样本、100000个原始ARM编码（22697接受）通过，新增dynamic target等变异；native23与native24的IR/分配/发码一致，后者只改测试。初次本地SDK链接不兼容，使用现有SDK14.4重新编译后通过，未将那次失败当通过。',
'独立跨exec缓存、超过64MiB映射AOT压力测试通过；8种ARM合成负载×5轮开关对照全部校验正确。product7 systemimage/vendorimage通过，产品库与最终私有候选摘要相同；18文件补丁回放、开发机源码和设备5个私有测试文件均核对。没有安装镜像或候选。','',
'本轮合成负载记录（elapsed变化相对同一候选关闭新后端）']
for name,d in work['summary'].items():lines.append(f'  {name}: {d["percent"]:+.3f}%')
lines += ['这些时间只随正确性测试留档；本轮未做PMU归因、动态新后端覆盖率、真实应用或游戏FPS验收。native17的历史性能百分比不能冒充本轮结果，性能门槛仍未通过。','',
'剩余实现与切换门槛',
f'156个旧分派方法工作清单现在为{counts}，之前为15实现/2部分/139待做。这是方法级工作清单，不是ISA覆盖率或动态执行比例。不能声称整数/系统全部齐全。',
'下一阶段应先加入真正的V128值分配、向量加载/存储与部分写入恢复，再补浮点算术/转换、FPCR/FPSR及精确慢路径和helper边界；随后完整原子/独占预约状态、系统调用/缓存维护、完整guest信号交付/sigreturn/嵌套/重入、多线程/fork与跨应用生命周期。剩余CRC、系统寄存器、MTE等继续按清单实现，不能靠旧后端兜底勾选。',
'最终需同时通过全功能覆盖、精确恢复、JIT/AOT兼容与失效、多应用正确性/性能门槛。enable_unified_native继续默认OFF，仅私有进程通过BERBERIS_UNIFIED_NATIVE=1启用；实际应用运行库仍83d22a0a，boot_completed=1。GPU身份/copy同步补偿、应用数据缓存未修改；未提交或推送。','']
report='\n'.join(lines)
for n in ['REPORT.integer-memory.zh-CN.txt','REPORT.validation.zh-CN.txt']:(b/n).write_text(report)
old=(b/'REPORT.zh-CN.txt').read_text();(b/'REPORT.zh-CN.txt').write_text(report+'\n以下为先前阶段记录：\n\n'+old)
(b/'STATUS.txt').write_text(f'INCOMPLETE — NOT DEPLOYED\nNative24: integer divide/long/high/unary/PC ops; scalar writeback/pairs/literals; calls/returns; ordered barriers and NZCV access. IR v9.\n{passed} passed / {skipped} skipped; {focused} focused; cross-exec, >64MiB AOT, product7 passed. Eight workloads correct.\nCoverage inventory {counts}; not ISA/dynamic coverage. Full functionality and performance gates remain pending.\nInstalled 83d22a0a; private candidate {hashes["libberberis_arm64.so"][:8]}. Keep default OFF until complete parity and validation.\n')
print(json.dumps({k:summary[k] for k in ['time','candidate','candidate_sha256','full','focused','deployed']},indent=2))
