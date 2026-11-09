from pathlib import Path
root=Path(__file__).parent/'source'
old=(Path(__file__).parent/'checkpoint-native27/lite_translator/arm64_to_loongarch64/lite_translate_region.cc').read_text()
helpers=old[old.index('  static bool MathFpCompare('):old.index('  void EmitMathFpLane(')]
lane=old[old.index('  void EmitMathFpLane('):old.index('  // Common S-vector arithmetic stays in LSX.')]
scale=old[old.index('  void ScaleFixedConversion('):old.index('  bool TranslateSshll4S(')]
table=old[old.index('constexpr auto MakeArmRsqrtEstimate()'):old.index('struct XRegisterUsage')]
table=table.replace('MakeArmRsqrtEstimate','MakePreciseFpRsqrtEstimate').replace('kArmRsqrtEstimate','kPreciseFpRsqrtEstimate').replace('alignas(16) constexpr auto','alignas(16) inline constexpr auto')
helpers=helpers.replace('kArmRsqrtEstimate','kPreciseFpRsqrtEstimate')
lane=lane.replace('  void EmitMathFpLane(const MathFpInsn& x) {','  void Emit(const MathFpInsn& x) {\n    CHECK(Supports(x.op));')
ops='Abs Neg Eq Gt Ge Lt Le AbsDiff Mul NegMul Add Sub Fma Fms Recps Rsqrts Rsqrte Recpe Sqrt Max Min MaxNum MinNum Round ToInt FromInt'.split()
header='''// Copyright (C) 2026 The Android Open Source Project
// SPDX-License-Identifier: Apache-2.0
#ifndef BERBERIS_LITE_TRANSLATOR_PRECISE_FP_LANE_H_
#define BERBERIS_LITE_TRANSLATOR_PRECISE_FP_LANE_H_
#include <array>
#include <functional>
#include "berberis/assembler/loongarch64.h"
#include "berberis/decoder/arm64/math_fp.h"
namespace berberis {
// Exact integer midpoint construction for ARM's reciprocal-sqrt estimate table.
'''+table+'''
// Shared mathematical lowering, not a guest decoder/dispatcher. Emits native
// code only: no runtime helper, guest memory access, or guest-state home access.
// Inputs: t0/t1/t2 raw lanes, t6 FPCR, t7 incoming sticky FPSR.
// Outputs: t0 raw result, t7 sticky FPSR. Clobbers t0..t5, t7/t8,
// vr0..vr2 and vr13..vr16. Caller owns the host FCSR save/restore boundary.
// The table-address callback must record relocations when producing mapped AOT.
class PreciseFpLane {
  using Assembler = loongarch64::Assembler;
  using Register = loongarch64::Register;
  using MathFpOp = arm64::MathFpOp;
  using MathFpInsn = arm64::MathFpInsn;
 public:
  using HostAddress = std::function<void(Register, uint64_t)>;
  explicit PreciseFpLane(Assembler& as, HostAddress address) : as_(as), address_(address) {}
  static bool Supports(MathFpOp op) {
    switch (op) {
'''+''.join('      case MathFpOp::k'+x+':\n' for x in ops)+'''        return true;
      default: return false;
    }
  }
'''+lane+''' private:
  void ZeroExtend32(Register r) { as_.BstrpickD(r, r, 31, 0); }
  void LiHost(Register r, uint64_t value) { address_(r, value); }
'''+helpers+scale+'''  Assembler& as_;
  HostAddress address_;
};
}  // namespace berberis
#endif
'''
(root/'lite_translator/include/berberis/lite_translator/precise_fp_lane.h').write_text(header)
p=root/'lite_translator/arm64_to_loongarch64/lite_translate_region.cc';s=p.read_text()
a=s.index('// ARM reciprocal-square-root estimate:');b=s.index('struct XRegisterUsage',a);s=s[:a]+s[b:]
a=s.index('  void MathFpNaNResult(');b=s.index('  // Common S-vector arithmetic stays in LSX.',a)
s=s[:a]+'''  void EmitMathFpLane(const MathFpInsn& x) {
    PreciseFpLane(as_, [&](Register r, uint64_t address) { LiHost(r, address); }).Emit(x);
  }
'''+s[b:];p.write_text(s)
p=root/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text()
s=s.replace('  kMinNum\n','  kMinNum,\n  kRecps, kRsqrts, kRsqrte, kRecpe, kRound, kToInt, kFromInt\n')
assert 'kFromInt' in s
s=s.replace('  bool absolute = false, zero = false, indexed = false, pair = false;', '''  bool absolute = false, zero = false, indexed = false, pair = false;
  bool general = false, uns = false, exact = false;
  uint8_t rounding = 0, int_width = 32, fractional = 0;''')
s=s.replace('constexpr std::array<ValueId, 5> Inputs', '''constexpr Type ResultType(const Node& n) {
  return n.op == Op::kFloat && n.fp.general ? Type::kI64 : ResultType(n.op);
}
constexpr std::array<ValueId, 5> Inputs''')
s=s.replace('kSemanticVersion = 11','kSemanticVersion = 12');p.write_text(s)
p=root/'optimizing_translator/region_ir.cc';s=p.read_text()
needle='    default:\n      return FpOperation::kNone;';assert needle in s
s=s.replace(needle,''.join(f'    case arm64::MathFpOp::k{x}: return FpOperation::k{x};\n' for x in 'Recps Rsqrts Rsqrte Recpe Round ToInt FromInt'.split())+needle,1)
s=s.replace('operation != FpOperation::kNone && !fp.general &&', 'operation != FpOperation::kNone &&')
s=s.replace('.vector = true,\n                   .fp = {operation,', '.vector = !fp.general,\n                   .fp = {operation,')
assert '.vector = !fp.general' in s
s=s.replace('fp.pair}};', 'fp.pair, fp.general, fp.uns, fp.exact,\n                          uint8_t(fp.rounding), uint8_t(fp.int_width), uint8_t(fp.fractional)}};')
assert 'uint8_t(fp.fractional)' in s
s=s.replace('ResultType(node.op)','ResultType(node)').replace('ResultType(n.op)','ResultType(n)')
s=s.replace('f.operation > FpOperation::kMinNum','f.operation > FpOperation::kFromInt')
needle='        if (n.fpsr_in != fp_effect)';assert needle in s
s=s.replace(needle,'''        if ((f.general && (f.operation != FpOperation::kToInt || f.lanes != 1)) ||
            (f.int_width != 32 && f.int_width != 64) ||
            (f.uns && f.operation != FpOperation::kToInt && f.operation != FpOperation::kFromInt) ||
            (f.exact && f.operation != FpOperation::kRound) || f.rounding > 5 ||
            (f.rounding && f.operation != FpOperation::kRound && f.operation != FpOperation::kToInt) ||
            (f.operation == FpOperation::kToInt && f.rounding == 5) ||
            (f.fractional && f.operation != FpOperation::kFromInt) || f.fractional > n.width)
          return "invalid FP conversion/rounding";
'''+needle)
p.write_text(s)
p=root/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text()
s=s.replace('    x.absolute = body.descriptor.absolute;', '''    x.absolute = body.descriptor.absolute;
    x.general = body.descriptor.general;
    x.uns = body.descriptor.uns;
    x.exact = body.descriptor.exact;
    x.rounding = body.descriptor.rounding;
    x.int_width = body.descriptor.int_width;
    x.fractional = body.descriptor.fractional;''')
needle='      default:\n        UNREACHABLE();\n    }\n    const unsigned width = body.width;';assert needle in s
s=s.replace(needle,''.join(f'      case FpOperation::k{x}: x.op = arm64::MathFpOp::k{x}; break;\n' for x in 'Recps Rsqrts Rsqrte Recpe Round ToInt FromInt'.split())+needle)
s=s.replace('      PreciseFpLane(as_).Emit(x);', '''      PreciseFpLane(as_, [&](R reg, uint64_t address) {
        Reference(reg, address, CodeReferenceKind::kHostAddress, address);
      }).Emit(x);''')
s=s.replace('      if (width == 64)\n        as_.Vinsgr2vrD(A::vr12, A::t0, i);','      if (width == 64 || x.general)\n        as_.Vinsgr2vrD(A::vr12, A::t0, i);')
s=s.replace('''      as_.Vld(A::vr0, A::sp, base + 240);
      WriteVector(*plan_.locations[n.output], A::vr0);''','''      if (n.fp.general) {
        as_.LdD(A::t0, A::sp, base + 240);
        Write(*plan_.locations[n.output], A::t0);
      } else {
        as_.Vld(A::vr0, A::sp, base + 240);
        WriteVector(*plan_.locations[n.output], A::vr0);
      }''')
s=s.replace('needs_lsx |= n.op == Op::kVectorStore || n.op == Op::kVectorExtract;', 'needs_lsx |= n.op == Op::kVectorStore || n.op == Op::kVectorExtract || n.op == Op::kFloat;')
p.write_text(s)
print('Remaining math FP lowerings extracted; exact conversions, rounding, estimates, scalar integer results wired')
