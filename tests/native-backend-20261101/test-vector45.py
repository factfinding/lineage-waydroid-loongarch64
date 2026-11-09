from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorWideningNarrowingMatchesIndependentArmOracleAndIr)');z=s.index('TEST(UnifiedNativeTest, IntegerVectorWidenNarrowKeeps',a);c=s[a:z].replace('Vector42','Vector45').replace('IntegerVectorWideningNarrowingMatches','IntegerVectorLongPairReductionAndHighNarrowMatches').replace('2248u','232u')
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_vector45.inc"\n#include "unified_vector45_oracle.inc"\n'+c+'''TEST(UnifiedNativeTest, IntegerVectorLongPairAndHighNarrowKeepsLiveSpillsAcrossLoop) {
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r)words.push_back((kUnifiedVector45Cases[2].words[0]&~0x3ffu)|(r<<5)|r);
  for(unsigned r=0;r<24;++r)words.push_back((kUnifiedVector45Cases[18].words[0]&~0x3ffu)|(r<<5)|r);
  words.push_back(0xd1000529);words.push_back(Cbnz(9,-49));
  MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ASSERT_GT(metrics.unified_native_spills,0u);
  ScopedExecRegion exec(&code);uint64_t random=0x45194519;
  for(unsigned trial=0;trial<128;++trial){ThreadState actual{},expected{};
    for(auto& v:actual.cpu.v)v=(__uint128_t{Rand(random)}<<64)|Rand(random);
    actual.cpu.x[9]=trial%7+1;expected.cpu=actual.cpu;VectorIrExpected(words,expected);
    ExecuteNative(exec.GetHostCodeAddr(),words,actual);Compare(actual.cpu,expected.cpu);
  }
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorLongPairAndHighNarrowRejectInvalidShapes) {
  const std::array<uint32_t,1> words{0x0e202820};auto built=BuildArm64Region(words,0x4000);ASSERT_TRUE(built.region);
  ASSERT_FALSE(Verify(*built.region));EXPECT_TRUE(VectorPairLong(built.region->blocks[1].nodes[0].vector_op));
  auto bad=*built.region;bad.blocks[1].nodes[0].immediate=64;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].vector_op=VectorOperation::kSaddlv;bad.blocks[1].nodes[0].immediate=32;EXPECT_TRUE(Verify(bad));
  const std::array<uint32_t,1> hn{0x0e224020};built=BuildArm64Region(hn,0x4000);ASSERT_TRUE(built.region);
  ASSERT_FALSE(Verify(*built.region));EXPECT_TRUE(VectorHighNarrow(built.region->blocks[1].nodes[0].vector_op));
  bad=*built.region;bad.blocks[1].nodes[0].shift=1;EXPECT_TRUE(Verify(bad));
}
'''+marker);p.write_text(s)
