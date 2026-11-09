from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorDotMatchesIndependentArmOracleAndIr)');z=s.index('TEST(UnifiedNativeTest, IntegerVectorDotUsesWordAccumulationWithoutQc)',a);c=s[a:z].replace('Dot51','Poly52').replace('IntegerVectorDot','IntegerVectorPolynomial').replace('160u','48u').replace('0x4fbfe800u','0x4e3fe000u').replace('0x2e9f9400u','0x0effe000u')
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_poly52.inc"\n#include "unified_poly52_oracle.inc"\n'+c+'''TEST(UnifiedNativeTest, IntegerVectorPolynomialExhaustsByteProducts) {
  for(bool wide:{false,true}) {
    std::vector<uint32_t> words{wide?0x0e22e020u:0x6e229c20u,0xd503201f,0xd503201f,0xd503201f};
    MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ScopedExecRegion exec(&code);
    for(unsigned x=0;x<256;++x)for(unsigned y=0;y<256;++y) {
      ThreadState actual{};actual.cpu.v[1]=~__uint128_t{0}/255*x;actual.cpu.v[2]=~__uint128_t{0}/255*y;actual.cpu.emulated_fpsr=0x12;
      ExecuteNative(exec.GetHostCodeAddr(),words,actual);
      unsigned product=0;for(unsigned bit=0;bit<8;++bit)if(y&(1u<<bit))product^=x<<bit;
      const unsigned bits=wide?16:8,mask=wide?65535:255;
      for(unsigned lane=0;lane<128/bits;++lane)ASSERT_EQ(unsigned(actual.cpu.v[0]>>(lane*bits))&mask,product&mask)<<x<<","<<y;
      ASSERT_EQ(actual.cpu.emulated_fpsr,0x12u);
    }
  }
  RecordProperty("native_exhaustive_byte_executions",131072);
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorPolynomialRejectsInvalidWideShapes) {
  const std::array<uint32_t,1> words{0x0ee2e020};auto built=BuildArm64Region(words,0x4000);ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  EXPECT_EQ(built.region->blocks[1].nodes[0].vector_op,VectorOperation::kPmull);
  auto bad=*built.region;bad.blocks[1].nodes[0].immediate=16;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].width=64;EXPECT_TRUE(Verify(bad));
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();mark='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates) {';assert mark in s;s=s.replace(mark,'''TEST_F(MappedAotTest, UnifiedNativeVectorOperationsPolynomialFullProductRelocates) {
  const uint32_t words[]{0x0ee2e020,0xd503201f,0xd503201f,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};state.cpu.v[1]=state.cpu.v[2]=0x8000000000000001ULL;Run(code,Pc(i),state);
    EXPECT_EQ(uint64_t(state.cpu.v[0]),1u);EXPECT_EQ(uint64_t(state.cpu.v[0]>>64),0x4000000000000000ULL);
    EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+mark,1);p.write_text(s)
