from pathlib import Path
b=Path(__file__).resolve().parent/'source'
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text()
s=s.replace('constexpr unsigned kFpScratchBytes = 304;', '''bool HasRepeatedFpPair(const Region& r) {
  for (const auto& b : r.blocks) {
    std::vector<std::array<uint32_t, 3>> pairs;
    for (const auto& n : b.nodes) {
      if (n.op != Op::kFloat || n.fp.lanes <= 1) continue;
      const std::array<uint32_t, 3> pair{n.inputs[0], n.inputs[1], n.width};
      if (std::find(pairs.begin(), pairs.end(), pair) != pairs.end()) return true;
      pairs.push_back(pair);
    }
  }
  return false;
}
constexpr unsigned kFpScratchBytes = 320;''')
s=s.replace('    lbt_arm_ = p.enable_lbt', '    cache_fp_pair_ = HasRepeatedFpPair(r);\n    lbt_arm_ = p.enable_lbt',1)
s=s.replace('      as_.Vst(A::vr4, A::sp, FpBase() + 288);','      as_.Vst(A::vr4, A::sp, FpBase() + 288);\n      if (cache_fp_pair_) as_.Vst(A::vr5, A::sp, FpBase() + 304);',1)
s=s.replace('      SetFpEnvironment();','      SetFpEnvironment(true);',1)
s=s.replace('      known_fpcr_ = kInvalid;','      known_fpcr_ = kInvalid;\n      cached_fp_pair_ = {kInvalid, kInvalid, 0};',1)
s=s.replace('  void SetFpEnvironment() {','  void SetFpEnvironment(bool entering = false) {',1)
a=s.index('  void SetFpEnvironment');z=s.index('  void EnsureFpEnvironment',a);t=s[a:z]
t=t.replace('    as_.Movgr2fcsr(A::t1);','''    auto* ready = as_.MakeLabel();
    if (entering)
      as_.LdD(A::t0, A::sp, FpBase() + 272);
    else
      as_.Movfcsr2gr(A::t0);
    // Cause describes each arithmetic operation; sticky host flags do not
    // affect guest causes. Only rounding and exception enables need matching.
    as_.Andi(A::t0, A::t0, 0x31f);
    as_.Beq(A::t0, A::t1, *ready);
    as_.Movgr2fcsr(A::t1);
    as_.Bind(ready);''')
s=s[:a]+t+s[z:]
a=s.index('  void RestoreFpEnvironment');z=s.index('  struct FpBody',a);t=s[a:z]
t=t.replace('    as_.Vld(A::vr4, A::sp, FpBase() + 288);','    as_.Vld(A::vr4, A::sp, FpBase() + 288);\n    if (cache_fp_pair_) as_.Vld(A::vr5, A::sp, FpBase() + 304);')
t=t.replace('    as_.Movgr2fcsr(A::t0);','''    auto* restored = as_.MakeLabel();
    as_.Movfcsr2gr(A::t1);
    as_.Beq(A::t0, A::t1, *restored);
    as_.Movgr2fcsr(A::t0);
    as_.Bind(restored);''')
s=s[:a]+t+s[z:]
a=s.index('    // vr4 is activation-preserved');z=s.index('    // FCLASS bits',a)
s=s[:a]+'''    auto classify = [&](V dst, V value) {
      if (single) as_.VfclassS(dst, value);
      else as_.VfclassD(dst, value);
    };
    // Cache the actual classification, including invalid inputs, rather than
    // a success assumption. SSA operands cannot change. The precise native
    // leaf bodies preserve vr5 even when an earlier operation took the slow
    // path. Block entry resets the compile-time key, covering joins/backedges.
    if (cache_fp_pair_) {
      const std::array<uint32_t, 3> pair{n.inputs[0], n.inputs[1], n.width};
      if (cached_fp_pair_ != pair) {
        classify(A::vr5, operands[0]);
        if (operands[1] != operands[0]) {
          classify(A::vr0, operands[1]);
          as_.VorV(A::vr5, A::vr5, A::vr0);
        }
        cached_fp_pair_ = pair;
      }
      if (fused && operands[2] != operands[0] && operands[2] != operands[1]) {
        classify(A::vr0, operands[2]);
        as_.VorV(A::vr4, A::vr5, A::vr0);
      } else as_.VorV(A::vr4, A::vr5, A::vr5);
    } else {
      for (unsigned i = 0; i < count; ++i) {
        if (i && (operands[i] == operands[0] || (i == 2 && operands[i] == operands[1]))) continue;
        classify(i ? A::vr0 : A::vr4, operands[i]);
        if (i) as_.VorV(A::vr4, A::vr4, A::vr0);
      }
    }
'''+s[z:]
s=s.replace('  bool memory_ordered_ = false;','  bool memory_ordered_ = false;\n  bool cache_fp_pair_ = false;\n  std::array<uint32_t, 3> cached_fp_pair_{kInvalid, kInvalid, 0};')
s=s.replace('// vr0..vr3 are scratch; FP activations preserve and borrow vr4. vr5..vr8','// vr0..vr3 are scratch; FP activations preserve and borrow vr4/vr5. vr6..vr8')
p.write_text(s)
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text();assert 'kSemanticVersion = 56' in s;p.write_text(s.replace('kSemanticVersion = 56','kSemanticVersion = 57'))
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();marker='TEST(UnifiedNativeTest, DeadNumericResultRetainsStickyStatusAndLocalCallsPreserveLiveValues) {'
test='''TEST(UnifiedNativeTest, ReusedVectorClassificationsSurviveSlowPathsAndLoopReentry) {
  std::vector<uint32_t> words(8, 0x4e22cc20);  // FMLA v0.4s,v1.4s,v2.4s.
  words.push_back(0x4ea41c81);  // MOV v1.16b,v4.16b replaces a formerly cached operand.
  for (unsigned i = 0; i < 8; ++i) words.push_back(0x4e22cc20);
  words.push_back(0xd1000400);  // SUB x0,x0,#1.
  words.push_back(Cbnz(0, -18));
  MachineCode native, legacy;
  TranslationMetrics metrics;
  Compile(words, native, metrics);
  LiteTranslateParams p;
  p.end_pc = ToGuestAddr(words.data() + words.size());
  p.allow_dispatch = false;
  p.enable_unified_native = false;
  ASSERT_TRUE(std::get<0>(TryLiteTranslateRegion(ToGuestAddr(words.data()), &legacy, p)));
  ScopedExecRegion fast(&native), reference(&legacy);
  constexpr uint32_t values[] = {0, 0x80000000, 0x3f000000, 0x3f800001, 1,
                                 0x00800000, 0x7f800000, 0x7fc12345, 0x7f812345};
  for (uint32_t fpcr : {0u, 0x01000000u, 0x03000000u, 0x00c00000u})
    for (uint32_t input : values)
      for (uint32_t replacement : values) {
        ThreadState actual{}, expected{};
        actual.cpu.x[0] = 2;
        actual.cpu.cached_fpcr = fpcr;
        actual.cpu.emulated_fpsr = 0x08000002;
        for (unsigned r = 0; r < 32; ++r) {
          const uint64_t bits = r == 1 ? input : r == 4 ? replacement : 0x3f000000;
          const uint64_t pair = bits | (bits << 32);
          actual.cpu.v[r] = (__uint128_t{pair} << 64) | pair;
        }
        expected.cpu = actual.cpu;
        ExecuteNative(reference.GetHostCodeAddr(), words, expected);
        ExecuteNative(fast.GetHostCodeAddr(), words, actual);
        Compare(actual.cpu, expected.cpu);
      }
}
'''
assert marker in s;s=s.replace(marker,test+marker);p.write_text(s)
print('Implemented native75')
