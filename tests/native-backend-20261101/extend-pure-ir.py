from pathlib import Path
p=Path(__file__).parent/'source/optimizing_translator/region_ir.cc'
s=p.read_text().replace('enum class Kind { kMove, kImmediate, kRegister, kMemory, kBranch, kCompareBranch };', '''enum class Kind { kMove, kImmediate, kRegister, kLogicalImmediate, kLogicalRegister,
                  kMultiply, kBitfield, kExtract, kVariableShift, kMemory, kBranch, kCompareBranch };''').replace('bool subtract = false, insert = false, store = false, nonzero = false;', '''unsigned opcode = 0, shift_type = 0, ra = 31, imms = 0, extend = 3;
  bool subtract = false, insert = false, store = false, nonzero = false;
  bool invert = false, indexed = false, signed_load = false;''')
s=s.replace('x && !x->set_flags && x->shift_type == 0 && x->shift_amount == 0','x && !x->set_flags')
s=s.replace('.width = (code >> 31) ? 64u : 32u,\n                     .subtract', '.width = (code >> 31) ? 64u : 32u,\n                     .shift = x->shift_amount,\n                     .shift_type = x->shift_type,\n                     .subtract')
a=s.index('  if (auto x = arm64::DecodeMemoryAccess(code);');z=s.index('  if ((code & 0xfc000000u)',a)
s=s[:a]+'''  if (auto x = arm64::DecodeShiftedRegister(code, true); x && !x->set_flags)
    return Decoded{.kind = Kind::kLogicalRegister, .rd = x->dst, .rn = x->src1,
                   .rm = x->src2, .width = x->is_64bit ? 64u : 32u, .shift = x->shift_amount,
                   .opcode = x->opcode, .shift_type = x->shift_type, .invert = x->invert};
  if ((code & 0x1f800000u) == 0x12000000u && ((code >> 29) & 3) != 3) {
    const unsigned width = code >> 31 ? 64 : 32, n = (code >> 22) & 1;
    const unsigned imms = (code >> 10) & 63, immr = (code >> 16) & 63;
    if (width == 32 && n) return std::nullopt;
    const unsigned pattern = (n << 6) | ((~imms) & 63);
    unsigned len = 0;
    for (unsigned v = pattern; v > 1; v >>= 1) ++len;
    if (len < 1) return std::nullopt;
    const unsigned bits = 1u << len, ones = imms & (bits - 1), rotation = immr & (bits - 1);
    if (ones == bits - 1) return std::nullopt;
    uint64_t element = (uint64_t{1} << (ones + 1)) - 1;
    const uint64_t mask = bits == 64 ? UINT64_MAX : (uint64_t{1} << bits) - 1;
    if (rotation) element = ((element >> rotation) | (element << (bits - rotation))) & mask;
    uint64_t immediate = 0;
    for (unsigned i = 0; i < width; i += bits) immediate |= element << i;
    return Decoded{.kind = Kind::kLogicalImmediate, .immediate = immediate,
                   .rd = code & 31, .rn = (code >> 5) & 31, .width = width,
                   .opcode = (code >> 29) & 3};
  }
  if ((code & 0x7fe00000u) == 0x1b000000u)
    return Decoded{.kind = Kind::kMultiply, .rd = code & 31, .rn = (code >> 5) & 31,
                   .rm = (code >> 16) & 31, .width = code >> 31 ? 64u : 32u,
                   .ra = (code >> 10) & 31, .subtract = bool(code & (1u << 15))};
  if (auto x = arm64::DecodeBitfield(code))
    return Decoded{.kind = Kind::kBitfield, .rd = x->dst, .rn = x->src,
                   .width = x->is_64bit ? 64u : 32u, .shift = x->immr,
                   .opcode = x->opcode, .imms = x->imms};
  if ((code & 0x7fa00000u) == 0x13800000u) {
    const unsigned width = code >> 31 ? 64 : 32, shift = (code >> 10) & 63;
    if (((code >> 22) & 1) != (code >> 31) || shift >= width) return std::nullopt;
    return Decoded{.kind = Kind::kExtract, .rd = code & 31, .rn = (code >> 5) & 31,
                   .rm = (code >> 16) & 31, .width = width, .shift = shift};
  }
  if ((code & 0x7fe0f000u) == 0x1ac02000u)
    return Decoded{.kind = Kind::kVariableShift, .rd = code & 31, .rn = (code >> 5) & 31,
                   .rm = (code >> 16) & 31, .width = code >> 31 ? 64u : 32u,
                   .shift_type = (code >> 10) & 3};
  if (auto x = arm64::DecodeMemoryAccess(code))
    return Decoded{.kind = Kind::kMemory, .immediate = x->offset, .rd = x->reg,
                   .rn = x->base, .rm = x->index, .width = x->opc == 3 ? 32u : 64u,
                   .shift = x->shift, .bytes = 1u << x->size, .extend = x->extend,
                   .store = x->opc == 0, .indexed = x->register_offset, .signed_load = x->opc >= 2};
''' +s[z:]
s=s.replace('    case Op::kInsert16:\n', '    case Op::kNot:\n    case Op::kSignExtend:\n    case Op::kInsert16:\n',1)
s=s.replace('    case Op::kStore:\n      return 2;', '''    case Op::kAnd:
    case Op::kOr:
    case Op::kXor:
    case Op::kShl:
    case Op::kLsr:
    case Op::kAsr:
    case Op::kRor:
    case Op::kMul:
    case Op::kStore:
      return 2;''',1)
a=s.index('      } else if (d.kind == Kind::kImmediate');z=s.index('      } else {\n        if (d.kind == Kind::kCompareBranch)',a)
s=s[:a]+'''      } else if (d.kind == Kind::kMemory) {
        ValueId base = read(d.rn, true, at), offset;
        if (d.indexed) {
          offset = read(d.rm, false, at);
          if (d.extend == 2)
            offset = emit(Node{.op = Op::kAnd, .inputs = {offset, constant(UINT32_MAX, at), kInvalid}, .pc = at});
          else if (d.extend == 6)
            offset = emit(Node{.op = Op::kSignExtend, .inputs = {offset, kInvalid, kInvalid},
                               .pc = at, .immediate = 32});
          if (d.shift)
            offset = emit(Node{.op = Op::kShl, .inputs = {offset, constant(d.shift, at), kInvalid}, .pc = at});
        } else offset = constant(d.immediate, at);
        ValueId address = emit(Node{.op = Op::kAdd, .inputs = {base, offset, kInvalid}, .pc = at});
        ValueId stored = d.store ? read(d.rd, false, at) : kInvalid;
        result = emit(Node{.op = d.store ? Op::kStore : Op::kLoad,
                           .inputs = {address, stored, kInvalid}, .pc = at, .width = uint8_t(d.width),
                           .access_bytes = uint8_t(d.bytes), .signed_load = d.signed_load}, !d.store);
      } else if (d.kind != Kind::kBranch && d.kind != Kind::kCompareBranch) {
        auto binary = [&](Op op, ValueId lhs, ValueId rhs) {
          return emit(Node{.op = op, .inputs = {lhs, rhs, kInvalid}, .pc = at, .width = uint8_t(d.width)});
        };
        auto shift = [&](ValueId input, unsigned kind, unsigned amount) {
          constexpr Op ops[] = {Op::kShl, Op::kLsr, Op::kAsr, Op::kRor};
          return binary(ops[kind], input, constant(amount, at));
        };
        auto extend = [&](ValueId input, unsigned bits) {
          return emit(Node{.op = Op::kSignExtend, .inputs = {input, kInvalid, kInvalid},
                             .pc = at, .immediate = bits, .width = uint8_t(d.width)});
        };
        ValueId lhs = read(d.rn, d.kind == Kind::kImmediate, at);
        if (d.kind == Kind::kBitfield) {
          const unsigned bits = d.shift > d.imms ? d.imms + 1 : d.imms - d.shift + 1;
          const unsigned dest = d.shift > d.imms ? d.width - d.shift : 0;
          const uint64_t mask = bits == 64 ? UINT64_MAX : (uint64_t{1} << bits) - 1;
          ValueId field = d.shift > d.imms ? lhs : shift(lhs, 1, d.shift);
          field = d.opcode == 0 ? extend(field, bits) : binary(Op::kAnd, field, constant(mask, at));
          result = dest ? shift(field, 0, dest) : field;
          if (d.opcode == 1)
            result = binary(Op::kOr, result,
                            binary(Op::kAnd, read(d.rd, false, at), constant(~(mask << dest), at)));
        } else if (d.kind == Kind::kExtract) {
          ValueId low = shift(read(d.rm, false, at), 1, d.shift);
          result = d.shift ? binary(Op::kOr, low, shift(lhs, 0, d.width - d.shift)) : low;
        } else if (d.kind == Kind::kVariableShift) {
          constexpr Op ops[] = {Op::kShl, Op::kLsr, Op::kAsr, Op::kRor};
          result = binary(ops[d.shift_type], lhs, read(d.rm, false, at));
        } else {
          const bool immediate = d.kind == Kind::kImmediate || d.kind == Kind::kLogicalImmediate;
          ValueId rhs = immediate ? constant(d.immediate, at) : read(d.rm, false, at);
          if (d.shift) rhs = shift(rhs, d.shift_type, d.shift);
          if (d.invert)
            rhs = emit(Node{.op = Op::kNot, .inputs = {rhs, kInvalid, kInvalid}, .pc = at, .width = uint8_t(d.width)});
          if (d.kind == Kind::kMultiply) {
            ValueId product = binary(Op::kMul, lhs, rhs);
            result = binary(d.subtract ? Op::kSub : Op::kAdd, read(d.ra, false, at), product);
          } else if (d.kind == Kind::kLogicalImmediate || d.kind == Kind::kLogicalRegister) {
            constexpr Op ops[] = {Op::kAnd, Op::kOr, Op::kXor};
            result = binary(ops[d.opcode], lhs, rhs);
          } else result = binary(d.subtract ? Op::kSub : Op::kAdd, lhs, rhs);
        }
''' +s[z:]
s=s.replace('d.kind == Kind::kImmediate)) state[d.rd] = result;', '(d.kind == Kind::kImmediate || d.kind == Kind::kLogicalImmediate))) state[d.rd] = result;')
s=s.replace('      for (unsigned j = 0; j < InputCount', '''      if (n.op == Op::kSignExtend && (n.immediate == 0 || n.immediate > n.width))
        return "invalid extension width";
      if (n.signed_load && (n.op != Op::kLoad || n.access_bytes * 8 >= n.width))
        return "invalid signed access";
      for (unsigned j = 0; j < InputCount''',1)
a=s.index('        case Op::kLoad:',s.index('ExecuteResult Execute'))
s=s[:a]+'''        case Op::kAnd: result = input(0) & input(1); break;
        case Op::kOr: result = input(0) | input(1); break;
        case Op::kXor: result = input(0) ^ input(1); break;
        case Op::kNot: result = ~input(0); break;
        case Op::kMul: result = input(0) * input(1); break;
        case Op::kSignExtend: {
          const uint64_t sign = uint64_t{1} << (n.immediate - 1);
          result = ((input(0) & (sign | (sign - 1))) ^ sign) - sign;
          break;
        }
        case Op::kShl:
        case Op::kLsr:
        case Op::kAsr:
        case Op::kRor: {
          const unsigned amount = input(1) & (n.width - 1);
          const uint64_t mask = n.width == 64 ? UINT64_MAX : UINT32_MAX;
          const uint64_t v = input(0) & mask;
          if (n.op == Op::kShl) result = v << amount;
          else if (n.op == Op::kLsr) result = v >> amount;
          else if (n.op == Op::kRor) result = amount ? (v >> amount) | (v << (n.width - amount)) : v;
          else {
            result = v >> amount;
            if (amount && (v & (uint64_t{1} << (n.width - 1)))) result |= mask << (n.width - amount);
          }
          break;
        }
''' +s[a:]
s=s.replace('          values[n.memory_out] =', '''          if (n.op == Op::kLoad && n.signed_load) {
            const uint64_t sign = uint64_t{1} << (8 * n.access_bytes - 1);
            result = (result ^ sign) - sign;
          }
          values[n.memory_out] =''')
p.write_text(s)
