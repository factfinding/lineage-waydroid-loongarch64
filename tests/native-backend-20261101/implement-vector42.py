from pathlib import Path
import json
b=Path(__file__).parent/'source';ops=json.loads((b.parent/'vector42-operations.json').read_text());old=json.loads((b.parent/'vector41-operations.json').read_text());new=sorted(set(ops)-set(old))
narrow=[o for o in new if o.startswith(('Xtn','Shrn','Rshrn'))];wide=[o for o in new if o not in narrow]
actions={'shll':'Shift','addl':'Add','addw':'Add','subl':'Sub','subw':'Sub','mull':'Mul','mlal':'Mla','mlsl':'Mls','abdl':'Abs','abal':'AbsAcc'}
act=lambda o:actions[o.lower()[1:].removesuffix('2')]
def pred(name,values):return 'constexpr bool '+name+'(VectorOperation op) {\n  return '+' ||\n         '.join('op == VectorOperation::k'+o for o in values)+';\n}\n'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 24','kSemanticVersion = 25');a=s.index('enum class VectorOperation');z=s.index('constexpr bool VectorReduction',a)
h='enum class VectorOperation : uint8_t {\n  kNone,\n'+''.join('  k'+n+',\n' for n in sorted(ops))+'  kCount\n};\n'
h+='enum class VectorWideAction : uint8_t { None, Shift, Add, Sub, Mul, Mla, Mls, Abs, AbsAcc };\nconstexpr VectorWideAction WideAction(VectorOperation op) {\n  switch(op) {\n'
for action in dict.fromkeys(actions.values()):h+=''.join('    case VectorOperation::k'+o+':\n' for o in wide if act(o)==action)+'      return VectorWideAction::'+action+';\n'
h+='    default: return VectorWideAction::None;\n  }\n}\nconstexpr bool VectorWiden(VectorOperation op) { return WideAction(op) != VectorWideAction::None; }\n'
h+=pred('VectorNarrow',narrow)+pred('VectorHighHalf',[o for o in new if o.endswith('2')])+pred('VectorWideInput',[o for o in wide if 'addw' in o.lower() or 'subw' in o.lower()])+pred('VectorUnsignedWide',[o for o in wide if o.startswith('U')]);s=s[:a]+h+s[z:]
for name,idx in [('VectorBinary',0),('VectorAccumulate',1)]:
 a=s.index('constexpr bool '+name);z=s.index('\n}',a)+2;s=s[:a]+pred(name,[o for o in sorted(ops) if ops[o][idx]]).rstrip()+s[z:]
p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text();a=s.index('        const bool extra = op == V::kShadd');z=s.index('      } else if (n.vector_op',a);c=s[a:z]
s=s[:a]+'''        if(VectorWiden(op) || VectorNarrow(op)) {
          const bool xtn = op == V::kXtn || op == V::kXtn2;
          if(n.immediate == 64 || (VectorWiden(op) && n.width != 128) ||
             (VectorNarrow(op) && n.width != (VectorHighHalf(op) ? 128 : 64)) ||
             (WideAction(op) == VectorWideAction::Shift && n.shift >= n.immediate) ||
             (VectorWiden(op) && WideAction(op) != VectorWideAction::Shift && n.shift) ||
             (xtn && n.shift) || (VectorNarrow(op) && !xtn && (!n.shift || n.shift > n.immediate)))
            return "invalid widening/narrowing vector semantics";
        } else {
'''+c+'        }\n'+s[z:]
a=s.index('        case Op::kVectorAlu: {');z=s.index('        case Op::kVectorExtract:',a);c=s[a:z]
c=c.replace('''          const unsigned bits = n.immediate, lanes = n.width / bits;''','''          if(VectorWiden(op) || VectorNarrow(op)) {
            const unsigned bits = n.immediate, lanes = 64 / bits;
            const bool high = VectorHighHalf(op), widen = VectorWiden(op);
            auto read = [&](unsigned arg,unsigned index,unsigned width) {
              const auto v = values[n.inputs[arg]];const unsigned bit = index*width;
              const uint64_t mask = width == 64 ? UINT64_MAX : (uint64_t{1}<<width)-1;
              return ((bit<64?v.low:v.high)>>(bit%64))&mask;
            };
            auto sign = [&](uint64_t v,unsigned width) -> __int128 {
              return v & (uint64_t{1}<<(width-1)) ? __int128(v)-(__int128{1}<<width) : v;
            };
            if(!widen && high)vector_result.low=values[n.inputs[2]].low;
            for(unsigned i=0;i<lanes;++i) {
              const unsigned outbits=widen?bits*2:bits;
              const uint64_t mask=outbits==64?UINT64_MAX:(uint64_t{1}<<outbits)-1;
              __int128 value;
              if(widen) {
                const bool uns=VectorUnsignedWide(op), widefirst=VectorWideInput(op);
                const uint64_t x=read(0,widefirst?i:i+(high?lanes:0),widefirst?bits*2:bits);
                const uint64_t y=read(1,i+(high?lanes:0),bits);
                const __int128 av=uns?__int128(x):sign(x,widefirst?bits*2:bits);
                const __int128 bv=uns?__int128(y):sign(y,bits);
                const __int128 acc=read(2,i,bits*2);
                switch(WideAction(op)) {
                  case VectorWideAction::Shift: value=av*(__int128{1}<<n.shift);break;
                  case VectorWideAction::Add: value=av+bv;break;
                  case VectorWideAction::Sub: value=av-bv;break;
                  case VectorWideAction::Mul: value=av*bv;break;
                  case VectorWideAction::Mla: value=acc+av*bv;break;
                  case VectorWideAction::Mls: value=acc-av*bv;break;
                  case VectorWideAction::Abs: value=av>bv?av-bv:bv-av;break;
                  case VectorWideAction::AbsAcc: value=acc+(av>bv?av-bv:bv-av);break;
                  default:value=0;break;
                }
              } else {
                value=read(0,i,bits*2);
                if(op==V::kRshrn || op==V::kRshrn2)value+=__int128{1}<<(n.shift-1);
                value>>=n.shift;
              }
              const unsigned bit=i*outbits+(!widen && high?64:0);
              (bit<64?vector_result.low:vector_result.high)|=(uint64_t(value)&mask)<<(bit%64);
            }
            break;
          }
          const unsigned bits = n.immediate, lanes = n.width / bits;''',1)
c=c.replace('''              case V::kNone:''',''.join('              case V::k'+o+':\n' for o in new)+'''              case V::kNone:''',1);s=s[:a]+c+s[z:];p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();a=s.index('  void VectorAlu');z=s.index('  struct FpBody',a);c=s[a:z];c=c.replace('&A::VmulW, &A::VmulW','&A::VmulW, &A::VmulD',1)
c=c.replace('''    switch (op) {
      case O::kSshl:''','''    if(VectorWiden(op) || VectorNarrow(op)) {
      if(VectorWiden(op)) {
        constexpr Immediate signed_wide[]{&A::VsllwilHB,&A::VsllwilWH,&A::VsllwilDW};
        constexpr Immediate unsigned_wide[]{&A::VsllwilHuBu,&A::VsllwilWuHu,&A::VsllwilDuWu};
        auto widen = [&](V out,V in) {
          if(VectorHighHalf(op)) {as_.VbsrlV(out,in,8);in=out;}
          (as_.*(VectorUnsignedWide(op)?unsigned_wide[size]:signed_wide[size]))(out,in,0);
        };
        if(VectorWideInput(op)) as_.VorV(A::vr0,lhs,lhs);else widen(A::vr0,lhs);
        if(VectorBinary(op))widen(A::vr1,rhs);
        switch(WideAction(op)) {
          case VectorWideAction::Shift:(as_.*shl[size+1])(dst,A::vr0,n.shift);break;
          case VectorWideAction::Add:(as_.*add[size+1])(dst,A::vr0,A::vr1);break;
          case VectorWideAction::Sub:(as_.*sub[size+1])(dst,A::vr0,A::vr1);break;
          case VectorWideAction::Mul:
          case VectorWideAction::Mla:
          case VectorWideAction::Mls:
            (as_.*mul[size+1])(dst,A::vr0,A::vr1);
            if(VectorAccumulate(op)) (as_.*(WideAction(op)==VectorWideAction::Mla?add[size+1]:sub[size+1]))(dst,old,dst);
            break;
          case VectorWideAction::Abs:
          case VectorWideAction::AbsAcc:
            (as_.*(VectorUnsignedWide(op)?umax[size+1]:smax[size+1]))(dst,A::vr0,A::vr1);
            (as_.*(VectorUnsignedWide(op)?umin[size+1]:smin[size+1]))(A::vr1,A::vr0,A::vr1);
            (as_.*sub[size+1])(dst,dst,A::vr1);
            if(VectorAccumulate(op))(as_.*add[size+1])(dst,old,dst);
            break;
          default:UNREACHABLE();
        }
      } else {
        constexpr Binary pick[]{&A::VpickevB,&A::VpickevH,&A::VpickevW};
        if(op==O::kRshrn || op==O::kRshrn2)(as_.*rlsr[size+1])(A::vr0,lhs,n.shift);
        else if(n.shift)(as_.*lsr[size+1])(A::vr0,lhs,n.shift);
        else as_.VorV(A::vr0,lhs,lhs);
        (as_.*pick[size])(dst,A::vr0,A::vr0);
        if(VectorHighHalf(op))as_.VpickevD(dst,dst,old);
        else as_.Vinsgr2vrD(dst,A::zero,1);
      }
      if(output && output->kind==LocationKind::kSpill)WriteVector(*output,dst);
      return;
    }
    switch (op) {
      case O::kSshl:''',1)
c=c.replace('''      case O::kNone:''',''.join('      case O::k'+o+':\n' for o in new)+'''      case O::kNone:''',1);s=s[:a]+c+s[z:];p.write_text(s)
