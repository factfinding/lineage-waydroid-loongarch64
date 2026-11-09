from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text()
s=s.replace('    reference.slots[31].low = actual.cpu.sp;', '''    for (unsigned r = 0; r < 32; ++r)
      reference.slots[32 + r] = {uint64_t(actual.cpu.v[r]), uint64_t(actual.cpu.v[r] >> 64)};
    reference.slots[31].low = actual.cpu.sp;''')
s=s.replace('    EXPECT_EQ(reference.slots[31].low, expected.cpu.sp);', '''    for (unsigned r = 0; r < 32; ++r) {
      EXPECT_EQ(reference.slots[32 + r].low, uint64_t(expected.cpu.v[r])) << r;
      EXPECT_EQ(reference.slots[32 + r].high, uint64_t(expected.cpu.v[r] >> 64)) << r;
    }
    EXPECT_EQ(reference.slots[31].low, expected.cpu.sp);''')
s=s.replace('  state.slots[31].low = initial.sp;', '''  for (unsigned r = 0; r < 32; ++r)
    state.slots[32 + r] = {uint64_t(initial.v[r]), uint64_t(initial.v[r] >> 64)};
  state.slots[31].low = initial.sp;''')
s=s.replace('  EXPECT_EQ(state.slots[31].low, expected.sp);', '''  for (unsigned r = 0; r < 32; ++r) {
    EXPECT_EQ(state.slots[32 + r].low, uint64_t(expected.v[r])) << r;
    EXPECT_EQ(state.slots[32 + r].high, uint64_t(expected.v[r] >> 64)) << r;
  }
  EXPECT_EQ(state.slots[31].low, expected.sp);''')
new='''
uint32_t VectorCopy(unsigned imm4, unsigned size, unsigned lane, unsigned rd, unsigned rn,
                    bool q = true, bool element_insert = false) {
  return 0x0e000400u | (uint32_t(q) << 30) | (uint32_t(element_insert) << 29) |
         (((1u << size) | (lane << (size + 1))) << 16) | (imm4 << 11) | (rn << 5) | rd;
}
TEST(UnifiedNativeTest, VectorLaneCopiesPreserveOtherLanesAndClearNarrowResults) {
  for (unsigned size = 0; size < 4; ++size)
    for (unsigned lane = 0; lane < (16u >> size); ++lane)
      for (unsigned rd : {0u, 1u, 31u}) {
        Differential({VectorCopy(3, size, lane, rd, 0), VectorCopy(7, size, lane, 2, rd, size == 3),
                      VectorCopy(0, size, lane, 3, rd), VectorCopy(1, size, 0, 4, 31)}, 32);
        for (unsigned src = 0; src < (16u >> size); ++src)
          Differential({VectorCopy(src << size, size, lane, rd, 1, true, true),
                        VectorCopy(0, size, lane, 3, rd), 0x91000400, 0x91000400}, 8);
        if (size < 3)
          Differential({VectorCopy(0, size, lane, rd, 1, false), VectorCopy(1, size, 0, 3, 0, false),
                        VectorCopy(5, size, lane, 2, 1, true), 0x91000400}, 32);
        if (size < 2)
          Differential({VectorCopy(5, size, lane, 2, 1, false), 0x91000400, 0x91000400, 0x91000400}, 32);
      }
}
TEST(UnifiedNativeTest, VectorSpillsParallelEdgesAndLoopsKeepBothHalves) {
  std::vector<uint32_t> pressure;
  for (unsigned r = 0; r < 24; ++r) pressure.push_back(VectorCopy(3, 3, r & 1, r, r));
  for (unsigned r = 0; r < 24; ++r) pressure.push_back(VectorCopy(7, 3, r & 1, r, r));
  MachineCode code;
  TranslationMetrics metrics;
  Compile(pressure, code, metrics);
  ASSERT_GT(metrics.unified_native_spills, 0u);
  Differential(pressure, 32);
  // Swap complete vectors using a temporary, including a root backedge.
  Differential({VectorCopy(0, 3, 0, 2, 0), VectorCopy(8, 3, 1, 2, 0, true, true),
                VectorCopy(0, 3, 0, 0, 1), VectorCopy(8, 3, 1, 0, 1, true, true),
                VectorCopy(0, 3, 0, 1, 2), VectorCopy(8, 3, 1, 1, 2, true, true),
                0xd1000529, Cbnz(9, -7)}, 64);
}
void VectorMemoryDifferential(uint32_t op, bool unaligned = false) {
  alignas(16) std::array<uint8_t, 512> data;
  for (unsigned i = 0; i < data.size(); ++i) data[i] = (i * 73 + 0x81) & 255;
  std::vector<uint32_t> words{0x91000463, op, 0x91000463, 0x91000463};
  MachineCode code;
  TranslationMetrics metrics;
  Compile(words, code, metrics);
  ScopedExecRegion exec(&code);
  auto before = data;
  ThreadState actual{}, expected{};
  for (unsigned r = 0; r < 32; ++r)
    actual.cpu.v[r] = (__uint128_t{0x9876543210fedcbaULL + r} << 64) | (0xabcdef0123456789ULL - r);
  actual.cpu.x[1] = 1;
  actual.cpu.x[2] = actual.cpu.sp = ToGuestAddr(data.data() + 160 + unsigned(unaligned));
  actual.cpu.flags = 13;
  expected.cpu = actual.cpu;
  expected.cpu.insn_addr = ToGuestAddr(words.data());
  for (unsigned i = 0; i < words.size(); ++i) InterpretInsn(&expected);
  auto expected_data = data;
  data = before;
  MemoryReference(words, actual.cpu, expected.cpu, data.data(), data.size());
  EXPECT_EQ(data, expected_data);
  data = before;
  ExecuteNative(exec.GetHostCodeAddr(), words, actual);
  Compare(actual.cpu, expected.cpu);
  EXPECT_EQ(data, expected_data);
}
TEST(UnifiedNativeTest, VectorMemoryWidthsAddressingWritebackAndRegister31) {
  for (unsigned size = 0; size <= 4; ++size)
    for (bool load : {false, true})
      for (unsigned rn : {2u, 31u})
        for (unsigned rt : {2u, 31u}) {
          const uint32_t bits = (size == 4 ? 0x00800000u : size << 30) |
                                (unsigned(load) << 22) | (rn << 5) | rt;
          VectorMemoryDifferential(0x3d000000u | bits | (3u << 10));
          for (unsigned mode : {0u, 1u, 3u})
            for (int offset : {-16, 0, 7})
              VectorMemoryDifferential(0x3c000000u | bits | ((uint32_t(offset) & 511) << 12) | (mode << 10), true);
          for (unsigned extend : {2u, 3u, 6u, 7u})
            for (unsigned scaled : {0u, 1u})
              VectorMemoryDifferential(0x3c200800u | bits | (1u << 16) | (extend << 13) | (scaled << 12));
        }
  for (uint32_t invalid : {0x7dc00000u, 0xfd800000u, 0x3c200800u, 0xec000000u, 0x1cffffffu})
    EXPECT_FALSE(opt::SupportsArm64(invalid, 0x4000));
}
TEST(UnifiedNativeTest, VectorPairAndLiteralMemoryMatchIndependentInterpreter) {
  for (unsigned size = 0; size < 3; ++size)
    for (bool load : {false, true})
      for (unsigned mode = 0; mode < 4; ++mode)
        for (unsigned rn : {2u, 31u}) {
          const uint32_t word = 0x2c000000u | (size << 30) | (mode << 23) | (unsigned(load) << 22) |
                                (0x7du << 15) | (31u << 10) | (rn << 5) | 2;
          VectorMemoryDifferential(word, true);
        }
  for (unsigned opc = 0; opc < 3; ++opc) {
    std::vector<uint32_t> words{0x91000463, 0xd503201f, 0x1c000000u | (opc << 30) | (0x7fffeu << 5) | 31, 0xd503201f};
    MachineCode code;
    TranslationMetrics metrics;
    Compile(words, code, metrics);
    ScopedExecRegion exec(&code);
    ThreadState actual{}, expected{};
    expected.cpu.insn_addr = ToGuestAddr(words.data());
    for (unsigned i = 0; i < words.size(); ++i) InterpretInsn(&expected);
    MemoryReference(words, actual.cpu, expected.cpu, words.data(), words.size() * 4);
    ExecuteNative(exec.GetHostCodeAddr(), words, actual);
    Compare(actual.cpu, expected.cpu);
  }
}
TEST(UnifiedNativeTest, VectorFaultRestoresDirtySpilledLanesAndDefersWriteback) {
  auto* area = static_cast<uint8_t*>(mmap(nullptr, 8192, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0));
  ASSERT_NE(area, MAP_FAILED);
  ASSERT_EQ(mprotect(area + 4096, 4096, PROT_NONE), 0);
  struct sigaction action{}, previous{};
  action.sa_sigaction = Fault;
  action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGSEGV, &action, &previous), 0);
  for (bool load : {false, true})
    for (bool pair : {false, true})
      for (unsigned successful_halves = 0; successful_halves < (pair ? 4u : 2u); ++successful_halves) {
        std::vector<uint32_t> words;
        for (unsigned r = 0; r < 24; ++r) words.push_back(VectorCopy(3, 3, r & 1, r, r));
        const uint32_t op = pair ? 0xac800000u | (1u << 10) : 0x3c800400u;
        words.push_back(op | (unsigned(load) << 22) | (28u << 5));
        words.push_back(0x91000400);
        MachineCode code;
        TranslationMetrics metrics;
        Compile(words, code, metrics);
        ASSERT_GT(metrics.unified_native_spills, 0u);
        auto installed = GetDefaultCodePoolInstance()->Add(&code);
        ThreadState actual{}, expected{};
        for (unsigned r = 0; r < 31; ++r) actual.cpu.x[r] = 0x12345678 + r;
        for (unsigned r = 0; r < 32; ++r) actual.cpu.v[r] = (__uint128_t{0xfedcba9876543210ULL + r} << 64) | (0x876543210abcdefULL + r);
        actual.cpu.x[28] = ToGuestAddr(area + 4096 - successful_halves * 8);
        expected.cpu = actual.cpu;
        expected.cpu.insn_addr = ToGuestAddr(words.data());
        for (unsigned i = 0; i < 24; ++i) InterpretInsn(&expected);
        std::memset(area, 0, 4096);
        active = &actual;
        fault_seen = 0;
        ExecuteNative(installed, words, actual);
        EXPECT_EQ(fault_seen, 1);
        Compare(actual.cpu, expected.cpu);
        if (!load)
          for (unsigned i = 0; i < successful_halves; ++i) {
            uint64_t value = 0;
            std::memcpy(&value, area + 4096 - successful_halves * 8 + i * 8, 8);
            EXPECT_EQ(value, uint64_t(expected.cpu.v[i / 2] >> ((i & 1) * 64)));
          }
      }
  ASSERT_EQ(sigaction(SIGSEGV, &previous, nullptr), 0);
  active = nullptr;
  ASSERT_EQ(munmap(area, 8192), 0);
}
TEST(UnifiedNativeTest, VectorNodesRequireTargetLsxBeforePublishingCode) {
  std::vector<uint32_t> words{0x91000400, 0x91000400, 0x91000400, 0x3d800000}; // STR Q0,[X0]
  LiteTranslateParams p;
  p.enable_unified_native = true;
  p.enable_integer_ir = true;
  p.end_pc = ToGuestAddr(words.data() + words.size());
  p.target_hwcap = 0;
  MachineCode code;
  EXPECT_FALSE(std::get<0>(TryUnifiedNative(ToGuestAddr(words.data()), &code, p)));
  EXPECT_EQ(code.install_size(), 0u);
}
'''
# Fault, MemoryReference and all helpers have been declared above the final namespace close.
a=s.rindex('}  // namespace');a=s.rindex('}  // namespace',0,a)
s=s[:a]+new+s[a:];p.write_text(s)
