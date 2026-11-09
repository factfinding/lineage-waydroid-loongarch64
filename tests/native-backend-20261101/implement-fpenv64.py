from pathlib import Path
b=Path(__file__).resolve().parent;p=b/'source/lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text()
s=s.replace('''    as_.AddiD(A::sp, A::sp, -int(frame_));
    costs_.Area''','''    as_.AddiD(A::sp, A::sp, -int(frame_));
    if (HasFloatingPoint(region_)) {
      as_.Movfcsr2gr(A::t0);
      as_.StD(A::t0, A::sp, FpBase()+272);
      LoadHome(kFpcrSlot, A::t0);
      SetFpEnvironment();
    }
    costs_.Area''')
s=s.replace('''      hardware_flags_ = kInvalid;  // No flag-state assumption at a CFG join.''','''      hardware_flags_ = kInvalid;  // No flag-state assumption at a CFG join.
      known_fpcr_ = kInvalid;''')
# Every path that releases this activation must restore its original host FCSR.
s=s.replace('    as_.AddiD(A::sp, A::sp, frame_);', '    RestoreFpEnvironment();\n    as_.AddiD(A::sp, A::sp, frame_);')
pos=s.index('  struct FpBody {');s=s[:pos]+'''  ValueId known_fpcr_ = kInvalid;
  // t0 holds the canonical ARM FPCR; t0/t1 are dedicated scratch registers.
  void SetFpEnvironment() {
    as_.StW(A::t0, A::sp, FpBase()+256);
    as_.BstrpickD(A::t0, A::t0, 23, 22);
    as_.SlliD(A::t0, A::t0, 1);
    as_.LiOptimized(A::t1, 0x78);
    as_.SrlD(A::t1, A::t1, A::t0);
    as_.Andi(A::t1, A::t1, 3);
    as_.SlliD(A::t1, A::t1, 8);
    as_.Movgr2fcsr(A::t1);
  }
  void EnsureFpEnvironment(ValueId fpcr) {
    if (known_fpcr_ == fpcr) return;
    auto* unchanged = as_.MakeLabel();
    Read(*plan_.locations[fpcr], A::t0);
    as_.LdWU(A::t1, A::sp, FpBase()+256);
    as_.Beq(A::t0, A::t1, *unchanged);
    SetFpEnvironment();
    as_.Bind(unchanged);
  }
  void RestoreFpEnvironment() {
    if (!HasFloatingPoint(region_)) return;
    as_.LdD(A::t0, A::sp, FpBase()+272);
    as_.Movgr2fcsr(A::t0);
  }
'''+s[pos:]
s=s.replace('''    as_.Movfcsr2gr(A::t0);
    as_.StD(A::t0, A::sp, base + 272);
''','')
a=s.index('    // Restore the entire host environment');z=s.index('    as_.Jirl(A::zero, A::ra, 0);',a);s=s[:a]+'''    // The activation owns host FCSR. All normal/runtime/recovery exits restore
    // it; guest memory accesses keep exact SSA snapshots while the mode is live.
'''+s[z:]
# Replace per-operation FCSR save/configure/restore in scalar normal path.
a=s.index('    as_.Movfcsr2gr(A::t0);',s.index('  bool ScalarFloatFast'));z=s.index('    if (fused) {',a);s=s[:a]+'''    EnsureFpEnvironment(n.fpcr_in);
'''+s[z:]
s=s.replace('''    as_.LdD(A::t0, A::sp, FpBase() + 272);
    as_.Movgr2fcsr(A::t0);
    // Restored before any slow branch; no state has been committed. Excluding
    // the lowest normal exponent also covers tininess before rounding to normal.
    normal(A::vr3, 2);''','''    // No architectural state has been committed. The cold body clears host
    // causes before retrying. Exclude the lowest normal exponent to cover
    // tininess before rounding; exact signed zeros need no repair.
    auto* zero_result = as_.MakeLabel();
    auto* checked_result = as_.MakeLabel();
    as_.Movfr2grD(A::t0, A::vr3);
    as_.BstrpickD(A::t0, A::t0, n.width-2, 0);
    as_.Beqz(A::t0, *zero_result);
    normal(A::vr3, 2);
    as_.B(*checked_result);
    as_.Bind(zero_result);
    as_.BstrpickD(A::t0, A::t1, 25, 25);
    as_.Bnez(A::t0, *slow);
    as_.Bind(checked_result);''')
old='''      as_.Movfr2grD(A::t0, reg);
      as_.BstrpickD(A::t0, A::t0, n.width - 2, frac);''';new='''      auto* zero = as_.MakeLabel();
      as_.Movfr2grD(A::t0, reg);
      if (margin == 1) {
        as_.BstrpickD(A::t0, A::t0, n.width-2, 0);
        as_.Beqz(A::t0, *zero);
      }
      as_.BstrpickD(A::t0, A::t0, n.width - 2, frac);''';assert old in s;s=s.replace(old,new,1)
start=s.index('  bool ScalarFloatFast');end=s.index('  void Float(',start);chunk=s[start:end].replace('''      as_.Beqz(A::t0, *slow);
    };''','''      as_.Beqz(A::t0, *slow);
      as_.Bind(zero);
    };''');s=s[:start]+chunk+s[end:]
a=s.index('  void Float(');z=s.index('  void Atomic(',a);chunk=s[a:z].replace('''    as_.Bind(done);
    hardware_flags_''','''    as_.Bind(done);
    known_fpcr_ = n.fpcr_in;
    hardware_flags_''');s=s[:a]+chunk+s[z:]
assert s.count('RestoreFpEnvironment();')==3
p.write_text(s)
p=b/'source/optimizing_translator/include/berberis/optimizing_translator/region_ir.h';p.write_text(p.read_text().replace('kSemanticVersion = 45','kSemanticVersion = 46'))
