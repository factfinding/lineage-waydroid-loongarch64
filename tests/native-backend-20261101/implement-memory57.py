from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h'
s=p.read_text().replace('kSemanticVersion = 39','kSemanticVersion = 40');p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('  kMemory,','  kMemory,\n  kMteMemory,',1)
mark='  // Ordinary pre/post-index accesses.'
assert mark in s
s=s.replace(mark,'''  // Existing user-mode MTE policy: no tag backing. Keep data zeroing,
  // tagged base writeback and LDG's destination-bit semantics explicit.
  if ((code & 0xff200000u) == 0xd9200000u) {
    const unsigned mode=(code>>10)&3, opc=(code>>22)&3;
    // The tag-block forms reserve the immediate field.
    if(mode==0 && opc!=1 && ((code>>12)&511))return std::nullopt;
    return Decoded{.kind=Kind::kMteMemory,
                   .immediate=(uint64_t{((code>>12)&511)^256}-256)*16,
                   .rd=code&31,.rn=(code>>5)&31,.opcode=opc,.imms=mode,
                   .writeback=mode==1 || mode==3,.postindex=mode==1};
  }
  // Release stores / acquire loads use an explicit ordered memory chain.
  // The conservative full barrier is before STLR and after LDAR.
  if((code&0x3ffffc00u)==0x089ffc00u || (code&0x3ffffc00u)==0x08dffc00u)
    return Decoded{.kind=Kind::kMemory,.rd=code&31,.rn=(code>>5)&31,
                   .bytes=1u<<(code>>30),.opcode=1,.store=!(code&(1u<<22))};
'''+mark,1)
mark='      } else if (d.kind == Kind::kMemory || d.kind == Kind::kPairMemory ||'
assert mark in s
s=s.replace(mark,'''      } else if(d.kind==Kind::kMteMemory) {
        const auto base=read(d.rn,true,at);
        const auto updated=imm(Op::kAdd,base,d.immediate);
        if(d.imms==0 && d.opcode==1)
          result=imm(Op::kAnd,read(d.rd,false,at),~UINT64_C(0x0f00000000000000));
        else if(d.imms==0 && d.opcode==3)
          result=constant(0,at);
        else if(d.imms!=0 && (d.opcode==1 || d.opcode==3)) {
          // Preserve the runtime's non-MTE compatibility policy for unaligned
          // addresses. Both forms start at a 16-byte granule, including STZ2G
          // at an address that is 16 modulo 32. Every scalar store can fault;
          // all snapshots retain the original base until the final commit.
          const auto start=imm(Op::kAnd,d.postindex?base:updated,~UINT64_C(15));
          for(unsigned offset=0;offset<(d.opcode==3?32u:16u);offset+=8)
            emit(Node{.op=Op::kStore,
                      .inputs={imm(Op::kAdd,start,offset),constant(0,at),kInvalid},
                      .pc=at,.access_bytes=8},false);
        }
        if(d.writeback)state[d.rn]=updated;
'''+mark,1)
mark='        result = emit(Node{.op = memory_op,'
assert mark in s
s=s.replace(mark,'''        if(d.opcode && d.kind==Kind::kMemory && d.store)
          emit(Node{.op=Op::kBarrier,.pc=at,.immediate=15,.shift=1},false);
'''+mark,1)
mark='        if (d.kind == Kind::kPairMemory) {'
s=s.replace(mark,'''        if(d.opcode && d.kind==Kind::kMemory && !d.store)
          emit(Node{.op=Op::kBarrier,.pc=at,.immediate=15,.shift=1},false);
'''+mark,1);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/lite_translate_region.cc';s=p.read_text()
s=s.replace('const uint64_t alignment_mask = is_stz2g ? ~UINT64_C(0x1f) : ~UINT64_C(0x0f);','const uint64_t alignment_mask = ~UINT64_C(0x0f);')
p.write_text(s)
p=b/'interpreter/arm64/interpreter.h';s=p.read_text()
s=s.replace("  // The effective address must be granule-aligned (16 for the 'g' forms,\n  // 32 for the '2g' forms); we mask defensively before zeroing so a\n  // misaligned guest address can't tear a host page.","  // Both zeroing forms start at a 16-byte granule; STZ2G covers two\n  // consecutive granules. Retain the current non-MTE compatibility policy\n  // of rounding a misaligned address down to one granule.")
s=s.replace('// Zero the 32-byte granule containing access_addr.\n        uint64_t aligned = access_addr & ~uint64_t{0x1F};','// Zero two consecutive 16-byte granules, including addresses 16 modulo 32.\n        uint64_t aligned = access_addr & ~uint64_t{0x0F};')
p.write_text(s)
