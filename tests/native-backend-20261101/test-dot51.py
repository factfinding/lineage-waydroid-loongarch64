from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturatingMultiplyHighMatchesIndependentArmOracleAndIr)');z=s.rfind('TEST(',a,s.index('IntegerVectorSaturatingMultiplyHighIgnoresInactiveLanes',a));c=s[a:z].replace('Satmul49','Dot51').replace('IntegerVectorSaturatingMultiplyHigh','IntegerVectorDot').replace('672u','160u').replace('0x4f7fd800u','0x4fbfe800u').replace('0x4f7fc800u','0x2e9f9400u')
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_dot51.inc"\n#include "unified_dot51_oracle.inc"\n'+c+'''TEST(UnifiedNativeTest, IntegerVectorDotUsesWordAccumulationWithoutQc) {
  for(bool uns:{false,true})for(unsigned byte:{128u,255u}) {
    std::vector<uint32_t> words{uns?0x6e829420u:0x4e829420u,0xd503201f,0xd503201f,0xd503201f};
    MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ScopedExecRegion exec(&code);
    ThreadState actual{};actual.cpu.v[0]=~__uint128_t{0};actual.cpu.v[1]=actual.cpu.v[2]=~__uint128_t{0}/255*byte;
    actual.cpu.emulated_fpsr=0x12;ExecuteNative(exec.GetHostCodeAddr(),words,actual);
    const int x=uns?int(byte):int(byte)-256;const uint32_t value=4*x*x-1;
    for(unsigned i=0;i<4;++i)EXPECT_EQ(uint32_t(actual.cpu.v[0]>>(i*32)),value);
    EXPECT_EQ(actual.cpu.emulated_fpsr,0x12u);
  }
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorDotRequiresWordsAndNoFpStatus) {
  const std::array<uint32_t,1> words{0x4e829420};auto built=BuildArm64Region(words,0x4000);ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  const auto& n=built.region->blocks[1].nodes[0];EXPECT_EQ(n.vector_op,VectorOperation::kSdot);EXPECT_EQ(n.fpsr_out,kInvalid);
  auto bad=*built.region;bad.blocks[1].nodes[0].immediate=8;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].width=32;EXPECT_TRUE(Verify(bad));
}
'''+marker);p.write_text(s)
