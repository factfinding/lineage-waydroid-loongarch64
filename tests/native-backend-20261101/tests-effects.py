from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, RandomIntegerProgramsMatchIndependentInterpreter)')
s=s[:a]+'''TEST(UnifiedNativeTest, BarriersAndNzcvSystemAccessPreserveExactState) {
  for (unsigned option = 0; option < 16; ++option) {
    Differential({0x91000400, 0xd503309fu | (option << 8), 0xd50330bfu | (option << 8),
                  0xd50330dfu | (option << 8)}, 64);
  }
  for (unsigned source : {0u, 1u, 2u, 31u})
    for (unsigned cc = 0; cc < 16; ++cc) {
      // The MSR overwrites prior LBT flags; CSEL must not reuse their owner.
      Differential({0xeb01001f, 0xd51b4200u | source, 0x9a810004u | (cc << 12), 0xd53b4203}, 128);
    }
  Differential({0xd51b421f, 0xd53b421f, 0xd53b4201, 0xd503201f}, 64);
}
''' +s[a:];p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();a=s.index('TEST(UnifiedIRTest, PairFaultSnapshotsDeferRegistersButKeepCommittedMemory)')
s=s[:a]+'''TEST(UnifiedIRTest, BarrierEffectsStayOrderedBetweenMemoryOperations) {
  class OrderedMemory : public Memory {
   public:
    uint64_t value = 0; std::vector<unsigned> events;
    bool Load(uint64_t, unsigned, uint64_t& v) override { events.push_back(2); v = value; return true; }
    bool Store(uint64_t, unsigned, uint64_t v) override { events.push_back(1); value = v; return true; }
    void Barrier(unsigned kind, unsigned option) override { events.push_back(10 + kind); EXPECT_EQ(option, 15u); }
  } memory;
  const uint32_t words[]{0xf9000020, 0xd5033fbf, 0xf9400022, 0xd5033f9f, 0xd5033fdf};
  auto ir = BuildArm64Region(words, 0x4000); ASSERT_TRUE(ir.region); ASSERT_FALSE(Verify(*ir.region));
  GuestState state; state.slots[0].low = 123; state.slots[1].low = 0x1000;
  ASSERT_EQ(Execute(*ir.region, state, memory).status, ExecuteStatus::kExit);
  EXPECT_EQ(state.slots[2].low, 123u);
  EXPECT_EQ(memory.events, (std::vector<unsigned>{1, 11, 2, 10, 12}));
  for (auto& node : ir.region->blocks[1].nodes)
    if (node.op == Op::kBarrier) {
      auto saved = node; node.immediate = 16; EXPECT_TRUE(Verify(*ir.region)); node = saved;
      node.shift = 3; EXPECT_TRUE(Verify(*ir.region)); node = saved;
      node.memory_in = kInvalid; EXPECT_TRUE(Verify(*ir.region)); node = saved;
      node.snapshot = 0; EXPECT_TRUE(Verify(*ir.region)); node = saved;
    }
}
''' +s[a:];p.write_text(s)
p=Path(__file__).parent/'portable_sanitize.cc';s=p.read_text().replace('switch(next()%10)', 'switch(next()%14)').replace('   case 9:n.shift=next();break;', '''   case 9:n.shift=next();break;
   case 10:r.blocks[1].dynamic_target=next();break;
   case 11:n.immediate=next();break;
   case 12:r.blocks[1].dynamic_target=r.blocks[1].parameters[next()%kSlots];break;
   case 13:n.width=next();break;''');p.write_text(s)
p=b/'optimizing_translator/README.txt';s=p.read_text().replace('IR semantic v8;', 'IR semantic v9;');s+='''
DMB/DSB/ISB are explicit ordered memory-token effects with no scalar result or
fault snapshot. They cannot be removed as dead scalar nodes. Native DMB/DSB
conservatively use DBAR 0; ISB uses IBAR 0, matching existing runtime policy.
Guest IC IVAU invalidation and exclusive/atomic semantics remain separate gates.
MRS/MSR NZCV read/write the canonical SSA flag value; MSR invalidates hardware
condition reuse by value identity rather than mutating an invisible side state.
''';p.write_text(s)
