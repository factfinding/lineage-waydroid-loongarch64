from pathlib import Path
p=Path(__file__).parent/'source/runtime/arm64/unified_native_test.cc';s=p.read_text()
s=s.replace('void NativeFpOracle(const Oracle& test, const uint64_t (&values)[2][128], unsigned& forms) {','void NativeFpOracle(const Oracle& test, const uint64_t (&values)[2][128], unsigned& forms, bool cube = false) {')
s=s.replace('for (unsigned seed = block * 8; seed < block * 8 + 8; ++seed) {','const unsigned chunk = cube ? 256 : 8;\n        for (unsigned seed = block * chunk; seed < (block + 1) * chunk; ++seed) {')
a='''            for (unsigned lane = 0; lane < 128 / test.width; ++lane)
              state.cpu.v[registers[reg]] |=
                  __uint128_t{values[test.width == 64][(seed + lane * 17 + reg * 29) % 128]}
                  << (lane * test.width);''';assert a in s
s=s.replace(a,'''            for (unsigned lane = 0; lane < 128 / test.width; ++lane) {
              const unsigned component = (reg == 0 ? seed >> 8 : reg == 1 ? seed >> 4 :
                  reg == 2 ? seed : (seed >> 8) + (seed >> 4) + seed) & 15;
              const unsigned index = cube ? component + lane * 17 : seed + lane * 17 + reg * 29;
              state.cpu.v[registers[reg]] |= __uint128_t{values[test.width == 64][index % 128]}
                  << (lane * test.width);
            }''')
marker='}  // namespace\n}  // namespace berberis\n';assert s.endswith(marker)
new=r'''
#include "unified_fp31_oracle.inc"
#include "fma_decode_oracle.inc"
TEST(UnifiedNativeTest, ScalarFusedAndDivideMatchQemuSpecialValueCube) {
  unsigned forms = 0;
  for (const auto& test : kUnifiedFp31Oracle)
    NativeFpOracle(test, kUnifiedFp31Values, forms, true);
  EXPECT_EQ(forms, 13u);
  RecordProperty("forms", forms);
  RecordProperty("native_executions", forms * 3 * 16 * 4096);
}
TEST(UnifiedNativeTest, ScalarFusedEveryAddendRegisterAndObservedEncoding) {
  for (const auto& test : kFmaDecodeOracle) {
    SCOPED_TRACE(testing::Message() << "word=" << std::hex << test.word);
    const std::vector<uint32_t> words{test.word, 0xd503201f, 0xd503201f, 0xd503201f};
    MachineCode code;
    TranslationMetrics metrics;
    Compile(words, code, metrics);
    ASSERT_EQ(metrics.unified_native_regions, 1u);
    ScopedExecRegion exec(&code);
    uint64_t hash = 14695981039346656037ULL;
    for (unsigned seed = 0; seed < 4; ++seed) {
      ThreadState state{};
      memcpy(state.cpu.v, kFmaDecodeVectors[(test.word >> 22) & 1][seed], sizeof(state.cpu.v));
      state.cpu.flags = 0xb;
      state.cpu.sp = 0x123456780;
      for (unsigned r = 0; r < 31; ++r) state.cpu.x[r] = 0x1122334455667788ULL + r;
      const CPUState initial = state.cpu;
      ExecuteNative(exec.GetHostCodeAddr(), words, state);
      const auto* vectors = reinterpret_cast<const uint64_t*>(state.cpu.v);
      for (unsigned i = 0; i < 64; ++i) hash = (hash ^ vectors[i]) * 1099511628211ULL;
      ASSERT_EQ(state.cpu.insn_addr, ToGuestAddr(words.data() + words.size()));
      EXPECT_EQ(memcmp(state.cpu.x, initial.x, sizeof(state.cpu.x)), 0);
      EXPECT_EQ(state.cpu.flags, initial.flags);
      EXPECT_EQ(state.cpu.sp, initial.sp);
      EXPECT_EQ(state.cpu.emulated_fpsr, 0u);
      EXPECT_EQ(state.cpu.cached_fpcr, 0u);
    }
    ASSERT_EQ(hash, test.hash);
  }
  RecordProperty("encodings_with_aliases", std::size(kFmaDecodeOracle));
}
TEST(UnifiedNativeTest, ScalarFusedAndDivideRecoverBothResultsAndStatusAtFollowingFault) {
  void* area = mmap(nullptr, 4096, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  ASSERT_NE(area, MAP_FAILED);
  const std::vector<uint32_t> words{0x1f420c20, 0x1e6618a4, 0xd53b4428, 0xf9400149};
  MachineCode code;
  TranslationMetrics metrics;
  Compile(words, code, metrics);
  auto installed = GetDefaultCodePoolInstance()->Add(&code);
  ThreadState state{};
  state.cpu.v[1] = 0x3ff0000000000000ULL;
  state.cpu.v[2] = 0x4000000000000000ULL;
  state.cpu.v[3] = 0x4008000000000000ULL;
  state.cpu.v[5] = 0x3ff0000000000000ULL;
  state.cpu.x[10] = ToGuestAddr(area);
  state.cpu.x[9] = 123;
  state.cpu.emulated_fpsr = 0x08000000;
  struct sigaction action{}, previous{};
  action.sa_sigaction = Fault; action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGSEGV, &action, &previous), 0);
  active = &state; fault_seen = 0;
  ExecuteNative(installed, words, state);
  EXPECT_EQ(fault_seen, 1);
  EXPECT_EQ(uint64_t(state.cpu.v[0]), 0x4014000000000000ULL);
  EXPECT_EQ(uint64_t(state.cpu.v[0] >> 64), 0u);
  EXPECT_EQ(uint64_t(state.cpu.v[4]), 0x7ff0000000000000ULL);
  EXPECT_EQ(uint64_t(state.cpu.v[4] >> 64), 0u);
  EXPECT_EQ(state.cpu.x[8], 0x08000002u);
  EXPECT_EQ(state.cpu.emulated_fpsr, 0x08000002u);
  EXPECT_EQ(state.cpu.x[9], 123u);
  EXPECT_EQ(state.cpu.insn_addr, ToGuestAddr(words.data() + 3));
  ASSERT_EQ(sigaction(SIGSEGV, &previous, nullptr), 0);
  active = nullptr;
  ASSERT_EQ(munmap(area, 4096), 0);
}
'''
s=s[:-len(marker)]+new+marker;p.write_text(s)
p=Path(__file__).parent/'source/runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt\n';assert s.endswith(marker)
s=s[:-len(marker)]+r'''
TEST(UnifiedIRTest, ScalarFusedUsesIndependentAddendAndRejectsInvalidShapes) {
  const std::array<uint32_t,4> words{0x1f420c20,0x1f620c20,0x1f628c20,0x1e6618a4};
  auto r=BuildArm64Region(words,0x4000);
  ASSERT_TRUE(r.region);
  ASSERT_FALSE(Verify(*r.region));
  const auto& block=r.region->blocks[1];
  EXPECT_EQ(block.nodes[0].inputs[2],block.parameters[35]);
  EXPECT_FALSE(block.nodes[0].fp.negate_addend);
  EXPECT_TRUE(block.nodes[1].fp.negate_addend);
  EXPECT_EQ(block.nodes[1].fp.operation,FpOperation::kFms);
  EXPECT_EQ(block.nodes[2].fp.operation,FpOperation::kFma);
  EXPECT_EQ(block.nodes[3].fp.operation,FpOperation::kDiv);
  auto bad=*r.region;
  bad.blocks[1].nodes[3].fp.negate_addend=true;
  EXPECT_TRUE(Verify(bad));
  for(uint32_t reserved : {0x1f820c20u,0x1fc20c20u,0x1ee21820u,0x2e62fc20u})
    EXPECT_FALSE(SupportsArm64(reserved,0x4000));
}
''' +marker;p.write_text(s)
