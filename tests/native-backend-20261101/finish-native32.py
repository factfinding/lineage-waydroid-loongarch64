from pathlib import Path
import json,re,datetime,collections,hashlib,xml.etree.ElementTree as E
b=Path(__file__).parent;e=b/'evidence';tag='native32'
for n in [tag+'-foundation',tag+'-full','cross-exec-'+tag,'large-aot-'+tag,'workloads-'+tag,'build-'+tag,'build-product12']:
 assert (e/(n+'.exit')).read_text().strip()=='0',n
full=(e/(tag+'-full.log')).read_text();focus=(e/(tag+'-foundation.log')).read_text()
passed=int(re.findall(r'\[  PASSED  \] (\d+) tests?',full)[-1]);skipped=int(re.findall(r'\[  SKIPPED \] (\d+) tests',full)[-1]);focused=int(re.findall(r'\[  PASSED  \] (\d+) tests?',focus)[-1])
assert (passed,skipped,focused)==(4174,12,90)
hashes=json.loads((e/(tag+'-hashes.json')).read_text());installed=json.loads((e/'installed-state.json').read_text())
assert installed['boot_completed']=='1' and installed['installed_runtime_sha256']=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098'
assert json.loads((e/('private-'+tag+'-verification.json')).read_text())==hashes
assert json.loads((e/('source-product-verification-'+tag+'.json')).read_text())['product_matches_tested_candidate']==hashes['libberberis_arm64.so']
assert json.loads((e/('patch-replay-'+tag+'.json')).read_text())['files_matched']==21
san=(e/('portable-sanitize-'+tag+'.txt')).read_text();assert '20,000 mutated' in san and '100,000 raw ARM encodings' in san
work=json.loads((e/('workloads-'+tag+'.json')).read_text());assert len(work['rows'])==80 and all(x['errors']==0 for x in work['rows'])
xml=E.fromstring((e/(tag+'-foundation.xml')).read_bytes());props={t.attrib['name']:{x.attrib['name']:int(x.attrib['value']) for x in t.iter('property')} for t in xml.iter('testcase') if list(t.iter('property'))}
assert props['FloatingPointMatchesIndependentQemuOracleAndRestoresHostFcsr']=={'math_forms':293,'ordinary_forms':293}
assert props['ScalarFusedAndDivideMatchQemuSpecialValueCube']=={'forms':13,'native_executions':2555904}
assert props['ScalarFusedEveryAddendRegisterAndObservedEncoding']=={'encodings_with_aliases':1863}
assert props['GeneralIntegerToFloatEveryScaleMatchesQemu']=={'forms':392,'native_executions':2408448}
for num in [31,32]:
 prov=json.loads((e/f'oracle{num}-provenance.json').read_text())
 assert hashlib.sha256((b/f'source/runtime/arm64/unified_fp{num}_oracle.inc').read_bytes()).hexdigest()==prov['sha256']
manifest=json.loads((b/'manifest.json').read_text())
for n,m in manifest.items():assert hashlib.sha256((b/'source'/n).read_bytes()).hexdigest()==m['after'],n
assert 'enable_unified_native = false' in (b/'source/lite_translator/include/berberis/lite_translator/lite_translate_region.h').read_text()
stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
c=json.loads((b/'COVERAGE.native32.json').read_text());counts=dict(collections.Counter(x['new_backend'] for x in c['entries']))
assert counts=={'implemented':50,'pending':99,'partial':7}
(b/'COVERAGE.json').write_text(json.dumps(c,indent=2,ensure_ascii=False)+'\n')
summary={'time':stamp,'candidate':tag,'candidate_sha256':hashes['libberberis_arm64.so'],'semantic_version':15,'full':{'passed':passed,'skipped':skipped},'focused':focused,'fp_oracle_tests':props,'fp_oracle_native_executions':3600384+2555904+1863*4+2408448,'installed':installed,'workloads':work['summary'],'deployed':False,'full_new_backend_coverage':False,'performance_gate_passed':False,'performance_status':'Functionality increment; conservative clobber saves; eight synthetic checks with regressions retained. No dynamic coverage, PMU or real-app/FPS acceptance.','coverage_inventory':counts,'sanitizer':san.strip()}
for n in ['validation-native32.json','validation-summary.json']:(e/n).write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
# Preserve the verified intermediate revision without changing current source identities.
for n in ['native31b-foundation','native31b-full','cross-exec-native31b','large-aot-native31b','workloads-native31b','build-native31b','build-product11']:assert (e/(n+'.exit')).read_text().strip()=='0'
(e/'validation-native31b.json').write_text(json.dumps({'candidate':'native31b','candidate_sha256':json.loads((e/'native31b-hashes.json').read_text())['libberberis_arm64.so'],'focused':86,'full':{'passed':4170,'skipped':12},'semantic_version':14,'fp_cube_executions':2555904,'fused_finite_encodings':1863,'product_build':'product11','deployed':False,'full_new_backend_coverage':False},indent=2)+'\n')
g=json.loads((b/'ACTIVATION_GATES.json').read_text());assert not g['production_enabled'];g['private_candidate_sha256']=hashes['libberberis_arm64.so'];g['last_installed_verification']=installed
g['regression_tests']={'candidate':tag,'passed':passed,'skipped':skipped,'focused_tests':focused,'full_new_backend_coverage':False}
g['current_candidate_validation']={'candidate':tag,'build':'passed','full_suite':summary['full'],'focused_suite':focused,'fp_oracle_tests':props,'fp_oracle_native_executions':summary['fp_oracle_native_executions'],'cross_exec':'passed, including existing native FP estimate table fresh-exec check','large_aot':'passed','workloads':'8 correct, five alternating rounds; not dynamic coverage','product_images':'product12 passed; source/product/private artifact hashes verified; not installed','connection_blocker':None,'performance_gate':summary['performance_status']}
g['gates']['fp_scalar_vector_exact_semantics']='partial: prior 293 math forms plus 8 scalar fused/5 divide forms and 392 W/X-to-S/D conversions with every legal fixed-point scale independently checked. FP width/FP16 conversions, FP-to-integer fixed forms, NZCV FP compare and conditional FP remain pending.'
g['gates']['native_fault_and_async_signal_recovery']='native32 adds fused/divide/general-int-to-FP numeric and FPSR restoration at a subsequent real page fault. Host FCSR checked by independent oracle runs. Full guest delivery/sigreturn/nesting/reentry and FP asynchronous/multithread matrix still pending.'
g['gates']['jit_aot_serialization_relocation_and_invalidation']='native32 verifies all fused sign variants, divide and mixed integer/FP widths/scale through two guest mappings. Existing table fresh-exec, cross-exec persistent cache and >64MiB stress pass; whole-backend lifetime gate incomplete.'
(b/'ACTIVATION_GATES.json').write_text(json.dumps(g,indent=2,ensure_ascii=False)+'\n')
report=f'''{stamp} native32：继续补齐浮点功能；整体尚未完成，未切换应用

本次完成
1. 标量 S/D FMADD、FMSUB、FNMADD、FNMSUB。Ra 是独立输入；对操作数预先改变符号，保留抵消为零、NaN 优先级及符号的 ARM 语义。共享子程序的键包含加数取负标志。
2. 标量 S/D 与向量 2S/4S/2D FDIV。使用原生除法并复用 NaN、非规格化输入、舍入前微小结果、默认 NaN 与 FPSR 异常处理。
3. 有符号/无符号 W/X 到 S/D 的整数转换，含每一种合法定点缩放。IR 明确将整数位值转移为已分配的 V128 输入，源整数宽度与目的浮点精度独立；XZR 不与 SP/V31 混淆。无符号 64 位大数通过保留低位粘滞信息的缩小和精确倍增保持舍入。运算结果仍由新 IR/分配/恢复路径原生发码，没有运行时旧解释器或旧翻译器调用。
4. 新增上述运算的真实后续页故障恢复、FPSR 累积和 AOT 两次地址映射验证。IR 语义版本现为 15；缓存兼容仍使用现有产物身份机制。

独立参考与验证
使用私有目录解包的 GNU AArch64 binutils 和 QEMU 工具，不修改系统工具或应用运行环境。GNU 与 LLVM 独立汇编输出逐字节相同，再由 QEMU ARM 执行生成参考数据；工具版本和生成物摘要见 evidence/oracle31-provenance.json、oracle32-provenance.json。不是物理 ARM 设备采样。
融合乘加/除法：13 种形式，3 组寄存器情况，16 种 FPCR 模式，4096 组特殊值组合，共 2,555,904 次新后端直接执行。另有 1,863 个有限值编码覆盖所有 Ra、重叠情况和既有观测编码，各 4 组输入。
通用整数到浮点：392 种形式，1,176 个独立核对的编码；128 组整数边界输入、16 种 FPCR 模式、3 组寄存器情况，共 2,408,448 次新后端直接执行。包含 W/X 有符号边界、无符号上界、精度边界、XZR 与 V31。
加上原有 293 种数学形式的两组参考数据，本版专项实际执行共 {summary['fp_oracle_native_executions']:,} 次参考比较，核对数值、相关寄存器、异常状态及完整宿主 FCSR。固定形式计数防止解码拒绝导致悄然跳过。

最终候选 {tag}
库 SHA256：{hashes['libberberis_arm64.so']}
测试 SHA256：{hashes['tests']}
90 项专项通过；完整回归 4174 项通过、12 项条件跳过。完整套件含大量旧后端测试，不等于全新后端覆盖。
ASan/UBSan：{san.strip()}。
跨 exec 持久缓存和大于 64MiB AOT 独立压力测试通过。product12 systemimage/vendorimage 构建通过；21 个文件的补丁回放、源码/产品摘要及设备上 5 个私有产物摘要核验通过，未安装。
8 类 ARM 合成负载 5 轮交替开关共 80 条记录均校验正确。耗时变化如下，正值为更慢：
'''
for name,d in work['summary'].items():report+=f'  {name}: {d["percent"]:+.3f}%\n'
report+='''计时仍包含明显退化，保守的浮点调用保存和整窗口拒绝等成本尚未完成优化；未测动态新后端覆盖、PMU 或真实应用帧率，不能宣称性能门槛通过。

过程与限制
native31 首次构建因新增独立参考 include 尚未生成而失败；缺少 GNU AArch64/QEMU 工具，私有解包补齐后 native31b 通过 86 专项/4170 完整回归及 product11。该失败日志保留。随后 native32 增加通用整数转换，完成上述验证。没有通过移除或跳过正确性用例解决失败。
本次没有切换任何应用，enable_unified_native 默认仍为 false。只有私有测试进程启用。实际安装运行库 SHA 仍为 83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，boot_completed=1；GPU 身份、copy 同步补偿和应用数据缓存均未改动，未提交或推送。

剩余任务
156 项旧入口核对清单现为 50 已实现、7 部分实现、99 待完成；入口有重叠别名，这不是 ISA 完成百分比。仍需继续补 S/D/FP16 宽度转换、浮点到整数的定点形式、NZCV 浮点比较/条件浮点、剩余整数 SIMD/重排/结构及 lane 访存/加密、原子和独占预约及内存模型、系统/helper 边界。
完整 guest 信号交付和 sigreturn、嵌套/重入、多线程/fork、完整缓存失效和生命周期、全局寄存器分配及跨应用正确性/性能验收仍未完成。继续保持默认关闭，全部功能及验证门槛通过后才能切换应用。
'''
for n in ['REPORT.floating-point.zh-CN.txt','REPORT.validation.zh-CN.txt']:
 p=b/n
 if 'native32：' not in p.read_text():(b/(n.replace('.txt','.native30c.txt'))).write_text(p.read_text())
 p.write_text(report)
p=b/'REPORT.zh-CN.txt';s=p.read_text()
if 'native32：' not in s:p.write_text(report+'\n以下为历史记录：\n\n'+s)
(b/'STATUS.txt').write_text(f'INCOMPLETE — NOT DEPLOYED\nNative32: scalar fused/divide and all general W/X-to-S/D integer/fixed conversions. IR v15.\n90 focused; 4174 full passed / 12 skipped; {summary["fp_oracle_native_executions"]:,} independent FP oracle executions. Cross-exec, >64MiB AOT, product12 and 8 synthetic workloads passed correctness checks.\nCoverage inventory {counts}; overlapping legacy entries, not ISA/dynamic coverage. Full functionality and performance gates pending.\nInstalled 83d22a0a; private candidate {hashes["libberberis_arm64.so"][:8]}. Keep default OFF until complete parity and validation.\n')
print(json.dumps({k:summary[k] for k in ['candidate','full','focused','fp_oracle_native_executions','deployed','coverage_inventory']},indent=2))
