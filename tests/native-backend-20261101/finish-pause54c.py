from pathlib import Path
import json,hashlib,collections,datetime,re,xml.etree.ElementTree as E
b=Path(__file__).parent;e=b/'evidence';tag='native54c'
def read(n):return json.loads((e/n).read_text())
def save(p,v):p.write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n')
for n in ['native54b-newvector','native54c-full','cross-exec-native54c','large-aot-native54c','build-native54c','build-product15']:
 assert (e/(n+'.exit')).read_text().strip()=='0',n
xml=E.parse(e/'native54c-full.xml')
tests=list(xml.iter('testcase'))
assert not list(xml.iter('failure')) and not list(xml.iter('error'))
skipped=sum(t.find('skipped') is not None for t in tests)
passed=sum(t.attrib.get('status')=='run' and t.find('skipped') is None for t in tests)
assert skipped==12 and passed>4257,(passed,skipped)
focus=[t for t in tests if t.attrib['classname'] in ['UnifiedNativeTest','UnifiedIRTest','RecoveryMapTest'] or t.attrib['classname']=='MappedAotTest' and t.attrib['name'].startswith('UnifiedNative')]
assert all(t.attrib.get('status')=='run' and t.find('skipped') is None for t in focus)
aes_exec=[t for t in tests if t.attrib['name']=='UnifiedNativeVectorOperationsAesTablesSurviveFreshExec'];assert len(aes_exec)==1 and aes_exec[0].attrib.get('status')=='run'
hashes=read('native54c-hashes.json');installed=read('installed-state.json')
assert installed['installed_runtime_sha256']=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098' and installed['boot_completed']=='1'
assert read('private-native54c-verification.json')==hashes
assert read('source-product-verification-native54c.json')['product_matches_tested_candidate']==hashes['libberberis_arm64.so']
assert read('patch-replay-native54c.json')['files_matched']==67
files=json.loads((b/'files.json').read_text())
different=[n for n in files if (b/'checkpoint-native54b'/n).read_bytes()!=(b/'checkpoint-native54c'/n).read_bytes()]
assert different==['runtime/arm64/aot/mapped_aot_test.cc'],different
assert read('native54b-hashes.json')['libberberis_arm64.so']==hashes['libberberis_arm64.so']
san=(e/'native54b-sanitizer.log').read_text().strip();assert '20,000 mutated' in san and '100,000 raw ARM encodings (29028 accepted)' in san
save(e/'native54c-sanitizer-source-equivalence.json',{'sanitizer_checkpoint':'native54b','candidate':'native54c','different_files':different,'runtime_and_sanitized_sources_identical':True})
manifest=json.loads((b/'manifest.json').read_text())
for n,m in manifest.items():assert hashlib.sha256((b/'source'/n).read_bytes()).hexdigest()==m['after'],n
assert 'enable_unified_native = false' in (b/'source/lite_translator/include/berberis/lite_translator/lite_translate_region.h').read_text()
props={t.attrib['name']:{p.attrib['name']:p.attrib['value'] for p in t.iter('property')} for t in tests if list(t.iter('property'))}
c=json.loads((b/'COVERAGE.json').read_text())
scopes={
 'TranslateSqrdmulh':'native49: scalar/vector/indexed SQDMULH/SQRDMULH H/S, ordered sticky QC; 172032 independent ARM reference comparisons plus native spills/faults.',
 'TranslateTbl16B':'native51b: TBL/TBX 1..4 wrapped vector tables, all byte indices and aliases; 49152 independent ARM comparisons; table loops/faults pass after spill lifetime reuse.',
 'TranslateSimdTail':'native51b: SDOT/UDOT vector/indexed typed word accumulations; 40960 independent ARM comparisons, overflow/QC preservation, spills/faults/AOT.',
 'TranslatePmull':'native52: PMUL byte, PMULL/PMULL2 byte and 64-bit carryless products; 12288 independent ARM comparisons plus 131072 exhaustive byte products, spills/faults/AOT.',
 'TranslateCryptoAes':'native53c/54c: AESE/AESD/AESMC/AESIMC typed native LSX lowering; 32768 independent ARM comparisons, spills/faults, two AOT mappings and fresh-exec symbol relocation.',
 'TranslateCryptoSha':'native54c: ten baseline SHA1/SHA256 forms lowered to existing typed word operations; 81920 independent ARM comparisons, spill loops/faults and AOT.'}
for x in c['entries']:
 if x['legacy_entry'] in scopes:x.update(new_backend='implemented',scope=scopes[x['legacy_entry']])
 if x['legacy_entry']=='TranslateMathInteger':x['scope']+='; audit found fixed-width SHLL/SHLL2 aliases still missing, alongside CRC/system identification forms; not complete.'
c['counts']=dict(collections.Counter(x['new_backend'] for x in c['entries']))
c['last_validation']={'candidate':tag,'semantic_version':37,'full_new_backend_coverage':False,'scope_change':'Integer SIMD, polynomial, AES/SHA; spill lifetime reuse. Paused after current crypto group at user request.'}
c['vector_audit_checkpoint']=f'{tag}: {len(focus)} foundation cases in full suite; {passed} full passed/{skipped} skipped; product15 built, not installed. Legacy method counts overlap and are not ISA/dynamic percentages.'
for n in ['COVERAGE.json','COVERAGE.native54c.json']:save(b/n,c)
stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='seconds')
summary={'time':stamp,'status':'paused_by_user_after_current_group','candidate':tag,'semantic_version':37,'candidate_sha256':hashes['libberberis_arm64.so'],'full':{'passed':passed,'skipped':skipped},'foundation_cases_in_full_suite':len(focus),'native54b_vector_suite_passed':75,'oracle_test_properties':props,'aes_reference_cases':32768,'sha_reference_cases':81920,'sanitizer':san,'cross_exec':'passed','large_aot':'passed','aes_aot_fresh_exec':'passed','product_images':'product15 passed; not installed','source_files':67,'coverage_inventory':c['counts'],'installed':installed,'deployed':False,'full_new_backend_coverage':False,'performance_gate_passed':False,'performance_status':'Last measured native37b had hash/decimal/indirect-call regressions. No new app FPS, PMU, dynamic native coverage, or cross-app performance acceptance.'}
for n in ['validation-native54c.json','validation-summary.json']:save(e/n,summary)
g=json.loads((b/'ACTIVATION_GATES.json').read_text());assert not g['production_enabled']
g.update(work_status='paused_by_user_after_current_group',private_candidate_sha256=hashes['libberberis_arm64.so'],last_installed_verification=installed,regression_tests={'candidate':tag,'passed':passed,'skipped':skipped,'foundation_cases_in_full_suite':len(focus),'full_new_backend_coverage':False},current_candidate_validation=summary)
g['gates']['native_integer_cfg_memory_spills']='Typed integer/vector lowering and lifetime-based spill slot reuse verified; table pressure case 143 spilled values reduced frame 2288 to 224 bytes. True global interval allocation/coalescing still pending.'
g['gates']['simd_crypto_partial_writes']='native54c integer SIMD families, dot/table/polynomial, baseline AES/SHA and structure memory validated; fixed-width SHLL aliases and remaining legacy semantics still pending. This is not all-ISA completeness.'
g['gates']['native_fault_and_async_signal_recovery']='Private real-fault and pending-exit tests cover integer/vector/FP/spills/AES/SHA. Full guest delivery/sigreturn/nesting/reentry/multithread still pending.'
g['gates']['jit_aot_serialization_relocation_and_invalidation']='IR v37, relocated new operations, AES table symbols across fresh exec, persistent cache cross-exec and >64MiB mapping passed. Whole-backend lifecycle gate remains incomplete.'
save(b/'ACTIVATION_GATES.json',g)
report=f'''新后端整数 SIMD 与 AES/SHA 收尾记录（{tag}，IR v37）
时间：{stamp}
状态：按用户“完成这一组后先暂停”暂停。AES/SHA 当前组已实现并验证，不启动下一组。整个新后端仍未完成；全部功能与验收通过后才允许切换应用的要求继续有效。

本组结果
- AESE/AESD/AESMC/AESIMC 原生 LSX 发码；S-box 按固定地址扫描，输入不改变访存地址或分支。Key XOR 为显式 IR；AOT 使用符号地址重定位。
- SHA1C/P/M/H/SU0/SU1 和 SHA256H/H2/SU0/SU1 展开为类型化的 32 位运算，使用统一分配与恢复机制。
- AES 32 编码×1024=32,768，SHA 80 编码×1024=81,920 次独立 ARM/QEMU 参考对照；编码由 GNU/LLVM 独立核对。数值、向量寄存器和状态、别名、循环、溢出寄存器、真实页故障及 AOT 均验证。
- 完整回归 {passed} 项通过，{skipped} 项条件跳过；其中统一 IR/原生/恢复/AOT 基础相关 {len(focus)} 项均通过。完整套件包含旧后端，不能当作整个新后端的覆盖证明。
- AES 表地址跨新进程重新加载通过；独立持久缓存跨 exec、超过 64MiB AOT 映射压力通过。
- ASan/UBSan：20,000 变异 IR/分配/恢复与 100,000 原始 ARM 编码（29,028 接受）通过。54b 与最终54c仅 AOT 测试文件不同，运行库完全一致，已逐文件确认。
- product15 systemimage/vendorimage 构建通过，未安装。67 个文件的补丁回放、开发机源码/产品与目标机五个私有产物摘要核验通过。

本轮此前已完成并保留的工作
native38–48：整数向量算术、逻辑、排列、正常及饱和移位、扩宽/窄化、成对/归约、修改立即数、索引乘法，以及直接向量广播。
native49–52：饱和高位乘法、1..4 表 TBL/TBX、SDOT/UDOT、PMUL/PMULL/PMULL2。
修复 spill 槽位只增不复用：严格在最后使用之后按宽度复用；保持故障快照活跃区间，同一压力案例143个溢出值的栈空间由2288降至224字节，原先失败的表查找循环/页故障测试通过。不是已完成全局分配器。

失败记录保留
native50 表查找数值/AOT通过，但两个高压力测试因栈帧过大拒绝候选；51b 修复并全量回归。
native53/53b 分别发现公共解码类型声明顺序和头文件显式引用缺失；53c 修正。
native54 使用 C++ 保留字作为局部名导致编译失败；54b 修正，54c 增加 AES 新进程 AOT 验证。相关失败源码/日志均保留，不计为通过。
更早39/40/43等失败和修正见历史记录，未删除。

暂停后的剩余项（未启动）
1. CRC、固定宽度 SHLL/SHLL2 别名、其余 ID/系统指令与访存形式；旧分发入口审计仍需复核。
2. 原子/独占预约及内存模型；syscall/helper 与 guest-host 重入。
3. 完整 guest 信号交付、sigreturn、嵌套、多线程/fork。
4. 真正的全局寄存器分配/合并、跨应用正确性与生命周期、动态覆盖和性能/回滚验收。
156 个重叠旧入口清单当前计数：{c['counts']}。不是 ISA 百分比。未声明额外 FP16 算术等扩展已完成。
最后性能对照仍是 native37b，哈希 +26.518%、十进制 +4.676%、间接调用 +14.779% 耗时退化未解除；本组没有新的真实应用 FPS/PMU 或跨应用性能结论。

现场与恢复
应用安装库：{installed['installed_runtime_sha256']}；boot_completed=1。
私有候选库：{hashes['libberberis_arm64.so']}；测试程序：{hashes['tests']}。
新后端默认 false。没有切换应用、安装候选/镜像、修改 GPU 身份/copy 同步补偿、清除应用数据或缓存；没有提交推送。
本地 checkpoint-native54c、source、baseline-source、manifest.json、implementation.patch、evidence 保留；开发机源目录与其一致。
后续仅在用户要求恢复后继续。恢复前阅读 STATUS.txt、COVERAGE.json、ACTIVATION_GATES.json 与本报告，核对源码/候选摘要。生成器和实现脚本多为一次性，不要盲目重跑。
'''
(b/'REPORT.integer-crypto.zh-CN.txt').write_text(report)
(b/'STATUS.txt').write_text(f'PAUSED AT USER REQUEST — CURRENT AES/SHA GROUP COMPLETE — WHOLE BACKEND INCOMPLETE — NOT DEPLOYED\n{tag}, IR v37, 67 scoped files. Full {passed} passed/{skipped} skipped, {len(focus)} foundation cases in full suite. AES/SHA independent reference, fault/spill/AOT and fresh-exec validation passed. product15 built, not installed.\nInstalled 83d22a0a; private f8fe4d58. Default OFF. No next group started.\nRemaining CRC/SHLL/system, atomics/memory model, runtime boundaries/full guest signals, global allocation, cross-app lifecycle/performance. See REPORT.integer-crypto.zh-CN.txt and ACTIVATION_GATES.json. Resume only when requested.\n')
print(json.dumps({'status':summary['status'],'full':summary['full'],'foundation':len(focus),'coverage':c['counts']},ensure_ascii=False))
