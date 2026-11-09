from pathlib import Path
b=Path(__file__).parent/'source';p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 29','kSemanticVersion = 30');p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text();mark='''  const uint32_t reduce = code & 0xfffffc00u, pair = code & 0xffbffc00u;''';assert mark in s
s=s.replace(mark,'''  if((code & 0x9ff80c00u)==0x0f000400u && ((code>>12)&15)<15) {
    const unsigned cmode=(code>>12)&15;const bool invert=code&(1u<<29);
    const uint64_t imm=(((code>>16)&7)<<5)|((code>>5)&31);uint64_t value=0;
    if(cmode<12) {
      const unsigned bits=cmode<8?32:16, shift=8*(cmode<8?cmode/2:(cmode/2)&1);
      for(unsigned bit=0;bit<64;bit+=bits)value|=imm<<(bit+shift);
      if(invert)value=~value;
    } else if(cmode<14) {
      const unsigned shift=cmode==12?8:16;
      value=(imm<<shift)|((uint64_t{1}<<shift)-1);value|=value<<32;
      if(invert)value=~value;
    } else if(!invert)value=imm*0x0101010101010101ULL;
    else for(unsigned byte=0;byte<8;++byte)if(imm&(1u<<byte))value|=uint64_t{255}<<(byte*8);
    return Decoded{.kind=Kind::kVectorImmediate,.immediate=value,.rd=code&31,
                   .width=code&(1u<<30)?128u:64u,.bytes=64,
                   .opcode=cmode<12 && (cmode&1)?(invert?2u:1u):0u,.vector=true};
  }
'''+mark,1)
mark='''                           .width = uint8_t(d.width)});
      } else if (d.kind == Kind::kVectorCopy) {''';assert mark in s
s=s.replace(mark,'''                           .width = uint8_t(d.width)});
        if(d.opcode) {
          const auto old=state[32+d.rd];
          result=emit(Node{.op=Op::kVectorAlu,.inputs={old,result,old},.pc=at,.immediate=8,
                           .width=uint8_t(d.width),.vector_op=d.opcode==1?VectorOperation::kOr:VectorOperation::kAnd});
        }
      } else if (d.kind == Kind::kVectorCopy) {''',1);p.write_text(s)
