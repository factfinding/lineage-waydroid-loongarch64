from pathlib import Path
import json
b=Path(__file__).parent/'source';ops=json.loads((b.parent/'vector44-operations.json').read_text());old=json.loads((b.parent/'vector43-operations.json').read_text());new=sorted(set(ops)-set(old))
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 26','kSemanticVersion = 27');a=s.index('enum class VectorOperation');z=s.index('constexpr bool VectorSaturatingNarrow(',a)
s=s[:a]+'enum class VectorOperation : uint8_t {\n  kNone,\n'+''.join('  k'+n+',\n' for n in sorted(ops))+'  kCount\n};\nconstexpr bool VectorSaturatingShiftImmediate(VectorOperation op) {\n  return '+' ||\n         '.join('op == VectorOperation::k'+o for o in new)+';\n}\n'+s[z:]
a=s.index('constexpr bool VectorSaturates(');z=s.index('\n}',a)+2;c=s[a:z].replace('  return ','  return VectorSaturatingShiftImmediate(op) || ',1);s=s[:a]+c+s[z:];p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('const bool left = op == V::kShl || op == V::kSli;','const bool left = op == V::kShl || op == V::kSli || VectorSaturatingShiftImmediate(op);',1)
a=s.index('        case Op::kVectorAlu: {');z=s.index('        case Op::kVectorExtract:',a);c=s[a:z];c=c.replace('''            switch (op) {
              case V::kSshl:''','''            switch (op) {
              case V::kSqshlImmediate:
              case V::kUqshlImmediate:
              case V::kSqshluImmediate:
                v = clamp((op == V::kUqshlImmediate ? __int128(a) : signed_value(a)) * (__int128{1}<<n.shift),op != V::kSqshlImmediate);
                break;
              case V::kSshl:''',1);s=s[:a]+c+s[z:];p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();a=s.index('  void VectorAlu');z=s.index('  struct FpBody',a);c=s[a:z]
c=c.replace('''    switch (op) {
      case O::kSshl:''','''    switch (op) {
      case O::kSqshlImmediate:
      case O::kUqshlImmediate:
      case O::kSqshluImmediate: {
        (as_.*shl[size])(dst,lhs,n.shift);
        (as_.*(op == O::kSqshlImmediate ? asr[size] : lsr[size]))(A::vr2,dst,n.shift);
        (as_.*eq[size])(A::vr2,A::vr2,lhs);
        as_.VnorV(A::vr2,A::vr2,A::vr2);
        if(op == O::kUqshlImmediate)constant(A::vr0,UINT64_MAX);
        else {
          (as_.*asr[size])(A::vr1,lhs,n.immediate-1);
          if(op == O::kSqshluImmediate) {
            as_.VorV(A::vr2,A::vr2,A::vr1);
            as_.VnorV(A::vr0,A::vr1,A::vr1);
          } else {
            constant(A::vr0,(uint64_t{1}<<(n.immediate-1))-1);
            as_.VxorV(A::vr0,A::vr0,A::vr1);
          }
        }
        as_.VbitselV(dst,dst,A::vr0,A::vr2);
        break;
      }
      case O::kSshl:''',1);s=s[:a]+c+s[z:];p.write_text(s)
