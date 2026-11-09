from pathlib import Path
import json,re,datetime,collections,hashlib,xml.etree.ElementTree as E
b=Path(__file__).parent;e=b/'evidence';tag='native34b'
for n in [tag+'-foundation',tag+'-full','cross-exec-'+tag,'large-aot-'+tag,'workloads-'+tag,'build-'+tag,'build-product13']:
 assert (e/(n+'.exit')).read_text().strip()=='0',n
full=(e/(tag+'-full.log')).read_text();focus=(e/(tag+'-foundation.log')).read_text()
passed=int(re.findall(r'\[  PASSED  \] (\d+) tests?',full)[-1]);skipped=int(re.findall(r'\[  SKIPPED \] (\d+) tests',full)[-1]);focused=int(re.findall(r'\[  PASSED  \] (\d+) tests?',focus)[-1])
assert (passed,skipped,focused)==(4184,12,100)
hashes=json.loads((e/(tag+'-hashes.json')).read_text());installed=json.loads((e/'installed-state.json').read_text())
assert installed['boot_completed']=='1' and installed['installed_runtime_sha256']=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098'
assert json.loads((e/('private-'+tag+'-verification.json')).read_text())==hashes
assert json.loads((e/('source-product-verification-'+tag+'.json')).read_text())['product_matches_tested_candidate']==hashes['libberberis_arm64.so']
assert json.loads((e/('patch-replay-'+tag+'.json')).read_text())['files_matched']==23
san=(e/('portable-sanitize-'+tag+'.txt')).read_text();assert '20,000 mutated' in san and '100,000 raw ARM encodings' in san
work=json.loads((e/('workloads-'+tag+'.json')).read_text());assert len(work['rows'])==80 and all(x['errors']==0 for x in work['rows'])
xml=E.fromstring((e/(tag+'-foundation.xml')).read_bytes());props={t.attrib['name']:{x.attrib['name']:int(x.attrib['value']) for x in t.iter('property')} for t in xml.iter('testcase') if list(t.iter('property'))}
expected={
'FloatingPointMatchesIndependentQemuOracleAndRestoresHostFcsr':{'math_forms':293,'ordinary_forms':295},
'ScalarFusedAndDivideMatchQemuSpecialValueCube':{'forms':13,'native_executions':2555904},
'ScalarFusedEveryAddendRegisterAndObservedEncoding':{'encodings_with_aliases':1863},
'GeneralIntegerToFloatEveryScaleMatchesQemu':{'forms':392,'native_executions':2408448},
'PrecisionConversionsMatchQemuIncludingAlternativeHalfAndFz16':{'forms':14,'native_executions':344064},
'FpNzcvCompareAndConditionalFormsMatchIndependentQemu':{'forms':136,'native_executions':351936},
'FpConditionalSelectAllConditionsCopiesBitsWithoutExceptions':{'native_executions':53248},
'EveryHalfEncodingWidensExactlyUnderAllControlModes':{'forms':4,'native_executions':50331648}}
assert props==expected,props
for label,name in [('oracle31','unified_fp31'),('oracle32','unified_fp32'),('oracle33','unified_fp33'),('half34','unified_half34')]:
 prov=json.loads((e/(label+'-provenance.json')).read_text())
 assert hashlib.sha256((b/('source/runtime/arm64/'+name+'_oracle.inc')).read_bytes()).hexdigest()==prov['sha256']
manifest=json.loads((b/'manifest.json').read_text())
for n,m in manifest.items():assert hashlib.sha256((b/'source'/n).read_bytes()).hexdigest()==m['after'],n
assert 'enable_unified_native = false' in (b/'source/lite_translator/include/berberis/lite_translator/lite_translate_region.h').read_text()
stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
c=json.loads((b/'COVERAGE.native34b.json').read_text());counts=dict(collections.Counter(x['new_backend'] for x in c['entries']))
assert counts=={'implemented':55,'pending':95,'partial':6}
(b/'COVERAGE.json').write_text(json.dumps(c,indent=2,ensure_ascii=False)+'\n')
qemu=(293+295)*3*16*128+2555904+1863*4+2408448+344064+351936+50331648
summary={'time':stamp,'candidate':tag,'candidate_sha256':hashes['libberberis_arm64.so'],'semantic_version':17,'full':{'passed':passed,'skipped':skipped},'focused':focused,'fp_oracle_tests':props,'qemu_oracle_native_executions':qemu,'interpreter_fcsel_native_executions':53248,'installed':installed,'workloads':work['summary'],'deployed':False,'full_new_backend_coverage':False,'performance_gate_passed':False,'performance_status':'Functionality increment; conservative saves and whole-window fallback costs remain. Synthetic timing regressions retained; no dynamic coverage/PMU/app FPS acceptance.','coverage_inventory':counts,'sanitizer':san.strip()}
for n in ['validation-native34b.json','validation-summary.json']:(e/n).write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
g=json.loads((b/'ACTIVATION_GATES.json').read_text());assert not g['production_enabled'];g['private_candidate_sha256']=hashes['libberberis_arm64.so'];g['last_installed_verification']=installed
g['regression_tests']={'candidate':tag,'passed':passed,'skipped':skipped,'focused_tests':focused,'full_new_backend_coverage':False}
g['current_candidate_validation']={'candidate':tag,'build':'passed','full_suite':summary['full'],'focused_suite':focused,'fp_oracle_tests':props,'qemu_oracle_native_executions':qemu,'interpreter_fcsel_native_executions':53248,'cross_exec':'passed; existing native estimate-table fresh-exec check also rerun','large_aot':'passed','workloads':'8 correct, five alternating rounds; not dynamic coverage','product_images':'product13 passed; source/product/private hashes verified; not installed','connection_blocker':None,'performance_gate':summary['performance_status']}
g['gates']['fp_scalar_vector_exact_semantics']='partial: H/S/D scalar precision conversion and H/S,S/D vector narrow/widen including high halves; S/D NZCV comparisons/conditional comparisons and FCSEL added. Independent QEMU/exhaustive-half and interpreter FCSEL checks pass. FP-to-integer fixed forms, FP16 arithmetic, round-to-odd and remaining legacy aliases/reductions still unclaimed.'
g['gates']['native_fault_and_async_signal_recovery']='native34b tests numeric FP/conditional NZCV/FPSR recovery at later page fault, false-predicate exception suppression and host FCSR preservation. Full guest delivery/sigreturn/nesting/reentry and FP asynchronous/multithread matrix still pending.'
g['gates']['jit_aot_serialization_relocation_and_invalidation']='native34b validates precision/partial-half and predicate/NZCV/selection through two guest mappings; existing table fresh-exec, cache cross-exec and >64MiB stress pass. Whole-backend lifecycle gate remains incomplete.'
g['gates']['simd_crypto_partial_writes']='partial: existing memory/copies/math plus width-changing vector operations and high-half preservation. Remaining integer SIMD/permutations/structure-lane memory/crypto pending.'
(b/'ACTIVATION_GATES.json').write_text(json.dumps(g,indent=2,ensure_ascii=False)+'\n')
report=f'''{stamp} native34b：补齐精度转换、浮点比较与条件运算；整体未完成，未切换应用

本轮实现
1. 标量 H/S/D 两两精度转换；向量 H↔S、S↔D 的 FCVTN/FCVTL 和高半形式。IR 显式记录源/目标精度、lane 数量和高半行为，窄化高半消费旧目标以保存低半。D→H 直接按半精度舍入，避免经 S 中转的双重舍入。
2. 将已有整数半精度语义与 S/D 精度转换发码整理到 PreciseFpLane，供旧/新后端共享数学语义。新后端仍独立使用统一 IR、原生分配和恢复机制发码，不在运行时调用旧解释器或旧翻译器。半精度处理涵盖 AHP、DN、FZ、FZ16 与舍入；不宣称已实现全部 FP16 算术。
3. S/D FCMP/FCMPE/FCCMP/FCCMPE。NZCV 是独立 I64 结果，FPSR 是有序独立结果。条件先由 SSA NZCV 计算，并以显式位值输入数学子程序；条件不成立时跳过输入分类与运算，只替换 NZCV，原 FPSR 保持不变。
4. S/D FCSEL 用位提取、整数条件选择、清零的向量位转移实现，复制 NaN 位模式也不触发浮点异常。新增精度转换及条件标志的真实页故障恢复、AOT 两次映射验证。IR 语义版本 17。

验证结果
最终私有库 SHA256：{hashes['libberberis_arm64.so']}
测试程序 SHA256：{hashes['tests']}
100 项专项全部通过；完整回归 4184 项通过、12 项条件跳过。完整套件仍包含旧后端测试，不能当作全部新后端覆盖。
新增独立 GNU/LLVM 汇编一致性与 QEMU 参考数据：14 种精度转换、64 组 FP 控制设置、3 组寄存器情况、128 组特殊/边界输入，共 344,064 次。包含双重舍入反例、NaN、非规格化数、半精度可选格式与高半别名。
半精度扩大精度另作穷举：所有 65,536 种 H 位模式，64 组控制设置，3 组寄存器情况，4 种形式，共 50,331,648 次。参考由 QEMU ARM 执行生成，不是物理 ARM 芯片采样。
136 种比较/条件比较由既有独立 QEMU 数据验证，共 351,936 次；53,248 次 FCSEL 执行与独立 ARM 解释器核对，包含全部条件/标志输入和特殊位模式。后者明确与 QEMU 数据来源区分。
本版全部 QEMU 参考执行合计 {qemu:,} 次，另有上述 FCSEL 解释器对照。固定形式计数继续保留，拒绝解码不能悄然减少覆盖。原有普通数学数据多接通两种半精度窄化，支持数从 293 增为 295。
ASan/UBSan：{san.strip()}。变异增加精度、半区、条件、备用 NZCV 字段，原始 ARM 编码解码/验证/分配也检查通过。
跨 exec 持久缓存、大于 64MiB AOT 压力均通过；product13 systemimage/vendorimage 构建通过。23 文件补丁回放、开发机源码/产品及设备上 5 个私有产物摘要相符。未安装候选或镜像。

合成负载与性能限制
8 类 ARM 负载各 5 轮交替开关，共 80 条记录全部校验正确。开启相对关闭的中位耗时变化（正数更慢）：
'''
for name,d in work['summary'].items():report+=f'  {name}: {d["percent"]:+.3f}%\n'
report+='''仍有性能退化，保存寄存器和整窗口拒绝等成本尚未优化完成。本轮无真实应用帧率、PMU、动态新后端覆盖验收，性能门槛没有通过。

过程记录
native33 的 14 形式对照、恢复/AOT 均通过，但旧普通数学形式计数仍预期 293，实际因 FCVTN/FCVTN2 新接通而为 295，导致唯一失败；已核实新增形式数值对照通过并更新固定计数，保留原失败日志。native34 的 99 专项通过后，native34b 添加全 H 编码穷举，完成最终验证。没有删除或跳过正确性测试。
权威语义参考：ARM FCVT 标量说明 https://support.arm.com/documentation/111108/2026-09/SIMD-FP-Instructions/FCVT--Floating-point-convert-precision--scalar--?lang=en 。具体正确性证据以独立执行数据、生成器、工具版本和摘要为准。

切换状态与剩余工作
新后端默认仍为 false，仅私有测试进程启用。实际安装库仍 83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，boot_completed=1。未切换任何应用，未改 GPU 身份/copy 同步补偿/应用数据缓存，未提交或推送。
156 项旧入口清单为 55 已实现、6 部分实现、95 待完成。含重叠别名，不是 ISA 完成百分比。后续仍需 FP→整数定点形式、剩余浮点归约/别名、整数 SIMD/重排/结构-lane 访存/加密、原子与独占预约及内存模型、系统/helper 边界。
完整 guest 信号交付/sigreturn、嵌套/重入、多线程/fork、完整缓存生命周期、全局分配和跨应用正确性/性能验收仍未完成。按用户要求，全部功能与验证门槛完成之前继续保持关闭。
'''
for n in ['REPORT.floating-point.zh-CN.txt','REPORT.validation.zh-CN.txt']:
 p=b/n
 if 'native34b：' not in p.read_text():(b/n.replace('.txt','.native32.txt')).write_text(p.read_text())
 p.write_text(report)
p=b/'REPORT.zh-CN.txt';old=p.read_text()
if 'native34b：' not in old:p.write_text(report+'\n以下为历史记录：\n\n'+old)
(b/'STATUS.txt').write_text(f'INCOMPLETE — NOT DEPLOYED\nNative34b: H/S/D scalar and vector precision conversion; S/D FP NZCV/conditional compare and FCSEL. IR v17.\n100 focused; 4184 full passed /12 skipped. {qemu:,} QEMU reference executions plus 53,248 independent interpreter FCSEL comparisons. Cross-exec, >64MiB AOT, product13 passed. Eight synthetic workloads correct; performance regressions remain.\nCoverage inventory {counts}; overlapping method list, not ISA/dynamic coverage. Full functionality and performance gates pending.\nInstalled 83d22a0a; private candidate {hashes["libberberis_arm64.so"][:8]}. Keep default OFF.\n')
print(json.dumps({k:summary[k] for k in ['candidate','full','focused','qemu_oracle_native_executions','deployed','coverage_inventory']},indent=2))
