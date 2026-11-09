from pathlib import Path
import json,shutil
b=Path(__file__).parent;s=b/'source'
for n in json.loads((b/'files.json').read_text()):
 p=b/'checkpoint-native18'/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(s/n,p)
p=s/'optimizing_translator/region_ir.cc';x=p.read_text().replace('  kMemory,','  kMemory,\n  kPairMemory,\n  kLiteral,\n  kNop,',1)
a=x.index('  // Ordinary pre/post-index accesses.')
x=x[:a]+'''  if ((code & 0x3e000000u) == 0x28000000u) {
    const unsigned opc = code >> 30, mode = (code >> 23) & 3;
    const unsigned rn = (code >> 5) & 31, rt = code & 31, rt2 = (code >> 10) & 31;
    const bool load = code & (1u << 22), writeback = mode == 1 || mode == 3;
    if (opc == 3 || (opc == 1 && (!load || mode == 0)) || (load && rt == rt2) ||
        (writeback && rn != 31 && (rn == rt || rn == rt2))) return std::nullopt;
    const unsigned bytes = opc == 2 ? 8 : 4;
    return Decoded{.kind = Kind::kPairMemory,
                   .immediate = (uint64_t{((code >> 15) & 127) ^ 64} - 64) * bytes,
                   .rd = rt, .rn = rn, .bytes = bytes, .ra = rt2, .store = !load,
                   .signed_load = opc == 1, .writeback = writeback, .postindex = mode == 1};
  }
  if ((code & 0x3f000000u) == 0x18000000u) {
    const unsigned opc = code >> 30;
    if (opc == 3) return Decoded{.kind = Kind::kNop};  // PRFM literal: hint only.
    return Decoded{.kind = Kind::kLiteral,
                   .immediate = (uint64_t{((code >> 5) & 0x7ffff) ^ 0x40000} - 0x40000) * 4,
                   .rd = code & 31, .bytes = opc == 1 ? 8u : 4u, .signed_load = opc == 2};
  }
  if (code == 0xd503201f) return Decoded{.kind = Kind::kNop};
''' +x[a:]
x=x.replace('      if (d.kind == Kind::kMove) {','      if (d.kind == Kind::kNop) {\n        // Architectural NOP and non-faulting prefetch hints have no state effects.\n      } else if (d.kind == Kind::kMove) {',1)
x=x.replace('      } else if (d.kind == Kind::kMemory) {\n        ValueId base = read(d.rn, true, at), offset;', '''      } else if (d.kind == Kind::kMemory || d.kind == Kind::kPairMemory || d.kind == Kind::kLiteral) {
        ValueId base = d.kind == Kind::kLiteral
                           ? emit(Node{.op = Op::kPcAddress, .pc = at})
                           : read(d.rn, true, at), offset;''',1)
x=x.replace('        if (d.writeback) state[d.rn] = updated_base;', '''        if (d.kind == Kind::kPairMemory) {
          ValueId second_address = emit(Node{.op = Op::kAdd,
              .inputs = {address, constant(d.bytes, at), kInvalid}, .pc = at});
          ValueId second = emit(Node{.op = d.store ? Op::kStore : Op::kLoad,
              .inputs = {second_address, d.store ? read(d.ra, false, at) : kInvalid, kInvalid},
              .pc = at, .width = uint8_t(d.width), .access_bytes = uint8_t(d.bytes),
              .signed_load = d.signed_load}, !d.store);
          // Both access snapshots retain the original architectural registers.
          // A failed second load publishes neither result. A first store may
          // already have committed, and is deliberately not rolled back.
          if (!d.store && d.ra != 31) state[d.ra] = second;
        }
        if (d.writeback) state[d.rn] = updated_base;''',1);p.write_text(x)
p=s/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';x=p.read_text().replace('kSemanticVersion = 6','kSemanticVersion = 7');p.write_text(x)
