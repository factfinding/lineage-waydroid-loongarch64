from pathlib import Path
import json,re,datetime,collections,hashlib
b=Path(__file__).parent;e=b/'evidence'
for n in ['native27-foundation','native27-full','cross-exec-native27','large-aot-native27','workloads-native27','build-native27','build-product9']:
 assert (e/(n+'.exit')).read_text().strip()=='0',n
full=(e/'native27-full.log').read_text();focus=(e/'native27-foundation.log').read_text()
passed=int(re.search(r'\[  PASSED  \] (\d+) tests',full)[1]);skipped=int(re.search(r'\[  SKIPPED \] (\d+) tests',full)[1]);focused=int(re.search(r'\[  PASSED  \] (\d+) tests',focus)[1])
hashes=json.loads((e/'native27-hashes.json').read_text());installed=json.loads((e/'installed-state.json').read_text())
assert installed['boot_completed']=='1' and installed['installed_runtime_sha256']=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098'
assert json.loads((e/'private-native27-verification.json').read_text())==hashes
assert json.loads((e/'source-product-verification-native27.json').read_text())['product_matches_tested_candidate']==hashes['libberberis_arm64.so']
assert json.loads((e/'patch-replay-native27.json').read_text())['files_matched']==18
san=(e/'portable-sanitize-native27.txt').read_text();assert '20,000 mutated' in san and '100,000 raw ARM encodings' in san
work=json.loads((e/'workloads-native27.json').read_text());assert len(work['rows'])==80 and all(x['errors']==0 for x in work['rows'])
manifest=json.loads((b/'manifest.json').read_text())
for n,m in manifest.items(): assert hashlib.sha256((b/'source'/n).read_bytes()).hexdigest()==m['after'],n
stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
c=json.loads((b/'COVERAGE.native27.json').read_text());assert c['last_validation']['candidate']=='native27';counts=dict(collections.Counter(x['new_backend'] for x in c['entries']))
(b/'COVERAGE.json').write_text(json.dumps(c,indent=2,ensure_ascii=False)+'\n')
summary={'time':stamp,'candidate':'native27','candidate_sha256':hashes['libberberis_arm64.so'],'full':{'passed':passed,'skipped':skipped},'focused':focused,'installed':installed,'workloads':work['summary'],'deployed':False,'full_new_backend_coverage':False,'performance_gate_passed':False,'performance_status':'Functionality-first increment; synthetic times only, no PMU, real-app/FPS or dynamic coverage acceptance.','coverage_inventory':counts,'sanitizer':san.strip()}
(e/'validation-native27.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n');(e/'validation-summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
g=json.loads((b/'ACTIVATION_GATES.json').read_text());g['private_candidate_sha256']=hashes['libberberis_arm64.so'];g['last_installed_verification']=installed
g['regression_tests']={'candidate':'native27','passed':passed,'skipped':skipped,'focused_tests':focused,'full_new_backend_coverage':False}
g['current_candidate_validation']={'candidate':'native27','build':'passed','full_suite':summary['full'],'focused_suite':focused,'cross_exec':'passed','large_aot':'passed','workloads':'8 correct; five alternating rounds; not dynamic new-backend coverage','product_images':'product9 passed; source/product and private artifact hashes verified; not installed','connection_blocker':None,'performance_gate':summary['performance_status']}
g['gates']['native_integer_cfg_memory_spills']='native27 V128 bank, disjoint aligned vector/scalar spills, vector edge/recovery copies validated; true global interval allocation/coalescing and remaining integer/system forms pending'
g['gates']['native_fault_and_async_signal_recovery']='native27 vector scalar-half/pair/writeback faults preserve dirty/spilled lanes, pending loop exits and mapped-AOT vector recovery passed; full guest delivery/sigreturn/nesting/reentry pending'
g['gates']['simd_crypto_partial_writes']='partial: typed vector memory B/H/S/D/Q, pairs/literals, scalar/vector DUP, INS, UMOV/SMOV, upper-zeroing and aliases tested. Vector arithmetic/permutations/structure-lane memory/crypto still pending'
g['gates']['jit_aot_serialization_relocation_and_invalidation']='native27 adds vector literal and lane-update relocation and second-half fault recovery; full FP/atomic/helper effect lifecycle validation pending'
g['gates']['cross_application_correctness_and_performance']='pending. Functionality prioritized; eight synthetic workloads correct, timings retained including regressions. No real-app/FPS or dynamic native coverage acceptance; no deployment.'
(b/'ACTIVATION_GATES.json').write_text(json.dumps(g,indent=2,ensure_ascii=False)+'\n')
lines=[f'{stamp} native27：整数/访存阶段后，接通原生V128分配、向量访存与单元素写入；仍未全功能完成，未部署','',
'用户要求继续有效：先补齐新后端剩余功能，全部实现并验证后再切换任何应用。未把旧后端回退计入覆盖；enable_unified_native默认OFF，只在私有测试进程设置BERBERIS_UNIFIED_NATIVE=1。','',
'本轮实现',
'上一阶段native24补齐整数除法、长/高位乘法、位反转/计数、PC地址、标量回写/成对/字面量访存、直接/间接调用返回、NZCV系统访问和有序屏障。59项专项、4143项完整回归通过，跨exec与大AOT通过。开发机自动更新重启中断了首次native24构建，保留中断日志后重新构建验证；没有把中断当通过。详见REPORT.integer-memory.zh-CN.txt。',
'当前native27将真正V128结果接入分配：使用vr9..vr23，保留vr0/vr1作临时寄存器，不占用Lite的vr4..vr8及宿主ABI保留的vr24..vr31。向量与标量拥有不同溢出区域，V128槽按16字节对齐，避免跨块复制时8字节标量目的覆盖仍需读取的128位源。',
'跨块传参、循环回边、普通退出、待处理信号和同步故障现在都能读写完整V0..V31。单元素INS以旧目的V128作为显式输入，保留其他元素；DUP/UMOV/SMOV以提取/扩展/复制语义表达。包括标量DUP/MOV的高位清零、源/目的别名、V31和XZR区分。保留的DUP general非零索引编码明确拒绝。',
'SIMD/FP寄存器B/H/S/D/Q的普通加载和存储、无符号偏移、非缩放偏移、寄存器偏移、前后回写、S/D/Q成对与字面量加载均接入统一IR和发码。不同寄存器组相同编号不误判为回写重叠。较窄加载清零目的向量其他位。',
'Q访存目前明确拆为两次有序64位访问，每次都有恢复入口。第二半加载失败时目的向量和base不发布，早先成功存储不回滚；成对指令的所有访问也保留共同的指令前寄存器状态。当前优先正确性，尚未将Q合并为单条LSX访存，也不声称128位访存具有原子性。',
'所有向量结果在发布代码前检查目标LSX能力；纯读取参数的vector store/extract也不能绕过检查。IR语义版本10。浮点寄存器的位级搬运已经接入，不代表浮点算术或浮点环境已完成。','',
'验证证据',
f'最终候选native27库SHA256：{hashes["libberberis_arm64.so"]}。专项{focused}项通过（包括原生、IR、恢复和AOT）；完整回归{passed}项通过、{skipped}项条件跳过。完整套件的大多数仍属既有后端，不能当作全新后端覆盖。',
'新增测试覆盖：所有标量/向量lane宽度与合法索引、寄存器别名、高位清零、各种寻址和回写、独立解释器/IR参考/原生三方对照、向量压力和溢出、不同类型溢出区域隔离、循环参数交换、待处理信号、单Q及pair的每个64位访问故障、AOT字面量重定位和AOT第二半故障。AOT先直接验证TryUnifiedNative接受同一窗口，避免legacy fallback误计通过。',
'本地ASan/UBSan最终记录：'+san.strip()+'。变异样本同时从整数与向量IR起始，涵盖坏类型、lane索引、内存宽度、快照和动态目标；这与目标机原生测试互补。',
'独立跨exec持久缓存和>64MiB AOT压力通过；8类ARM合成负载、5轮交替开关共80条记录全部校验正确。product9 systemimage/vendorimage构建通过；18文件补丁回放、开发机源码/产品库及目标机5个私有文件均核验摘要。未安装候选或镜像。',
'历史过程：native25新增向量功能首轮65专项通过；native26补充向量AOT/类型/待处理信号/分配隔离后70专项及4154完整回归通过。随后源码核对发现需要拒绝DUP general保留索引，并补齐标量DUP，形成native27。保留中间结果，不将中间候选标成最终验收。','',
'合成负载耗时（同一native27候选开启相对关闭；正值表示更慢）']
for name,d in work['summary'].items():lines.append(f'  {name}: {d["percent"]:+.3f}%')
lines += ['这些计时只是正确性运行的附带记录。未采集本轮PMU、每帧指令或真实应用FPS，未计动态新后端覆盖率；启用运行中仍可能遇到旧后端回退。性能门槛未通过，不能跨版本挪用native17或native24百分比。','',
'仍需实现与验收',
f'156个旧方法工作清单：{counts}。清单包含重叠别名，不能解释为ISA完成百分比；未完成项远不止测试工作。',
'下一优先级是浮点/向量算术及精确FPCR/FPSR/NaN/舍入/非规格化数语义，建立有明确clobber与恢复约束的helper边界；之后补齐结构/单lane访存、向量重排/加密等其他SIMD，原子/独占预约与内存模型、系统调用/缓存维护、完整guest信号交付/sigreturn/嵌套/重入、多线程/fork及跨应用生命周期验证。全局分配/合并与代码成本优化仍待实施。',
'只有全部功能、精确恢复、JIT/AOT与失效、多应用正确性及性能门槛一起通过才切换。实际应用仍使用83d22a0a运行库，boot_completed=1；GPU身份、copy同步补偿、应用数据缓存均未修改。未提交或推送。','']
report='\n'.join(lines)
for n in ['REPORT.vector-memory.zh-CN.txt','REPORT.validation.zh-CN.txt']:(b/n).write_text(report)
old=(b/'REPORT.zh-CN.txt').read_text();(b/'REPORT.zh-CN.txt').write_text(report+'\n以下为先前阶段记录：\n\n'+old)
(b/'STATUS.txt').write_text(f'INCOMPLETE — NOT DEPLOYED\nNative27: V128 allocation/spills, vector scalar/pair/literal memory, scalar/vector lane copies and precise recovery. IR v10.\n{passed} passed / {skipped} skipped; {focused} focused; cross-exec, >64MiB AOT, product9 passed. Eight synthetic workloads correct.\nCoverage method inventory {counts}; not ISA/dynamic coverage. Full functionality and performance gates remain pending.\nInstalled 83d22a0a; private candidate {hashes["libberberis_arm64.so"][:8]}. Keep default OFF until complete parity and validation.\n')
print(json.dumps({k:summary[k] for k in ['time','candidate','candidate_sha256','full','focused','deployed','coverage_inventory']},indent=2))
