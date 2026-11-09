from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('  kSelect,','  kSelect,\n  kAddFlags,\n  kSubFlags,\n  kLogicalFlags,').replace('kSemanticVersion = 3','kSemanticVersion = 4');p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('    case Op::kNot:\n    case Op::kSignExtend:', '    case Op::kLogicalFlags:\n    case Op::kNot:\n    case Op::kSignExtend:',1).replace('    case Op::kUlt:\n    case Op::kEqual:\n    case Op::kStore:', '    case Op::kUlt:\n    case Op::kEqual:\n    case Op::kAddFlags:\n    case Op::kSubFlags:\n    case Op::kStore:',1)
needle='      auto flags = [&](ValueId lhs, ValueId rhs, ValueId result, ValueId carry, bool logical) {\n'
assert needle in s
s=s.replace(needle,needle+'''        // Preserve arithmetic flag semantics until target lowering. Expanding
        // NZCV to scalar bit arithmetic here hides hardware flag instructions.
        if (logical)
          return emit(Node{.op = Op::kLogicalFlags, .inputs = {result, kInvalid, kInvalid},
                           .pc = at, .width = uint8_t(d.width)});
        if (carry == kInvalid)
          return emit(Node{.op = d.subtract ? Op::kSubFlags : Op::kAddFlags,
                           .inputs = {lhs, rhs, kInvalid}, .pc = at, .width = uint8_t(d.width)});
''')
needle='        case Op::kUlt:\n        case Op::kEqual: {'
assert needle in s
s=s.replace(needle,'''        case Op::kAddFlags:
        case Op::kSubFlags:
        case Op::kLogicalFlags: {
          const uint64_t mask = n.width == 32 ? UINT32_MAX : UINT64_MAX;
          const uint64_t lhs = input(0) & mask;
          const bool logical = n.op == Op::kLogicalFlags, sub = n.op == Op::kSubFlags;
          const uint64_t rhs = logical ? 0 : input(1) & mask;
          const uint64_t value = logical ? lhs : (sub ? lhs - rhs : lhs + rhs) & mask;
          const uint64_t carry = !logical && (sub ? lhs >= rhs : value < lhs);
          const uint64_t overflow = logical ? 0 :
              (((lhs ^ value) & (sub ? lhs ^ rhs : ~(lhs ^ rhs))) >> (n.width - 1)) & 1;
          result = ((value >> (n.width - 1)) << 3) | ((value == 0) << 2) | (carry << 1) | overflow;
          break;
        }
'''+needle)
p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text().replace('#include <algorithm>', '#include <asm/hwcap.h>\n#include <sys/auxv.h>\n#include <algorithm>')
s=s.replace('frame_((plan.spill_bytes + 8 + 15) & ~15u) {}','''frame_((plan.spill_bytes + 32 + 15) & ~15u) {
    const unsigned long hwcap = p.target_hwcap ? *p.target_hwcap : getauxval(AT_HWCAP);
    lbt_arm_ = p.enable_lbt && (hwcap & HWCAP_LOONGARCH_LBT_ARM);
    lbt_x86_ = lbt_arm_ && (hwcap & HWCAP_LOONGARCH_LBT_X86);
  }''')
needle='  void Emit(const Node& n, const Block& b) {'
assert needle in s
s=s.replace(needle,'''  void Flags(const Node& n, R dst) {
    Read(*plan_.locations[n.inputs[0]], A::t0);
    const bool logical = n.op == Op::kLogicalFlags, sub = n.op == Op::kSubFlags;
    if (logical) {
      if (n.width == 32) as_.BstrpickD(A::t0, A::t0, 31, 0);
      as_.SrliD(A::t1, A::t0, n.width - 1);
      as_.SlliD(A::t1, A::t1, 3);
      as_.Sltui(A::t0, A::t0, 1);
      as_.SlliD(A::t0, A::t0, 2);
      as_.Or(dst, A::t0, A::t1);
      return;
    }
    Read(*plan_.locations[n.inputs[1]], A::t1);
    if (n.width == 32 ? lbt_arm_ : lbt_x86_) {
      if (n.width == 32) {
        if (sub) as_.ArmSubW(A::t0, A::t1, 14);
        else as_.ArmAddW(A::t0, A::t1, 14);
      } else {
        if (sub) as_.X86SubD(A::t0, A::t1);
        else as_.X86AddD(A::t0, A::t1);
      }
      as_.ArmMfFlag(dst, 0x39);
      as_.BstrpickD(dst, dst, 31, 28);
      if (sub) as_.Xori(dst, dst, CPUState::kFlagCarry);
      return;
    }
    // Baseline hosts need no LBT state. These private activation temporaries
    // never overlap allocated spills and are dead before recovery/edge copies.
    const int base = plan_.spill_bytes;
    if (n.width == 32) {
      as_.BstrpickD(A::t0, A::t0, 31, 0);
      as_.BstrpickD(A::t1, A::t1, 31, 0);
    }
    as_.StD(A::t0, A::sp, base);
    as_.StD(A::t1, A::sp, base + 8);
    if (sub) as_.SubD(A::t0, A::t0, A::t1);
    else as_.AddD(A::t0, A::t0, A::t1);
    if (n.width == 32) as_.BstrpickD(A::t0, A::t0, 31, 0);
    as_.StD(A::t0, A::sp, base + 16);
    as_.SrliD(A::t1, A::t0, n.width - 1);
    as_.SlliD(A::t1, A::t1, 3);
    as_.Sltui(A::t0, A::t0, 1);
    as_.SlliD(A::t0, A::t0, 2);
    as_.Or(A::t1, A::t1, A::t0);
    as_.StD(A::t1, A::sp, base + 24);
    as_.LdD(A::t0, A::sp, base + (sub ? 0 : 16));
    as_.LdD(A::t1, A::sp, base + (sub ? 8 : 0));
    as_.Sltu(A::t0, A::t0, A::t1);
    if (sub) as_.Xori(A::t0, A::t0, 1);
    as_.SlliD(A::t0, A::t0, 1);
    as_.LdD(A::t1, A::sp, base + 24);
    as_.Or(A::t1, A::t1, A::t0);
    as_.StD(A::t1, A::sp, base + 24);
    as_.LdD(A::t0, A::sp, base);
    as_.LdD(A::t1, A::sp, base + 16);
    as_.Xor(A::t0, A::t0, A::t1);
    as_.StD(A::t0, A::sp, base + 16);
    as_.LdD(A::t0, A::sp, base);
    as_.LdD(A::t1, A::sp, base + 8);
    as_.Xor(A::t1, A::t0, A::t1);
    as_.LdD(A::t0, A::sp, base + 16);
    if (sub) as_.And(A::t0, A::t0, A::t1);
    else as_.Andn(A::t0, A::t0, A::t1);
    as_.SrliD(A::t0, A::t0, n.width - 1);
    as_.LdD(A::t1, A::sp, base + 24);
    as_.Or(dst, A::t0, A::t1);
  }
'''+needle)
s=s.replace('    } else if (n.op == Op::kSelect) {','    } else if (n.op == Op::kAddFlags || n.op == Op::kSubFlags || n.op == Op::kLogicalFlags) {\n      Flags(n, dst);\n    } else if (n.op == Op::kSelect) {')
s=s.replace('  uint32_t frame_;','  uint32_t frame_;\n  bool lbt_arm_ = false, lbt_x86_ = false;').replace('allocation->spill_bytes + 32 > 2048','allocation->spill_bytes + 48 > 2048')
p.write_text(s)
# Exercise both native target lowering choices against the same independent oracle.
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text().replace('void Compile(const std::vector<uint32_t>& words, MachineCode& code, TranslationMetrics& m) {','void Compile(const std::vector<uint32_t>& words, MachineCode& code, TranslationMetrics& m, bool lbt = true) {').replace('  p.metrics = &m;', '  p.metrics = &m;\n  p.enable_lbt = lbt;')
s=s.replace('void Differential(const std::vector<uint32_t>& words, unsigned trials) {', 'void Differential(const std::vector<uint32_t>& words, unsigned trials, bool lbt = true) {').replace('  Compile(words, code, m);\n  ASSERT_EQ(m.unified_native_regions', '  Compile(words, code, m, lbt);\n  ASSERT_EQ(m.unified_native_regions',1)
pos=s.index('TEST(UnifiedNativeTest, LogicalFlagsAndZeroRegister)')
s=s[:pos]+'''TEST(UnifiedNativeTest, SoftwareFlagLoweringWithoutLbt) {
  for (unsigned wide = 0; wide < 2; ++wide)
    for (unsigned sub = 0; sub < 2; ++sub) {
      const uint32_t code = (wide << 31) | (sub << 30) | 0x2b010000u;
      Differential({code | 2, 0x9a9f37e3, code | 31, 0x9a9f77e4}, 1024, false);
      const uint32_t compare = (wide << 31) | (sub << 30) | 0x3a41000fu;
      Differential({compare, 0x9a9f37e3, compare | 0x800, 0x9a9f77e4}, 128, false);
    }
}
'''+s[pos:];p.write_text(s)
