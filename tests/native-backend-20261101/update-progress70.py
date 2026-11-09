from pathlib import Path
import json
b=Path(__file__).resolve().parent
perf=json.loads((b/'evidence/workloads-native69.json').read_text())['summary']
for name in ['ACTIVATION_GATES.json','COVERAGE.json']:
 p=b/name;d=json.loads(p.read_text())
 if name.startswith('ACTIVATION'):
  d['regression_tests']={'candidate':'native69','passed':4325,'skipped':13,'full_new_backend_coverage':False}
  d['private_candidate_sha256']='a77eabdbae69af5bf081c40d98826e49cf4581215398267099eaf0b964f1ce69'
  d['current_candidate_validation']={'candidate':'native70','semantic_version':52,'build':'passed','full_suite':'running','deployed':False,'performance_gate_passed':False}
  d['latest_performance']={'candidate':'native69','summary':perf,'game_hotpath':'Correct outputs, vector FMA remains materially slower; must fix before switch.'}
  g=d['gates'];g['native_integer_cfg_memory_spills']='Native65 read-before-write/load commit coalescing, native67 conservative CFG graph coalescing, native68 dirty snapshot values across edges. Full native69 passed. Independent read/write-phase interference checks and ASan/UBSan passed.'
  g['atomic_ordering_exclusives_barriers']='Implemented and full native69 passed. DMB uses full read/write ordering DBAR 0x10; DSB retains completion DBAR 0; AM*_DB redundant outer barriers removed. Native70 narrows the actual scratch clobber sets; validation running.'
  g['fp_scalar_vector_exact_semantics']='Native69 vector normal/zero fast path and activation-preserved vr4 passed ARM/QEMU matrices, but FMA hotpath cost remains unacceptable. Native70 scalar truncating S-to-W fast path under validation.'
  g['jit_aot_serialization_relocation_and_invalidation']='Current IR v52, recovery v3. Final persistent cross-exec, >64MiB AOT and product image validation pending.'
  g['cross_application_correctness_and_performance']='Open: native69 eight checksums correct, remaining hash +13.2%, indirect +11.2%, atomic +13.0%; continuous vector FMA much slower. No app switch or new FPS claim.'
 else:
  d['last_validation']={'candidate':'native69','semantic_version':51,'full_suite_passed':4325,'skipped':13,'full_new_backend_coverage':False}
  d['current_source']={'candidate':'native70','semantic_version':52,'build':'passed','full_suite':'running'}
 p.write_text(json.dumps(d,indent=2)+'\n')
(b/'STATUS.txt').write_text('''ACTIVE — FUNCTIONAL BASELINE IMPLEMENTED, ACCEPTANCE INCOMPLETE — NOT DEPLOYED
Current source/candidate native70, IR v52, recovery v3, 74 scoped files; build passed, full regression/performance running. Latest complete regression native69: 4325 passed, 13 conditional skips (new opt-in native hotpath comparison skipped normally); that hotpath comparison separately passed correctness.
Original 156 overlapping legacy method entries implemented; inline TLS/HINT audited. Not exhaustive ISA/dynamic app coverage. Unsupported legacy OS/ISA extensions are not claimed.
Native65 read-before-write and delayed memory commit coalescing; native66 correct ordering-versus-completion barriers; native67 conservative CFG graph coalescing; native68 dirty snapshot values and direct dispatch PC; native69 S/D vector normal/zero FP fast path, borrowed vr4 activation preservation. All passed complete regressions. Native67/68 ASan/UBSan also independently checked allocation interference before reads and after writes.
Native70 implements low-bit-mask lowering/address copy removal, narrower atomic scratch clobbers, and scalar truncating S-to-W fast conversion; validation in progress.
Latest accepted eight-workload measurements native69: decimal -12.2%, hash +13.2%, rle -6.1%, pointer -4.9%, vector integer -80.5%, scalar float -33.1%, indirect +11.2%, atomic +13.0%. These are CPU workload times, not game FPS. Captured game/continuous vector-FMA comparison exposes remaining FP regressions despite correct results. Performance gate remains OPEN.
Next: remove FP guard overhead and remaining integer/call/atomic regressions, final persistent/AOT/product/cross-app validation, then application switch. Defaults OFF; installed runtime unchanged (83d22a0a...). No commit/push, no GPU or app-data changes. User requested all remaining work; do not stop at a milestone.
''')
