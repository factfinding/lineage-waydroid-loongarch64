from pathlib import Path
p=Path(__file__).parent/'source/lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text()
def rep(a,b):
 global s
 assert a in s,a[:100];s=s.replace(a,b)
rep('#include "berberis/lite_translator/unified_native.h"','#include "berberis/lite_translator/unified_native.h"\n#include "berberis/lite_translator/precise_fp_lane.h"')
rep('std::array<unsigned, 65> slots{};', 'std::array<unsigned, kStateSlots> slots{};')
rep('int Home(unsigned slot) {','''bool HasFloatingPoint(const Region& r) {
  for (const auto& b : r.blocks)
    for (const auto& n : b.nodes)
      if (n.op == Op::kFloat) return true;
  return false;
}
constexpr unsigned kFpScratchBytes = 288;
unsigned FrameBytes(const Region& r, const NativeAllocation& plan) {
  return (plan.spill_bytes + 32 + (HasFloatingPoint(r) ? kFpScratchBytes : 0) + 15) & ~15u;
}
int Home(unsigned slot) {
  if (slot == kFpcrSlot) return offsetof(ThreadState, cpu.cached_fpcr);
  if (slot == kFpsrSlot) return offsetof(ThreadState, cpu.emulated_fpsr);''')
rep('frame_((plan.spill_bytes + 32 + 15) & ~15u)', 'frame_(FrameBytes(r, plan))')
rep('    as_.Finalize();','''    // Local semantic routines are deduplicated by operation/shape. They never
    // decode or dispatch guest instructions and contain no guest memory access.
    for (const auto& body : fp_bodies_) EmitFpBody(body);
    as_.Finalize();''')
rep('    if (slot == kNzcvSlot)\n      as_.LdHU', '    if (slot >= kFpcrSlot)\n      as_.LdWU(dst, A::s8, Home(slot));\n    else if (slot == kNzcvSlot)\n      as_.LdHU')
rep('    if (slot == kNzcvSlot)\n      as_.StH', '    if (slot >= kFpcrSlot)\n      as_.StW(src, A::s8, Home(slot));\n    else if (slot == kNzcvSlot)\n      as_.StH')
ops='Abs Neg Eq Gt Ge Lt Le AbsDiff Mul NegMul Add Sub Fma Fms Sqrt Max Min MaxNum MinNum'.split()
mapping='\n'.join(f'      case FpOperation::k{x}: x.op = arm64::MathFpOp::k{x}; break;' for x in ops)
code='''  struct FpBody {
    FpDescriptor descriptor;
    unsigned width;
    A::Label* label;
  };
  std::vector<FpBody> fp_bodies_;
  int FpBase() const { return plan_.spill_bytes + 32; }
  void EmitFpBody(const FpBody& body) {
    const int base = FpBase();
    as_.Bind(body.label);
    as_.Vld(A::vr9, A::sp, base + 192);
    as_.Vld(A::vr10, A::sp, base + 208);
    as_.Vld(A::vr11, A::sp, base + 224);
    as_.LdWU(A::t6, A::sp, base + 256);
    as_.LdWU(A::t7, A::sp, base + 264);
    as_.Movfcsr2gr(A::t0);
    as_.StD(A::t0, A::sp, base + 272);
    // ARM RMode 0,1,2,3 -> host 0,2,3,1; clear host flags and disable traps.
    as_.BstrpickD(A::t0, A::t6, 23, 22);
    as_.SlliD(A::t0, A::t0, 1);
    as_.LiOptimized(A::t1, 0x78);
    as_.SrlD(A::t1, A::t1, A::t0);
    as_.Andi(A::t1, A::t1, 3);
    as_.SlliD(A::t1, A::t1, 8);
    as_.Movgr2fcsr(A::t1);
    arm64::MathFpInsn x;
    x.width = body.width;
    x.absolute = body.descriptor.absolute;
    switch (body.descriptor.operation) {
MAPPING
      default: UNREACHABLE();
    }
    const unsigned width = body.width;
    auto lane = [&](V source, unsigned index, R dest) {
      if (index) as_.VbsrlV(A::vr0, source, index * (width / 8));
      else as_.VorV(A::vr0, source, source);
      as_.Movfr2grD(dest, A::vr0);
      if (width == 32) as_.BstrpickD(dest, dest, 31, 0);
    };
    as_.VxorV(A::vr12, A::vr12, A::vr12);
    for (unsigned i = 0; i < body.descriptor.lanes; ++i) {
      if (body.descriptor.pair) {
        const unsigned pairs = std::max(1u, unsigned(body.descriptor.lanes) / 2);
        const V source = i < pairs ? A::vr9 : A::vr10;
        lane(source, 2 * (i % pairs), A::t0);
        lane(source, 2 * (i % pairs) + 1, A::t1);
      } else {
        lane(A::vr9, i, A::t0);
        if (body.descriptor.zero) as_.Move(A::t1, A::zero);
        else lane(A::vr10, body.descriptor.indexed ? body.descriptor.element : i, A::t1);
      }
      lane(A::vr11, i, A::t2);
      PreciseFpLane(as_).Emit(x);
      if (width == 64) as_.Vinsgr2vrD(A::vr12, A::t0, i);
      else as_.Vinsgr2vrW(A::vr12, A::t0, i);
    }
    as_.Vst(A::vr12, A::sp, base + 240);
    as_.StW(A::t7, A::sp, base + 264);
    // Restore the entire host environment, including sticky/cause bits, before
    // any subsequent guest access, pending-signal poll, or generated-code exit.
    as_.LdD(A::t0, A::sp, base + 272);
    as_.Movgr2fcsr(A::t0);
    as_.Jirl(A::zero, A::ra, 0);
  }
  void Float(const Node& n) {
    const int base = FpBase();
    // Stage sources before overwriting any allocated register: destination may
    // alias any guest operand and both outputs can be independently dead/spilled.
    for (unsigned i = 0; i < 3; ++i) {
      ReadVector(*plan_.locations[n.inputs[i]], A::vr0);
      as_.Vst(A::vr0, A::sp, base + 192 + i * 16);
    }
    Read(*plan_.locations[n.fpcr_in], A::t0);
    as_.StW(A::t0, A::sp, base + 256);
    Read(*plan_.locations[n.fpsr_in], A::t0);
    as_.StW(A::t0, A::sp, base + 264);
    // Explicit local-call clobber boundary. The first correctness implementation
    // preserves this bank; a later liveness-aware call allocator can shrink it.
    for (unsigned i = 0; i < 7; ++i) as_.StD(kRegisters[8 + i], A::sp, base + i * 8);
    for (unsigned i = 0; i < 8; ++i) as_.Vst(kVectorRegisters[i], A::sp, base + 64 + i * 16);
    as_.StD(A::ra, A::sp, base + 280);
    auto it = std::find_if(fp_bodies_.begin(), fp_bodies_.end(), [&](const auto& b) {
      return b.descriptor == n.fp && b.width == n.width;
    });
    A::Label* label;
    if (it == fp_bodies_.end()) {
      label = as_.MakeLabel();
      fp_bodies_.push_back({n.fp, n.width, label});
    } else label = it->label;
    as_.Bl(*label);
    as_.LdD(A::ra, A::sp, base + 280);
    for (unsigned i = 0; i < 7; ++i) as_.LdD(kRegisters[8 + i], A::sp, base + i * 8);
    for (unsigned i = 0; i < 8; ++i) as_.Vld(kVectorRegisters[i], A::sp, base + 64 + i * 16);
    if (plan_.locations[n.output]) {
      as_.Vld(A::vr0, A::sp, base + 240);
      WriteVector(*plan_.locations[n.output], A::vr0);
    }
    if (plan_.locations[n.fpsr_out]) {
      as_.LdWU(A::t0, A::sp, base + 264);
      Write(*plan_.locations[n.fpsr_out], A::t0);
    }
    hardware_flags_ = kInvalid;
  }
'''.replace('MAPPING',mapping)
rep('  void Emit(const Node& n, const Block&) {',code+'  void Emit(const Node& n, const Block&) {')
rep('    if (n.op == Op::kConstant || (!memory && !plan_.locations[n.output])) return;', '''    if (n.op == Op::kConstant || (!memory && !plan_.locations[n.output] &&
        (n.fpsr_out == kInvalid || !plan_.locations[n.fpsr_out]))) return;
    if (n.op == Op::kFloat) { Float(n); return; }''')
rep('allocation->spill_bytes + 48 > 2048','FrameBytes(*built.region, *allocation) > 2032')
p.write_text(s)
print('typed FP native emission, local semantic routines and state homes wired')
