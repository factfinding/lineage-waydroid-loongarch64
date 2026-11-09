from pathlib import Path
import json
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 30','kSemanticVersion = 31').replace('  kVectorSplat,','  kVectorSplat,\n  kVectorBroadcast,').replace('op == Op::kVectorAlu || op == Op::kFloat','op == Op::kVectorBroadcast || op == Op::kVectorAlu || op == Op::kFloat');p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('#include "vector_decode.inc"','#include "vector_decode.inc"\n#include "vector_indexed_decode.inc"')
s=s.replace('''  return find(kVectorBinaryPatterns, 0xffe0fc00u);
}''','''  if(auto d=find(kVectorBinaryPatterns, 0xffe0fc00u))return d;
  if(auto d=find(kVectorIndexed16Patterns,0xfff0fc00u)) {
    d->rm=(code>>16)&15;d->indexed=true;d->imms=d->shift;d->shift=0;return d;
  }
  if(auto d=find(kVectorIndexed32Patterns,0xffe0fc00u)) {
    d->indexed=true;d->imms=d->shift;d->shift=0;return d;
  }
  return std::nullopt;
}''',1)
s=s.replace('    case Op::kVectorSplat:\n      return 1;','    case Op::kVectorSplat:\n    case Op::kVectorBroadcast:\n      return 1;')
mark='''      } else if (d.kind == Kind::kVectorAlu) {
        const auto first = state[32 + d.rn];''';assert mark in s
s=s.replace(mark,mark+'''
        ValueId second=VectorBinary(d.vector_op)?state[32+d.rm]:first;
        if(d.indexed)second=emit(Node{.op=Op::kVectorBroadcast,.inputs={second,kInvalid,kInvalid},
                                     .pc=at,.immediate=d.immediate,.width=128,.shift=uint8_t(d.imms)});''',1).replace('VectorBinary(d.vector_op) ? state[32 + d.rm] : first,','second,',1)
s=s.replace('} else if (n.op == Op::kVectorSplat) {','} else if (n.op == Op::kVectorSplat || n.op == Op::kVectorBroadcast) {',1)
s=s.replace('if (n.op == Op::kVectorInsert || n.op == Op::kVectorExtract || n.op == Op::kVectorSplat) {','if (n.op == Op::kVectorInsert || n.op == Op::kVectorExtract || n.op == Op::kVectorSplat || n.op == Op::kVectorBroadcast) {',1)
s=s.replace('((n.op == Op::kVectorInsert || n.op == Op::kVectorExtract) && j == 0)','((n.op == Op::kVectorInsert || n.op == Op::kVectorExtract || n.op == Op::kVectorBroadcast) && j == 0)',1)
mark='''        case Op::kVectorSplat: {
          const uint64_t mask''';assert mark in s
s=s.replace(mark,'''        case Op::kVectorBroadcast: {
          const auto source=values[n.inputs[0]];const unsigned bit=n.shift*n.immediate;
          const uint64_t mask=n.immediate==64?UINT64_MAX:(uint64_t{1}<<n.immediate)-1;
          const uint64_t lane=((bit<64?source.low:source.high)>>(bit%64))&mask;
          for(unsigned pos=0;pos<64;pos+=n.immediate)vector_result.low|=lane<<pos;
          if(n.width==128)vector_result.high=vector_result.low;
          break;
        }
'''+mark,1);p.write_text(s)
p=b/'assembler/include/berberis/assembler/loongarch64.h';s=p.read_text();mark='  void VreplveiW(SimdRegister vd, SimdRegister vj, uint32_t index) {';assert mark in s
s=s.replace(mark,'''  void VreplveiB(SimdRegister vd, SimdRegister vj, uint32_t index) {
    CHECK_LT(index,16u);
    Emit32(0x72f7'8000 | (index<<10) | EncodeVj(vj) | EncodeVd(vd));
  }
  void VreplveiH(SimdRegister vd, SimdRegister vj, uint32_t index) {
    CHECK_LT(index,8u);
    Emit32(0x72f7'c000 | (index<<10) | EncodeVj(vj) | EncodeVd(vd));
  }
  void VreplveiD(SimdRegister vd, SimdRegister vj, uint32_t index) {
    CHECK_LT(index,2u);
    Emit32(0x72f7'f000 | (index<<10) | EncodeVj(vj) | EncodeVd(vd));
  }
'''+mark,1);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();mark='''    if (n.op == Op::kVectorInsert) {
      ReadVector''';assert mark in s
s=s.replace(mark,'''    if(n.op==Op::kVectorBroadcast) {
      const V input=VectorInput(n.inputs[0],A::vr1);
      switch(n.immediate) {
        case 8:as_.VreplveiB(dst,input,n.shift);break;
        case 16:as_.VreplveiH(dst,input,n.shift);break;
        case 32:as_.VreplveiW(dst,input,n.shift);break;
        case 64:as_.VreplveiD(dst,input,n.shift);break;
      }
      if(n.width==64)as_.Vinsgr2vrD(dst,A::zero,1);
    } else if (n.op == Op::kVectorInsert) {
      ReadVector''',1)
s=s.replace('if (n.op == Op::kVectorInsert || n.op == Op::kVectorExtract || n.op == Op::kVectorSplat) {','if (n.op == Op::kVectorInsert || n.op == Op::kVectorExtract || n.op == Op::kVectorSplat || n.op == Op::kVectorBroadcast) {',1);p.write_text(s)
p=b.parent/'files.json';files=json.loads(p.read_text());files += ['assembler/include/berberis/assembler/loongarch64.h','optimizing_translator/vector_indexed_decode.inc','runtime/arm64/unified_indexed48.inc','runtime/arm64/unified_indexed48_oracle.inc'];p.write_text(json.dumps(files,indent=2)+'\n')
