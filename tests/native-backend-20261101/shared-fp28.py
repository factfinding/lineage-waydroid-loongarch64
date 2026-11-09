from pathlib import Path
import json
base=Path(__file__).parent;root=base/'source'
p=root/'lite_translator/arm64_to_loongarch64/lite_translate_region.cc';s=p.read_text()
helpers=s[s.index('  static bool MathFpCompare('):s.index('  // Round finite/infinite t0')]
lane=s[s.index('  void EmitMathFpLane('):s.index('  // Common S-vector arithmetic stays in LSX.')]
# The common arithmetic core excludes estimates and conversions, whose dedicated
# lowerings remain in Lite until their typed IR effects are implemented.
a=lane.index('    if (op == MathFpOp::kFromInt) {');b=lane.index('    if (x.absolute)',a);lane=lane[:a]+lane[b:]
a=lane.index('    if (op == MathFpOp::kToInt) {');b=lane.index('    // Signaling NaNs',a);lane=lane[:a]+'''    if (op == MathFpOp::kFms) {
      as_.LiOptimized(Assembler::t3, sign);
      as_.Xor(Assembler::t0, Assembler::t0, Assembler::t3);
    }
'''+lane[b:]
a=lane.index('    } else if (op == MathFpOp::kRound)');b=lane.index('    else if (op == MathFpOp::kMax',a);lane=lane[:a]+'    } '+lane[b:]
a=lane.index('      // Step operations');b=lane.index('      auto move =',a);lane=lane[:a]+lane[b:]
a=lane.index('      if (op == MathFpOp::kRsqrts) {');b=lane.index('      // ARM detects tininess',a);lane=lane[:a]+lane[b:]
a=lane.index('    const bool step =');b=lane.index('    auto* done',a);lane=lane[:a]+'''    const bool unary = op == MathFpOp::kSqrt;
'''+lane[b:]
lane=lane.replace('  void EmitMathFpLane(const MathFpInsn& x) {','  void Emit(const MathFpInsn& x) {\n    CHECK(Supports(x.op));')
ops='Abs Neg Eq Gt Ge Lt Le AbsDiff Mul NegMul Add Sub Fma Fms Sqrt Max Min MaxNum MinNum'.split()
supported='\n'.join('      case MathFpOp::k'+x+':' for x in ops)
header='''// Copyright (C) 2026 The Android Open Source Project
// SPDX-License-Identifier: Apache-2.0
#ifndef BERBERIS_LITE_TRANSLATOR_PRECISE_FP_LANE_H_
#define BERBERIS_LITE_TRANSLATOR_PRECISE_FP_LANE_H_
#include <array>
#include "berberis/assembler/loongarch64.h"
#include "berberis/decoder/arm64/math_fp.h"
namespace berberis {
// Shared semantic lowering, not a guest decoder/dispatcher. Emits native code
// only; no runtime C++ helper, guest memory, or guest-state home access.
// Inputs: t0/t1/t2 raw lanes, t6 FPCR, t7 incoming sticky FPSR.
// Outputs: t0 raw result, t7 sticky FPSR. Clobbers t0..t5, t7,
// vr0..vr2 and vr13..vr16. Caller owns the host FCSR save/restore boundary.
class PreciseFpLane {
  using Assembler = loongarch64::Assembler;
  using Register = loongarch64::Register;
  using MathFpOp = arm64::MathFpOp;
  using MathFpInsn = arm64::MathFpInsn;
 public:
  explicit PreciseFpLane(Assembler& as) : as_(as) {}
  static bool Supports(MathFpOp op) {
    switch (op) {
'''+supported+'''
        return true;
      default: return false;
    }
  }
'''+lane+''' private:
  void ZeroExtend32(Register r) { as_.BstrpickD(r, r, 31, 0); }
'''+helpers+'''  Assembler& as_;
};
}  // namespace berberis
#endif
'''
name='lite_translator/include/berberis/lite_translator/precise_fp_lane.h';(root/name).write_text(header)
# Keep both backends on exactly the same audited common arithmetic implementation.
s=s.replace('#include "berberis/lite_translator/lite_translate_region.h"','#include "berberis/lite_translator/lite_translate_region.h"\n#include "berberis/lite_translator/precise_fp_lane.h"')
assert 'precise_fp_lane.h' in s
s=s.replace('  void EmitMathFpLane(const MathFpInsn& x) {','''  void EmitMathFpLane(const MathFpInsn& x) {
    if (PreciseFpLane::Supports(x.op)) {
      PreciseFpLane(as_).Emit(x);
      return;
    }''')
p.write_text(s)
files=json.loads((base/'files.json').read_text());assert name not in files;files.append(name);(base/'files.json').write_text(json.dumps(files,indent=2)+'\n')
print('shared arithmetic emitter extracted, explicit clobber contract')
