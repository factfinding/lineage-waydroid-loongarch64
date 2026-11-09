from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorWideningNarrowingMatchesIndependentArmOracleAndIr)');z=s.index('TEST(UnifiedNativeTest, IntegerVectorWidenNarrowKeeps',a);c=s[a:z].replace('Vector42','Immediate47').replace('IntegerVectorWideningNarrowingMatches','IntegerVectorModifiedImmediatesMatch').replace('2248u','30720u').replace('trial < 256','trial < 4').replace('index * 256','index * 4')
c=c.replace('''  for (const auto& test : kUnifiedImmediate47Cases)
    for (uint32_t word : test.words) {''','''  for (uint32_t word : kUnifiedImmediate47Codes) {''',1).replace('test.name << " word="','"word="',1)
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_immediate47.inc"\n#include "unified_immediate47_oracle.inc"\n'+c+'''TEST(UnifiedNativeTest, IntegerVectorModifiedImmediatesKeepLiveSpillsAndClearInactiveHighHalf) {
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r)words.push_back(0x4f001420u|r); // ORR .4S,#1
  for(unsigned r=0;r<24;++r)words.push_back(0x2f001420u|r); // BIC .2S,#1, clears high64
  words.push_back(0xd1000529);words.push_back(Cbnz(9,-49));
  MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ASSERT_GT(metrics.unified_native_spills,0u);
  ScopedExecRegion exec(&code);uint64_t random=0x47194719;
  for(unsigned trial=0;trial<128;++trial){ThreadState actual{},expected{};
    for(auto& v:actual.cpu.v)v=(__uint128_t{Rand(random)}<<64)|Rand(random);
    actual.cpu.x[9]=trial%7+1;expected.cpu=actual.cpu;VectorIrExpected(words,expected);
    ExecuteNative(exec.GetHostCodeAddr(),words,actual);Compare(actual.cpu,expected.cpu);
    for(unsigned r=0;r<24;++r)EXPECT_EQ(uint64_t(actual.cpu.v[r]>>64),0u);
  }
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorModifiedImmediateReadModifyWriteUsesTypedNodes) {
  const std::array<uint32_t,1> words{0x4f001420};auto built=BuildArm64Region(words,0x4000);ASSERT_TRUE(built.region);
  ASSERT_FALSE(Verify(*built.region));const auto& nodes=built.region->blocks[1].nodes;
  ASSERT_EQ(nodes.back().op,Op::kVectorAlu);EXPECT_EQ(nodes.back().vector_op,VectorOperation::kOr);
  EXPECT_EQ(nodes.back().inputs[0],built.region->blocks[1].parameters[32]);EXPECT_EQ(nodes.back().fpsr_out,kInvalid);
  for(uint32_t reserved:{0x2f00f400u,0x0f000c00u,0x8f000400u})EXPECT_FALSE(SupportsArm64(reserved,0x4000));
}
'''+marker);p.write_text(s)
