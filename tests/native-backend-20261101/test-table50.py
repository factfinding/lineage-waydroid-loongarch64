from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorModifiedImmediatesMatchIndependentArmOracleAndIr)');z=s.index('TEST(UnifiedNativeTest, IntegerVectorModifiedImmediatesKeep',a);c=s[a:z].replace('Immediate47','Table50').replace('IntegerVectorModifiedImmediatesMatch','IntegerVectorTableLookupMatches').replace('30720u','192u').replace('trial < 4','trial < 256').replace('index * 4','index * 256')
c=c.replace('''      actual.cpu.emulated_fpsr = 0x12 | ((trial & 1) << 27);''','''      const unsigned rm=(word>>16)&31;actual.cpu.v[rm]=0;
      for(unsigned j=0;j<16;++j)actual.cpu.v[rm]|=__uint128_t((trial+j*17)&255)<<(j*8);
      actual.cpu.emulated_fpsr = 0x12 | ((trial & 1) << 27);''',1)
assert 'trial+j*17' in c
a=s.index('TEST(UnifiedNativeTest, IntegerVectorIndexedMultiplyKeepsLiveSpillsAcrossLoop)');z=s.index('#include "unified_satmul49.inc"',a);c+=s[a:z].replace('IntegerVectorIndexedMultiply','IntegerVectorTableLookup').replace('0x4f7f2800u','0x4e1f6000u').replace('0x6f7f0800u','0x0e1f7000u')
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_table50.inc"\n#include "unified_table50_oracle.inc"\n'+c+marker);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorTableLookupHasBoundedTypedTables) {
  const std::array<uint32_t,1> words{0x4e1f6000};auto built=BuildArm64Region(words,0x4000);ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  auto bad=*built.region;unsigned tables=0;
  for(auto& n:bad.blocks[1].nodes)if(n.vector_op==VectorOperation::kTable){++tables;n.shift=17;}
  EXPECT_EQ(tables,2u);EXPECT_TRUE(Verify(bad));
  bad=*built.region;for(auto& n:bad.blocks[1].nodes)if(n.vector_op==VectorOperation::kTable)n.immediate=16;
  EXPECT_TRUE(Verify(bad));
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();mark='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates) {';assert mark in s
s=s.replace(mark,'''TEST_F(MappedAotTest, UnifiedNativeVectorOperationsTableWrapAndExtensionRelocate) {
  const uint32_t words[]{0x4e0863c2,0x0e0873c3,0xd503201f,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};
    for(unsigned r=0;r<32;++r)state.cpu.v[r]=__uint128_t{r*0x0101010101010101ULL}|(__uint128_t{r*0x0101010101010101ULL}<<64);
    state.cpu.v[3]=~__uint128_t{0}/255*170;
    state.cpu.v[8]=__uint128_t{0x3f0fff4030201000ULL}|(__uint128_t{0x3f0fff4030201000ULL}<<64);
    Run(code,Pc(i),state);
    EXPECT_EQ(uint64_t(state.cpu.v[2]),0x011e000001001f1eULL);EXPECT_EQ(uint64_t(state.cpu.v[2]>>64),0x011e000001001f1eULL);
    EXPECT_EQ(uint64_t(state.cpu.v[3]),0x011eaaaa01001f1eULL);EXPECT_EQ(uint64_t(state.cpu.v[3]>>64),0u);
    EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+mark,1);p.write_text(s)
