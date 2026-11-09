from pathlib import Path
import json
b=Path(__file__).parent/'source';ops=json.loads((b.parent/'vector43-operations.json').read_text());old=json.loads((b.parent/'vector42-operations.json').read_text());new=sorted(set(ops)-set(old))
def pred(name,values):return 'constexpr bool '+name+'(VectorOperation op) {\n  return '+' ||\n         '.join('op == VectorOperation::k'+o for o in values)+';\n}\n'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 25','kSemanticVersion = 26');a=s.index('enum class VectorOperation');z=s.index('enum class VectorWideAction',a)
s=s[:a]+'enum class VectorOperation : uint8_t {\n  kNone,\n'+''.join('  k'+n+',\n' for n in sorted(ops))+'  kCount\n};\n'+pred('VectorSaturatingNarrow',new)+pred('VectorNarrowUnsignedInput',[o for o in new if o.startswith('U')])+pred('VectorNarrowUnsignedOutput',[o for o in new if o.startswith('U') or 'shrun' in o or 'xtun' in o])+pred('VectorNarrowRounding',[o for o in new if 'rsh' in o]+['Rshrn','Rshrn2'])+s[z:]
for name in ['VectorNarrow','VectorHighHalf','VectorSaturates']:
 a=s.index('constexpr bool '+name+'(');z=s.index('\n}',a)+2;c=s[a:z];added=[o for o in new if name!='VectorHighHalf' or o.endswith('2')];c=c.replace('  return ','  return '+' ||\n         '.join('op == VectorOperation::k'+o for o in added)+' ||\n         ',1);s=s[:a]+c+s[z:]
a=s.index('constexpr bool VectorAccumulate');z=s.index('\n}',a)+2;s=s[:a]+pred('VectorAccumulate',[o for o in sorted(ops) if ops[o][1]]).rstrip()+s[z:];p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text();s=s.replace('const bool xtn = op == V::kXtn || op == V::kXtn2;','const bool xtn = op == V::kXtn || op == V::kXtn2 || op == V::kSqxtn || op == V::kSqxtn2 ||\n                           op == V::kUqxtn || op == V::kUqxtn2 || op == V::kSqxtun || op == V::kSqxtun2;',1)
s=s.replace('(VectorNarrow(op) && n.width != (VectorHighHalf(op) ? 128 : 64))','(VectorNarrow(op) && n.width != (VectorHighHalf(op) ? 128 : 64) &&\n               !(VectorSaturatingNarrow(op) && !VectorHighHalf(op) && n.width == n.immediate))',1)
a=s.index('        case Op::kVectorAlu: {');z=s.index('        case Op::kVectorExtract:',a);c=s[a:z]
c=c.replace('const unsigned bits = n.immediate, lanes = 64 / bits;','const unsigned bits = n.immediate, lanes = n.width < 64 ? 1 : 64 / bits;\n            bool saturated = false;',1)
c=c.replace('''                value = read(0, i, bits * 2);
                if (op == V::kRshrn || op == V::kRshrn2) value += __int128{1} << (n.shift - 1);
                value >>= n.shift;''','''                const auto src = read(0,i,bits*2);
                value = VectorSaturatingNarrow(op) && !VectorNarrowUnsignedInput(op) ? sign(src,bits*2) : __int128(src);
                if(VectorNarrowRounding(op))value+=__int128{1}<<(n.shift-1);
                value >>= n.shift;
                if(VectorSaturatingNarrow(op)) {
                  const bool uns = VectorNarrowUnsignedOutput(op);
                  const __int128 lo = uns ? 0 : -(__int128{1}<<(bits-1));
                  const __int128 hi = (__int128{1}<<(bits-!uns))-1;
                  saturated |= value<lo || value>hi;
                  value = std::max(lo,std::min(hi,value));
                }''',1)
assert 'value = read(0, i, bits * 2);' not in c
c=c.replace('''            break;
          }
          const unsigned bits''','''            if(VectorSaturatingNarrow(op))
              values[n.fpsr_out]={values[n.fpsr_in].low | (saturated ? uint64_t{1}<<27 : 0),0};
            break;
          }
          const unsigned bits''',1)
c=c.replace('''              case V::kNone:''',''.join('              case V::k'+o+':\n' for o in new)+'''              case V::kNone:''',1);s=s[:a]+c+s[z:];p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();a=s.index('  void VectorAlu');z=s.index('  struct FpBody',a);c=s[a:z]
qa=c.index('    if (VectorSaturates(op) && plan_.locations[n.fpsr_out]) {');qz=c.index('    const unsigned output_width',qa);qc=c[qa:qz];qc=qc.replace('if (VectorSaturates(op) && plan_.locations[n.fpsr_out]) {','if (plan_.locations[n.fpsr_out]) {',1).replace('n.width','active_bits').replace('A::vr2','mask')
method='  void VectorQc(const Node& n, V mask, unsigned active_bits) {\n'+qc+'  }\n'
c=c[:qa]+'    if(VectorSaturates(op))VectorQc(n,A::vr2,n.width);\n'+c[qz:]
c=c.replace('auto constant = [&](V out, uint64_t value) {','auto constant = [&](V out, uint64_t value, unsigned lane_size = 4) {',1).replace('switch (size) {','switch (lane_size == 4 ? size : lane_size) {',1)
a2=c.index('''      } else {
        constexpr Binary pick''');z2=c.index('''      if (output && output->kind == LocationKind::kSpill)''',a2)
c=c[:a2]+'''      } else {
        constexpr Binary pick[]{&A::VpickevB,&A::VpickevH,&A::VpickevW};
        const bool sat=VectorSaturatingNarrow(op), uns=VectorNarrowUnsignedInput(op);
        if(n.shift) {
          const auto shift = VectorNarrowRounding(op) ? (sat && !uns ? rasr[size+1] : rlsr[size+1]) :
                                                       (sat && !uns ? asr[size+1] : lsr[size+1]);
          (as_.*shift)(A::vr0,lhs,n.shift);
        } else as_.VorV(A::vr0,lhs,lhs);
        if(sat) {
          const bool unsigned_out=VectorNarrowUnsignedOutput(op);
          if(uns)as_.VorV(dst,A::vr0,A::vr0);
          else {
            constant(A::vr1,unsigned_out?0:-(uint64_t{1}<<(n.immediate-1)),size+1);
            (as_.*smax[size+1])(dst,A::vr0,A::vr1);
          }
          constant(A::vr1,(uint64_t{1}<<(n.immediate-!unsigned_out))-1,size+1);
          (as_.*(uns?umin[size+1]:smin[size+1]))(dst,dst,A::vr1);
          (as_.*eq[size+1])(A::vr1,A::vr0,dst);
          as_.VnorV(A::vr1,A::vr1,A::vr1);
          (as_.*pick[size])(dst,dst,dst);
        } else (as_.*pick[size])(dst,A::vr0,A::vr0);
        if(VectorHighHalf(op))as_.VpickevD(dst,dst,old);
        else if(n.width<64) {
          as_.Movfr2grD(A::t0,dst);as_.BstrpickD(A::t0,A::t0,n.width-1,0);
          as_.VxorV(dst,dst,dst);as_.Vinsgr2vrD(dst,A::t0,0);
        } else as_.Vinsgr2vrD(dst,A::zero,1);
        if(sat)VectorQc(n,A::vr1,n.width<64?n.immediate*2:128);
      }
'''+c[z2:]
c=c.replace('''      case O::kNone:''',''.join('      case O::k'+o+':\n' for o in new)+'''      case O::kNone:''',1);s=s[:a]+method+c+s[z:];p.write_text(s)
