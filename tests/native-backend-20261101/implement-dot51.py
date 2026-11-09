from pathlib import Path
import json
b=Path(__file__).parent/'source';p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 33','kSemanticVersion = 34').replace('  kShadd,','  kSdot,\n  kShadd,').replace('  kUhadd,','  kUdot,\n  kUhadd,')
for name in ['VectorBinary','VectorAccumulate']:
 mark='constexpr bool '+name+'(VectorOperation op) {\n  return ';assert mark in s;s=s.replace(mark,mark+'op == VectorOperation::kSdot || op == VectorOperation::kUdot || ',1)
p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('#include "vector_satmul_decode.inc"','#include "vector_satmul_decode.inc"\n#include "vector_dot_decode.inc"');mark='''  if (auto d = find(kVectorSatMulBinaryPatterns, 0xffe0fc00u)) return d;''';assert mark in s
s=s.replace(mark,mark+'''
  if(auto d=find(kVectorDotBinaryPatterns,0xffe0fc00u))return d;
  if(auto d=find(kVectorDotIndexedPatterns,0xffe0fc00u)) {
    d->indexed=true;d->imms=d->shift;d->shift=0;return d;
  }''',1)
mark='''        if (VectorHighNarrow(op) && n.shift != n.immediate)''';assert mark in s;s=s.replace(mark,'''        if((op==V::kSdot || op==V::kUdot) && n.immediate!=32)return "invalid dot element";
'''+mark,1)
mark='''              case V::kTable:''';assert mark in s;s=s.replace(mark,'''              case V::kSdot:
              case V::kUdot: {
                int64_t sum=c;
                for(unsigned j=0;j<4;++j) {
                  int x=(a>>(j*8))&255,y=(b>>(j*8))&255;
                  if(op==V::kSdot){x-=x&128?256:0;y-=y&128?256:0;}
                  sum+=x*y;
                }
                v=sum;break;
              }
'''+mark,1);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();mark='''      case O::kTable:''';assert mark in s
s=s.replace(mark,'''      case O::kSdot:
      case O::kUdot: {
        as_.VorV(dst,old,old);
        V first=lhs,second=rhs;
        // Keep one home/spilled source in the now-free accumulator scratch.
        // Only if both sources spill must one be reloaded for each byte.
        if(lhs==A::vr0){as_.VorV(A::vr2,lhs,lhs);first=A::vr2;}
        else if(rhs==A::vr1){as_.VorV(A::vr2,rhs,rhs);second=A::vr2;}
        for(unsigned byte=0;byte<4;++byte) {
          V source=second==A::vr1?VectorInput(n.inputs[1],A::vr1):second;
          as_.VslliW(A::vr0,first,24-8*byte);as_.VslliW(A::vr1,source,24-8*byte);
          if(op==O::kUdot){as_.VsrliW(A::vr0,A::vr0,24);as_.VsrliW(A::vr1,A::vr1,24);}
          else{as_.VsraiW(A::vr0,A::vr0,24);as_.VsraiW(A::vr1,A::vr1,24);}
          // Word accumulation: signed byte products can overflow a halfword sum.
          as_.VmaddW(dst,A::vr0,A::vr1);
        }
        break;
      }
'''+mark,1);p.write_text(s)
p=b.parent/'files.json';files=json.loads(p.read_text());files+=['optimizing_translator/vector_dot_decode.inc','runtime/arm64/unified_dot51.inc','runtime/arm64/unified_dot51_oracle.inc'];p.write_text(json.dumps(files,indent=2)+'\n')
