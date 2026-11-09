from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis';assert marker in s
s=s.replace(marker,'''#include "unified_vector40.inc"
TEST(UnifiedNativeTest, IntegerVectorHalvingAbsoluteDifferencePairAndReduction) {
  unsigned encodings=0;
  for(const auto& test:kUnifiedVector40Cases)for(uint32_t word:test.words) {
    SCOPED_TRACE(testing::Message()<<test.name<<" word="<<std::hex<<word);
    Differential({word,0xd503201f,0xd503201f,0xd503201f},128,true,true,true,true);++encodings;
    if(HasFatalFailure())return;
  }
  EXPECT_EQ(encodings,468u);RecordProperty("native_encodings",encodings);RecordProperty("native_executions",encodings*128);
}
TEST(UnifiedNativeTest, IntegerVectorPairAndHalvingKeepLiveSpillsAcrossLoop) {
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r)words.push_back(0x4e222400u|(r<<5)|r); // SHSUB .16B
  for(unsigned r=0;r<24;++r)words.push_back(0x4e22bc00u|(r<<5)|r); // ADDP .16B
  words.push_back(0xd1000529);words.push_back(Cbnz(9,-49));
  MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ASSERT_GT(metrics.unified_native_spills,0u);
  Differential(words,128,true,true,true,true);
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';assert marker in s
s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorReductionRejectsWrongLaneCounts) {
  const std::array<uint32_t,1> words{0x4e31b820};auto built=BuildArm64Region(words,0x4000);
  ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  const auto& n=built.region->blocks[1].nodes[0];EXPECT_EQ(n.vector_op,VectorOperation::kAddv);
  auto bad=*built.region;bad.blocks[1].nodes[0].width=64;bad.blocks[1].nodes[0].immediate=64;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].vector_op=VectorOperation::kSmaxv;bad.blocks[1].nodes[0].immediate=64;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].vector_op=VectorOperation::kShsub;bad.blocks[1].nodes[0].immediate=64;EXPECT_TRUE(Verify(bad));
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();marker='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates)';assert marker in s
s=s.replace(marker,'''TEST_F(MappedAotTest, UnifiedNativeVectorOperationsPairReductionRelocates) {
  // ADDP V0.16B,V1.16B,V2.16B; ADDV B3,V0.16B; ADDP D4,V1.2D.
  const uint32_t words[]{0x4e22bc20,0x4e31b803,0x5ef1b824,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i){
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};state.cpu.v[1]=__uint128_t{0x0101010101010101ULL}|(__uint128_t{0x0202020202020202ULL}<<64);
    state.cpu.v[2]=__uint128_t{0x0303030303030303ULL}|(__uint128_t{0x0404040404040404ULL}<<64);
    Run(code,Pc(i),state);EXPECT_EQ(state.cpu.v[3],80u);EXPECT_EQ(state.cpu.v[4],0x0303030303030303ULL);
    EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+marker);p.write_text(s)
