from pathlib import Path
import json,re,datetime,collections,hashlib,xml.etree.ElementTree as E
b=Path(__file__).parent;e=b/'evidence';tag='native37b'
for n in [tag+'-foundation',tag+'-full','cross-exec-'+tag,'large-aot-'+tag,'workloads-'+tag,'build-'+tag,'build-product14']:
 assert (e/(n+'.exit')).read_text().strip()=='0',n
full=(e/(tag+'-full.log')).read_text();focus=(e/(tag+'-foundation.log')).read_text()
passed=int(re.findall(r'\[  PASSED  \] (\d+) tests?',full)[-1]);skipped=int(re.findall(r'\[  SKIPPED \] (\d+) tests',full)[-1]);focused=int(re.findall(r'\[  PASSED  \] (\d+) tests?',focus)[-1]);assert (passed,skipped,focused)==(4198,12,114)
hashes=json.loads((e/(tag+'-hashes.json')).read_text());installed=json.loads((e/'installed-state.json').read_text())
assert installed['boot_completed']=='1' and installed['installed_runtime_sha256']=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098'
assert json.loads((e/('private-'+tag+'-verification.json')).read_text())==hashes
assert json.loads((e/('source-product-verification-'+tag+'.json')).read_text())['product_matches_tested_candidate']==hashes['libberberis_arm64.so']
assert json.loads((e/('patch-replay-'+tag+'.json')).read_text())['files_matched']==26
san=(e/('portable-sanitize-'+tag+'.txt')).read_text();assert '20,000 mutated' in san and '100,000 raw ARM encodings (28249 accepted)' in san
files=json.loads((b/'files.json').read_text());different=[n for n in files if (b/'checkpoint-native37'/n).read_bytes()!=(b/'checkpoint-native37b'/n).read_bytes()];assert set(different)=={'runtime/arm64/unified_ir_test.cc','optimizing_translator/README.txt'}
(e/'native37b-sanitizer-source-equivalence.json').write_text(json.dumps({'sanitizer_source':'checkpoint-native37','candidate':'checkpoint-native37b','different_files':different,'runtime_and_sanitized_sources_identical':True},indent=2)+'\n')
work=json.loads((e/('workloads-'+tag+'.json')).read_text());assert len(work['rows'])==80 and all(x['errors']==0 for x in work['rows'])
xml=E.parse(e/(tag+'-foundation.xml'));props={t.attrib['name']:{x.attrib['name']:int(x.attrib['value']) for x in t.iter('property')} for t in xml.iter('testcase') if list(t.iter('property'))}
expected=json.loads((e/'validation-native34b.json').read_text())['fp_oracle_tests'];expected['FloatingPointMatchesIndependentQemuOracleAndRestoresHostFcsr']={'math_forms':295,'ordinary_forms':297}
expected.update({'FloatToFixedIntegerEveryScaleMatchesQemu':{'forms':832,'native_executions':5111808},'FpScalarPairsAndVectorReductionTreeMatchQemu':{'forms':12,'native_executions':73728},'FloatingBitTransfersPreservePayloadAndOtherLanes':{'native_executions':5184},'FloatingImmediateEveryBitPatternAndDestination':{'native_executions':3072},'StructureAndLaneMemoryAllLegalFormsMatchIndependentInterpreter':{'native_encodings':6804},'StructureEveryAccessFaultRetainsDirtySpilledRegistersAndCommittedStores':{'native_faults':512}});assert props==expected,props
for i in [35,36]:
 prov=json.loads((e/(f'oracle{i}-provenance.json')).read_text());assert hashlib.sha256((b/f'source/runtime/arm64/unified_fp{i}_oracle.inc').read_bytes()).hexdigest()==prov['sha256']
assert hashlib.sha256((b/'source/runtime/arm64/unified_memory37.inc').read_bytes()).hexdigest()==json.loads((e/'memory37-report.json').read_text())['sha256']
manifest=json.loads((b/'manifest.json').read_text())
for n,m in manifest.items():assert hashlib.sha256((b/'source'/n).read_bytes()).hexdigest()==m['after'],n
assert 'enable_unified_native = false' in (b/'source/lite_translator/include/berberis/lite_translator/lite_translate_region.h').read_text()
stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
c=json.loads((b/'COVERAGE.native37b.json').read_text());counts=dict(collections.Counter(x['new_backend'] for x in c['entries']));assert counts=={'implemented':75,'pending':76,'partial':5}
qemu=59612124+4*3*16*128+5111808+73728;assert qemu==64822236
summary={'time':stamp,'candidate':tag,'candidate_sha256':hashes['libberberis_arm64.so'],'semantic_version':20,'full':{'passed':passed,'skipped':skipped},'focused':focused,'oracle_and_memory_tests':props,'qemu_oracle_native_executions':qemu,'independent_interpreter_native_executions':53248+5184+3072+6804,'new_structure_memory_faults':512,'installed':installed,'workloads':work['summary'],'deployed':False,'full_new_backend_coverage':False,'performance_gate_passed':False,'performance_status':'Synthetic correctness passed; decimal/hash/indirect-call timing regressions remain. No dynamic native coverage/PMU/app FPS acceptance.','coverage_inventory':counts,'sanitizer':san.strip()}
for n in ['validation-native37b.json','validation-summary.json']:(e/n).write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
(b/'COVERAGE.json').write_text(json.dumps(c,indent=2,ensure_ascii=False)+'\n')
g=json.loads((b/'ACTIVATION_GATES.json').read_text());assert not g['production_enabled'];g['private_candidate_sha256']=hashes['libberberis_arm64.so'];g['last_installed_verification']=installed
g['regression_tests']={'candidate':tag,'passed':passed,'skipped':skipped,'focused_tests':focused,'full_new_backend_coverage':False}
g['current_candidate_validation']={'candidate':tag,'build':'passed','full_suite':summary['full'],'focused_suite':focused,'oracle_and_memory_tests':props,'qemu_oracle_native_executions':qemu,'cross_exec':'passed','large_aot':'passed','workloads':'8 correct, five alternating rounds; not dynamic coverage','product_images':'product14 passed; 26 source/product/private identities verified; not installed','connection_blocker':None,'performance_gate':summary['performance_status']}
g['gates']['fp_scalar_vector_exact_semantics']='Expanded: all S/D FP-to-fixed integer scales, scalar/vector FP moves/immediates, scalar pairs and four-lane S min/max reductions. FP16 arithmetic/round-to-odd and remaining aliases not claimed; full backend acceptance still incomplete.'
g['gates']['simd_crypto_partial_writes']='Added LD/ST1..4 multiple/interleaved/lane and LD1R..4R replicate with staged destination/writeback. 6,804 independent-encoder and interpreter/native cases; 512 faults and AOT passed. Integer SIMD/permutations/crypto remain pending.'
g['gates']['native_fault_and_async_signal_recovery']='Native37b precise FP fixed/reduction and structure memory recovery passed, including all pre-instruction dirty/spilled vector destinations, register wrap, delayed base writeback and prior stores. Full guest signals/sigreturn/nesting/reentry/multithread still pending.'
g['gates']['jit_aot_serialization_relocation_and_invalidation']='IR v20; new fixed/reduction/high-lane and LD4/ST4 cases validated at two mappings; cross-exec and >64MiB AOT pass. Whole-backend lifecycle gate remains incomplete.'
(b/'ACTIVATION_GATES.json').write_text(json.dumps(g,indent=2,ensure_ascii=False)+'\n')
report=f'''新后端功能补齐与验证记录（native37b）
时间：{stamp}

当前结论：本次三组功能已实现并验证；整个新后端仍未完成，禁止切换应用。
实际应用库仍为 {installed['installed_runtime_sha256']}，Android boot_completed=1。
私有候选库 {hashes['libberberis_arm64.so']}；测试程序 {hashes['tests']}；IR 语义版本20。
新后端默认OFF，仅独立测试进程启用。未安装候选/镜像，未改GPU身份、copy同步补偿、应用数据/缓存；未提交推送。

新增实现
1. S/D→W/X和SIMD定点FCVTZS/FCVTZU，所有合法fractional位数。按整数指数/尾数精确缩放，截断后判断饱和；不使用可能额外产生OFC/IXC的宿主浮点乘法。保留FZ输入和IOC/IXC、无符号负数及负整数边界规则。
2. H/S/D标量、S/D与W/X间FMOV，高D lane搬运，标量及向量FP全部立即数，都是纯位语义；不执行浮点转换或改FPSR。四种S四lane min/max归约严格按成对树顺序，独立FPSR效果；另补S/D标量成对归约。
3. LD/ST1..4整寄存器/交错/单lane及LD1R..4R复制加载。包括合法宽度/lane、Q=0高位清零、V31回绕、SP基址与立即数/寄存器后索引。使用统一IR的类型化内存操作和寄存器分配；全部加载成功后才发布目的和基址，之前成功的存储在后续故障时不回滚。

验证结果
- 114项专项通过；完整套件4198通过、12按条件跳过。完整套件包含旧后端，不能视为新后端全部覆盖。
- 新定点转换832形式、2496别名编码、5,111,808次QEMU参考对照；12归约形式73,728次。
- 浮点搬运5184次、全部立即数3072次独立ARM解释器/IR/native对照。
- 6804个结构访存编码经GNU/LLVM独立汇编一致，逐一进行ARM解释器/IR/native对照；46代表形式共512次真实页故障，包含脏/溢出向量寄存器和部分已提交存储。
- 包含历史浮点矩阵，本次专项共64,822,236次QEMU参考native执行；另68,308次独立解释器对照。不是物理ARM指令采样。
- 20,000变异IR/分配/恢复和100,000原始ARM编码ASan/UBSan检查通过，28,249编码被接受；最终37b相对37仅修正测试并更新README，实际执行源码相同，有逐文件证明。
- 独立跨exec缓存、>64MiB AOT压力通过；新增操作的两映射AOT和故障恢复通过。
- product14 systemimage/vendorimage构建通过，未安装。26文件补丁回放、远端源码/产品及设备五私有二进制摘要一致。

保留的失败与修正
- native35：数值/故障/AOT通过，103/104专项通过；非法编码测试误写1f20fc20（实际FNMSUB），独立LLVM反汇编确认后修正。
- native36：107/110通过。旧参考矩阵新增两种高D lane搬运，295/297计数更新；纯搬运/立即数测试初始只有1条指令，未满足现有4条候选门槛，改为指令加3条NOP，保留必须原生接受的断言。没有把旧后端回退算通过。
- native37：113/114通过；非法半word lane测试误写0d401400（实际LD1 byte lane5），改为独立LLVM判非法的0d404400。37b完整重测通过，所有原日志/XML保留。

八类合成负载
5轮、相邻开/关交替，共80记录全部校验正确。以下为开启新后端相对关闭的elapsed中位变化，正数更慢：
'''
for name,v in work['summary'].items():report+=f"- {name}: {v['percent']:+.3f}%\n"
report+='''上述耗时包含启动、预热、包装及可能的旧后端回退；没有动态原生覆盖率，不是单个新操作成本或应用FPS。性能门槛未通过，哈希和间接调用等退化仍需解决。

剩余工作与切换门槛
156个旧入口工作清单：75已实现、5部分、76待完成，存在重叠别名，不是ISA完成百分比。
仍需整数SIMD/移位饱和/重排/加密、CRC及其余整数/系统语义；原子与独占预约/内存模型；syscall/helper与guest-host重入边界；完整guest信号交付/sigreturn/嵌套/多线程/fork；全局分配/调用clobber优化、跨应用生命周期、真实动态覆盖及性能验收。未声明FP16算术/round-to-odd等额外形式已实现。
用户要求全部补齐并通过验证后才切换，继续有效。COVERAGE.json和ACTIVATION_GATES.json明确保持整体未完成，不能以阶段回归通过或fallback稳定提前切换。
'''
for n in ['REPORT.zh-CN.txt','REPORT.validation.zh-CN.txt']:
 p=b/n;backup=b/(p.stem+'.native34b'+p.suffix)
 if p.exists() and not backup.exists():backup.write_bytes(p.read_bytes())
for n in ['REPORT.structure-memory.zh-CN.txt','REPORT.zh-CN.txt','REPORT.validation.zh-CN.txt']:(b/n).write_text(report)
(b/'STATUS.txt').write_text(f'INCOMPLETE — NOT DEPLOYED\nNative37b: fixed FP-to-int, FP bit moves/immediates/reductions, full AdvSIMD structure/lane/replicate memory. IR v20.\n114 focused; 4198 full passed /12 skipped. 64,822,236 QEMU native comparisons, 68,308 independent interpreter comparisons, 512 structure faults. Cross-exec, >64MiB AOT, product14 passed.\nInventory {counts}; overlapping legacy methods, not ISA/dynamic coverage. Integer SIMD/crypto/atomic/runtime/full guest signals and cross-app performance gates remain open.\nInstalled 83d22a0a; private 5c015178. Keep default OFF. Latest REPORT.structure-memory.zh-CN.txt.\n')
print(json.dumps({k:summary[k] for k in ['candidate','full','focused','qemu_oracle_native_executions','deployed','coverage_inventory']},indent=2))
