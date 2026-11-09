from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorDotMatchesIndependentArmOracleAndIr)');z=s.index('TEST(UnifiedNativeTest, IntegerVectorDotUsesWordAccumulationWithoutQc)',a);c=s[a:z].replace('Dot51','Sha54').replace('IntegerVectorDot','IntegerVectorSha').replace('160u','80u').replace('trial < 256','trial < 1024').replace('index * 256','index * 1024').replace('0x4fbfe800u','0x5e1f4000u').replace('0x2e9f9400u','0x5e1f0000u')
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_sha54.inc"\n#include "unified_sha54_oracle.inc"\n'+c+marker);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorShaRoundsLowerToWordSsaAndScalarClearsUnusedLanes) {
  const std::array<uint32_t,1> words{0x5e024020};auto built=BuildArm64Region(words,0x4000);ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  unsigned rotates=0,adds=0;
  for(const auto& n:built.region->blocks[1].nodes) {
    rotates+=n.op==Op::kRor;adds+=n.op==Op::kAdd;EXPECT_EQ(n.fpsr_out,kInvalid);EXPECT_FALSE(HasMemoryEffect(n.op));EXPECT_NE(n.op,Op::kFloat);
    if(n.op==Op::kRor || n.op==Op::kAdd || n.op==Op::kXor || n.op==Op::kAnd)EXPECT_EQ(n.width,32u);
  }
  EXPECT_GT(rotates,0u);EXPECT_GT(adds,0u);
  const std::array<uint32_t,1> scalar{0x5e280820};built=BuildArm64Region(scalar,0x4000);ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  EXPECT_EQ(built.region->blocks[1].nodes.back().op,Op::kVectorSplat);EXPECT_EQ(built.region->blocks[1].nodes.back().width,64u);
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();mark='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates) {';assert mark in s;s=s.replace(mark,'''TEST_F(MappedAotTest, UnifiedNativeVectorOperationsShaWordLoweringRelocates) {
  const uint32_t words[]{0x5e280820,0x5e282862,0xd503201f,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};state.cpu.v[1]=(~__uint128_t{0}<<32)|0x12345678u;Run(code,Pc(i),state);
    EXPECT_EQ(state.cpu.v[0],0x048d159eu);EXPECT_EQ(state.cpu.v[2],0u);EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+mark,1);p.write_text(s)
