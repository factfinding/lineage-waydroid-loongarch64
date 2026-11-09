from pathlib import Path
import json,collections
b=Path(__file__).parent;c=json.loads((b/'COVERAGE.native27.json').read_text())
implemented={'TranslateFaddp2S','TranslateFmax4S','TranslateFmul2S4SByElement','TranslateFmulSByElement','TranslateMathFp','TranslateScalarFcvtWS'}
partial={
 'TranslateScalarFpBinary':'S/D multiply/add/subtract/min/max/number forms and negated multiply; division remains pending.',
 'TranslateUnaryFp':'S/D square root implemented; S/D width conversions and vector narrowing/widening remain pending.',
 'TranslateVectorFpBinary':'S/D vector multiply/add/subtract implemented; division remains pending.',
 'TranslateVectorFcvtToInt':'Unscaled S/D vector/general conversion with rounding/saturation implemented; fixed-point fractional forms remain pending.'}
assert implemented|partial.keys() <= {x['legacy_entry'] for x in c['entries']}
for x in c['entries']:
 n=x['legacy_entry']
 if n in implemented:x.update(new_backend='implemented',scope='Typed FP operands plus explicit FPCR input and ordered FPSR input/output; independent numerical result, native allocation/local semantic routines/recovery. 293 math forms tested with two ARM/QEMU data sets, alias/control combinations; overlapping legacy aliases are counted separately.')
 if n in partial:x.update(new_backend='partial',scope=partial[n])
c['other_coverage'].append({'feature':'explicit floating point state and native semantic routines','status':'implemented subset, validated by native30c; full FP/ISA coverage still incomplete','scope':'MRS/MSR FPCR/FPSR, separate status/numeric SSA results, conservative local-call clobber saves, host FCSR restore before memory/exit, dead numeric result status retention, FP snapshots, shared mathematical emitter with no runtime interpreter or opaque guest-code helper. Estimate table symbolic AOT relocation and fresh-exec reuse. Reference Execute explicitly rejects FP arithmetic before effects; native correctness uses external QEMU data.'})
c['last_validation']={'candidate':'native30c','semantic_version':13,'scope_change':'Native math FP, conversions/rounding/estimates, explicit FPCR/FPSR writes, precise subsequent-memory recovery and table-aware AOT relocation. Full backend remains incomplete.','full_new_backend_coverage':False}
(b/'COVERAGE.native30c.json').write_text(json.dumps(c,indent=2,ensure_ascii=False)+'\n')
print(dict(collections.Counter(x['new_backend'] for x in c['entries'])))
