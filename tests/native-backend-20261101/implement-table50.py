from pathlib import Path
import json
b=Path(__file__).parent/'source';p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 32','kSemanticVersion = 33').replace('  kTest,','  kTable,\n  kTest,')
for name in ['VectorBinary','VectorAccumulate']:
 mark='constexpr bool '+name+'(VectorOperation op) {\n  return ';assert mark in s;s=s.replace(mark,mark+'op == VectorOperation::kTable || ',1)
p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('  kVectorImmediate,','  kVectorImmediate,\n  kVectorTable,');mark='''  if (auto d = DecodeVector(code)) return d;''';assert mark in s
s=s.replace(mark,mark+'''
  if((code&0xbfe08c00u)==0x0e000000u)
    return Decoded{.kind=Kind::kVectorTable,.rd=code&31,.rn=(code>>5)&31,.rm=(code>>16)&31,
                   .width=code&(1u<<30)?128u:64u,.bytes=((code>>13)&3)+1,.opcode=(code>>12)&1,.vector=true};''',1)
mark='''      } else if (d.kind == Kind::kVectorImmediate) {''';assert mark in s
s=s.replace(mark,'''      } else if(d.kind==Kind::kVectorTable) {
        const auto indices=state[32+d.rm];
        auto splat=[&](uint64_t value,unsigned bits) {
          return emit(Node{.op=Op::kVectorSplat,.inputs={constant(value,at),kInvalid,kInvalid},.pc=at,.immediate=bits,.width=128});
        };
        auto alu=[&](VectorOperation op,ValueId a,ValueId b,ValueId c,unsigned shift=0) {
          return emit(Node{.op=Op::kVectorAlu,.inputs={a,b,c},.pc=at,.immediate=8,
                           .width=uint8_t(d.width),.shift=uint8_t(shift),.vector_op=op});
        };
        const auto zero=d.bytes&1?splat(0,64):kInvalid;
        result=alu(VectorOperation::kTable,state[32+d.rn],d.bytes>1?state[32+((d.rn+1)&31)]:zero,indices,std::min(d.bytes,2u)*16);
        if(d.bytes>2) {
          const auto offset=splat(32,8);
          const auto upper_indices=alu(VectorOperation::kSub,indices,offset,indices);
          const auto upper=alu(VectorOperation::kTable,state[32+((d.rn+2)&31)],d.bytes>3?state[32+((d.rn+3)&31)]:zero,upper_indices,(d.bytes-2)*16);
          result=alu(VectorOperation::kOr,result,upper,result);
        }
        if(d.opcode) {
          const auto bound=splat(d.bytes*16,8);
          const auto mask=alu(VectorOperation::kHi,bound,indices,bound);
          result=alu(VectorOperation::kBit,result,mask,state[32+d.rd]);
        }
'''+mark,1)
s=s.replace('''(op == V::kExt && (n.immediate != 8 || n.shift >= n.width / 8)) ||''','''(op == V::kExt && (n.immediate != 8 || n.shift >= n.width / 8)) ||
              (op == V::kTable && (n.immediate!=8 || (n.shift!=16 && n.shift!=32))) ||''',1)
s=s.replace('!left && !right && op != V::kExt && op != V::kReverse && n.shift','!left && !right && op != V::kExt && op != V::kReverse && op!=V::kTable && n.shift',1)
mark='''              case V::kSqdmulh:''';assert mark in s;s=s.replace(mark,'''              case V::kTable:
                v=c<n.shift?lane(c>=16?1:0,c%16):0;break;
'''+mark,1);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();mark='''      case O::kSqdmulh:''';assert mark in s
s=s.replace(mark,'''      case O::kTable:
        as_.VshufB(dst,rhs,lhs,old);
        constant(A::vr0,n.shift);
        as_.VsltBu(A::vr2,old,A::vr0);
        as_.VandV(dst,dst,A::vr2);
        break;
'''+mark,1);p.write_text(s)
p=b.parent/'files.json';files=json.loads(p.read_text());files+=['runtime/arm64/unified_table50.inc','runtime/arm64/unified_table50_oracle.inc'];p.write_text(json.dumps(files,indent=2)+'\n')
