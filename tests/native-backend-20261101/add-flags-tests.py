from pathlib import Path
p=Path(__file__).parent/'source/runtime/arm64/unified_native_test.cc'
s=p.read_text()
pos=s.index('TEST(UnifiedNativeTest, MoveWideDiamondsLoopsAndUnchangedState)')
s=s[:pos]+r'''TEST(UnifiedNativeTest, FlagArithmeticCarryAndExtendedOperands) {
  for (unsigned wide = 0; wide < 2; ++wide)
    for (unsigned sub = 0; sub < 2; ++sub) {
      uint32_t sf = wide << 31, op = sub << 30;
      for (unsigned flag = 0; flag < 2; ++flag) {
        const uint32_t carry = sf | op | (flag << 29) | 0x1a010002u;
        // Exercise all operand extremes and both input carry states, then consume
        // generated flags before subsequent writes can hide a wrong result.
        Differential({carry, 0x9a9f37e3, carry ^ 3, 0x9a9f77e4}, 1024);
        for (unsigned extend = 0; extend < 8; ++extend)
          for (unsigned shift : {0u, 1u, 4u}) {
            uint32_t code = sf | op | (flag << 29) | 0x0b210000u | (extend << 13) | (shift << 10);
            Differential({code | 2, code | 0, code | (31 << 5) | 31, 0x9a9f37e3}, 64);
          }
      }
      for (unsigned kind = 0; kind < 3; ++kind)
        for (unsigned shift : {0u, 1u, 31u, wide ? 63u : 7u}) {
          uint32_t code = sf | op | 0x2b010000u | (kind << 22) | (shift << 10);
          Differential({code | 2, 0x9a9f37e3, code | 31, 0x9a9f77e4}, 128);
        }
      for (unsigned imm : {0u, 1u, 4095u})
        for (unsigned shift : {0u, 1u}) {
          uint32_t code = sf | op | 0x31000000u | (shift << 22) | (imm << 10);
          Differential({code | 2, code | (31 << 5) | 31, 0x9a9f37e3, code | 0}, 128);
        }
    }
}
TEST(UnifiedNativeTest, LogicalFlagsAndZeroRegister) {
  for (unsigned wide = 0; wide < 2; ++wide)
    for (unsigned invert = 0; invert < 2; ++invert)
      for (unsigned shift = 0; shift < 4; ++shift) {
        uint32_t code = (wide << 31) | 0x6a010000u | (invert << 21) | (shift << 22) | (7 << 10);
        Differential({code | 2, 0x9a9f37e3, code | 31, 0x9a9f77e4}, 128);
      }
  Differential({0xf2401c02, 0x9a9f37e3, 0x72001c1f, 0x9a9f77e4}, 128);
}
TEST(UnifiedNativeTest, ConditionalSelectCompareAndAllConditions) {
  for (unsigned wide = 0; wide < 2; ++wide)
    for (unsigned cc = 0; cc < 16; ++cc) {
      for (unsigned op = 0; op < 4; ++op) {
        uint32_t code = (wide << 31) | 0x1a810000u | (cc << 12) | ((op >> 1) << 30) | ((op & 1) << 10);
        Differential({code | 2, code | 0, code | 33, code | 31}, 256);
      }
      for (unsigned sub = 0; sub < 2; ++sub)
        for (unsigned immediate = 0; immediate < 2; ++immediate)
          for (unsigned nzcv = 0; nzcv < 16; ++nzcv) {
            uint32_t code = (wide << 31) | (sub << 30) | 0x3a410000u | (cc << 12) | (immediate << 11) | nzcv;
            Differential({code, 0x9a9f37e3, code | (31 << 5), 0x9a9f77e4}, 32);
          }
    }
}
TEST(UnifiedNativeTest, FlagAndBitBranchesAcrossJoinsAndLoops) {
  for (unsigned cc = 0; cc < 16; ++cc)
    Differential({0x54000060u | cc, 0x91000400, 0x14000002, 0xd1000400, 0x8b000021}, 256);
  for (unsigned bit = 0; bit < 64; ++bit)
    for (unsigned nonzero = 0; nonzero < 2; ++nonzero) {
      uint32_t branch = 0x36000060u | ((bit >> 5) << 31) | ((bit & 31) << 19) | (nonzero << 24);
      Differential({branch, 0x91000400, 0x14000002, 0xd1000400, 0x8b000021}, 128);
    }
  // SUBS x9,x9,#1; B.NE backedge, including the root-block entry edge.
  Differential({0x91000400, 0x91000421, 0xf1000529, 0x54ffffa1}, 128);
  // Two predecessors produce different flag values, consumed at the join.
  Differential({0xb4000068, 0xb1000402, 0x14000002, 0xf1000402, 0x9a9f37e3}, 128);
}
TEST(UnifiedNativeTest, OverwrittenPureFlagCalculationsAreNotEmitted) {
  std::vector<uint32_t> repeated{0xab01001f, 0xab01001f, 0xab01001f, 0xab010002};
  std::vector<uint32_t> minimal{0xd280001f, 0xd280001f, 0xd280001f, 0xab010002};
  MachineCode a, b;
  TranslationMetrics ma, mb;
  Compile(repeated, a, ma);
  Compile(minimal, b, mb);
  EXPECT_EQ(a.install_size(), b.install_size());
  Differential(repeated, 128);
}
''' +s[pos:]
s=s.replace('0x394001ef, 0xeb11015f','0x394001ef, 0x4e22cc20')
pos=s.index('TEST(UnifiedNativeTest, UnsupportedTailDoesNotSplitExistingRegion)')
s=s[:pos]+r'''TEST(UnifiedNativeTest, FaultRetainsEarlierFlagsAndDiscardedLoadStillFaults) {
  void* bad = mmap(nullptr, 4096, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  ASSERT_NE(bad, MAP_FAILED);
  // ADDS x2,x0,x1; CSEL x3,x0,x1,CS; LDR xzr,[x28]; SUBS xzr,x0,x0.
  // The last instruction overwrites NZCV only on success. Recovery needs ADDS.
  std::vector<uint32_t> words{0xab010002, 0x9a812003, 0xf940039f, 0xeb00001f};
  MachineCode code;
  TranslationMetrics metrics;
  Compile(words, code, metrics);
  auto installed = GetDefaultCodePoolInstance()->Add(&code);
  ASSERT_NE(installed, kNullHostCodeAddr);
  struct sigaction action{}, previous{};
  action.sa_sigaction = Fault;
  action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGSEGV, &action, &previous), 0);
  for (uint64_t value : {uint64_t{0}, UINT64_MAX, uint64_t{0x7fffffffffffffffULL}}) {
    ThreadState state{}, expected{};
    state.cpu.x[0] = value;
    state.cpu.x[1] = 1;
    state.cpu.x[28] = ToGuestAddr(bad);
    state.cpu.flags = 15;
    state.cpu.cached_fpcr = 0x1000000;
    state.cpu.emulated_fpsr = 0x8000002;
    expected.cpu = state.cpu;
    expected.cpu.insn_addr = ToGuestAddr(words.data());
    InterpretInsn(&expected);
    InterpretInsn(&expected);
    active = &state;
    fault_seen = 0;
    ExecuteNative(installed, words, state);
    EXPECT_EQ(fault_seen, 1);
    Compare(state.cpu, expected.cpu);
  }
  ASSERT_EQ(sigaction(SIGSEGV, &previous, nullptr), 0);
  active = nullptr;
  ASSERT_EQ(munmap(bad, 4096), 0);
}
''' +s[pos:]
# Existing signal test now also checks flags written before the polled backedge.
s=s.replace('{0x91000400, 0x91000421, 0x91000442, 0x17fffffd}', '{0x91000400, 0x91000421, 0xb1000442, 0x17fffffd}')
s=s.replace('EXPECT_EQ(state.cpu.x[0], state.cpu.x[2]);','EXPECT_EQ(state.cpu.x[0], state.cpu.x[2]);\n  EXPECT_EQ(state.cpu.flags, 0u);')
p.write_text(s)
