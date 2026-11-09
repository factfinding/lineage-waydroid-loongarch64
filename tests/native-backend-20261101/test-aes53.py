from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorPolynomialMatchesIndependentArmOracleAndIr)');z=s.index('TEST(UnifiedNativeTest, IntegerVectorPolynomialExhaustsByteProducts)',a);c=s[a:z].replace('Poly52','Aes53').replace('IntegerVectorPolynomial','IntegerVectorAes').replace('48u','32u').replace('trial < 256','trial < 1024').replace('index * 256','index * 1024').replace('0x4e3fe000u | (r << 5) | r','0x4e284be0u | r').replace('0x0effe000u','0x4e287800u')
c=c.replace('''        actual.cpu.emulated_fpsr = 0x12 | ((trial & 1) << 27);''','''        if(trial<256) {
          const unsigned rn=(word>>5)&31,rd=word&31;if(rd!=rn)actual.cpu.v[rd]=0;actual.cpu.v[rn]=0;
          for(unsigned j=0;j<16;++j)actual.cpu.v[rn]|=__uint128_t((trial+j*17)&255)<<(j*8);
        }
        actual.cpu.emulated_fpsr = 0x12 | ((trial & 1) << 27);''',1)
assert 'trial+j*17' in c
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_aes53.inc"\n#include "unified_aes53_oracle.inc"\n'+c+marker);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorAesSeparatesKeyXorAndRejectsPartialWidths) {
  const std::array<uint32_t,1> words{0x4e284820};auto built=BuildArm64Region(words,0x4000);ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  const auto& nodes=built.region->blocks[1].nodes;ASSERT_EQ(nodes.size(),2u);
  EXPECT_EQ(nodes[0].vector_op,VectorOperation::kXor);EXPECT_EQ(nodes[1].vector_op,VectorOperation::kAesSubShift);
  EXPECT_EQ(nodes[0].inputs[0],built.region->blocks[1].parameters[33]);EXPECT_EQ(nodes[0].inputs[1],built.region->blocks[1].parameters[32]);
  auto bad=*built.region;bad.blocks[1].nodes[1].width=64;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[1].immediate=16;EXPECT_TRUE(Verify(bad));
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();mark='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates) {';assert mark in s;s=s.replace(mark,'''TEST_F(MappedAotTest, UnifiedNativeVectorOperationsAesFixedTablesRelocate) {
  const uint32_t words[]{0x4e284820,0x4e286802,0x4e285823,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};Run(code,Pc(i),state);
    EXPECT_EQ(state.cpu.v[0],~__uint128_t{0}/255*0x63);EXPECT_EQ(state.cpu.v[2],state.cpu.v[0]);
    EXPECT_EQ(state.cpu.v[3],~__uint128_t{0}/255*0x52);EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+mark,1);p.write_text(s)
