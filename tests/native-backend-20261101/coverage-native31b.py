from pathlib import Path
import json,collections
b=Path(__file__).parent;c=json.loads((b/'COVERAGE.native30c.json').read_text())
scopes={
'TranslateScalarFmadd':'S/D FMADD/FMSUB/FNMADD/FNMSUB use independent Ra, pre-operation operand sign changes, NaN/zero/rounding/FPSR semantics. 8 forms covered by independent QEMU special cube plus every addend register and finite alias/observed encodings. FP16 is not supported by this legacy entry or this implementation.',
'TranslateScalarFpBinary':'S/D multiply/divide/add/subtract/min/max/number and negated multiply supported. Division independently checked against QEMU special cube. Scope is this legacy S/D entry; FP16 remains pending elsewhere.',
'TranslateVectorFpBinary':'S/D vector multiply/divide/add/subtract supported, inactive lanes cleared. FDIV 2S/4S/2D independent QEMU cube includes special values and control modes; invalid D/Q=0 rejected.'}
for x in c['entries']:
 if x['legacy_entry'] in scopes:x.update(new_backend='implemented',scope=scopes[x['legacy_entry']])
c['other_coverage'].append({'feature':'scalar fused and scalar/vector divide','status':'implemented subset; validated by native31b','scope':'13 forms /39 GNU and LLVM matched encodings /2,555,904 QEMU oracle native executions. Numeric and FPSR recovery after real page fault; all fused signs and divide relocated through AOT. Default remains off.'})
c['last_validation']={'candidate':'native31b','semantic_version':14,'scope_change':'Independent fused addend and operand-sign semantics, S/D division. Full backend incomplete.','full_new_backend_coverage':False}
(b/'COVERAGE.native31b.json').write_text(json.dumps(c,indent=2,ensure_ascii=False)+'\n')
print(dict(collections.Counter(x['new_backend'] for x in c['entries'])))
