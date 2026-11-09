from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h'
s=p.read_text().replace('kSemanticVersion = 37','kSemanticVersion = 38').replace('  kMulHighSigned,','  kCrc32,\n  kMulHighSigned,');p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('  kCryptoSha,','  kCryptoSha,\n  kCrc32,')
mark='  if (auto d = DecodeSha(code)) return d;'
assert mark in s
s=s.replace(mark,mark+'''
  // CRC always writes a W result; only the message width depends on sf.
  if ((code & 0x7fe0e000u) == 0x1ac04000u) {
    const unsigned bytes = 1u << ((code >> 10) & 3);
    if (bool(code >> 31) != (bytes == 8)) return std::nullopt;
    return Decoded{.kind=Kind::kCrc32,.immediate=(code >> 12)&1,
                   .rd=code&31,.rn=(code>>5)&31,.rm=(code>>16)&31,
                   .width=32,.bytes=bytes};
  }
  // SHLL is the fixed full-element shift, unlike the SSHLL/USHLL immediate
  // encodings. Its shift is performed after zero extension to twice the width.
  if ((code & 0xbf3ffc00u) == 0x2e213800u) {
    const unsigned size=(code>>22)&3;
    if(size==3)return std::nullopt;
    return Decoded{.kind=Kind::kVectorAlu,.immediate=8u<<size,
                   .rd=code&31,.rn=(code>>5)&31,.width=128,.shift=8u<<size,
                   .vector=true,.vector_op=(code&(1u<<30))?VectorOperation::kUshll2:VectorOperation::kUshll};
  }
  // These identity constants are the existing runtime's guest CPU contract,
  // not properties of the LoongArch host.
  switch(code & 0xffffffe0u) {
    case 0xd53b00e0u:return Decoded{.kind=Kind::kMove,.immediate=0x10,.rd=code&31};
    case 0xd53b0020u:return Decoded{.kind=Kind::kMove,.immediate=0x8444c004,.rd=code&31};
    case 0xd5380000u:return Decoded{.kind=Kind::kMove,.immediate=0x410fd034,.rd=code&31};
    case 0xd53be000u:return Decoded{.kind=Kind::kMove,.immediate=19200000,.rd=code&31};
    case 0xd50b7b20u:case 0xd50b7e20u:
      return Decoded{.kind=Kind::kBarrier,.immediate=15,.opcode=1};
    default:break;
  }
''',1)
mark='  if (auto x = arm64::DecodeMemoryAccess(code))'
assert mark in s
s=s.replace(mark,'''  // Prefetch hints must not fault or change guest registers, even for unmapped
  // or tagged addresses. Preserve reserved address-extension rejection.
  if ((code & 0xffc00000u)==0xf9800000u || (code & 0xffe00c00u)==0xf8800000u ||
      ((code & 0xffe00c00u)==0xf8a00800u && (code&(1u<<14))))
    return Decoded{.kind=Kind::kNop};
  // EL0 unprivileged accesses have the same permissions as ordinary accesses
  // in this user-mode runtime; reuse their precise memory effects/snapshots.
  if ((code & 0x3f200c00u)==0x38000800u) {
    const unsigned size=code>>30,opc=(code>>22)&3;
    if ((opc==2 && size==3)||(opc==3 && size>=2))return std::nullopt;
    return Decoded{.kind=Kind::kMemory,
                   .immediate=uint64_t{((code>>12)&511)^256}-256,
                   .rd=code&31,.rn=(code>>5)&31,.width=opc==3?32u:64u,
                   .bytes=1u<<size,.store=opc==0,.signed_load=opc>=2};
  }
'''+mark,1)
s=s.replace('    case Op::kMul:\n','    case Op::kCrc32:\n    case Op::kMul:\n',1)
mark='      } else if (d.kind == Kind::kPcAddress) {'
s=s.replace(mark,'''      } else if(d.kind==Kind::kCrc32) {
        result=emit(Node{.op=Op::kCrc32,
                         .inputs={read(d.rn,false,at),read(d.rm,false,at),kInvalid},
                         .pc=at,.immediate=d.immediate,.width=32,.access_bytes=uint8_t(d.bytes)});
'''+mark,1)
mark='      if (n.op == Op::kCondition &&'
s=s.replace(mark,'''      if(n.op==Op::kCrc32 && (n.width!=32 || n.immediate>1 || n.shift ||
          (n.access_bytes!=1 && n.access_bytes!=2 && n.access_bytes!=4 && n.access_bytes!=8)))
        return "invalid CRC semantics";
'''+mark,1)
s=s.replace('(WideAction(op) == VectorWideAction::Shift && n.shift >= n.immediate)',
'''(WideAction(op) == VectorWideAction::Shift &&
               (n.shift > n.immediate || (n.shift == n.immediate && !VectorUnsignedWide(op))))''')
# Verify the helper name below against the existing header, before applying.
mark='        case Op::kMul:\n          result = input(0) * input(1);'
assert mark in s
s=s.replace(mark,'''        case Op::kCrc32: {
          uint32_t crc=uint32_t(input(0));
          uint64_t message=input(1);
          const uint32_t polynomial=n.immediate?0x82f63b78u:0xedb88320u;
          for(unsigned i=0;i<n.access_bytes*8;++i) {
            crc=(crc>>1)^((0u-((crc^uint32_t(message))&1))&polynomial);
            message>>=1;
          }
          result=crc;
          break;
        }
'''+mark,1);p.write_text(s)
p=b/'assembler/include/berberis/assembler/loongarch64.h';s=p.read_text();mark='  void MulhD('
at=s.index(mark)
methods='  // CRC operands are message rj, accumulator rk (unlike ARM source order).\n'
for c in [False,True]:
 for size,suffix in enumerate(['B','H','W','D']):
  name='Crcc' if c else 'Crc';opcode=(0x260000 if c else 0x240000)+size*0x8000
  methods+=f'  void {name}W{suffix}W(Register rd, Register rj, Register rk) {{ Emit3R(0x{opcode:08x}, rd, rj, rk); }}\n'
s=s[:at]+methods+s[at:];p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();mark='    } else if (n.op == Op::kPcAddress) {'
assert mark in s
s=s.replace(mark,'''    } else if(n.op==Op::kCrc32) {
      const R crc=Input(n.inputs[0],A::t0),message=Input(n.inputs[1],A::t1);
      using Crc=void(A::*)(R,R,R);
      constexpr Crc ieee[]{&A::CrcWBW,&A::CrcWHW,&A::CrcWWW,&A::CrcWDW};
      constexpr Crc castagnoli[]{&A::CrccWBW,&A::CrccWHW,&A::CrccWWW,&A::CrccWDW};
      const unsigned size=n.access_bytes==8?3:n.access_bytes==4?2:n.access_bytes==2?1:0;
      (as_.*(n.immediate?castagnoli[size]:ieee[size]))(dst,message,crc);
      // Common W-result publication below removes LoongArch sign extension.
'''+mark,1);p.write_text(s)
