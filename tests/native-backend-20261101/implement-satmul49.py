from pathlib import Path
import json
b=Path(__file__).parent/'source';p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 31','kSemanticVersion = 32').replace('  kSqneg,','  kSqdmulh,\n  kSqneg,').replace('  kSqrshl,','  kSqrdmulh,\n  kSqrshl,')
for name in ['VectorSaturates','VectorBinary']:
 mark='constexpr bool '+name+'(VectorOperation op) {\n  return ';assert mark in s;s=s.replace(mark,mark+'op == VectorOperation::kSqdmulh || op == VectorOperation::kSqrdmulh || ',1)
p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('#include "vector_indexed_decode.inc"','#include "vector_indexed_decode.inc"\n#include "vector_satmul_decode.inc"');mark='  if (auto d = find(kVectorIndexed16Patterns, 0xfff0fc00u)) {';assert mark in s
s=s.replace(mark,'''  if(auto d=find(kVectorSatMulBinaryPatterns,0xffe0fc00u))return d;
  if(auto d=find(kVectorSatMulIndexed16Patterns,0xfff0fc00u)) {
    d->rm=(code>>16)&15;d->indexed=true;d->imms=d->shift;d->shift=0;return d;
  }
  if(auto d=find(kVectorSatMulIndexed32Patterns,0xffe0fc00u)) {
    d->indexed=true;d->imms=d->shift;d->shift=0;return d;
  }
'''+mark,1)
mark='''        if (VectorHighNarrow(op) && n.shift != n.immediate)''';assert mark in s
s=s.replace(mark,'''        if((op==V::kSqdmulh || op==V::kSqrdmulh) && n.immediate!=16 && n.immediate!=32)
          return "invalid saturating multiply element";
'''+mark,1)
mark='''              case V::kShadd:
''';assert mark in s
s=s.replace(mark,'''              case V::kSqdmulh:
              case V::kSqrdmulh: {
                const __int128 product=2*signed_value(a)*signed_value(b);
                const __int128 bias=op==V::kSqrdmulh?(__int128{1}<<(bits-1)):0;
                v=clamp((product+bias)>>bits,false);break;
              }
'''+mark,1);p.write_text(s)
p=b/'assembler/include/berberis/assembler/loongarch64.h';s=p.read_text();mark='  void VmulH(SimdRegister vd, SimdRegister vj, SimdRegister vk) {';assert mark in s
s=s.replace(mark,'''  void VmuhH(SimdRegister vd, SimdRegister vj, SimdRegister vk) {
    Emit32(0x7086'8000 | EncodeVk(vk) | EncodeVj(vj) | EncodeVd(vd));
  }
  void VmuhW(SimdRegister vd, SimdRegister vj, SimdRegister vk) {
    Emit32(0x7087'0000 | EncodeVk(vk) | EncodeVj(vj) | EncodeVd(vd));
  }
'''+mark,1);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();mark='''      case O::kSqneg: {''';assert mark in s
s=s.replace(mark,'''      case O::kSqdmulh:
      case O::kSqrdmulh: {
        // Full product high/low halves avoid widening every lane. Rounded
        // unsigned low-half shift retains the carry into the doubled high half.
        (as_.*mul[size])(A::vr2,lhs,rhs);
        (as_.*(size==1?&A::VmuhH:&A::VmuhW))(dst,lhs,rhs);
        (as_.*shl[size])(dst,dst,1);
        (as_.*(op==O::kSqrdmulh?rlsr[size]:lsr[size]))(A::vr2,A::vr2,n.immediate-1);
        (as_.*add[size])(dst,dst,A::vr2);
        // Only min * min saturates; it wraps to min and needs one decrement.
        constant(A::vr2,uint64_t{1}<<(n.immediate-1));
        (as_.*eq[size])(A::vr0,lhs,A::vr2);
        (as_.*eq[size])(A::vr1,rhs,A::vr2);
        as_.VandV(A::vr2,A::vr0,A::vr1);
        (as_.*add[size])(dst,dst,A::vr2);
        break;
      }
'''+mark,1);p.write_text(s)
p=b.parent/'files.json';files=json.loads(p.read_text());files+=['optimizing_translator/vector_satmul_decode.inc','runtime/arm64/unified_satmul49.inc','runtime/arm64/unified_satmul49_oracle.inc'];p.write_text(json.dumps(files,indent=2)+'\n')
