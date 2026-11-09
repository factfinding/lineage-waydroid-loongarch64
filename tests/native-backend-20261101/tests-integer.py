from pathlib import Path
p=Path(__file__).parent/'source/runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, RandomIntegerProgramsMatchIndependentInterpreter)')
s=s[:a]+'''TEST(UnifiedNativeTest, DivideAndWideMultiplyExtremeInputsAndAliases) {
  for (uint32_t opcode : {0x1ac00800u, 0x1ac00c00u, 0x9ac00800u, 0x9ac00c00u,
                          0x9b407c00u, 0x9bc07c00u})
    for (unsigned rd : {0u, 1u, 2u, 31u})
      for (unsigned rn : {0u, 2u, 31u})
        for (unsigned rm : {1u, 2u, 31u}) {
          uint32_t op = opcode | (rm << 16) | (rn << 5) | rd;
          // A live flag owner must also survive the new integer instructions.
          Differential({0xeb01001f, op, 0x9a810007, 0x910004e7}, 64);
        }
  for (uint32_t opcode : {0x9b200000u, 0x9b208000u, 0x9ba00000u, 0x9ba08000u})
    for (unsigned ra : {0u, 1u, 2u, 31u})
      for (unsigned rd : {0u, 1u, 2u, 31u}) {
        uint32_t op = opcode | (1u << 16) | (ra << 10) | rd;
        Differential({0x9100054a, op, 0x9100054a, 0x9100054a}, 128);
      }
}
TEST(UnifiedNativeTest, UnaryBitOperationsAndPcAddresses) {
  for (unsigned width : {32u, 64u})
    for (unsigned op = 0; op <= 5; ++op) {
      if (width == 32 && op == 3) continue;
      for (unsigned rn : {0u, 1u, 2u, 31u})
        for (unsigned rd : {0u, 1u, 31u}) {
          uint32_t insn = (width == 64 ? 0xdac00000u : 0x5ac00000u) | (op << 10) | (rn << 5) | rd;
          Differential({0x9100054a, insn, 0x9100054a, 0x9100054a}, 128);
        }
    }
  for (bool page : {false, true})
    for (int offset : {0, 1, -1, 1048575, -1048576}) {
      uint32_t imm = uint32_t(offset) & 0x1fffff;
      uint32_t op = (page ? 0x90000000u : 0x10000000u) | ((imm & 3) << 29) | ((imm >> 2) << 5);
      Differential({op, op | 1, op | 31, 0x91000421}, 32);
      std::vector<uint32_t> words{op, op | 1, op | 31, 0x91000421};
      MachineCode code; TranslationMetrics m; Compile(words, code, m);
      ScopedExecRegion exec(&code);
      // Execute the same generated code with a guest root on a different page
      // and page offset. ADRP must derive its page from the current guest PC.
      void* relocated = mmap(nullptr, 8192, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
      ASSERT_NE(relocated, MAP_FAILED);
      auto* guest = reinterpret_cast<uint32_t*>(static_cast<char*>(relocated) + 4076);
      std::copy(words.begin(), words.end(), guest);
      ThreadState actual{}, expected{};
      actual.cpu.insn_addr = ToGuestAddr(guest); expected.cpu = actual.cpu;
      for (unsigned i = 0; i < words.size(); ++i) InterpretInsn(&expected);
      SetResidence(actual, kOutsideGeneratedCode);
      berberis_RunGeneratedCode(&actual, AsHostCode(exec.GetHostCodeAddr()));
      Compare(actual.cpu, expected.cpu);
      ASSERT_EQ(munmap(relocated, 8192), 0);
    }
  for (uint32_t invalid : {0x5ac00c00u, 0xdac01800u, 0x1b407c00u, 0x5ac10800u})
    EXPECT_FALSE(opt::SupportsArm64(invalid, 0x4000));
}
''' +s[a:]
a=s.index('TEST(UnifiedNativeTest, UnsupportedPrefixRejectsWithoutEmissionAndDefaultStaysOff)')
s=s[:a]+'''TEST(UnifiedNativeTest, IndexedWritebackMatchesIndependentInterpreter) {
  alignas(16) std::array<uint8_t, 512> data;
  for (unsigned i = 0; i < data.size(); ++i) data[i] = (i * 73 + 0x81) & 255;
  for (unsigned size = 0; size < 4; ++size)
    for (unsigned opc = 0; opc < 4; ++opc) {
      if ((opc == 2 && size == 3) || (opc == 3 && size >= 2)) continue;
      for (unsigned mode : {1u, 3u})
        for (int offset : {-16, 0, 24})
          for (unsigned rn : {2u, 31u})
            for (unsigned rt : {0u, 31u}) {
              uint32_t op = (size << 30) | 0x38000000u | (opc << 22) |
                            ((uint32_t(offset) & 511) << 12) | (mode << 10) | (rn << 5) | rt;
              std::vector<uint32_t> words{0x91000463, op, 0x91000463, 0x91000463};
              MachineCode code; TranslationMetrics m; Compile(words, code, m); ScopedExecRegion exec(&code);
              auto before = data;
              ThreadState actual{}, expected{};
              actual.cpu.x[0] = 0x80fedcba98765432ULL;
              actual.cpu.x[2] = actual.cpu.sp = ToGuestAddr(data.data() + 128);
              actual.cpu.flags = 13; actual.cpu.x[3] = 7; expected.cpu = actual.cpu;
              expected.cpu.insn_addr = ToGuestAddr(words.data());
              for (unsigned i = 0; i < words.size(); ++i) InterpretInsn(&expected);
              auto expected_data = data; data = before;
              ExecuteNative(exec.GetHostCodeAddr(), words, actual);
              Compare(actual.cpu, expected.cpu); EXPECT_EQ(data, expected_data); data = before;
            }
    }
  // Architecturally constrained-unpredictable writeback/base overlaps remain
  // rejected, including store overlaps, rather than being assigned a policy.
  EXPECT_FALSE(opt::SupportsArm64(0xf8408421, 0x4000));
  EXPECT_FALSE(opt::SupportsArm64(0xf8008421, 0x4000));
}
TEST(UnifiedNativeTest, FailedIndexedAccessDoesNotCommitBaseOrDestination) {
  void* bad = mmap(nullptr, 4096, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  ASSERT_NE(bad, MAP_FAILED);
  struct sigaction action{}, previous{}; action.sa_sigaction = Fault; action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask); ASSERT_EQ(sigaction(SIGSEGV, &action, &previous), 0);
  for (bool store : {false, true})
    for (unsigned mode : {1u, 3u})
      for (unsigned rn : {2u, 31u}) {
        uint32_t op = (store ? 0xf8000000u : 0xf8400000u) | (8u << 12) | (mode << 10) | (rn << 5);
        std::vector<uint32_t> words{0x91000400, op, 0x91000400, 0x91000400};
        MachineCode code; TranslationMetrics m; Compile(words, code, m);
        auto installed = GetDefaultCodePoolInstance()->Add(&code); ASSERT_NE(installed, kNullHostCodeAddr);
        ThreadState state{}; state.cpu.x[0] = 100; state.cpu.flags = 11;
        state.cpu.x[2] = state.cpu.sp = ToGuestAddr(bad);
        active = &state; fault_seen = 0; ExecuteNative(installed, words, state);
        EXPECT_EQ(fault_seen, 1); EXPECT_EQ(state.cpu.x[0], 101u);
        EXPECT_EQ(state.cpu.x[2], ToGuestAddr(bad)); EXPECT_EQ(state.cpu.sp, ToGuestAddr(bad));
        EXPECT_EQ(state.cpu.flags, 11u); EXPECT_EQ(state.cpu.insn_addr, ToGuestAddr(words.data() + 1));
      }
  active = nullptr; ASSERT_EQ(sigaction(SIGSEGV, &previous, nullptr), 0); ASSERT_EQ(munmap(bad, 4096), 0);
}
''' +s[a:];p.write_text(s)
