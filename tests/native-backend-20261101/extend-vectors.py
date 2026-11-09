from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text()
s=s.replace('  kBarrier,\n','  kVectorLoad,\n  kVectorStore,\n  kVectorInsert,\n  kVectorExtract,\n  kVectorSplat,\n  kBarrier,\n')
s=s.replace('op == Op::kStore || op == Op::kBarrier','op == Op::kStore || op == Op::kVectorLoad || op == Op::kVectorStore ||\n         op == Op::kBarrier')
s=s.replace('HasScalarResult', 'HasResult').replace('op != Op::kStore && op != Op::kBarrier','op != Op::kStore && op != Op::kVectorStore && op != Op::kBarrier')
s=s.replace('struct Snapshot {','constexpr Type ResultType(Op op) {\n  return op == Op::kVectorLoad || op == Op::kVectorInsert || op == Op::kVectorSplat\n             ? Type::kV128 : Type::kI64;\n}\nstruct Snapshot {')
s=s.replace('kSemanticVersion = 9','kSemanticVersion = 10')
p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text()
s=s.replace('  kNop,','  kVectorCopy,\n  kNop,')
s=s.replace('bool invert = false, indexed = false, signed_load = false;', 'bool invert = false, indexed = false, signed_load = false, vector = false;')
anchor='  if ((code & 0x3e000000u) == 0x28000000u) {'
new='''  // SIMD/FP memory accesses use V31 normally; their X/SP base is a
  // different register bank, so equal register numbers are not overlaps.
  if ((code & 0x3e000000u) == 0x2c000000u) {
    const unsigned opc = code >> 30, mode = (code >> 23) & 3;
    const bool load = code & (1u << 22);
    const unsigned rt = code & 31, rt2 = (code >> 10) & 31;
    if (opc == 3 || (load && rt == rt2)) return std::nullopt;
    const unsigned bytes = 4u << opc;
    return Decoded{.kind = Kind::kPairMemory,
                   .immediate = (uint64_t{((code >> 15) & 127) ^ 64} - 64) * bytes,
                   .rd = rt, .rn = (code >> 5) & 31, .width = 128,
                   .bytes = bytes, .ra = rt2, .store = !load, .vector = true,
                   .writeback = mode == 1 || mode == 3, .postindex = mode == 1};
  }
  if ((code & 0x3f000000u) == 0x1c000000u) {
    const unsigned opc = code >> 30;
    if (opc == 3) return std::nullopt;
    return Decoded{.kind = Kind::kLiteral,
                   .immediate = (uint64_t{((code >> 5) & 0x7ffff) ^ 0x40000} - 0x40000) * 4,
                   .rd = code & 31, .width = 128, .bytes = 4u << opc, .vector = true};
  }
  const bool vector_scaled = (code & 0x3f000000u) == 0x3d000000u;
  const bool vector_unscaled = (code & 0x3f200c00u) == 0x3c000000u;
  const bool vector_indexed = (code & 0x3f200c00u) == 0x3c200800u;
  const bool vector_writeback = (code & 0x3f200400u) == 0x3c000400u;
  if (vector_scaled || vector_unscaled || vector_indexed || vector_writeback) {
    const unsigned opc = (code >> 22) & 3, size = code >> 30;
    if (opc >= 2 && size) return std::nullopt;
    const unsigned scale = opc >= 2 ? 4 : size, extend = (code >> 13) & 7;
    if (vector_indexed && (extend & 2) == 0) return std::nullopt;
    return Decoded{.kind = Kind::kMemory,
                   .immediate = vector_scaled ? uint64_t{(code >> 10) & 4095} << scale
                                              : uint64_t{((code >> 12) & 511) ^ 256} - 256,
                   .rd = code & 31, .rn = (code >> 5) & 31, .rm = (code >> 16) & 31,
                   .width = 128, .shift = (code & (1u << 12)) ? scale : 0,
                   .bytes = 1u << scale, .extend = extend,
                   .store = !(opc & 1), .indexed = vector_indexed, .vector = true,
                   .writeback = vector_writeback, .postindex = vector_writeback && !(code & (1u << 11))};
  }
  // Lane copy operations have explicit typed insert/extract/splat semantics.
  // Insertion consumes the old destination, preserving all other lanes.
  if ((code & 0x9fe08400u) == 0x0e000400u) {
    const unsigned imm5 = (code >> 16) & 31, imm4 = (code >> 11) & 15;
    if ((imm5 & 15) == 0) return std::nullopt;
    const unsigned size = std::countr_zero(imm5), bits = 8u << size;
    const bool q = code & (1u << 30), element_insert = code & (1u << 29);
    unsigned opcode;
    if (element_insert) {
      if (!q || (imm4 & ((1u << size) - 1))) return std::nullopt;
      opcode = 5;
    } else {
      switch (imm4) {
        case 0: opcode = 0; if (!q && size == 3) return std::nullopt; break;
        case 1: opcode = 1; if (!q && size == 3) return std::nullopt; break;
        case 3: opcode = 2; if (!q) return std::nullopt; break;
        case 5: opcode = 3; if (size >= (q ? 3u : 2u)) return std::nullopt; break;
        case 7: opcode = 4; if (q != (size == 3)) return std::nullopt; break;
        default: return std::nullopt;
      }
    }
    return Decoded{.kind = Kind::kVectorCopy, .immediate = bits,
                   .rd = code & 31, .rn = (code >> 5) & 31,
                   .width = q ? 128u : 64u, .shift = imm5 >> (size + 1),
                   .opcode = opcode, .imms = imm4 >> size, .vector = opcode != 3 && opcode != 4};
  }
'''
assert anchor in s;s=s.replace(anchor,new+anchor)
s=s.replace('return op == Op::kLoad || op == Op::kStore;', 'return op == Op::kLoad || op == Op::kStore || op == Op::kVectorLoad || op == Op::kVectorStore;')
s=s.replace('    case Op::kLoad:\n      return 1;', '    case Op::kLoad:\n    case Op::kVectorLoad:\n    case Op::kVectorExtract:\n    case Op::kVectorSplat:\n      return 1;')
s=s.replace('    case Op::kStore:\n      return 2;', '    case Op::kStore:\n    case Op::kVectorStore:\n    case Op::kVectorInsert:\n      return 2;')
s=s.replace('node.output = value(Type::kI64, b, block.nodes.size())','node.output = value(ResultType(node.op), b, block.nodes.size())')
s=s.replace('      } else if (d.kind == Kind::kMove) {','''      } else if (d.kind == Kind::kVectorCopy) {
        auto extract = [&](unsigned reg, unsigned lane) {
          return emit(Node{.op = Op::kVectorExtract, .inputs = {state[32 + reg], kInvalid, kInvalid},
                           .pc = at, .immediate = d.immediate, .shift = uint8_t(lane)});
        };
        ValueId input = d.opcode == 1 || d.opcode == 2 ? read(d.rn, false, at)
                          : extract(d.rn, d.opcode == 5 ? d.imms : d.shift);
        if (d.opcode == 2 || d.opcode == 5) {
          result = emit(Node{.op = Op::kVectorInsert, .inputs = {state[32 + d.rd], input, kInvalid},
                             .pc = at, .immediate = d.immediate, .width = 128, .shift = uint8_t(d.shift)});
        } else if (d.opcode == 0 || d.opcode == 1) {
          result = emit(Node{.op = Op::kVectorSplat, .inputs = {input, kInvalid, kInvalid},
                             .pc = at, .immediate = d.immediate, .width = uint8_t(d.width)});
        } else if (d.opcode == 3) {
          result = emit(Node{.op = Op::kSignExtend, .inputs = {input, kInvalid, kInvalid},
                             .pc = at, .immediate = d.immediate, .width = uint8_t(d.width / 2)});
        } else result = input;
      } else if (d.kind == Kind::kMove) {''')
s=s.replace('ValueId stored = d.store ? read(d.rd, false, at) : kInvalid;', 'ValueId stored = d.store ? (d.vector ? state[32 + d.rd] : read(d.rd, false, at)) : kInvalid;\n        const Op memory_op = d.vector ? (d.store ? Op::kVectorStore : Op::kVectorLoad)\n                                      : (d.store ? Op::kStore : Op::kLoad);')
s=s.replace('Node{.op = d.store ? Op::kStore : Op::kLoad,','Node{.op = memory_op,')
s=s.replace('d.store ? read(d.ra, false, at) : kInvalid','d.store ? (d.vector ? state[32 + d.ra] : read(d.ra, false, at)) : kInvalid')
s=s.replace('if (!d.store && d.ra != 31) state[d.ra] = second;', 'if (!d.store && (d.vector || d.ra != 31)) state[(d.vector ? 32 : 0) + d.ra] = second;')
s=s.replace('(d.rd != 31 ||\n', '(d.vector || d.rd != 31 ||\n').replace('state[d.rd] = result;', 'state[(d.vector ? 32 : 0) + d.rd] = result;')
s=s.replace('if (n.width != 32 && n.width != 64) return "invalid width";', '''const bool vector_result = ResultType(n.op) == Type::kV128;
      const bool vector_memory = n.op == Op::kVectorLoad || n.op == Op::kVectorStore;
      if (vector_memory || n.op == Op::kVectorInsert) {
        if (n.width != 128) return "invalid vector width";
      } else if (n.op == Op::kVectorSplat) {
        if (n.width != 64 && n.width != 128) return "invalid splat width";
      } else if (n.width != 32 && n.width != 64) return "invalid width";
      if (n.op == Op::kVectorInsert || n.op == Op::kVectorExtract || n.op == Op::kVectorSplat) {
        if (n.immediate != 8 && n.immediate != 16 && n.immediate != 32 && n.immediate != 64)
          return "invalid lane width";
        if (n.shift >= 128 / n.immediate || (n.op == Op::kVectorSplat && n.shift))
          return "invalid lane index";
        if (n.op == Op::kVectorExtract && n.width != 64) return "invalid extract result";
      }''')
s=s.replace('if (!use(n.inputs[j], Type::kI64)) return "use before definition/type mismatch";', '''if (!use(n.inputs[j], ((n.op == Op::kVectorStore && j == 1) ||
                               ((n.op == Op::kVectorInsert || n.op == Op::kVectorExtract) && j == 0))
                                  ? Type::kV128 : Type::kI64))
          return "use before definition/type mismatch";''')
s=s.replace('n.access_bytes != 8))','n.access_bytes != 8 && !(vector_memory && n.access_bytes == 16)))')
s=s.replace('HasScalarResult', 'HasResult').replace('if (!define(n.output, Type::kI64, b, i))', 'if (!define(n.output, vector_result ? Type::kV128 : Type::kI64, b, i))')
s=s.replace('uint64_t result = 0;\n      auto input', 'uint64_t result = 0;\n      Bits vector_result{};\n      auto input')
needle='        case Op::kBarrier:\n          memory.Barrier'
new='''        case Op::kVectorExtract: {
          const auto v = values[n.inputs[0]];
          const unsigned bit = n.shift * n.immediate;
          const uint64_t mask = n.immediate == 64 ? UINT64_MAX : (uint64_t{1} << n.immediate) - 1;
          result = ((bit < 64 ? v.low : v.high) >> (bit % 64)) & mask;
          break;
        }
        case Op::kVectorInsert: {
          vector_result = values[n.inputs[0]];
          const unsigned bit = n.shift * n.immediate;
          const uint64_t mask = n.immediate == 64 ? UINT64_MAX : (uint64_t{1} << n.immediate) - 1;
          auto& half = bit < 64 ? vector_result.low : vector_result.high;
          half = (half & ~(mask << (bit % 64))) | ((input(1) & mask) << (bit % 64));
          break;
        }
        case Op::kVectorSplat: {
          const uint64_t mask = n.immediate == 64 ? UINT64_MAX : (uint64_t{1} << n.immediate) - 1;
          for (unsigned bit = 0; bit < 64; bit += n.immediate) vector_result.low |= (input(0) & mask) << bit;
          if (n.width == 128) vector_result.high = vector_result.low;
          break;
        }
        case Op::kVectorLoad:
        case Op::kVectorStore: {
          // Q accesses are two ordered 64-bit accesses, also in native code.
          // Registers publish only after both succeed; a first store is not rolled back.
          if (n.op == Op::kVectorStore) vector_result = values[n.inputs[1]];
          for (unsigned offset = 0; offset < n.access_bytes; offset += 8) {
            auto& half = offset ? vector_result.high : vector_result.low;
            const unsigned bytes = std::min(8u, unsigned(n.access_bytes));
            const bool ok = n.op == Op::kVectorLoad ? memory.Load(input(0) + offset, bytes, half)
                                                    : memory.Store(input(0) + offset, bytes, half);
            if (!ok) {
              materialize(r.snapshots[n.snapshot].values, n.pc);
              return {ExecuteStatus::kMemoryFault, n.snapshot, input(0) + offset};
            }
            if (bytes < 8) half &= (uint64_t{1} << (bytes * 8)) - 1;
          }
          values[n.memory_out] = {values[n.memory_in].low + 1, 0};
          break;
        }
'''
assert needle in s;s=s.replace(needle,new+needle)
s=s.replace('values[n.output] = {result & (n.width == 32 ? UINT32_MAX : UINT64_MAX), 0};','values[n.output] = ResultType(n.op) == Type::kV128 ? vector_result\n                         : Bits{result & (n.width == 32 ? UINT32_MAX : UINT64_MAX), 0};')
p.write_text(s)
