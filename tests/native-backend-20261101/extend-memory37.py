from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 19','kSemanticVersion = 20');p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('  kPairMemory,','  kPairMemory,\n  kStructureMemory,')
marker='  if ((code & 0xffe0fc00u) == 0x5e000400u) {';assert s.count(marker)==1
s=s.replace(marker,'''  if ((code & 0xbf000000u) == 0x0c000000u || (code & 0xbf000000u) == 0x0d000000u) {
    const bool single = code & (1u << 24), post = code & (1u << 23), load = code & (1u << 22);
    const bool q = code & (1u << 30), r = code & (1u << 21), s = code & (1u << 12);
    const unsigned rm = (code >> 16) & 31, size = (code >> 10) & 3;
    if (!post && rm) return std::nullopt;
    unsigned bits = 8u << size, structures = 1, repeats = 1, lane = 0, mode = 0;
    if (!single) {
      if (r) return std::nullopt;
      switch ((code >> 12) & 15) {
        case 0: structures = 4; break;
        case 2: repeats = 4; break;
        case 4: structures = 3; break;
        case 6: repeats = 3; break;
        case 7: break;
        case 8: structures = 2; break;
        case 10: repeats = 2; break;
        default: return std::nullopt;
      }
      if (bits == 64 && !q && structures != 1) return std::nullopt;
    } else {
      const unsigned opcode = (code >> 13) & 7;
      structures = ((opcode & 1) << 1) + unsigned(r) + 1;
      mode = 1;
      switch (opcode >> 1) {
        case 0: bits = 8; lane = (unsigned(q) << 3) | (unsigned(s) << 2) | size; break;
        case 1:
          if (size & 1) return std::nullopt;
          bits = 16; lane = (unsigned(q) << 2) | (unsigned(s) << 1) | (size >> 1); break;
        case 2:
          if (size & 2) return std::nullopt;
          if (size & 1) {
            if (s) return std::nullopt;
            bits = 64; lane = q;
          } else { bits = 32; lane = (unsigned(q) << 1) | s; }
          break;
        case 3:
          if (!load || s) return std::nullopt;
          mode = 2; break;
      }
    }
    return Decoded{.kind = Kind::kStructureMemory,
                   .rd = code & 31, .rn = (code >> 5) & 31, .rm = rm,
                   .width = bits, .shift = lane, .bytes = q ? 16u : 8u,
                   .opcode = mode, .imms = repeats, .extend = structures,
                   .store = !load, .vector = true, .writeback = post};
  }
'''+marker)
marker='      } else if (d.kind == Kind::kMemory || d.kind == Kind::kPairMemory ||'
assert s.count(marker)==1
s=s.replace(marker,'''      } else if (d.kind == Kind::kStructureMemory) {
        // Every access uses the same pre-instruction register snapshot. Stage
        // all loaded vectors before publishing any destination or writeback;
        // earlier stores deliberately remain committed if a later access faults.
        const ValueId base = read(d.rn, true, at);
        const unsigned count = d.imms * d.extend;
        std::array<ValueId, 4> staged{};
        auto empty = [&] {
          return emit(Node{.op = Op::kVectorSplat, .inputs = {constant(0, at), kInvalid, kInvalid},
                           .pc = at, .immediate = 64, .width = 64});
        };
        for (unsigned i = 0; i < count; ++i)
          staged[i] = d.store || d.opcode == 1 ? state[32 + ((d.rd + i) & 31)] : empty();
        unsigned offset = 0;
        if (d.opcode == 0 && d.extend == 1) {
          // LD1/ST1 whole registers need only the established 64/128-bit path.
          for (unsigned i = 0; i < count; ++i) {
            const auto address = imm(Op::kAdd, base, offset);
            auto value = emit(Node{.op = d.store ? Op::kVectorStore : Op::kVectorLoad,
                                   .inputs = {address, d.store ? staged[i] : kInvalid, kInvalid},
                                   .pc = at, .width = 128, .access_bytes = uint8_t(d.bytes)}, !d.store);
            if (!d.store) staged[i] = value;
            offset += d.bytes;
          }
        } else {
          const unsigned lanes = d.opcode == 0 ? d.bytes * 8 / d.width : 1;
          for (unsigned lane = 0; lane < lanes; ++lane) for (unsigned i = 0; i < count; ++i) {
            const unsigned index = d.opcode == 1 ? d.shift : lane;
            const auto address = imm(Op::kAdd, base, offset);
            ValueId input = kInvalid;
            if (d.store)
              input = emit(Node{.op = Op::kVectorExtract, .inputs = {staged[i], kInvalid, kInvalid},
                                .pc = at, .immediate = d.width, .shift = uint8_t(index)});
            const auto loaded = emit(Node{.op = d.store ? Op::kStore : Op::kLoad,
                                          .inputs = {address, input, kInvalid}, .pc = at,
                                          .access_bytes = uint8_t(d.width / 8)}, !d.store);
            if (!d.store) {
              if (d.opcode == 2)
                staged[i] = emit(Node{.op = Op::kVectorSplat, .inputs = {loaded, kInvalid, kInvalid},
                                      .pc = at, .immediate = d.width, .width = uint8_t(d.bytes * 8)});
              else
                staged[i] = emit(Node{.op = Op::kVectorInsert, .inputs = {staged[i], loaded, kInvalid},
                                      .pc = at, .immediate = d.width, .width = 128,
                                      .shift = uint8_t(index)});
            }
            offset += d.width / 8;
          }
        }
        if (!d.store)
          for (unsigned i = 0; i < count; ++i) state[32 + ((d.rd + i) & 31)] = staged[i];
        if (d.writeback)
          state[d.rn] = raw(Op::kAdd, base, d.rm == 31 ? constant(offset, at) : read(d.rm, false, at));
'''+marker);p.write_text(s)
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text().replace('EXPECT_EQ(math_forms, 293u);','EXPECT_EQ(math_forms, 295u);').replace('EXPECT_EQ(ordinary_forms, 295u);','EXPECT_EQ(ordinary_forms, 297u);');p.write_text(s)
