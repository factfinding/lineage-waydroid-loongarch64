from pathlib import Path
import json,collections
b=Path(__file__).parent;c=json.loads((b/'COVERAGE.native32.json').read_text())
scopes={
'TranslateFcvtDS':'S->D scalar width conversion with FPCR/FPSR, NaN payload, input flushing and upper-bit clearing; included in 14-form independent width oracle.',
'TranslateUnaryFp':'S/D square root and S/D scalar/vector widening/narrowing now supported, including FCVTN2 low-half preservation and FCVTL2 high-half input. Existing sqrt and new precision oracle plus recovery/AOT validated.',
'TranslateHalfConvert':'H/S vector widening/narrowing and high halves; AHP/DN/FZ/FZ16 and rounding. All 65,536 H bit patterns checked for widening under 64 controls, 3 alias cases; new scalar H/S/D conversion also admitted.',
'TranslateFpCompare':'S/D FCMP/FCMPE/FCCMP/FCCMPE with explicit I64 NZCV and separate FPSR outputs. Predicate false skips FP classification entirely; independent 136-form QEMU oracle and fault/AOT cases.',
'TranslateScalarFcsel':'S/D FCSEL lowers to typed extraction, integer condition/select, and zeroing vector bit transfer. All 16 conditions/16 flag inputs, four destination aliases and special values checked against independent ARM interpreter; no arithmetic exception.'}
for x in c['entries']:
 if x['legacy_entry'] in scopes:x.update(new_backend='implemented',scope=scopes[x['legacy_entry']])
c['other_coverage'].append({'feature':'precision conversion, FP NZCV/conditional effects','status':'implemented subset validated by native34b','scope':'14 width forms x64 controls; direct D->H avoiding double rounding; exhaustive H widening (50,331,648 executions). 136 QEMU compare forms, conditional exception suppression, FCSEL pure bit semantics. Explicit results participate in native fault recovery/AOT. FP16 arithmetic and round-to-odd conversion are not claimed.'})
c['last_validation']={'candidate':'native34b','semantic_version':17,'scope_change':'H/S/D widths, S/D FP comparisons and conditional FP; full backend and performance still incomplete.','full_new_backend_coverage':False}
(b/'COVERAGE.native34b.json').write_text(json.dumps(c,indent=2,ensure_ascii=False)+'\n')
print(dict(collections.Counter(x['new_backend'] for x in c['entries'])))
