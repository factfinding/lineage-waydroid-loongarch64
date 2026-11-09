from pathlib import Path
import json,re,datetime,collections,hashlib,xml.etree.ElementTree as E
b=Path(__file__).parent;e=b/'evidence';tag='native30c'
for n in [tag+'-foundation',tag+'-full','cross-exec-'+tag,'large-aot-'+tag,'workloads-'+tag,'build-'+tag,'build-product10']:
 assert (e/(n+'.exit')).read_text().strip()=='0',n
full=(e/(tag+'-full.log')).read_text();focus=(e/(tag+'-foundation.log')).read_text()
# Use the outer suite summary: the mapped-AOT test also execs one child test.
passed=int(re.findall(r'\[  PASSED  \] (\d+) tests?',full)[-1]);skipped=int(re.findall(r'\[  SKIPPED \] (\d+) tests',full)[-1]);focused=int(re.findall(r'\[  PASSED  \] (\d+) tests?',focus)[-1])
assert (passed,skipped,focused)==(4165,12,81)
hashes=json.loads((e/(tag+'-hashes.json')).read_text());installed=json.loads((e/'installed-state.json').read_text())
assert installed['boot_completed']=='1' and installed['installed_runtime_sha256']=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098'
assert json.loads((e/('private-'+tag+'-verification.json')).read_text())==hashes
assert json.loads((e/('source-product-verification-'+tag+'.json')).read_text())['product_matches_tested_candidate']==hashes['libberberis_arm64.so']
assert json.loads((e/('patch-replay-'+tag+'.json')).read_text())['files_matched']==19
san=(e/('portable-sanitize-'+tag+'.txt')).read_text();assert '20,000 mutated' in san and '100,000 raw ARM encodings' in san
work=json.loads((e/('workloads-'+tag+'.json')).read_text());assert len(work['rows'])==80 and all(x['errors']==0 for x in work['rows'])
xml=E.fromstring((e/(tag+'-foundation.xml')).read_bytes());forms={}
for t in xml.iter('testcase'):
 if t.attrib.get('name')=='FloatingPointMatchesIndependentQemuOracleAndRestoresHostFcsr':
  forms={x.attrib['name']:int(x.attrib['value']) for x in t.iter('property')}
assert forms=={'math_forms':293,'ordinary_forms':293},forms
manifest=json.loads((b/'manifest.json').read_text())
for n,m in manifest.items():assert hashlib.sha256((b/'source'/n).read_bytes()).hexdigest()==m['after'],n
assert 'enable_unified_native = false' in (b/'source/lite_translator/include/berberis/lite_translator/lite_translate_region.h').read_text()
stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
c=json.loads((b/('COVERAGE.'+tag+'.json')).read_text());counts=dict(collections.Counter(x['new_backend'] for x in c['entries']))
(b/'COVERAGE.json').write_text(json.dumps(c,indent=2,ensure_ascii=False)+'\n')
summary={'time':stamp,'candidate':tag,'candidate_sha256':hashes['libberberis_arm64.so'],'semantic_version':13,'full':{'passed':passed,'skipped':skipped},'focused':focused,'fp_oracle_forms':forms,'fp_oracle_native_executions':sum(forms.values())*3*16*128,'installed':installed,'workloads':work['summary'],'deployed':False,'full_new_backend_coverage':False,'performance_gate_passed':False,'performance_status':'Functionality-first increment. Conservative FP clobber saves; synthetic times recorded, no PMU/real-app/FPS/dynamic native coverage acceptance.','coverage_inventory':counts,'sanitizer':san.strip()}
(e/('validation-'+tag+'.json')).write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n');(e/'validation-summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
g=json.loads((b/'ACTIVATION_GATES.json').read_text());assert not g['production_enabled'];g['private_candidate_sha256']=hashes['libberberis_arm64.so'];g['last_installed_verification']=installed
g['regression_tests']={'candidate':tag,'passed':passed,'skipped':skipped,'focused_tests':focused,'full_new_backend_coverage':False}
g['current_candidate_validation']={'candidate':tag,'build':'passed','full_suite':summary['full'],'focused_suite':focused,'fp_oracle_forms':forms,'fp_oracle_native_executions':summary['fp_oracle_native_executions'],'cross_exec':'passed, including native FP estimate table fresh-exec mapped-AOT test','large_aot':'passed','workloads':'8 correct; five alternating rounds; not dynamic new-backend coverage','product_images':'product10 passed; source/product/private artifact hashes verified; not installed','connection_blocker':None,'performance_gate':summary['performance_status']}
g['gates']['fp_scalar_vector_exact_semantics']='partial: 293 S/D math forms with two independent QEMU data sets; explicit FPCR/FPSR and ordered status, rounding/conversions/estimates and exact later-memory recovery. Scalar fused families, division, FP width/FP16 conversion, general-int-to-FP/fixed forms, NZCV FP compares and conditional FP forms still pending.'
g['gates']['native_fault_and_async_signal_recovery']='native30c restores explicit FPCR/FPSR and dirty/spilled numeric FP values after later guest-memory faults. Host FCSR restored before access/exit. Full guest delivery/sigreturn/nesting/reentry and FP-specific asynchronous/multithread matrix still pending.'
g['gates']['simd_crypto_partial_writes']='partial: prior memory/lane copies plus S/D math operations and narrow zeroing. Remaining integer SIMD, permutations, structure/lane memory, FP16/width conversion and crypto pending.'
g['gates']['jit_aot_serialization_relocation_and_invalidation']='native30c local math routines and read-only estimate table use symbolic AOT references; two guest mappings and a fresh-exec table test passed. Broader complete-backend lifecycle validation pending.'
g['gates']['cross_application_correctness_and_performance']='pending: eight synthetic workloads correct with timings including regressions retained. Conservative clobber saves prioritize functionality; no app switch or current FPS/PMU/dynamic native coverage claim.'
(b/'ACTIVATION_GATES.json').write_text(json.dumps(g,indent=2,ensure_ascii=False)+'\n')
lines=[f'{stamp} native30c：补齐一批原生浮点语义和显式状态；整体未完成、未部署','',
'用户要求：先补齐新后端全部剩余功能，实现并验证通过后才切换。enable_unified_native仍默认关闭，仅私有测试进程启用。没有把旧后端回退或解释器执行算作新后端覆盖。','',
'实现范围',
'浮点节点使用三个V128语义操作数，并显式消费FPCR及先前FPSR；数值结果和新的FPSR是两个独立SSA结果。即使数值被覆盖，只要异常标志仍可观察，运算就不能被死代码删除。浮点转通用寄存器可产生I64结果，其他形式产生完整V128，高位清零按指令规定执行。',
'MRS/MSR FPCR/FPSR均接入统一IR，写入截为32位。验证器检查每一步浮点控制/状态顺序、块出口与内存快照，拒绝使用旧状态。跨块分配、退出和故障恢复包含这两个状态，CPUState home使用32位读写，避免覆盖相邻字段。',
'已接入S/D符号操作、SIMD比较、加减乘、SIMD FMA/FMS及索引形式、min/max/number及成对形式、sqrt、倒数/平方根估算与步进、FRINT模式、带舍入与饱和的浮点转整数、SIMD有符号/无符号整数转浮点和固定缩放。包含标量FP转W/X整数，源与目的重叠、V31/XZR区别。',
'将已有精确数学发码整理为PreciseFpLane，与旧后端共享数学语义；新后端仍从统一IR、分配结果及恢复信息自行发码。运行时不调用旧翻译器、解释器或不透明的ARM指令执行helper。按运算形状共享本区域内的原生子程序；调用边界在私有栈帧保存t2..t8和vr9..vr16，输入先暂存，两个结果独立写回。当前保存范围较保守，之后需按活跃值减少保存，不能据此声称浮点性能已完成优化。',
'完整宿主FCSR保存于当前激活栈帧，依据SSA FPCR设置运算环境，结束后在任何后续guest访存/退出前恢复。倒平方根只读估算表使用已有符号地址重定位，持久代码不固化当前进程的地址。IR语义版本13；IR本身不持久化，产物兼容仍由既有build-id/参数键约束。',
'限制：便携Execute仍是整数/位级参考执行器，对含浮点算术的区域在任何副作用前明确返回UnsupportedFloatingPoint。不能把宿主C++浮点运算当精确ARM语义。浮点的独立正确性证据来自既有ARM/QEMU参考数据，不声称本轮获得物理ARM设备的新采样。','',
'验证结果',
f'最终私有库SHA256：{hashes["libberberis_arm64.so"]}。81项专项通过；完整回归4165项通过、12项条件跳过。完整套件包含大量旧后端测试，不是全新后端覆盖率。',
'新后端直接接受并原生执行293种数学指令形式，两组数据，每组3种别名、16种FP控制组合、128种输入，共3,600,384次执行；结果、相关寄存器、FPSR及完整宿主FCSR对照通过。形式计数固定为293，防止解码覆盖减少后仅跳过用例。',
'另外验证数值结果全死而异常标志仍存活、多次共享调用保存整数活跃值、向量溢出后的真实页故障恢复、FPCR/FPSR跨分支写入和清除、写入截断、快照不能引用旧状态、AOT两次映射和新进程内估算表重定位。新AOT测试先直接证明同一窗口被TryUnifiedNative接受，避免回退冒充覆盖。',
'ASan/UBSan：'+san.strip()+ '。变异覆盖整数、向量、浮点、FP控制写入，以及类型/操作数/双输出/舍入/宽度/快照等字段。',
'独立跨exec持久缓存、大于64MiB AOT压力均通过。8类ARM合成负载5轮交替开关共80条记录校验正确。product10 systemimage/vendorimage构建通过；19个文件补丁回放、开发机源码/产品及设备5个私有产物均核验摘要。未安装候选或镜像。',
'过程记录：native28第一次编译发现测试缺少分配器头文件，修正后构建通过。native28b有3个旧的拒绝测试仍使用如今已支持的FMA，更新为尚不支持的SVC/无效编码后全部通过；保留检查及失败日志，没有删除或跳过测试。native28c完成76专项/4160完整回归。后续加入估算/转换、控制写入和跨exec表重定位，最终native30c完成上述验证。','',
'本候选合成负载耗时（开启相对关闭，正值表示更慢）']
for name,d in work['summary'].items():lines.append(f'  {name}: {d["percent"]:+.3f}%')
lines+=['这些是正确性负载附带计时，尚未测动态新后端覆盖率，仍可能有旧后端回退；不是原神或所有应用的帧率结论。未采集本轮PMU/每帧指令/FPS，性能门槛仍未通过。','',
'剩余工作与切换条件',
f'156个旧方法工作清单为{counts}。方法别名有重叠，不是ISA完成百分比；仍有大量功能未实现。',
'下一批先补标量融合乘加家族、除法、S/D/FP16宽度转换、通用整数转浮点及剩余固定点形式、写NZCV的浮点比较与条件浮点指令；随后其余整数SIMD/重排/结构和lane访存/加密，原子/独占预约及内存模型，系统调用/helper/缓存维护。',
'完整guest信号交付/sigreturn、嵌套/重入、多线程/fork、全部JIT/AOT失效和生命周期，以及多应用正确性与性能门槛仍待完成。全局分配/合并、调用边界活跃值保存和快路径优化也未完成。当前成功仅代表上述功能阶段通过测试，不代表后端已全部实现。',
'实际应用仍使用83d22a0a运行库，boot_completed=1。GPU身份、copy同步补偿、应用数据缓存未修改；未提交、推送或切换应用。','']
report='\n'.join(lines)
for n in ['REPORT.floating-point.zh-CN.txt','REPORT.validation.zh-CN.txt']:(b/n).write_text(report)
p=b/'REPORT.zh-CN.txt';old=p.read_text();marker='native30c：补齐一批原生浮点语义和显式状态'
if marker not in old:p.write_text(report+'\n以下为先前阶段记录：\n\n'+old)
(b/'STATUS.txt').write_text(f'INCOMPLETE — NOT DEPLOYED\nNative30c: typed FP numerical/status outputs, 293 math forms, FPCR/FPSR writes, local semantic routines, exact subsequent-memory recovery and estimate-table AOT/fresh-exec relocation. IR v13.\n{passed} passed / {skipped} skipped; {focused} focused; 3,600,384 FP oracle executions. Cross-exec, >64MiB AOT, product10 passed. Eight synthetic workloads correct.\nCoverage method inventory {counts}; not ISA/dynamic coverage. Full functionality and performance gates remain pending.\nInstalled 83d22a0a; private candidate {hashes["libberberis_arm64.so"][:8]}. Keep default OFF until complete parity and validation.\n')
print(json.dumps({k:summary[k] for k in ['time','candidate','candidate_sha256','full','focused','fp_oracle_native_executions','deployed','coverage_inventory']},indent=2))
