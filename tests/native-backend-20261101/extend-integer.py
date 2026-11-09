from pathlib import Path
import shutil,json
b=Path(__file__).parent;s=b/'source'
for n in json.loads((b/'files.json').read_text()):
 p=b/'checkpoint-native17'/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(s/n,p)
p=s/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';x=p.read_text().replace('  kMul,','''  kMul,
  kMulHighSigned,
  kMulHighUnsigned,
  kSignedDivide,
  kUnsignedDivide,
  kReverseBits,
  kReverseBytes,
  kCountLeadingZeros,
  kCountLeadingSigns,
  kPcAddress,''').replace('kSemanticVersion = 5','kSemanticVersion = 6');p.write_text(x)
p=s/'optimizing_translator/region_ir.cc';x=p.read_text().replace('#include <algorithm>','#include <algorithm>\n#include <bit>')
x=x.replace('  kMultiply,','  kMultiply,\n  kMultiplyLong,\n  kMultiplyHigh,\n  kDivide,\n  kUnary,\n  kPcAddress,')
x=x.replace('  bool set_flags = false;','  bool set_flags = false, writeback = false, postindex = false;')
a=x.index('  if ((code & 0x7fe00000u) == 0x1b000000u)')
x=x[:a]+'''  if ((code & 0xff600000u) == 0x9b200000u)
    return Decoded{.kind = Kind::kMultiplyLong, .rd = code & 31, .rn = (code >> 5) & 31,
                   .rm = (code >> 16) & 31, .opcode = (code >> 23) & 1,
                   .ra = (code >> 10) & 31, .subtract = bool(code & (1u << 15))};
  if ((code & 0xffe0fc00u) == 0x9b407c00u || (code & 0xffe0fc00u) == 0x9bc07c00u)
    return Decoded{.kind = Kind::kMultiplyHigh, .rd = code & 31, .rn = (code >> 5) & 31,
                   .rm = (code >> 16) & 31, .opcode = (code >> 23) & 1};
  if ((code & 0x7fe0f800u) == 0x1ac00800u)
    return Decoded{.kind = Kind::kDivide, .rd = code & 31, .rn = (code >> 5) & 31,
                   .rm = (code >> 16) & 31, .width = code >> 31 ? 64u : 32u,
                   .opcode = (code >> 10) & 1};
  if ((code & 0x7fff0000u) == 0x5ac00000u) {
    const unsigned opcode = (code >> 10) & 63;
    if (opcode > 5 || (opcode == 3 && !(code >> 31))) return std::nullopt;
    return Decoded{.kind = Kind::kUnary, .rd = code & 31, .rn = (code >> 5) & 31,
                   .width = code >> 31 ? 64u : 32u, .opcode = opcode};
  }
  if ((code & 0x1f000000u) == 0x10000000u) {
    const uint64_t imm = (((code >> 5) & 0x7ffffu) << 2) | ((code >> 29) & 3);
    const unsigned shift = code >> 31 ? 12 : 0;
    return Decoded{.kind = Kind::kPcAddress,
                   .immediate = ((imm ^ 0x100000u) - 0x100000u) << shift,
                   .rd = code & 31, .shift = shift};
  }
''' + x[a:]
a=x.index('  if (auto x = arm64::DecodeMemoryAccess(code))')
x=x[:a]+'''  // Ordinary pre/post-index accesses. Reject constrained-unpredictable base
  // overlaps; do not silently pick a writeback ordering for those encodings.
  if ((code & 0x3f200400u) == 0x38000400u) {
    const unsigned size = code >> 30, opc = (code >> 22) & 3;
    if ((opc == 2 && size == 3) || (opc == 3 && size >= 2) ||
        (((code >> 5) & 31) != 31 && ((code >> 5) & 31) == (code & 31))) return std::nullopt;
    return Decoded{.kind = Kind::kMemory,
                   .immediate = uint64_t{((code >> 12) & 511) ^ 256} - 256,
                   .rd = code & 31, .rn = (code >> 5) & 31,
                   .width = opc == 3 ? 32u : 64u, .bytes = 1u << size,
                   .store = opc == 0, .signed_load = opc >= 2,
                   .writeback = true, .postindex = !(code & (1u << 11))};
  }
''' + x[a:]
x=x.replace('    case Op::kConstant:\n      return 0;', '    case Op::kConstant:\n    case Op::kPcAddress:\n      return 0;')
x=x.replace('    case Op::kCondition:\n    case Op::kLogicalFlags:', '''    case Op::kReverseBits:
    case Op::kReverseBytes:
    case Op::kCountLeadingZeros:
    case Op::kCountLeadingSigns:
    case Op::kCondition:
    case Op::kLogicalFlags:''',1)
x=x.replace('    case Op::kMul:\n    case Op::kUlt:', '''    case Op::kMul:
    case Op::kMulHighSigned:
    case Op::kMulHighUnsigned:
    case Op::kSignedDivide:
    case Op::kUnsignedDivide:
    case Op::kUlt:''',1)
x=x.replace('      } else if (d.kind == Kind::kMemory) {', '''      } else if (d.kind == Kind::kPcAddress) {
        result = emit(Node{.op = Op::kPcAddress, .pc = at, .immediate = d.immediate,
                           .shift = uint8_t(d.shift)});
      } else if (d.kind == Kind::kMemory) {''',1)
x=x.replace('        ValueId stored = d.store ? read(d.rd, false, at) : kInvalid;', '''        ValueId updated_base = address;
        if (d.postindex) address = base;
        ValueId stored = d.store ? read(d.rd, false, at) : kInvalid;''',1)
x=x.replace('                      !d.store);\n      } else if (!IsBranch(d.kind))', '''                      !d.store);
        if (d.writeback) state[d.rn] = updated_base;
      } else if (!IsBranch(d.kind))''',1)
x=x.replace('        if (d.kind == Kind::kConditionalSelect) {', '''        if (d.kind == Kind::kDivide || d.kind == Kind::kMultiplyHigh) {
          Op op = d.kind == Kind::kDivide
                      ? (d.opcode ? Op::kSignedDivide : Op::kUnsignedDivide)
                      : (d.opcode ? Op::kMulHighUnsigned : Op::kMulHighSigned);
          result = binary(op, lhs, read(d.rm, false, at));
        } else if (d.kind == Kind::kUnary) {
          constexpr Op ops[] = {Op::kReverseBits, Op::kReverseBytes, Op::kReverseBytes,
                               Op::kReverseBytes, Op::kCountLeadingZeros, Op::kCountLeadingSigns};
          result = emit(Node{.op = ops[d.opcode], .inputs = {lhs, kInvalid, kInvalid}, .pc = at,
                             .immediate = d.opcode >= 1 && d.opcode <= 3 ? 8u << d.opcode : 0,
                             .width = uint8_t(d.width)});
        } else if (d.kind == Kind::kMultiplyLong) {
          ValueId rhs = read(d.rm, false, at);
          lhs = d.opcode ? binary(Op::kAnd, lhs, constant(UINT32_MAX, at)) : extend(lhs, 32);
          rhs = d.opcode ? binary(Op::kAnd, rhs, constant(UINT32_MAX, at)) : extend(rhs, 32);
          result = binary(d.subtract ? Op::kSub : Op::kAdd, read(d.ra, false, at), binary(Op::kMul, lhs, rhs));
        } else if (d.kind == Kind::kConditionalSelect) {''',1)
x=x.replace('      if (n.op == Op::kCondition &&', '''      if (n.op == Op::kPcAddress && (n.width != 64 || (n.shift != 0 && n.shift != 12)))
        return "invalid PC address";
      if ((n.op == Op::kMulHighSigned || n.op == Op::kMulHighUnsigned) && n.width != 64)
        return "invalid high multiply width";
      if (n.op == Op::kReverseBytes &&
          ((n.immediate != 16 && n.immediate != 32 && n.immediate != 64) || n.immediate > n.width))
        return "invalid reverse group";
      if (n.op == Op::kCondition &&''',1)
a=x.index('        case Op::kSignExtend: {',x.index('ExecuteResult Execute'))
x=x[:a]+'''        case Op::kMulHighUnsigned:
          result = (__uint128_t{input(0)} * input(1)) >> 64;
          break;
        case Op::kMulHighSigned:
          result = static_cast<__uint128_t>(__int128_t{std::bit_cast<int64_t>(input(0))} *
                                            std::bit_cast<int64_t>(input(1))) >> 64;
          break;
        case Op::kSignedDivide:
        case Op::kUnsignedDivide: {
          const uint64_t mask = n.width == 32 ? UINT32_MAX : UINT64_MAX;
          const uint64_t a = input(0) & mask, b = input(1) & mask;
          const bool neg_a = n.op == Op::kSignedDivide && (a >> (n.width - 1));
          const bool neg_b = n.op == Op::kSignedDivide && (b >> (n.width - 1));
          const uint64_t mag_a = neg_a ? (-a & mask) : a, mag_b = neg_b ? (-b & mask) : b;
          result = mag_b ? mag_a / mag_b : 0;
          if (neg_a != neg_b) result = -result;
          break;
        }
        case Op::kReverseBits:
          for (unsigned i = 0; i < n.width; ++i) result |= ((input(0) >> i) & 1) << (n.width - 1 - i);
          break;
        case Op::kReverseBytes:
          for (unsigned i = 0; i < n.width; i += 8) {
            unsigned target = (i / n.immediate) * n.immediate + n.immediate - 8 - i % n.immediate;
            result |= ((input(0) >> i) & 255) << target;
          }
          break;
        case Op::kCountLeadingZeros:
        case Op::kCountLeadingSigns: {
          const uint64_t mask = n.width == 32 ? UINT32_MAX : UINT64_MAX;
          uint64_t v = input(0) & mask;
          if (n.op == Op::kCountLeadingSigns && (v >> (n.width - 1))) v ^= mask;
          result = std::countl_zero(v) - (64 - n.width);
          if (n.op == Op::kCountLeadingSigns) --result;
          break;
        }
        case Op::kPcAddress:
          result = (n.shift ? n.pc & ~uint64_t{4095} : n.pc) + n.immediate;
          break;
''' + x[a:];p.write_text(x)
p=s/'lite_translator/arm64_to_loongarch64/unified_native.cc';x=p.read_text()
a=x.index('    } else if (n.op == Op::kAddFlags')
x=x[:a]+'''    } else if (n.op == Op::kPcAddress) {
      as_.AddiD(dst, A::s7, n.pc - region_.source_begin);
      if (n.shift) {
        as_.SrliD(dst, dst, 12);
        as_.SlliD(dst, dst, 12);
      }
      as_.LiOptimized(A::t1, n.immediate);
      as_.AddD(dst, dst, A::t1);
    } else if (n.op == Op::kReverseBits || n.op == Op::kReverseBytes ||
               n.op == Op::kCountLeadingZeros || n.op == Op::kCountLeadingSigns) {
      R input = Input(n.inputs[0], A::t0);
      if (n.op == Op::kReverseBits) {
        if (n.width == 64) as_.BitrevD(dst, input); else as_.BitrevW(dst, input);
      } else if (n.op == Op::kReverseBytes) {
        if (n.immediate == 16) as_.Revb4H(dst, input);
        if (n.immediate == 32) as_.Revb2W(dst, input);
        if (n.immediate == 64) as_.RevbD(dst, input);
      } else {
        if (n.op == Op::kCountLeadingSigns) {
          if (n.width == 64) as_.SraiD(A::t1, input, 63);
          else { as_.SlliD(A::t1, input, 32); as_.SraiD(A::t1, A::t1, 63); }
          as_.Xor(A::t0, input, A::t1); input = A::t0;
        }
        if (n.width == 64) as_.ClzD(dst, input); else as_.ClzW(dst, input);
        if (n.op == Op::kCountLeadingSigns) as_.AddiD(dst, dst, -1);
      }
    } else if (n.op == Op::kSignedDivide || n.op == Op::kUnsignedDivide) {
      Read(*plan_.locations[n.inputs[0]], A::t0);
      Read(*plan_.locations[n.inputs[1]], A::t1);
      const bool sign = n.op == Op::kSignedDivide;
      if (n.width == 32) {
        if (sign) {
          as_.SlliD(A::t0, A::t0, 32); as_.SraiD(A::t0, A::t0, 32);
          as_.SlliD(A::t1, A::t1, 32); as_.SraiD(A::t1, A::t1, 32);
        } else { as_.BstrpickD(A::t0, A::t0, 31, 0); as_.BstrpickD(A::t1, A::t1, 31, 0); }
      }
      auto* zero = as_.MakeLabel(); auto* done = as_.MakeLabel();
      as_.Beq(A::t1, A::zero, *zero);
      if (sign && n.width == 64) {
        // Bypass every divisor -1, including INT64_MIN / -1. No third
        // scratch register or host overflow behavior is required.
        auto* divide = as_.MakeLabel();
        as_.AddiD(A::t1, A::t1, 1);
        as_.Bne(A::t1, A::zero, *divide);
        as_.SubD(dst, A::zero, A::t0); as_.B(*done);
        as_.Bind(divide); as_.AddiD(A::t1, A::t1, -1);
      }
      if (sign) as_.DivD(dst, A::t0, A::t1); else as_.DivDU(dst, A::t0, A::t1);
      as_.B(*done); as_.Bind(zero); as_.Move(dst, A::zero); as_.Bind(done);
''' + x[a:]
x=x.replace('          case Op::kMul:\n            as_.MulD(dst, lhs, rhs);\n            break;', '''          case Op::kMul:
            as_.MulD(dst, lhs, rhs);
            break;
          case Op::kMulHighSigned:
            as_.MulhD(dst, lhs, rhs);
            break;
          case Op::kMulHighUnsigned:
            as_.MulhDU(dst, lhs, rhs);
            break;''');p.write_text(x)
