from pathlib import Path
root=Path(__file__).parent/'source'
p=root/'optimizing_translator/region_ir.cc';s=p.read_text()
s=s.replace('  kNzcv,','  kNzcv,\n  kFpRead,')
a='  auto fp = arm64::DecodeMathFp(code);'
s=s.replace(a,'''  if ((code & 0xffffffe0u) == 0xd53b4400u || (code & 0xffffffe0u) == 0xd53b4420u)
    return Decoded{.kind = Kind::kFpRead, .rd = code & 31,
                   .opcode = (code >> 5) & 1};
'''+a)
s=s.replace('      } else if (d.kind == Kind::kFloat) {','''      } else if (d.kind == Kind::kFpRead) {
        result = imm(Op::kAnd, state[d.opcode ? kFpsrSlot : kFpcrSlot], UINT32_MAX);
      } else if (d.kind == Kind::kFloat) {''')
s=s.replace('    ValueId effect = block.parameters[kMemorySlot];','    ValueId effect = block.parameters[kMemorySlot];\n    ValueId fp_effect = block.parameters[kFpsrSlot];')
s=s.replace('        if (!use(n.fpcr_in, Type::kI64)', '''        if ((f.indexed && f.operation != FpOperation::kMul &&
             f.operation != FpOperation::kFma && f.operation != FpOperation::kFms) ||
            (f.absolute && f.operation != FpOperation::kGt && f.operation != FpOperation::kGe) ||
            (f.zero && (f.operation < FpOperation::kEq || f.operation > FpOperation::kLe)))
          return "invalid FP operand mode";
        if (n.fpsr_in != fp_effect) return "broken FP status order";
        if (!use(n.fpcr_in, Type::kI64)''')
s=s.replace('        available[n.fpsr_out] = true;','        available[n.fpsr_out] = true;\n        fp_effect = n.fpsr_out;')
s=s.replace('      if (edge.arguments[kMemorySlot] != effect)', '      if (edge.arguments[kFpsrSlot] != fp_effect) return "edge loses FP status effects";\n      if (edge.arguments[kMemorySlot] != effect)')
p.write_text(s)
p=root/'runtime/arm64/unified_native_test.cc';s=p.read_text()
new=r'''
#include "math_fp_oracle.inc"
#include "lsx_normal_fp_oracle.inc"
template <typename Oracle>
void NativeFpOracle(const Oracle& test, const uint64_t (&values)[2][128], unsigned& forms) {
  if (!opt::SupportsArm64(test.code[0], 0x4000)) return;
  ++forms;
  for (unsigned alias = 0; alias < 3; ++alias) {
    const uint32_t word = test.code[alias];
    SCOPED_TRACE(testing::Message() << test.name << " alias=" << alias);
    const std::vector<uint32_t> words{word, 0xd503201f, 0xd503201f, 0xd503201f};
    MachineCode code;
    TranslationMetrics metrics;
    Compile(words, code, metrics);
    ASSERT_EQ(metrics.unified_native_regions, 1u);
    ScopedExecRegion exec(&code);
    for (unsigned control = 0; control < 16; ++control)
      for (unsigned block = 0; block < 16; ++block) {
        uint64_t hash = 14695981039346656037ULL;
        auto mix = [&](uint64_t value) { hash = (hash ^ value) * 1099511628211ULL; };
        for (unsigned seed = block * 8; seed < block * 8 + 8; ++seed) {
          ThreadState state{};
          for (unsigned reg = 0; reg < 4; ++reg) {
            const unsigned registers[] = {1, 2, 0, 31};
            for (unsigned lane = 0; lane < 128 / test.width; ++lane)
              state.cpu.v[registers[reg]] |= __uint128_t{
                  values[test.width == 64][(seed + lane * 17 + reg * 29) % 128]} << (lane * test.width);
          }
          state.cpu.x[0] = uint64_t(state.cpu.v[1]);
          state.cpu.x[1] = uint64_t(state.cpu.v[2]);
          state.cpu.x[2] = uint64_t(state.cpu.v[0]);
          state.cpu.flags = 0xb;
          state.cpu.cached_fpcr = ((control & 3) << 22) | ((control >> 2) << 24);
          state.cpu.emulated_fpsr = 0x08000002;
          uint32_t saved, observed;
          constexpr uint32_t sentinel = 0x001f0300;
          asm volatile("movfcsr2gr %0, $fcsr0\nmovgr2fcsr $fcsr0, %1"
                       : "=&r"(saved) : "r"(sentinel) : "memory");
          ExecuteNative(exec.GetHostCodeAddr(), words, state);
          asm volatile("movfcsr2gr %0, $fcsr0\nmovgr2fcsr $fcsr0, %1"
                       : "=&r"(observed) : "r"(saved) : "memory");
          ASSERT_EQ(observed, sentinel);
          ASSERT_EQ(state.cpu.cached_fpcr, ((control & 3) << 22) | ((control >> 2) << 24));
          for (unsigned reg : {0u, 1u, 2u, 31u}) {
            mix(uint64_t(state.cpu.v[reg])); mix(uint64_t(state.cpu.v[reg] >> 64));
          }
          mix(state.cpu.x[0]); mix(state.cpu.x[1]);
          mix(uint64_t{state.cpu.flags} << 28); mix(state.cpu.emulated_fpsr);
          ASSERT_EQ(state.cpu.insn_addr, ToGuestAddr(words.data() + words.size()));
        }
        ASSERT_EQ(hash, test.hash[alias][control][block]) << "control=" << control << " block=" << block;
      }
  }
}
TEST(UnifiedNativeTest, FloatingPointMatchesIndependentQemuOracleAndRestoresHostFcsr) {
  unsigned math_forms = 0, ordinary_forms = 0;
  for (const auto& test : kMathFpOracle) NativeFpOracle(test, kMathFpValues, math_forms);
  for (const auto& test : kLsxNormalFpOracle) NativeFpOracle(test, kLsxNormalFpValues, ordinary_forms);
  // An accidental decode regression must not turn this into an empty pass.
  EXPECT_GE(math_forms, 50u);
  EXPECT_GE(ordinary_forms, 5u);
  RecordProperty("math_forms", math_forms);
  RecordProperty("ordinary_forms", ordinary_forms);
}
TEST(UnifiedNativeTest, DeadNumericResultRetainsStickyStatusAndLocalCallsPreserveLiveValues) {
  std::vector<uint32_t> words;
  for (unsigned r = 0; r < 24; ++r) words.push_back(0x91000400u | (r << 5) | r);
  // Every invalid result except the last is dead; all FPSR dependencies remain live.
  for (unsigned i = 0; i < 8; ++i) words.push_back(0x6e22dc20);
  words.push_back(0x4e080c60); // DUP v0.2d, x3 overwrites the last invalid result too.
  words.push_back(0xd53b4428); // MRS x8, FPSR.
  words.push_back(0xd53b4409); // MRS x9, FPCR.
  MachineCode code;
  TranslationMetrics metrics;
  Compile(words, code, metrics);
  ASSERT_GT(metrics.unified_native_spills, 0u);
  ScopedExecRegion exec(&code);
  ThreadState actual{}, expected{};
  for (unsigned r = 0; r < 31; ++r) actual.cpu.x[r] = 0x12345678 + r;
  actual.cpu.v[1] = __uint128_t{0x7f8000007f800000ULL} << 64 | 0x7f8000007f800000ULL;
  actual.cpu.cached_fpcr = 0x03000000;
  actual.cpu.emulated_fpsr = 0x08000002;
  actual.cpu.flags = 0xb;
  expected.cpu = actual.cpu;
  for (unsigned r = 0; r < 24; ++r) ++expected.cpu.x[r];
  expected.cpu.v[0] = __uint128_t{expected.cpu.x[3]} << 64 | expected.cpu.x[3];
  expected.cpu.emulated_fpsr |= 1;
  expected.cpu.x[8] = expected.cpu.emulated_fpsr;
  expected.cpu.x[9] = expected.cpu.cached_fpcr;
  expected.cpu.insn_addr = ToGuestAddr(words.data() + words.size());
  ExecuteNative(exec.GetHostCodeAddr(), words, actual);
  Compare(actual.cpu, expected.cpu);
}
TEST(UnifiedNativeTest, FloatingPointSpillsAndStatusRecoverBeforeFollowingFault) {
  void* area = mmap(nullptr, 4096, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  ASSERT_NE(area, MAP_FAILED);
  std::vector<uint32_t> words;
  for (unsigned r = 0; r < 24; ++r) words.push_back(0x6e20dc00u | (31u << 16) | (30u << 5) | r);
  words.push_back(0xf9400380); // LDR x0, [x28].
  words.push_back(0x91000400);
  MachineCode code;
  TranslationMetrics metrics;
  Compile(words, code, metrics);
  ASSERT_GT(metrics.unified_native_spills, 0u);
  auto installed = GetDefaultCodePoolInstance()->Add(&code);
  ThreadState actual{}, expected{};
  actual.cpu.v[30] = __uint128_t{0x7f8000007f800000ULL} << 64 | 0x7f8000007f800000ULL;
  actual.cpu.cached_fpcr = 0x03000000;
  actual.cpu.emulated_fpsr = 0x08000002;
  actual.cpu.flags = 0xb;
  actual.cpu.x[28] = ToGuestAddr(area);
  expected.cpu = actual.cpu;
  for (unsigned r = 0; r < 24; ++r)
    expected.cpu.v[r] = __uint128_t{0x7fc000007fc00000ULL} << 64 | 0x7fc000007fc00000ULL;
  expected.cpu.emulated_fpsr |= 1;
  expected.cpu.insn_addr = ToGuestAddr(words.data() + 24);
  struct sigaction action{}, previous{};
  action.sa_sigaction = Fault; action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGSEGV, &action, &previous), 0);
  active = &actual; fault_seen = 0;
  ExecuteNative(installed, words, actual);
  EXPECT_EQ(fault_seen, 1);
  Compare(actual.cpu, expected.cpu);
  ASSERT_EQ(sigaction(SIGSEGV, &previous, nullptr), 0);
  active = nullptr;
  ASSERT_EQ(munmap(area, 4096), 0);
}
'''
marker='}  // namespace\n}  // namespace berberis\n';assert s.endswith(marker);s=s[:-len(marker)]+new+marker;p.write_text(s)
p=root/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt\n';assert s.endswith(marker)
new=r'''
TEST(UnifiedIRTest, FloatingPointHasIndependentResultAndOrderedStatusWithRecovery) {
  const std::array<uint32_t, 4> words{0x6e22dc20, 0x4e22cc20, 0xf9400020, 0xd53b4423};
  auto built = BuildArm64Region(words, 0x4000);
  ASSERT_TRUE(built.region);
  const auto& r = *built.region;
  ASSERT_FALSE(Verify(r));
  const auto& nodes = r.blocks[1].nodes;
  ASSERT_EQ(nodes[0].op, Op::kFloat);
  ASSERT_EQ(nodes[1].op, Op::kFloat);
  EXPECT_EQ(nodes[1].fpsr_in, nodes[0].fpsr_out);
  EXPECT_EQ(r.snapshots[0].values[kFpsrSlot], nodes[1].fpsr_out);
  EXPECT_EQ(r.values[nodes[0].output].type, Type::kV128);
  EXPECT_EQ(r.values[nodes[0].fpsr_out].type, Type::kI64);
  const std::array<unsigned, 2> regs{4, 5};
  auto plan = AllocateNative(r, regs, regs);
  ASSERT_TRUE(plan);
  ASSERT_TRUE(plan->locations[nodes[1].fpsr_out]);
  EXPECT_TRUE(LowerRecovery(r, 0, plan->locations, 7, 100, 104, {32,32,plan->spill_bytes}));
  auto invalid = r;
  invalid.blocks[1].nodes[1].fpsr_in = r.blocks[1].parameters[kFpsrSlot];
  EXPECT_TRUE(Verify(invalid));
  invalid = r;
  invalid.blocks[1].successors[0].arguments[kFpsrSlot] = r.blocks[1].parameters[kFpsrSlot];
  EXPECT_TRUE(Verify(invalid));
  invalid = r;
  invalid.blocks[1].nodes[0].fpsr_out = invalid.blocks[1].nodes[0].output;
  EXPECT_TRUE(Verify(invalid));
  GuestState state, saved;
  BoundedMemory memory;
  EXPECT_EQ(Execute(r, state, memory).status, ExecuteStatus::kUnsupportedFloatingPoint);
  EXPECT_EQ(state, saved); // Never silently use host C++ float semantics.
}
'''
s=s[:-len(marker)]+new+marker;p.write_text(s)
print('Independent oracle, dead result, high-pressure and recovery tests added')
