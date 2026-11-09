from pathlib import Path
import json
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 22','kSemanticVersion = 23')
a=s.index('enum class VectorOperation');z=s.index('constexpr bool VectorSaturates',a)
ops=json.loads((b.parent/'vector40-operations.json').read_text())
s=s[:a]+'enum class VectorOperation : uint8_t {\n  kNone,\n'+''.join('  k'+n+',\n' for n in sorted(ops))+'  kCount\n};\nconstexpr bool VectorReduction(VectorOperation op) {\n  return '+ ' ||\n         '.join('op == VectorOperation::k'+o for o in ['Addv','Smaxv','Sminv','Umaxv','Uminv'])+';\n}\n'+s[z:]
for name,idx in [('VectorBinary',0),('VectorAccumulate',1)]:
 a=s.index('constexpr bool '+name);z=s.index('\n}',a)+2
 s=s[:a]+'constexpr bool '+name+'(VectorOperation op) {\n  return '+' ||\n         '.join('op == VectorOperation::k'+o for o in sorted(ops) if ops[o][idx])+';\n}'+s[z:]
p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text()
s=s.replace('''        const bool left = op == V::kShl''','''        const bool extra = op == V::kShadd || op == V::kUhadd || op == V::kSrhadd ||
                           op == V::kUrhadd || op == V::kShsub || op == V::kUhsub ||
                           op == V::kSabd || op == V::kUabd || op == V::kSaba || op == V::kUaba ||
                           op == V::kSmaxp || op == V::kSminp || op == V::kUmaxp || op == V::kUminp;
        if ((extra && n.immediate == 64) ||
            ((VectorReduction(op) || op == V::kAddp) && n.width <= n.immediate) ||
            (VectorReduction(op) && n.immediate == 64 && op != V::kAddv) ||
            (VectorReduction(op) && n.immediate == 32 && n.width == 64))
          return "invalid vector pair/reduction width";
        const bool left = op == V::kShl''',1)
s=s.replace('''          for (unsigned i = 0; i < lanes; ++i) {
            const uint64_t a = lane(0, i), b = lane(1, i), c = lane(2, i);''','''          for (unsigned i = 0; i < (VectorReduction(op) ? 1 : lanes); ++i) {
            const uint64_t a = lane(0, i), b = lane(1, i), c = lane(2, i);''',1)
s=s.replace('''            switch (op) {
              case V::kSqadd:''','''            switch (op) {
              case V::kShadd: v = (signed_value(a) + signed_value(b)) >> 1; break;
              case V::kUhadd: v = (__int128(a) + b) >> 1; break;
              case V::kSrhadd: v = (signed_value(a) + signed_value(b) + 1) >> 1; break;
              case V::kUrhadd: v = (__int128(a) + b + 1) >> 1; break;
              case V::kShsub: v = (signed_value(a) - signed_value(b)) >> 1; break;
              case V::kUhsub: v = (__int128(a) - b) >> 1; break;
              case V::kSabd:
              case V::kSaba: {
                const auto difference = signed_value(a) - signed_value(b);
                v = (difference < 0 ? -difference : difference) + (op == V::kSaba ? c : 0); break;
              }
              case V::kUabd:
              case V::kUaba: v = (a > b ? a - b : b - a) + (op == V::kUaba ? c : 0); break;
              case V::kAddp:
              case V::kSmaxp:
              case V::kSminp:
              case V::kUmaxp:
              case V::kUminp: {
                const unsigned arg = i / (lanes / 2), index = (i % (lanes / 2)) * 2;
                const uint64_t x = lane(arg,index), y = lane(arg,index+1);
                if(op == V::kAddp) v = x + y;
                if(op == V::kSmaxp) v = (x ^ sign) > (y ^ sign) ? x : y;
                if(op == V::kSminp) v = (x ^ sign) < (y ^ sign) ? x : y;
                if(op == V::kUmaxp) v = std::max(x,y);
                if(op == V::kUminp) v = std::min(x,y);
                break;
              }
              case V::kAddv:
              case V::kSmaxv:
              case V::kSminv:
              case V::kUmaxv:
              case V::kUminv:
                v = a;
                for(unsigned j=1;j<lanes;++j) {
                  const uint64_t x = lane(0,j);
                  if(op == V::kAddv) v += x;
                  if(op == V::kSmaxv) v = (v ^ sign) > (x ^ sign) ? v : x;
                  if(op == V::kSminv) v = (v ^ sign) < (x ^ sign) ? v : x;
                  if(op == V::kUmaxv) v = std::max(v,x);
                  if(op == V::kUminv) v = std::min(v,x);
                }
                break;
              case V::kSqadd:''',1);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();a=s.index('  void VectorAlu(');z=s.index('  struct FpBody',a);c=s[a:z]
c=c.replace('''    switch (op) {
      case O::kSqadd:''','''    switch (op) {
      case O::kShadd:
      case O::kUhadd:
      case O::kSrhadd:
      case O::kUrhadd: {
        constexpr Binary sa[]{&A::VavgB,&A::VavgH,&A::VavgW};
        constexpr Binary ua[]{&A::VavgBu,&A::VavgHu,&A::VavgWu};
        constexpr Binary sr[]{&A::VavgrB,&A::VavgrH,&A::VavgrW};
        constexpr Binary ur[]{&A::VavgrBu,&A::VavgrHu,&A::VavgrWu};
        (as_.*(op == O::kShadd ? sa[size] : op == O::kUhadd ? ua[size] :
               op == O::kSrhadd ? sr[size] : ur[size]))(dst,lhs,rhs);
        break;
      }
      case O::kShsub:
      case O::kUhsub:
        (as_.*(op == O::kShsub ? asr[size] : lsr[size]))(A::vr2,lhs,1);
        (as_.*(op == O::kShsub ? asr[size] : lsr[size]))(A::vr3,rhs,1);
        (as_.*sub[size])(dst,A::vr2,A::vr3);
        as_.VnorV(A::vr2,lhs,lhs);
        as_.VandV(A::vr2,A::vr2,rhs);
        (as_.*shl[size])(A::vr2,A::vr2,n.immediate-1);
        (as_.*lsr[size])(A::vr2,A::vr2,n.immediate-1);
        (as_.*sub[size])(dst,dst,A::vr2);
        break;
      case O::kSabd:
      case O::kUabd:
      case O::kSaba:
      case O::kUaba: {
        constexpr Binary sa[]{&A::VabsdB,&A::VabsdH,&A::VabsdW};
        constexpr Binary ua[]{&A::VabsdBu,&A::VabsdHu,&A::VabsdWu};
        (as_.*(op == O::kSabd || op == O::kSaba ? sa[size] : ua[size]))(dst,lhs,rhs);
        if(VectorAccumulate(op)) (as_.*add[size])(dst,old,dst);
        break;
      }
      case O::kAddp:
      case O::kSmaxp:
      case O::kSminp:
      case O::kUmaxp:
      case O::kUminp: {
        constexpr Binary even[]{&A::VpickevB,&A::VpickevH,&A::VpickevW,&A::VpickevD};
        constexpr Binary odd[]{&A::VpickodB,&A::VpickodH,&A::VpickodW,&A::VpickodD};
        (as_.*even[size])(A::vr2,rhs,lhs);
        (as_.*odd[size])(A::vr3,rhs,lhs);
        (as_.*(op == O::kAddp ? add[size] : op == O::kSmaxp ? smax[size] :
               op == O::kSminp ? smin[size] : op == O::kUmaxp ? umax[size] : umin[size]))(dst,A::vr2,A::vr3);
        if(n.width == 64) as_.VpickevW(dst,dst,dst);
        break;
      }
      case O::kAddv:
      case O::kSmaxv:
      case O::kSminv:
      case O::kUmaxv:
      case O::kUminv: {
        as_.VorV(dst,lhs,lhs);
        const auto reduce = op == O::kAddv ? add[size] : op == O::kSmaxv ? smax[size] :
                            op == O::kSminv ? smin[size] : op == O::kUmaxv ? umax[size] : umin[size];
        for(unsigned bytes=n.width/16;bytes>=n.immediate/8;bytes/=2) {
          as_.VbsrlV(A::vr2,dst,bytes);
          (as_.*reduce)(dst,dst,A::vr2);
        }
        break;
      }
      case O::kSqadd:''',1)
c=c.replace('''    if (n.width < 64) {
      as_.Movfr2grD(A::t0, dst);
      as_.BstrpickD(A::t0, A::t0, n.width - 1, 0);''','''    const unsigned output_width = VectorReduction(op) ? n.immediate : n.width;
    if (output_width < 64) {
      as_.Movfr2grD(A::t0, dst);
      as_.BstrpickD(A::t0, A::t0, output_width - 1, 0);''',1).replace('} else if (n.width == 64)\n      as_.Vinsgr2vrD', '} else if (output_width == 64)\n      as_.Vinsgr2vrD',1)
s=s[:a]+c+s[z:];p.write_text(s)
