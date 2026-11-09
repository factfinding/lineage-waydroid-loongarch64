from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorWideningNarrowingMatchesIndependentArmOracleAndIr)');z=s.index('TEST(UnifiedNativeTest, IntegerVectorWidenNarrowKeeps',a);c=s[a:z].replace('Vector42','Vector43').replace('IntegerVectorWideningNarrowingMatches','IntegerVectorSaturatingNarrowingMatches').replace('2248u','4140u')
a2=c.index('        if (trial < 16)');z2=c.index('        actual.cpu.emulated_fpsr',a2)
inputs=(b.parent/'vector43-input-generator.txt').read_text();inputs=inputs.replace('unsigned word=words[i],bits,shift=0;','unsigned bits,shift=0;').replace('U ', 'uint64_t ').replace('(U)', '(uint64_t)');inputs=inputs.replace('src[r*2]=src[r*2+1]=0;','actual.cpu.v[r]=0;').replace('src[r*2+bit/64]|=v<<(bit%64);','actual.cpu.v[r]|=__uint128_t(v)<<bit;')
c=c[:a2]+inputs+'\n'+c[z2:]
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_vector43.inc"\n#include "unified_vector43_oracle.inc"\n'+c+'''TEST(UnifiedNativeTest, IntegerVectorSaturatingNarrowIgnoresInactiveLanesAndKeepsOldLowHalf) {
  // SQXTN B0,H1: only one element participates, regardless of high-lane saturation.
  for(unsigned active:{0u,127u,128u,65535u}) {
    std::vector<uint32_t> words{0x5e214820,0xd53b4427,0xd503201f,0xd503201f};
    MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ScopedExecRegion exec(&code);
    ThreadState actual{},expected{};actual.cpu.v[1]=~__uint128_t{0};actual.cpu.v[1]&=~__uint128_t{65535};
    // Put positive overflowing values in every inactive halfword.
    actual.cpu.v[1]=0;for(unsigned lane=1;lane<8;++lane)actual.cpu.v[1]|=__uint128_t{32767}<<(lane*16);
    actual.cpu.v[1]|=active;actual.cpu.emulated_fpsr=0x12;expected.cpu=actual.cpu;VectorIrExpected(words,expected);
    ExecuteNative(exec.GetHostCodeAddr(),words,actual);Compare(actual.cpu,expected.cpu);
    EXPECT_EQ(actual.cpu.emulated_fpsr,active==128?0x08000012u:0x12u);
  }
  // SQXTN2 preserves V0.low while replacing its high half. Dead numerical results must still set QC.
  for(const std::vector<uint32_t>& words:{std::vector<uint32_t>{0x4e214820,0xd53b4427,0xd503201f,0xd503201f},
      std::vector<uint32_t>{0x4e214820,0x6e201c00,0xd53b4427,0xd503201f}}) {
    MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ScopedExecRegion exec(&code);
    ThreadState actual{},expected{};actual.cpu.v[0]=0x123456789abcdef0ULL;actual.cpu.v[1]=128;actual.cpu.emulated_fpsr=0x12;
    expected.cpu=actual.cpu;VectorIrExpected(words,expected);ExecuteNative(exec.GetHostCodeAddr(),words,actual);
    Compare(actual.cpu,expected.cpu);EXPECT_EQ(actual.cpu.emulated_fpsr,0x08000012u);
  }
}
TEST(UnifiedNativeTest, IntegerVectorSaturatingNarrowRecoversSpillsAndQcAtPageFault) {
  void* area=mmap(nullptr,4096,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);ASSERT_NE(area,MAP_FAILED);
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r)words.push_back(0x0e228000u|(r<<5)|r);
  for(unsigned r=0;r<24;++r)words.push_back(0x4e214800u|(r<<5)|r);
  words.push_back(0xf9400380);MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);
  ASSERT_GT(metrics.unified_native_spills,0u);auto installed=GetDefaultCodePoolInstance()->Add(&code);
  ThreadState actual{},expected{};uint64_t random=0x43194319;
  for(auto& v:actual.cpu.v)v=(__uint128_t{Rand(random)}<<64)|Rand(random);
  actual.cpu.x[28]=ToGuestAddr(area);actual.cpu.flags=11;actual.cpu.emulated_fpsr=0x12;expected.cpu=actual.cpu;
  std::vector<uint32_t> prefix(words.begin(),words.begin()+48);VectorIrExpected(prefix,expected);expected.cpu.insn_addr=ToGuestAddr(words.data()+48);
  struct sigaction action{},previous{};action.sa_sigaction=Fault;action.sa_flags=SA_SIGINFO;
  sigemptyset(&action.sa_mask);ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  active=&actual;fault_seen=0;ExecuteNative(installed,words,actual);EXPECT_EQ(fault_seen,1);Compare(actual.cpu,expected.cpu);
  ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0);active=nullptr;ASSERT_EQ(munmap(area,4096),0);
}
'''+marker);p.write_text(s)
