from pathlib import Path
import json,collections
b=Path(__file__).parent;c=json.loads((b/'COVERAGE.native34b.json').read_text())
scopes={
'TranslateVectorFcvtToInt':'S/D scalar/vector and W/X output conversion, all five unscaled rounding choices and every legal fixed fractional count; 832 new fixed forms, 5,111,808 independent QEMU executions; recovery/AOT checked.',
'TranslateFpReduction':'Four-lane S max/min/numeric reductions in architectural pairwise tree order, with one FPSR effect and upper-bit clearing; scalar S/D pair reductions also added. 12-form independent QEMU plus fault/AOT tests.'}
for name in ['TranslateFmovD','TranslateFmovS','TranslateFmovDFromX','TranslateFmovSFromW','TranslateFmovWFromS','TranslateFmovXFromD']:
 scopes[name]='Typed bit transfer through allocated vector/GPR values, zeroing unused scalar bits; high D lane transfers preserve other lane. Independent interpreter/IR/native comparisons cover aliases and register31.'
for name in ['TranslateFmovImmediate','TranslateVectorFmovImmediate']:
 scopes[name]='Every imm8 and destinations V0/V31 for H/S/D scalar and 2S/4S/2D vector forms: 3,072 independent interpreter/IR/native comparisons, no FP numerical/status effects.'
for name in ['TranslateLd2Multiple','TranslateLd4Multiple4S','TranslateLdSt1D','TranslateLdSt1Multiple','TranslateLdSt1S','TranslateLoadLane','TranslateLoadReplicate','TranslateSt2Multiple','TranslateStLane','TranslateStructureMultiple']:
 scopes[name]='Unified LD/ST1..4 whole-register/interleaved/lane and LD1R..4R replicate memory; legal widths/lanes, Q=0 clearing, vector register wraparound, SP and immediate/register postindex. GNU/LLVM agree for 6,804 encodings, all compared interpreter/IR/native. Every representative access fault preserves pre-instruction dirty/spilled registers and earlier committed stores; mapped AOT checked.'
for x in c['entries']:
 if x['legacy_entry'] in scopes:x.update(new_backend='implemented',scope=scopes[x['legacy_entry']])
c['other_coverage'].append({'feature':'FP fixed conversions, bit transfers/reductions and AdvSIMD structure memory','status':'implemented subset; native37b validation','scope':'Standalone scalar H bit transfers/immediates do not claim FP16 arithmetic; structure memory lowering reuses typed memory/snapshot operations without legacy fallback. Broad integer SIMD, atomics, runtime boundaries and whole-backend gates remain open.'})
c['last_validation']={'candidate':'native37b','semantic_version':20,'scope_change':'Fixed FP-to-integer, pure floating moves/immediates, min/max reductions, structure/lane/replicate memory.','full_new_backend_coverage':False}
(b/'COVERAGE.native37b.json').write_text(json.dumps(c,indent=2,ensure_ascii=False)+'\n');print(dict(collections.Counter(x['new_backend'] for x in c['entries'])))
