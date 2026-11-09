from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorIndexedMultiplyMatchesIndependentArmOracleAndIr)');z=s.index('}  // namespace\n}  // namespace berberis',a);c=s[a:z].replace('Indexed48','Satmul49').replace('IntegerVectorIndexedMultiply','IntegerVectorSaturatingMultiplyHigh').replace('1728u','672u').replace('0x4f7f2800u','0x4f7fd800u').replace('0x6f7f0800u','0x4f7fc800u')
c=c.replace('''        actual.cpu.emulated_fpsr = 0x12 | ((trial & 1) << 27);''','''        if(trial>=16 && trial<32)for(auto& v:actual.cpu.v)
          v=__uint128_t(kSatmul49Edges[trial-16])|(__uint128_t(kSatmul49Edges[trial-16])<<64);
        actual.cpu.emulated_fpsr = 0x12 | ((trial & 1) << 27);''',1)
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_satmul49.inc"\n#include "unified_satmul49_oracle.inc"\n'+c+'''TEST(UnifiedNativeTest, IntegerVectorSaturatingMultiplyHighIgnoresInactiveLanesAndKeepsDeadResultQc) {
  for(bool scalar:{false,true})for(bool saturate_low:{false,true})for(bool initially_set:{false,true}) {
    const uint32_t word=scalar?0x5e62b420u:0x4e62b420u;
    std::vector<uint32_t> words{word,0x6e201c00,0xd53b4427,0xd503201f};
    MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ScopedExecRegion exec(&code);
    ThreadState actual{},expected{};
    const __uint128_t source=(__uint128_t{0x8000800080008000ULL}<<64)|0x8000800080000000ULL|(saturate_low?0x8000:1);
    actual.cpu.v[1]=source;actual.cpu.v[2]=source;actual.cpu.emulated_fpsr=0x12|(initially_set?0x08000000:0);
    expected.cpu=actual.cpu;VectorIrExpected(words,expected);ExecuteNative(exec.GetHostCodeAddr(),words,actual);Compare(actual.cpu,expected.cpu);
    EXPECT_EQ(actual.cpu.v[0],0u);EXPECT_EQ(actual.cpu.x[7],0x12u|((!scalar||saturate_low||initially_set)?0x08000000u:0u));
  }
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorSaturatingMultiplyHighRequiresHalfOrWordAndOrderedQc) {
  const std::array<uint32_t,1> words{0x5e62b420};auto built=BuildArm64Region(words,0x4000);ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  const auto& n=built.region->blocks[1].nodes[0];EXPECT_EQ(n.vector_op,VectorOperation::kSqdmulh);EXPECT_NE(n.fpsr_out,kInvalid);
  auto bad=*built.region;bad.blocks[1].nodes[0].immediate=8;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].fpsr_in=bad.blocks[1].parameters[kFpcrSlot];EXPECT_TRUE(Verify(bad));
}
'''+marker);p.write_text(s)
