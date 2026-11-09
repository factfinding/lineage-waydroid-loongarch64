from pathlib import Path
import json
b=Path(__file__).parent/'source';ops=json.loads((b.parent/'vector45-operations.json').read_text());old=json.loads((b.parent/'vector44-operations.json').read_text());new=sorted(set(ops)-set(old));hn=[o for o in new if 'hn' in o]
def pred(name,values):return 'constexpr bool '+name+'(VectorOperation op) {\n  return '+' ||\n         '.join('op == VectorOperation::k'+o for o in values)+';\n}\n'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 27','kSemanticVersion = 28');a=s.index('enum class VectorOperation');z=s.index('constexpr bool VectorSaturatingShiftImmediate(',a)
s=s[:a]+'enum class VectorOperation : uint8_t {\n  kNone,\n'+''.join('  k'+n+',\n' for n in sorted(ops))+'  kCount\n};\n'+pred('VectorHighNarrow',hn)+pred('VectorPairLong',['Saddlp','Uaddlp','Sadalp','Uadalp'])+pred('VectorLongSum',['Saddlv','Uaddlv'])+s[z:]
for name,vals in [('VectorNarrow',hn),('VectorHighHalf',[o for o in hn if o.endswith('2')]),('VectorNarrowRounding',[o for o in hn if o.startswith('R')])]:
 a=s.index('constexpr bool '+name+'(');z=s.index('\n}',a)+2;c=s[a:z].replace('  return ','  return '+' ||\n         '.join('op == VectorOperation::k'+o for o in vals)+' ||\n         ',1);s=s[:a]+c+s[z:]
for name,idx in [('VectorBinary',0),('VectorAccumulate',1)]:
 a=s.index('constexpr bool '+name+'(');z=s.index('\n}',a)+2;s=s[:a]+pred(name,[o for o in sorted(ops) if ops[o][idx]]).rstrip()+s[z:]
p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text();s=s.replace('''        if (VectorWiden(op) || VectorNarrow(op)) {''','''        if((VectorPairLong(op) || VectorLongSum(op)) &&
           (n.immediate==64 || (VectorLongSum(op) && n.width==64 && n.immediate==32)))
          return "invalid long pair/reduction width";
        if(VectorHighNarrow(op) && n.shift!=n.immediate)return "invalid high-narrow shift";
        if (VectorWiden(op) || VectorNarrow(op)) {''',1)
a=s.index('        case Op::kVectorAlu: {');z=s.index('        case Op::kVectorExtract:',a);c=s[a:z];mark='''          if (VectorWiden(op) || VectorNarrow(op)) {''';assert mark in c
c=c.replace(mark,'''          if(VectorPairLong(op) || VectorLongSum(op)) {
            const unsigned bits=n.immediate,outbits=bits*2,lanes=n.width/bits;
            const bool uns=op==V::kUaddlp || op==V::kUadalp || op==V::kUaddlv;
            const uint64_t inmask=(uint64_t{1}<<bits)-1;
            const uint64_t outmask=outbits==64?UINT64_MAX:(uint64_t{1}<<outbits)-1;
            auto lane=[&](unsigned i)->__int128 {
              const auto v=values[n.inputs[0]];const unsigned bit=i*bits;
              uint64_t x=((bit<64?v.low:v.high)>>(bit%64))&inmask;
              return !uns && (x&(uint64_t{1}<<(bits-1)))?__int128(x)-(__int128{1}<<bits):__int128(x);
            };
            if(VectorLongSum(op)) {
              __int128 total=0;for(unsigned i=0;i<lanes;++i)total+=lane(i);
              vector_result.low=uint64_t(total)&outmask;
            } else for(unsigned i=0;i<lanes/2;++i) {
              const unsigned bit=i*outbits;__int128 total=lane(i*2)+lane(i*2+1);
              if(VectorAccumulate(op)) {
                const auto v=values[n.inputs[2]];total+=((bit<64?v.low:v.high)>>(bit%64))&outmask;
              }
              (bit<64?vector_result.low:vector_result.high)|=(uint64_t(total)&outmask)<<(bit%64);
            }
            break;
          }
'''+mark,1)
c=c.replace('''                const auto src = read(0, i, bits * 2);''','''                uint64_t src = read(0,i,bits*2);
                if(VectorHighNarrow(op)) {
                  const auto rhs=read(1,i,bits*2);
                  const bool sub=op==V::kSubhn || op==V::kSubhn2 || op==V::kRsubhn || op==V::kRsubhn2;
                  src=sub?src-rhs:src+rhs;
                  if(bits<32)src&=(uint64_t{1}<<(bits*2))-1;
                }''',1)
c=c.replace('''              case V::kNone:''',''.join('              case V::k'+o+':\n' for o in new)+'''              case V::kNone:''',1);s=s[:a]+c+s[z:];p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();a=s.index('  void VectorAlu');z=s.index('  struct FpBody',a);c=s[a:z];mark='''    if (VectorWiden(op) || VectorNarrow(op)) {''';assert mark in c
c=c.replace(mark,'''    if(VectorPairLong(op) || VectorLongSum(op)) {
      constexpr Binary signed_pair[]{&A::VhaddwHB,&A::VhaddwWH,&A::VhaddwDW};
      constexpr Binary unsigned_pair[]{&A::VhaddwHuBu,&A::VhaddwWuHu,&A::VhaddwDuWu};
      const bool uns=op==O::kUaddlp || op==O::kUadalp || op==O::kUaddlv;
      (as_.*(uns?unsigned_pair[size]:signed_pair[size]))(dst,lhs,lhs);
      if(VectorAccumulate(op))(as_.*add[size+1])(dst,old,dst);
      if(VectorLongSum(op)) {
        for(unsigned bytes=n.width/16;bytes>=n.immediate/4;bytes/=2){
          as_.VbsrlV(A::vr2,dst,bytes);(as_.*add[size+1])(dst,dst,A::vr2);
        }
        as_.Movfr2grD(A::t0,dst);
        if(n.immediate<32)as_.BstrpickD(A::t0,A::t0,n.immediate*2-1,0);
        as_.VxorV(dst,dst,dst);as_.Vinsgr2vrD(dst,A::t0,0);
      } else if(n.width==64)as_.Vinsgr2vrD(dst,A::zero,1);
      if(output && output->kind==LocationKind::kSpill)WriteVector(*output,dst);
      return;
    }
'''+mark,1)
mark='''        const bool sat = VectorSaturatingNarrow(op), uns = VectorNarrowUnsignedInput(op);
        if (n.shift) {''';assert mark in c
c=c.replace(mark,'''        const bool sat = VectorSaturatingNarrow(op), uns = VectorNarrowUnsignedInput(op);
        V source=lhs;
        if(VectorHighNarrow(op)) {
          const bool subop=op==O::kSubhn || op==O::kSubhn2 || op==O::kRsubhn || op==O::kRsubhn2;
          (as_.*(subop?sub[size+1]:add[size+1]))(A::vr0,lhs,rhs);source=A::vr0;
        }
        if (n.shift) {''',1).replace('(as_.*shift)(A::vr0, lhs, n.shift);','(as_.*shift)(A::vr0, source, n.shift);',1).replace('''          as_.VorV(A::vr0, lhs, lhs);
        if (sat)''','''          as_.VorV(A::vr0, source, source);
        if (sat)''',1)
c=c.replace('''      case O::kNone:''',''.join('      case O::k'+o+':\n' for o in new)+'''      case O::kNone:''',1);s=s[:a]+c+s[z:];p.write_text(s)
