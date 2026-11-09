from pathlib import Path
import json
root=Path(__file__).parent/'source'
def edit(name,fn):
 p=root/name;p.write_text(fn(p.read_text()))
def rep(s,a,b):
 assert a in s,a[:100];return s.replace(a,b)
h='optimizing_translator/include/berberis/optimizing_translator/region_ir.h'
s=(root/h).read_text()
s=rep(s,'constexpr unsigned kMemorySlot', 'constexpr unsigned kFpcrSlot = 65, kFpsrSlot = 66;\nconstexpr unsigned kMemorySlot')
s=rep(s,'enum class Op : uint8_t {','''// Explicit FP semantics, independent of guest register numbers/encodings.
// Numerical and sticky-status results are separate SSA values.
enum class FpOperation : uint8_t {
  kNone, kAbs, kNeg, kEq, kGt, kGe, kLt, kLe, kAbsDiff, kMul,
  kNegMul, kAdd, kSub, kFma, kFms, kSqrt, kMax, kMin, kMaxNum, kMinNum
};
struct FpDescriptor {
  FpOperation operation = FpOperation::kNone;
  uint8_t lanes = 1, element = 0;
  bool absolute = false, zero = false, indexed = false, pair = false;
  bool operator==(const FpDescriptor&) const = default;
};
enum class Op : uint8_t {''')
s=rep(s,'  kVectorSplat,','  kVectorSplat,\n  kFloat,')
s=rep(s,'op == Op::kVectorSplat ? Type::kV128','op == Op::kVectorSplat || op == Op::kFloat ? Type::kV128')
s=rep(s,'  bool signed_load = false;\n};','''  bool signed_load = false;
  FpDescriptor fp{};
  ValueId fpcr_in = kInvalid, fpsr_in = kInvalid, fpsr_out = kInvalid;
};
constexpr std::array<ValueId, 5> Inputs(const Node& n) {
  return {n.inputs[0], n.inputs[1], n.inputs[2], n.fpcr_in, n.fpsr_in};
}''')
s=rep(s,'kSemanticVersion = 10','kSemanticVersion = 11')
s=rep(s,'kBudget, kInvalidIR };','kBudget, kInvalidIR, kUnsupportedFloatingPoint };')
s=rep(s,'// replacement for Lite and never called by the runtime dispatch path.','''// replacement for Lite and never called by the runtime dispatch path.
// FP arithmetic is validated with external ARM/QEMU oracle data in native tests.
// This integer/bit reference rejects FP regions BEFORE executing any effects;
// it must never silently approximate FP flags/NaNs using host C++ arithmetic.''')
(root/h).write_text(s)
p=root/'optimizing_translator/region_ir.cc';s=p.read_text()
s=rep(s,'#include "berberis/decoder/arm64/memory_accesses.h"','#include "berberis/decoder/arm64/memory_accesses.h"\n#include "berberis/decoder/arm64/math_fp.h"')
s=rep(s,'  kVectorCopy,','  kVectorCopy,\n  kFloat,')
s=rep(s,'  unsigned condition = 0;','  unsigned condition = 0;\n  FpDescriptor fp{};')
# Define safe semantic mapping; no opaque guest opcode stored in IR.
ops='Abs Neg Eq Gt Ge Lt Le AbsDiff Mul NegMul Add Sub Fma Fms Sqrt Max Min MaxNum MinNum'.split()
mapping='\n'.join(f'    case arm64::MathFpOp::k{x}: return FpOperation::k{x};' for x in ops)
s=rep(s,'std::optional<Decoded> Decode(uint32_t code, uint64_t pc) {',f'''FpOperation FloatOperation(arm64::MathFpOp op) {{
  switch (op) {{
{mapping}
    default: return FpOperation::kNone;
  }}
}}
std::optional<Decoded> Decode(uint32_t code, uint64_t pc) {{
  auto fp = arm64::DecodeMathFp(code);
  // Ordinary SIMD binary arithmetic has a separate legacy decode path.
  if ((code & 0xbfa0fc00u) == 0x2e20dc00u) fp.op = arm64::MathFpOp::kMul;
  if ((code & 0xbfa0fc00u) == 0x0e20d400u) fp.op = arm64::MathFpOp::kAdd;
  if ((code & 0xbfa0fc00u) == 0x0ea0d400u) fp.op = arm64::MathFpOp::kSub;
  // Scalar S/D binary operations. Division and FP16 are not admitted here.
  if ((code & 0xff200c00u) == 0x1e200800u && ((code >> 22) & 3) < 2) {{
    constexpr arm64::MathFpOp binary[] = {{arm64::MathFpOp::kMul, arm64::MathFpOp::kNone,
      arm64::MathFpOp::kAdd, arm64::MathFpOp::kSub, arm64::MathFpOp::kMax,
      arm64::MathFpOp::kMin, arm64::MathFpOp::kMaxNum, arm64::MathFpOp::kMinNum,
      arm64::MathFpOp::kNegMul}};
    const unsigned op = (code >> 12) & 15;
    fp.op = op < std::size(binary) ? binary[op] : arm64::MathFpOp::kNone;
  }}
  if ((code & 0xffbffc00u) == 0x1e21c000u) fp.op = arm64::MathFpOp::kSqrt;
  const auto operation = FloatOperation(fp.op);
  if (operation != FpOperation::kNone && !fp.general &&
      ((code & (1u << 28)) || fp.width != 64 || (code & (1u << 30))))
    return Decoded{{.kind = Kind::kFloat, .rd = fp.rd, .rn = fp.rn, .rm = fp.rm,
      .width = fp.width, .vector = true,
      .fp = {{operation, uint8_t(fp.lanes), uint8_t(fp.element), fp.absolute,
             fp.zero, fp.indexed, fp.pair}}}};
''')
s=rep(s,'    case Op::kSelect:\n      return 3;','    case Op::kSelect:\n    case Op::kFloat:\n      return 3;')
s=rep(s,'      if (HasMemoryEffect(node.op)) {','''      if (node.op == Op::kFloat) {
        node.fpsr_out = value(Type::kI64, b, block.nodes.size());
        state[kFpsrSlot] = node.fpsr_out;
      }
      if (HasMemoryEffect(node.op)) {''')
s=rep(s,'      } else if (d.kind == Kind::kVectorCopy) {','''      } else if (d.kind == Kind::kFloat) {
        result = emit(Node{.op = Op::kFloat,
                           .inputs = {state[32 + d.rn], state[32 + d.rm], state[32 + d.rd]},
                           .pc = at, .width = uint8_t(d.width), .fp = d.fp,
                           .fpcr_in = state[kFpcrSlot], .fpsr_in = state[kFpsrSlot]});
      } else if (d.kind == Kind::kVectorCopy) {''')
s=rep(s,'((n.op == Op::kVectorStore && j == 1) ||','((n.op == Op::kFloat) || (n.op == Op::kVectorStore && j == 1) ||')
s=rep(s,'      if (HasMemoryEffect(n.op)) {','''      if (n.op == Op::kFloat) {
        const auto& f = n.fp;
        if (f.operation == FpOperation::kNone || f.operation > FpOperation::kMinNum ||
            (f.lanes != 1 && f.lanes != 2 && f.lanes != 4) || f.lanes * n.width > 128 ||
            f.element >= 128 / n.width || (!f.indexed && f.element) ||
            n.immediate || n.shift || n.access_bytes ||
            (f.pair && (f.indexed || f.zero || f.absolute ||
              (f.operation != FpOperation::kAdd && f.operation != FpOperation::kMax &&
               f.operation != FpOperation::kMin && f.operation != FpOperation::kMaxNum &&
               f.operation != FpOperation::kMinNum)))) return "invalid FP semantics";
        if (!use(n.fpcr_in, Type::kI64) || !use(n.fpsr_in, Type::kI64))
          return "unavailable FP environment";
        if (!define(n.fpsr_out, Type::kI64, b, i)) return "invalid FP status result";
        available[n.fpsr_out] = true;
      } else if (n.fp != FpDescriptor{} || n.fpcr_in != kInvalid ||
                 n.fpsr_in != kInvalid || n.fpsr_out != kInvalid) return "FP effect on non-FP node";
      if (HasMemoryEffect(n.op)) {''')
s=rep(s,'  std::vector<Bits> values(r.values.size());','''  for (const auto& b : r.blocks)
    for (const auto& n : b.nodes)
      if (n.op == Op::kFloat) return {ExecuteStatus::kUnsupportedFloatingPoint};
  std::vector<Bits> values(r.values.size());''')
s=rep(s,'        case Op::kConstant:\n          result', '        case Op::kFloat:\n          return {ExecuteStatus::kUnsupportedFloatingPoint};\n        case Op::kConstant:\n          result')
p.write_text(s)
p=root/'optimizing_translator/native_allocation.cc';s=p.read_text()
s=rep(s,'(i->output != kInvalid && live[i->output])','(i->output != kInvalid && live[i->output]) ||\n          (i->fpsr_out != kInvalid && live[i->fpsr_out])')
s=rep(s,'for (auto input : i->inputs)', 'for (auto input : Inputs(*i))')
s=rep(s,'HasMemoryEffect(n.op) || live[n.output]', 'HasMemoryEffect(n.op) || live[n.output] ||\n          (n.fpsr_out != kInvalid && live[n.fpsr_out])')
s=rep(s,'for (auto v : n.inputs)', 'for (auto v : Inputs(n))')
s=rep(s,'(s < 32 || s == kNzcvSlot)', '(s < 32 || s >= kNzcvSlot)')
s=rep(s,'!HasMemoryEffect(n.op) && !live[n.output]', '!HasMemoryEffect(n.op) && !live[n.output] &&\n          (n.fpsr_out == kInvalid || !live[n.fpsr_out])')
s=rep(s,'      if (n.output == kInvalid) continue;', '''      if (n.fpsr_out != kInvalid && last[n.fpsr_out] >= 0) allocate(n.fpsr_out, i);
      if (n.output == kInvalid) continue;''')
p.write_text(s)
print('IR dual FP results and allocation added')
