from pathlib import Path
import json,shutil
base=Path(__file__).parent;b=base/'source'
for n in json.loads((base/'files.json').read_text()):
 p=base/'checkpoint-native15'/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(b/n,p)
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('  kLogicalFlags,','  kLogicalFlags,\n  kCondition,').replace('kSemanticVersion = 4','kSemanticVersion = 5');p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('    case Op::kLogicalFlags:\n','    case Op::kCondition:\n    case Op::kLogicalFlags:\n',1)
a=s.index('      auto condition = [&](unsigned cc) {');z=s.index('      auto normalize =',a)
s=s[:a]+'''      auto condition = [&](unsigned cc) {
        return emit(Node{.op = Op::kCondition,
                         .inputs = {state[kNzcvSlot], kInvalid, kInvalid},
                         .pc = at, .immediate = cc});
      };
'''+s[z:]
s=s.replace('      if (n.width != 32 && n.width != 64) return "invalid width";', '      if (n.width != 32 && n.width != 64) return "invalid width";\n      if (n.op == Op::kCondition && (n.immediate >= 16 || n.width != 64)) return "invalid condition code";')
a=s.index('        case Op::kAddFlags:',s.index('ExecuteResult Execute'))
s=s[:a]+'''        case Op::kCondition: {
          const uint64_t f = input(0);
          const bool nbit = f & 8, z = f & 4, c = f & 2, v = f & 1;
          switch (n.immediate >> 1) {
            case 0: result = z; break;
            case 1: result = c; break;
            case 2: result = nbit; break;
            case 3: result = v; break;
            case 4: result = c && !z; break;
            case 5: result = nbit == v; break;
            case 6: result = nbit == v && !z; break;
            default: result = 1; break;
          }
          if ((n.immediate & 1) && n.immediate != 15) result ^= 1;
          break;
        }
'''+s[a:];p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text()
s=s.replace('      as_.Bind(labels_[b]);','      as_.Bind(labels_[b]);\n      hardware_flags_ = kInvalid;  // No flag-state assumption at a CFG join.')
s=s.replace('        Read(*plan_.locations[block.condition], A::t0);\n        if (block.condition_width == 32) as_.BstrpickD(A::t0, A::t0, 31, 0);', '''        R condition = Input(block.condition, A::t0);
        if (block.condition_width == 32) {
          as_.BstrpickD(A::t0, condition, 31, 0);
          condition = A::t0;
        }''').replace('        as_.Bne(A::t0, A::zero, *nonzero);','        as_.Bne(condition, A::zero, *nonzero);')
a=s.index('  void Flags(const Node& n, R dst) {');z=s.index('    // Baseline hosts need no LBT state.',a)
s=s[:a]+'''  void Condition(const Node& n, R dst) {
    unsigned cc = n.immediate;
    if (cc >= 14) {
      as_.AddiD(dst, A::zero, 1);
      return;
    }
    // The owner is a specific SSA flag value, not merely the last guest PC.
    // CCMP selects, software/logical flags and CFG joins cannot reuse stale LBT.
    if (n.inputs[0] == hardware_flags_) {
      if (hardware_subtract_ && (cc >> 1) == 4) {
        as_.SetArmJ(A::t0, 3);  // !hardware borrow
        as_.SetArmJ(A::t1, 1);  // !Z
        as_.And(dst, A::t0, A::t1);
        if (cc & 1) as_.Xori(dst, dst, 1);
      } else {
        if (hardware_subtract_ && (cc >> 1) == 1) cc ^= 1;
        as_.SetArmJ(dst, cc);
      }
      return;
    }
    Read(*plan_.locations[n.inputs[0]], A::t0);
    switch (cc >> 1) {
      case 0: as_.SrliD(dst, A::t0, 2); break;
      case 1: as_.SrliD(dst, A::t0, 1); break;
      case 2: as_.SrliD(dst, A::t0, 3); break;
      case 3: as_.Move(dst, A::t0); break;
      case 4:
        as_.SrliD(A::t1, A::t0, 1);
        as_.SrliD(A::t0, A::t0, 2);
        as_.Xori(A::t0, A::t0, 1);
        as_.And(dst, A::t0, A::t1);
        break;
      case 5:
        as_.SrliD(A::t1, A::t0, 3);
        as_.Xor(dst, A::t1, A::t0);
        as_.Xori(dst, dst, 1);
        break;
      case 6:
        as_.SrliD(A::t1, A::t0, 3);
        as_.Xor(A::t1, A::t1, A::t0);
        as_.Xori(A::t1, A::t1, 1);
        as_.SrliD(A::t0, A::t0, 2);
        as_.Xori(A::t0, A::t0, 1);
        as_.And(dst, A::t0, A::t1);
        break;
    }
    as_.Andi(dst, dst, 1);
    if (cc & 1) as_.Xori(dst, dst, 1);
  }
  void Flags(const Node& n, R dst) {
    const bool logical = n.op == Op::kLogicalFlags, sub = n.op == Op::kSubFlags;
    if (logical) {
      Read(*plan_.locations[n.inputs[0]], A::t0);
      if (n.width == 32) as_.BstrpickD(A::t0, A::t0, 31, 0);
      as_.SrliD(A::t1, A::t0, n.width - 1);
      as_.SlliD(A::t1, A::t1, 3);
      as_.Sltui(A::t0, A::t0, 1);
      as_.SlliD(A::t0, A::t0, 2);
      as_.Or(dst, A::t0, A::t1);
      return;
    }
    if (n.width == 32 ? lbt_arm_ : lbt_x86_) {
      R lhs = Input(n.inputs[0], A::t0), rhs = Input(n.inputs[1], A::t1);
      if (n.width == 32) {
        if (sub) as_.ArmSubW(lhs, rhs, 14);
        else as_.ArmAddW(lhs, rhs, 14);
      } else {
        if (sub) as_.X86SubD(lhs, rhs);
        else as_.X86AddD(lhs, rhs);
      }
      as_.ArmMfFlag(dst, 0x39);
      as_.BstrpickD(dst, dst, 31, 28);
      if (sub) as_.Xori(dst, dst, CPUState::kFlagCarry);
      hardware_flags_ = n.output;
      hardware_subtract_ = sub;
      return;
    }
    Read(*plan_.locations[n.inputs[0]], A::t0);
    Read(*plan_.locations[n.inputs[1]], A::t1);
'''+s[z:]
s=s.replace('    } else if (n.op == Op::kSelect) {','    } else if (n.op == Op::kCondition) {\n      Condition(n, dst);\n    } else if (n.op == Op::kSelect) {')
s=s.replace('  bool lbt_arm_ = false, lbt_x86_ = false;', '  bool lbt_arm_ = false, lbt_x86_ = false;\n  ValueId hardware_flags_ = kInvalid;\n  bool hardware_subtract_ = false;')
p.write_text(s)
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, FlagAndBitBranchesAcrossJoinsAndLoops)')
s=s[:a]+'''TEST(UnifiedNativeTest, ConditionsUseTheirOwnFlagsAcrossHardwareAndSoftwareWriters) {
  for (bool lbt : {false, true})
    for (unsigned wide = 0; wide < 2; ++wide)
      for (unsigned sub = 0; sub < 2; ++sub)
        for (unsigned cc = 0; cc < 16; ++cc) {
          uint32_t arithmetic = (wide << 31) | (sub << 30) | 0x2b010002u;
          uint32_t select = (wide << 31) | 0x1a810000u | (cc << 12);
          uint32_t logical = (wide << 31) | 0x6a01001fu;
          uint32_t compare = (wide << 31) | 0x7a410000u | (cc << 12) | (15 - cc);
          Differential({arithmetic, select | 3, logical, select | 4, compare, select | 5}, 256, lbt);
          // The join has two flag producers. Its first instruction cannot
          // assume the last producer encountered in code-emission order ran.
          Differential({0xb4000068, arithmetic, 0x14000002, logical, select | 3}, 128, lbt);
        }
}
'''+s[a:];p.write_text(s)
p=b/'optimizing_translator/README.txt';s=p.read_text()+'''
Condition predicates also remain semantic IR operations. Within a block, LBT
condition reuse is keyed by the exact SSA flag value and carry convention;
joins reset the key, and selects/software writers cannot alias it. Otherwise
the predicate is evaluated from its allocated canonical NZCV value. Conditional
branches use an already allocated boolean directly, without an extra move.
''';p.write_text(s)
