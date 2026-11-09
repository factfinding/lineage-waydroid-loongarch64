from pathlib import Path
import json
b=Path(__file__).parent/'source';p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 23','kSemanticVersion = 24')
a=s.index('enum class VectorOperation');z=s.index('constexpr bool VectorReduction',a);ops=json.loads((b.parent/'vector41-operations.json').read_text())
s=s[:a]+'enum class VectorOperation : uint8_t {\n  kNone,\n'+''.join('  k'+n+',\n' for n in sorted(ops))+'  kCount\n};\n'+s[z:]
a=s.index('constexpr bool VectorBinary');z=s.index('\n}',a)+2
s=s[:a]+'constexpr bool VectorBinary(VectorOperation op) {\n  return '+' ||\n         '.join('op == VectorOperation::k'+o for o in sorted(ops) if ops[o][0])+';\n}'+s[z:];p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text();a=s.index('        case Op::kVectorAlu: {');z=s.index('        case Op::kVectorExtract:',a);c=s[a:z]
c=c.replace('''            switch (op) {
              case V::kShadd:''','''            switch (op) {
              case V::kSshl:
              case V::kUshl:
              case V::kSrshl:
              case V::kUrshl: {
                const int count = int(b & 255) - ((b & 128) ? 256 : 0);
                const bool arithmetic = op == V::kSshl || op == V::kSrshl;
                const bool rounding = op == V::kSrshl || op == V::kUrshl;
                if(count >= 0) v = unsigned(count) >= bits ? 0 : a << count;
                else {
                  const unsigned right = -count;
                  if(rounding) {
                    if(right > bits) v = 0;
                    else v = ((arithmetic ? signed_value(a) : __int128(a)) + (__int128{1} << (right-1))) >> right;
                  } else if(arithmetic) v = signed_value(a) >> std::min(right,bits-1);
                  else v = right >= bits ? 0 : a >> right;
                }
                break;
              }
              case V::kShadd:''',1);s=s[:a]+c+s[z:];p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();a=s.index('  void VectorAlu');z=s.index('  struct FpBody',a);c=s[a:z]
c=c.replace('''    switch (op) {
      case O::kShadd:''','''    switch (op) {
      case O::kSshl:
      case O::kUshl:
      case O::kSrshl:
      case O::kUrshl: {
        constexpr Binary vl[]{&A::VsllB,&A::VsllH,&A::VsllW,&A::VsllD};
        constexpr Binary vr[]{&A::VsrlB,&A::VsrlH,&A::VsrlW,&A::VsrlD};
        constexpr Binary va[]{&A::VsraB,&A::VsraH,&A::VsraW,&A::VsraD};
        const bool arithmetic = op == O::kSshl || op == O::kSrshl;
        const bool rounding = op == O::kSrshl || op == O::kUrshl;
        // ARM uses a signed low byte, whereas LSX masks the count modulo width.
        (as_.*shl[size])(A::vr2,rhs,n.immediate-8);
        (as_.*asr[size])(A::vr2,A::vr2,n.immediate-8);
        (as_.*vl[size])(dst,lhs,A::vr2);
        constant(A::vr1,n.immediate);
        (as_.*ltu[size])(A::vr1,A::vr2,A::vr1);
        as_.VandV(dst,dst,A::vr1);
        as_.VxorV(A::vr1,A::vr1,A::vr1);
        (as_.*sub[size])(A::vr2,A::vr1,A::vr2);
        if(rounding) {
          constant(A::vr1,1);
          (as_.*sub[size])(A::vr2,A::vr2,A::vr1);
          constant(A::vr1,n.immediate-1);
          (as_.*umin[size])(A::vr1,A::vr2,A::vr1);
          (as_.*(arithmetic ? va[size] : vr[size]))(A::vr1,lhs,A::vr1);
          // ceil(truncated shifted input / 2) retains the rounding bit even at
          // a count equal to width, without overflowing a 64-bit element.
          (as_.*(arithmetic ? rasr[size] : rlsr[size]))(A::vr1,A::vr1,1);
        } else {
          if(arithmetic) {
            constant(A::vr1,n.immediate-1);
            (as_.*umin[size])(A::vr1,A::vr2,A::vr1);
            (as_.*va[size])(A::vr1,lhs,A::vr1);
          } else (as_.*vr[size])(A::vr1,lhs,A::vr2);
          // lhs is consumed; vr0 is now available even for a spilled source.
          constant(A::vr0,1);
          (as_.*sub[size])(A::vr2,A::vr2,A::vr0);
        }
        constant(A::vr0,arithmetic ? 128 : n.immediate-(rounding ? 0 : 1));
        (as_.*ltu[size])(A::vr0,A::vr2,A::vr0);
        as_.VandV(A::vr1,A::vr1,A::vr0);
        as_.VorV(dst,dst,A::vr1);
        break;
      }
      case O::kShadd:''',1);s=s[:a]+c+s[z:];p.write_text(s)
