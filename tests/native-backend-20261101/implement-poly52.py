from pathlib import Path
import json
b=Path(__file__).parent/'source';p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 34','kSemanticVersion = 35').replace('  kRasr,','  kPmul,\n  kPmull,\n  kPmull2,\n  kRasr,')
mark='constexpr bool VectorBinary(VectorOperation op) {\n  return ';assert mark in s;s=s.replace(mark,mark+'op == VectorOperation::kPmul || op == VectorOperation::kPmull || op == VectorOperation::kPmull2 || ',1);p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('#include "vector_dot_decode.inc"','#include "vector_dot_decode.inc"\n#include "vector_poly_decode.inc"');mark='''  if (auto d = find(kVectorDotBinaryPatterns, 0xffe0fc00u)) return d;''';assert mark in s;s=s.replace(mark,mark+'\n  if(auto d=find(kVectorPolyPatterns,0xffe0fc00u))return d;',1)
mark='''        if (VectorHighNarrow(op) && n.shift != n.immediate)''';assert mark in s;s=s.replace(mark,'''        if((op==V::kPmul && n.immediate!=8) ||
           ((op==V::kPmull || op==V::kPmull2) && ((n.immediate!=8 && n.immediate!=64) || n.width!=128)))
          return "invalid polynomial multiply shape";
'''+mark,1)
mark='''          if (VectorPairLong(op) || VectorLongSum(op)) {''';assert mark in s
s=s.replace(mark,'''          if(op==V::kPmul || op==V::kPmull || op==V::kPmull2) {
            const unsigned bits=n.immediate;const bool wide=op!=V::kPmul,high=op==V::kPmull2;
            const unsigned lanes=wide?64/bits:n.width/bits,outbits=wide?bits*2:bits;
            auto read=[&](unsigned arg,unsigned lane) {
              const auto source=values[n.inputs[arg]];const unsigned bit=lane*bits+(high?64:0);
              return ((bit<64?source.low:source.high)>>(bit%64)) & (bits==64?UINT64_MAX:(uint64_t{1}<<bits)-1);
            };
            for(unsigned lane=0;lane<lanes;++lane) {
              const uint64_t a=read(0,lane),b=read(1,lane);__uint128_t product=0;
              for(unsigned bit=0;bit<bits;++bit)if((b>>bit)&1)product^=__uint128_t(a)<<bit;
              if(outbits==128){vector_result={uint64_t(product),uint64_t(product>>64)};}
              else {
                const unsigned pos=lane*outbits;const uint64_t mask=(uint64_t{1}<<outbits)-1;
                (pos<64?vector_result.low:vector_result.high)|=(uint64_t(product)&mask)<<(pos%64);
              }
            }
            break;
          }
'''+mark,1)
mark='''              case V::kNone:''';assert mark in s;s=s.replace(mark,'''              case V::kPmul:
              case V::kPmull:
              case V::kPmull2:
'''+mark,1);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();mark='''    if (VectorPairLong(op) || VectorLongSum(op)) {''';assert mark in s
s=s.replace(mark,'''    if(op==O::kPmul || op==O::kPmull || op==O::kPmull2) {
      const bool wide=op!=O::kPmul,high=op==O::kPmull2;
      if(n.immediate==64) {
        // Carryless 64x64 ->128, with a fixed 64-iteration native loop.
        // Operand bits select no branches or memory addresses. Only the four
        // reserved vector scratch registers and t0 are used.
        if(high)as_.VbsrlV(A::vr0,lhs,8);else as_.VorV(A::vr0,lhs,lhs);
        as_.Vinsgr2vrD(A::vr0,A::zero,1);
        as_.VreplveiD(A::vr1,rhs,high?1:0);
        as_.VxorV(dst,dst,dst);as_.LiOptimized(A::t0,64);
        auto* loop=as_.MakeLabel();as_.Bind(loop);
        as_.VslliD(A::vr2,A::vr1,63);as_.VsraiD(A::vr2,A::vr2,63);
        as_.VandV(A::vr2,A::vr0,A::vr2);as_.VxorV(dst,dst,A::vr2);
        as_.VsrliD(A::vr2,A::vr0,63);as_.VbsllV(A::vr2,A::vr2,8);
        as_.VslliD(A::vr0,A::vr0,1);as_.VorV(A::vr0,A::vr0,A::vr2);as_.VsrliD(A::vr1,A::vr1,1);
        as_.AddiD(A::t0,A::t0,-1);as_.Bnez(A::t0,*loop);
      } else {
        if(high){as_.VbsrlV(A::vr0,lhs,8);as_.VbsrlV(A::vr1,rhs,8);}
        else{as_.VorV(A::vr0,lhs,lhs);as_.VorV(A::vr1,rhs,rhs);}
        if(wide){as_.VsllwilHuBu(A::vr0,A::vr0,0);as_.VsllwilHuBu(A::vr1,A::vr1,0);}
        as_.VxorV(dst,dst,dst);
        for(unsigned bit=0;bit<8;++bit) {
          as_.VandiB(A::vr2,A::vr1,1);
          (as_.*mul[wide?1:0])(A::vr2,A::vr0,A::vr2);as_.VxorV(dst,dst,A::vr2);
          if(bit!=7){(as_.*shl[wide?1:0])(A::vr0,A::vr0,1);(as_.*lsr[wide?1:0])(A::vr1,A::vr1,1);}
        }
        if(n.width==64)as_.Vinsgr2vrD(dst,A::zero,1);
      }
      if(output && output->kind==LocationKind::kSpill)WriteVector(*output,dst);
      return;
    }
'''+mark,1)
mark='''      case O::kNone:''';assert mark in s;s=s.replace(mark,'''      case O::kPmul:
      case O::kPmull:
      case O::kPmull2:
'''+mark,1);p.write_text(s)
p=b.parent/'files.json';files=json.loads(p.read_text());files+=['optimizing_translator/vector_poly_decode.inc','runtime/arm64/unified_poly52.inc','runtime/arm64/unified_poly52_oracle.inc'];p.write_text(json.dumps(files,indent=2)+'\n')
