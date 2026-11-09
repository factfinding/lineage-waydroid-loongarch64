from pathlib import Path
import json,collections
b=Path(__file__).parent;c=json.loads((b/'COVERAGE.native31b.json').read_text())
for x in c['entries']:
 if x['legacy_entry'] in ['TranslateScvtfScalarGeneral','TranslateUcvtfScalarGeneral']:
  x.update(new_backend='implemented',scope='W/X to S/D signed/unsigned conversion, all legal fixed-point scales, XZR source and V31 destination. Explicit integer-to-vector bit transfer in IR, independent integer width, exact rounding/FPSR and native recovery. 392 forms total checked against independent QEMU; not FP16.')
c['other_coverage'].append({'feature':'general integer input for FP conversion','status':'implemented subset, validated by native32','scope':'392 forms, 1,176 GNU/LLVM agreed encodings, 2,408,448 native executions versus QEMU across 128 integer patterns, 16 FPCR modes and 3 register cases. General source lifted with explicit typed bit transfer, preserving full X width for S conversion; XZR differs from SP/V31; numeric/status recovery and AOT relocation tested.'})
c['last_validation']={'candidate':'native32','semantic_version':15,'scope_change':'Scalar fused/divide, W/X to S/D integer conversion including every legal fractional scale. Full functionality/performance still incomplete.','full_new_backend_coverage':False}
(b/'COVERAGE.native32.json').write_text(json.dumps(c,indent=2,ensure_ascii=False)+'\n')
print(dict(collections.Counter(x['new_backend'] for x in c['entries'])))
