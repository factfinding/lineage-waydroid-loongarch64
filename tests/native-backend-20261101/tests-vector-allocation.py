from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();needle='TEST(UnifiedNativeTest, VectorNodesRequireTargetLsxBeforePublishingCode) {'
new='''TEST(UnifiedNativeTest, PendingSignalMaterializesVectorLoopParameters) {
  std::vector<uint32_t> words{0x91000400, VectorCopy(3, 3, 1, 0, 0),
                              VectorCopy(0, 3, 1, 1, 0), 0x17fffffd};
  MachineCode code;
  TranslationMetrics metrics;
  Compile(words, code, metrics);
  ScopedExecRegion exec(&code);
  ThreadState state{};
  state.cpu.x[0] = 123;
  state.cpu.v[0] = (__uint128_t{456} << 64) | 789;
  state.pending_signals_status.store(kPendingSignalsPresent);
  ExecuteNative(exec.GetHostCodeAddr(), words, state);
  EXPECT_EQ(state.cpu.x[0], 124u);
  EXPECT_EQ(uint64_t(state.cpu.v[0]), 789u);
  EXPECT_EQ(uint64_t(state.cpu.v[0] >> 64), 124u);
  EXPECT_EQ(uint64_t(state.cpu.v[1]), 124u);
  EXPECT_EQ(uint64_t(state.cpu.v[1] >> 64), 124u);
  EXPECT_EQ(state.cpu.insn_addr, ToGuestAddr(words.data()));
}
TEST(UnifiedNativeTest, VectorAllocationSpillsAndRecoveryKeepDisjointBanks) {
  std::vector<uint32_t> words;
  for (unsigned r = 0; r < 24; ++r) {
    words.push_back(0x91000400u | (r << 5) | r);
    words.push_back(VectorCopy(3, 3, r & 1, r, r));
  }
  words.push_back(0x3dc00380); // LDR Q0,[X28]
  auto ir = opt::BuildArm64Region(words, 0x4000);
  ASSERT_TRUE(ir.region);
  const std::array<unsigned, 2> regs{4, 5}, vectors{9, 10};
  auto plan = opt::AllocateNative(*ir.region, regs, vectors);
  ASSERT_TRUE(plan);
  ASSERT_GT(plan->spilled_values, 0u);
  std::vector<unsigned> scalar, vector;
  for (const auto& loc : plan->locations)
    if (loc && loc->kind == opt::LocationKind::kSpill) {
      (loc->type == opt::Type::kV128 ? vector : scalar).push_back(loc->index);
      EXPECT_EQ(loc->index % (loc->type == opt::Type::kV128 ? 16 : 8), 0u);
    }
  ASSERT_FALSE(scalar.empty());
  ASSERT_FALSE(vector.empty());
  for (unsigned a : scalar)
    for (unsigned b : vector) EXPECT_TRUE(a + 8 <= b || b + 16 <= a);
  for (unsigned snap = 0; snap < ir.region->snapshots.size(); ++snap)
    EXPECT_TRUE(opt::LowerRecovery(*ir.region, snap, plan->locations, 1, 0, 4,
                                  {32, 32, plan->spill_bytes}));
  auto spilled = opt::AllocateNative(*ir.region, regs);
  ASSERT_TRUE(spilled);
  for (const auto& loc : spilled->locations)
    if (loc) EXPECT_NE(loc->kind, opt::LocationKind::kVector);
  const std::array<unsigned, 2> duplicate{9, 9};
  EXPECT_FALSE(opt::AllocateNative(*ir.region, regs, duplicate));
}
'''
assert needle in s;s=s.replace(needle,new+needle);p.write_text(s)
