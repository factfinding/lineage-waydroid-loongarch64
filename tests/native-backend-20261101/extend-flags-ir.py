from pathlib import Path
p=Path(__file__).parent/'source/optimizing_translator/region_ir.cc';s=p.read_text()
s=s.replace('  kCompareBranch\n','  kCompareBranch,\n  kConditionalBranch,\n  kTestBranch,\n  kCarry,\n  kExtended,\n  kConditionalSelect,\n  kConditionalCompare\n')
s=s.replace('bool invert = false, indexed = false, signed_load = false;', 'bool invert = false, indexed = false, signed_load = false;\n  bool set_flags = false;\n  unsigned condition = 0;')
s=s.replace('if (auto x = arm64::DecodeAddSubImmediate(code); x && !x->set_flags)', 'if (auto x = arm64::DecodeAddSubImmediate(code))')
s=s.replace('.subtract = x->is_sub};', '.subtract = x->is_sub, .set_flags = x->set_flags};')
s=s.replace('if (auto x = arm64::DecodeShiftedRegister(code, false); x && !x->set_flags)', 'if (auto x = arm64::DecodeShiftedRegister(code, false))')
s=s.replace('.subtract = bool(code & (1u << 30))};', '.subtract = bool(code & (1u << 30)), .set_flags = x->set_flags};',1)
s=s.replace('if (auto x = arm64::DecodeShiftedRegister(code, true); x && !x->set_flags)', 'if (auto x = arm64::DecodeShiftedRegister(code, true))')
s=s.replace('.invert = x->invert};', '.invert = x->invert, .set_flags = x->set_flags};')
s=s.replace('if ((code & 0x1f800000u) == 0x12000000u && ((code >> 29) & 3) != 3)', 'if ((code & 0x1f800000u) == 0x12000000u)')
s=s.replace('.opcode = (code >> 29) & 3};', '.opcode = (code >> 29) & 3, .set_flags = ((code >> 29) & 3) == 3};',1)
a=s.index('  if ((code & 0x7fe00000u) == 0x1b000000u)')
s=s[:a]+'''  if ((code & 0x1fe00000u) == 0x0b200000u) {
    const unsigned shift = (code >> 10) & 7;
    if (shift > 4) return std::nullopt;
    return Decoded{.kind = Kind::kExtended, .rd = code & 31, .rn = (code >> 5) & 31,
                   .rm = (code >> 16) & 31, .width = code >> 31 ? 64u : 32u,
                   .shift = shift, .extend = (code >> 13) & 7,
                   .subtract = bool(code & (1u << 30)), .set_flags = bool(code & (1u << 29))};
  }
  if ((code & 0x1fe0fc00u) == 0x1a000000u)
    return Decoded{.kind = Kind::kCarry, .rd = code & 31, .rn = (code >> 5) & 31,
                   .rm = (code >> 16) & 31, .width = code >> 31 ? 64u : 32u,
                   .subtract = bool(code & (1u << 30)), .set_flags = bool(code & (1u << 29))};
  if ((code & 0x3fe00800u) == 0x1a800000u)
    return Decoded{.kind = Kind::kConditionalSelect, .rd = code & 31, .rn = (code >> 5) & 31,
                   .rm = (code >> 16) & 31, .width = code >> 31 ? 64u : 32u,
                   .opcode = (((code >> 30) & 1) << 1) | ((code >> 10) & 1),
                   .condition = (code >> 12) & 15};
  if ((code & 0x3fe00410u) == 0x3a400000u)
    return Decoded{.kind = Kind::kConditionalCompare, .immediate = code & 15,
                   .rn = (code >> 5) & 31, .rm = (code >> 16) & 31,
                   .width = code >> 31 ? 64u : 32u, .subtract = bool(code & (1u << 30)),
                   .indexed = bool(code & (1u << 11)), .condition = (code >> 12) & 15};
''' +s[a:]
a=s.index('  return std::nullopt;\n}\nbool IsMemory')
s=s[:a]+'''  if ((code & 0xff000010u) == 0x54000000u) {
    uint64_t imm = (code >> 5) & 0x7ffff;
    return Decoded{.kind = Kind::kConditionalBranch,
                   .target = pc + ((imm ^ 0x40000u) - 0x40000u) * 4,
                   .condition = code & 15};
  }
  if ((code & 0x7e000000u) == 0x36000000u) {
    uint64_t imm = (code >> 5) & 0x3fff;
    return Decoded{.kind = Kind::kTestBranch,
                   .target = pc + ((imm ^ 0x2000u) - 0x2000u) * 4,
                   .rn = code & 31, .shift = ((code >> 26) & 32) | ((code >> 19) & 31),
                   .nonzero = bool(code & (1u << 24))};
  }
''' +s[a:]
s=s.replace('bool IsMemory(Op op) {', '''bool IsBranch(Kind kind) {
  return kind == Kind::kBranch || kind == Kind::kCompareBranch ||
         kind == Kind::kConditionalBranch || kind == Kind::kTestBranch;
}
bool IsMemory(Op op) {''')
s=s.replace('    case Op::kConstant:\n      return 0;', '    case Op::kSelect:\n      return 3;\n    case Op::kConstant:\n      return 0;',1)
s=s.replace('    case Op::kStore:\n      return 2;', '    case Op::kUlt:\n    case Op::kEqual:\n    case Op::kStore:\n      return 2;',1)
s=s.replace('if (d->kind == Kind::kBranch || d->kind == Kind::kCompareBranch)', 'if (IsBranch(d->kind))')
a=s.index('      ValueId result = kInvalid;')
s=s[:a]+'''      // Pure flag expressions are SSA values too. Keeping their bits explicit
      // lets allocation discard overwritten flags and unrelated bit computations.
      auto raw = [&](Op op, ValueId lhs, ValueId rhs) {
        return emit(Node{.op = op, .inputs = {lhs, rhs, kInvalid}, .pc = at});
      };
      auto imm = [&](Op op, ValueId lhs, uint64_t rhs) { return raw(op, lhs, constant(rhs, at)); };
      auto bit = [&](ValueId v, unsigned index) { return imm(Op::kAnd, imm(Op::kLsr, v, index), 1); };
      auto invert = [&](ValueId v) { return imm(Op::kXor, v, 1); };
      auto select = [&](ValueId condition, ValueId yes, ValueId no, unsigned width = 64) {
        return emit(Node{.op = Op::kSelect, .inputs = {condition, yes, no}, .pc = at, .width = uint8_t(width)});
      };
      auto condition = [&](unsigned cc) {
        ValueId flags = state[kNzcvSlot], test;
        switch (cc >> 1) {
          case 0: test = bit(flags, 2); break;
          case 1: test = bit(flags, 1); break;
          case 2: test = bit(flags, 3); break;
          case 3: test = bit(flags, 0); break;
          case 4: test = raw(Op::kAnd, bit(flags, 1), invert(bit(flags, 2))); break;
          case 5: test = raw(Op::kEqual, bit(flags, 3), bit(flags, 0)); break;
          case 6: test = raw(Op::kAnd, raw(Op::kEqual, bit(flags, 3), bit(flags, 0)), invert(bit(flags, 2))); break;
          default: test = constant(1, at); break;  // AL and NV both hold.
        }
        return (cc & 1) && cc != 15 ? invert(test) : test;
      };
      auto normalize = [&](ValueId v) { return d.width == 64 ? v : imm(Op::kAnd, v, UINT32_MAX); };
      auto flags = [&](ValueId lhs, ValueId rhs, ValueId result, ValueId carry, bool logical) {
        ValueId n = bit(result, d.width - 1), z = raw(Op::kEqual, result, constant(0, at));
        ValueId c = constant(0, at), v = c;
        if (!logical) {
          lhs = normalize(lhs); rhs = normalize(rhs);
          if (carry != kInvalid) {
            // ADC/SBC saturated limbs need the equal-and-carry term: adding
            // carry to RHS first would lose its carry when RHS is all ones.
            ValueId other = d.subtract ? rhs : result;
            ValueId order = d.subtract ? raw(Op::kUlt, rhs, lhs) : raw(Op::kUlt, result, lhs);
            c = raw(Op::kOr, order, raw(Op::kAnd, raw(Op::kEqual, other, lhs), carry));
          } else c = d.subtract ? invert(raw(Op::kUlt, lhs, rhs)) : raw(Op::kUlt, result, lhs);
          ValueId signs = raw(Op::kXor, lhs, rhs);
          if (!d.subtract) signs = imm(Op::kXor, signs, UINT64_MAX);
          v = bit(raw(Op::kAnd, signs, raw(Op::kXor, lhs, result)), d.width - 1);
        }
        return raw(Op::kOr, raw(Op::kOr, imm(Op::kShl, n, 3), imm(Op::kShl, z, 2)),
                   raw(Op::kOr, imm(Op::kShl, c, 1), v));
      };
''' +s[a:]
s=s.replace('} else if (d.kind != Kind::kBranch && d.kind != Kind::kCompareBranch) {', '} else if (!IsBranch(d.kind)) {')
s=s.replace('ValueId lhs = read(d.rn, d.kind == Kind::kImmediate, at);', 'ValueId lhs = read(d.rn, d.kind == Kind::kImmediate || d.kind == Kind::kExtended, at);')
s=s.replace('''        if (d.kind == Kind::kBitfield) {''','''        if (d.kind == Kind::kConditionalSelect) {
          ValueId rhs = read(d.rm, false, at);
          if (d.opcode & 2) rhs = binary(Op::kXor, rhs, constant(UINT64_MAX, at));
          if (d.opcode & 1) rhs = binary(Op::kAdd, rhs, constant(1, at));
          result = select(condition(d.condition), lhs, rhs, d.width);
        } else if (d.kind == Kind::kConditionalCompare) {
          ValueId test = condition(d.condition);
          ValueId rhs = d.indexed ? constant(d.rm, at) : read(d.rm, false, at);
          ValueId arithmetic = binary(d.subtract ? Op::kSub : Op::kAdd, lhs, rhs);
          state[kNzcvSlot] = select(test, flags(lhs, rhs, arithmetic, kInvalid, false), constant(d.immediate, at));
        } else if (d.kind == Kind::kBitfield) {''')
s=s.replace('''          if (d.shift) rhs = shift(rhs, d.shift_type, d.shift);''','''          if (d.kind == Kind::kExtended) {
            const unsigned bits = std::min(d.width, 8u << (d.extend & 3));
            if (d.extend & 4) rhs = extend(rhs, bits);
            else if (bits < 64) rhs = binary(Op::kAnd, rhs, constant((uint64_t{1} << bits) - 1, at));
          }
          if (d.shift) rhs = shift(rhs, d.shift_type, d.shift);''')
s=s.replace('''            result = binary(ops[d.opcode], lhs, rhs);
          } else
            result = binary(d.subtract ? Op::kSub : Op::kAdd, lhs, rhs);''','''            result = binary(ops[d.opcode == 3 ? 0 : d.opcode], lhs, rhs);
            if (d.set_flags) state[kNzcvSlot] = flags(lhs, rhs, result, kInvalid, true);
          } else {
            ValueId carry = d.kind == Kind::kCarry ? bit(state[kNzcvSlot], 1) : kInvalid;
            result = binary(d.subtract ? Op::kSub : Op::kAdd, lhs, rhs);
            if (carry != kInvalid)
              result = binary(d.subtract ? Op::kSub : Op::kAdd, result, d.subtract ? invert(carry) : carry);
            if (d.set_flags) state[kNzcvSlot] = flags(lhs, rhs, result, carry, false);
          }''')
s=s.replace('''        if (d.kind == Kind::kCompareBranch) {''','''        if (d.kind == Kind::kConditionalBranch) {
          block.condition = condition(d.condition);
          block.successors.push_back(edge(at + 4, state));
          block.successors.push_back(edge(d.target, state));
        } else if (d.kind == Kind::kCompareBranch || d.kind == Kind::kTestBranch) {''')
s=s.replace('''          block.condition_width = d.width;
          block.successors.push_back''','''          if (d.kind == Kind::kTestBranch) block.condition = bit(block.condition, d.shift);
          block.condition_width = d.width;
          block.successors.push_back''')
s=s.replace('(d.rd != 31 || (d.kind == Kind::kImmediate || d.kind == Kind::kLogicalImmediate))', '(d.rd != 31 || (!d.set_flags && (d.kind == Kind::kImmediate || d.kind == Kind::kExtended || d.kind == Kind::kLogicalImmediate)))')
a=s.index('        case Op::kAnd:',s.index('ExecuteResult Execute'))
s=s[:a]+'''        case Op::kUlt:
        case Op::kEqual: {
          const uint64_t mask = n.width == 32 ? UINT32_MAX : UINT64_MAX;
          result = n.op == Op::kUlt ? (input(0) & mask) < (input(1) & mask)
                                    : (input(0) & mask) == (input(1) & mask);
          break;
        }
        case Op::kSelect: result = input(0) ? input(1) : input(2); break;
''' +s[a:]
p.write_text(s)
