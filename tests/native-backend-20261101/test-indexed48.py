from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorWideningNarrowingMatchesIndependentArmOracleAndIr)');z=s.index('#include "unified_vector43.inc"',a);c=s[a:z].replace('Vector42','Indexed48').replace('IntegerVectorWideningNarrowingMatches','IntegerVectorIndexedMultiplyMatches').replace('IntegerVectorWidenNarrow','IntegerVectorIndexedMultiply').replace('2248u','1728u').replace('0x0e228000u','0x4f7f2800u').replace('0x4f088c00u','0x6f7f0800u').replace('// SMLAL .8H','// SMLAL2 .4S, H[7]').replace('// RSHRN2 .16B,#8','// MLA .8H, H[7]')
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_indexed48.inc"\n#include "unified_indexed48_oracle.inc"\n'+c+marker);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorIndexedMultiplyBroadcastIsTypedAndRejectsInvalidLane) {
  const std::array<uint32_t,1> words{0x4f7f2800};auto built=BuildArm64Region(words,0x4000);ASSERT_TRUE(built.region);
  ASSERT_FALSE(Verify(*built.region));const auto& nodes=built.region->blocks[1].nodes;
  ASSERT_EQ(nodes.size(),2u);EXPECT_EQ(nodes[0].op,Op::kVectorBroadcast);EXPECT_EQ(nodes[0].immediate,16u);
  EXPECT_EQ(nodes[0].shift,7u);EXPECT_EQ(nodes[0].inputs[0],built.region->blocks[1].parameters[47]);
  EXPECT_EQ(nodes[1].vector_op,VectorOperation::kSmlal2);EXPECT_EQ(nodes[1].inputs[1],nodes[0].output);
  auto bad=*built.region;bad.blocks[1].nodes[0].shift=8;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].inputs[0]=bad.blocks[1].parameters[0];EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].immediate=0;EXPECT_TRUE(Verify(bad));
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();mark='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates) {';assert mark in s
s=s.replace(mark,'''TEST_F(MappedAotTest, UnifiedNativeVectorOperationsIndexedBroadcastRelocates) {
  // MUL .8H with the highest indexed halfword; MOVI; ORR immediate.
  const uint32_t words[]{0x4f7f8820,0x4f000403,0x4f001423,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};state.cpu.v[1]=__uint128_t{0x0002000200020002ULL}|(__uint128_t{0x0003000300030003ULL}<<64);
    state.cpu.v[15]=__uint128_t{5}<<112;Run(code,Pc(i),state);
    EXPECT_EQ(uint64_t(state.cpu.v[0]),0x000a000a000a000aULL);EXPECT_EQ(uint64_t(state.cpu.v[0]>>64),0x000f000f000f000fULL);
    EXPECT_EQ(uint64_t(state.cpu.v[3]),0x0000000100000001ULL);EXPECT_EQ(uint64_t(state.cpu.v[3]>>64),0x0000000100000001ULL);
    EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+mark,1);p.write_text(s)
