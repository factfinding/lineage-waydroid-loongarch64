from pathlib import Path
import json,collections
b=Path(__file__).parent;p=b/'COVERAGE.json';d=json.loads(p.read_text())
groups={
'native38: direct allocated LSX integer arithmetic, logical, shifts and permutation; 11,656 independently assembled encodings and native/IR/interpreter comparison': '''BicVector Bsl16B Bsl8B Cmeq Cmgt4S Cmhs Cmtst32 Cnt8B16B Ext FullPermute IntegerVector Permute4S RoundingShift VectorAdd2D VectorAddSub4S VectorLogical VectorMulAcc4S VectorNeg32 VectorRev32 VectorRev64 VectorShift32 Zip1_2S Zip2D Zip2_2S''',
'native39b: signed/unsigned saturating arithmetic and mixed-sign accumulate, scalar/vector, ordered sticky QC; independent ARM/QEMU oracle': 'Usqadd',
'native40b: pair min/max and arithmetic, native/IR/interpreter differential': 'SignedMinMaxPair2S Umaxp IntegerMisc',
'native41: variable shifts and rounding, all signed low-byte counts including out-of-range; independent ARM/QEMU oracle': 'Urshl Ushl',
'native42: typed long arithmetic, shift/widen and truncate/round narrow; independent ARM/QEMU oracle': 'Sshll4S Sshll8H UnsignedWide Ushll4S Xtn',
'native43b: all legal scalar/vector lower/upper saturating narrowing and rounding with ordered QC, independent ARM/QEMU oracle': 'SaturatingNarrow Sqrshrn4H Vp9Narrow',
'native44: saturating immediate shifts including signed-to-unsigned and scalar inactive lanes, independent ARM/QEMU oracle': 'SaturatingLeftImmediate',
'native45: pairwise long accumulation and scalar long reduction; independent ARM/QEMU oracle': 'Uaddlp Uaddlv',
'native38–45: arithmetic, halves, differences, long pairs, saturation, shifts and narrowing dispatched by this legacy method all have typed native counterparts; oracle/IR/native checks': 'GeekbenchInteger SimdIntegerExtra Vp9ThreeSame',
'native31–37b: generic precise FP semantic lowering already covers this legacy spelling; original independent QEMU matrices retained, status/recovery ordered': 'FabdS Fabs4S Fcmeq4S Fcmeq4SZero Fcmge4S Fcmgt4S Fminp2S Fmla4SByElement FmlaFmls4S Fneg2S4S ScalarFabsFneg Scvtf2S4S ScvtfScalarVector Ucvtf4S UcvtfScalarVector VectorFmin'
}
lookup={'Translate'+n:scope for scope,names in groups.items() for n in names.split()}
for e in d['entries']:
 if e['legacy_entry'] in lookup:
  e['new_backend']='implemented';e['scope']=lookup[e['legacy_entry']]
 if e['legacy_entry']=='TranslateVp9Wide':e['new_backend']='partial';e['scope']='Non-indexed wide arithmetic/accumulation covered by native42; indexed variants remain open.'
 if e['legacy_entry']=='TranslateSimdTail':e['new_backend']='partial';e['scope']='REV16 and SSRA/USRA/SLI/SRI implemented in native38; SDOT/UDOT and indexed dot remain open.'
 if e['legacy_entry']=='TranslateMathInteger':e['new_backend']='partial';e['scope']='FP state, NZCV, barriers and scalar/vector arithmetic overlap implemented semantics; CRC and remaining special integer/system paths require explicit completion audit.'
d['vector_audit_checkpoint']='native45 targeted validation, native41 foundation; full suite/product remains native37b. Categories overlap and are not ISA/dynamic percentages.'
d['counts']=dict(collections.Counter(x['new_backend'] for x in d['entries']))
p.write_text(json.dumps(d,indent=2)+'\n');(b/'COVERAGE.native45.json').write_bytes(p.read_bytes());print(d['counts']);print('Remaining:',[x['legacy_entry'] for x in d['entries'] if x['new_backend']!='implemented'])
