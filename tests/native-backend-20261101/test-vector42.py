from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturationMatchesIndependentArmOracleAndIr)');z=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturationExhausts',a);c=s[a:z].replace('Vector39','Vector42').replace('IntegerVectorSaturationMatches','IntegerVectorWideningNarrowingMatches').replace('352u','2248u')
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_vector42.inc"\n#include "unified_vector42_oracle.inc"\n'+c+'''TEST(UnifiedNativeTest, IntegerVectorWidenNarrowKeepsLiveSpillsAcrossLoop) {
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r)words.push_back(0x0e228000u|(r<<5)|r); // SMLAL .8H
  for(unsigned r=0;r<24;++r)words.push_back(0x4f088c00u|(r<<5)|r); // RSHRN2 .16B,#8
  words.push_back(0xd1000529);words.push_back(Cbnz(9,-49));
  MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ASSERT_GT(metrics.unified_native_spills,0u);
  // Independent ARM single-instruction fixtures above also cover each operation's input aliases.
  uint64_t random=0x42194219;
  for(unsigned trial=0;trial<128;++trial){ThreadState actual{},expected{};
    for(auto& v:actual.cpu.v)v=(__uint128_t{Rand(random)}<<64)|Rand(random);
    actual.cpu.x[9]=trial%7+1;expected.cpu=actual.cpu;VectorIrExpected(words,expected);
    ExecuteNative(ScopedExecRegion(&code).GetHostCodeAddr(),words,actual);Compare(actual.cpu,expected.cpu);
  }
}
TEST(UnifiedNativeTest, IntegerVectorWidenNarrowRecoversDirtySpillsAtPageFault) {
  void* area=mmap(nullptr,4096,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);ASSERT_NE(area,MAP_FAILED);
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r)words.push_back(0x0e228000u|(r<<5)|r);
  for(unsigned r=0;r<24;++r)words.push_back(0x4f088c00u|(r<<5)|r);
  words.push_back(0xf9400380);
  MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ASSERT_GT(metrics.unified_native_spills,0u);
  auto installed=GetDefaultCodePoolInstance()->Add(&code);ThreadState actual{},expected{};uint64_t random=0x42194219;
  for(auto& v:actual.cpu.v)v=(__uint128_t{Rand(random)}<<64)|Rand(random);
  actual.cpu.x[28]=ToGuestAddr(area);actual.cpu.flags=11;actual.cpu.emulated_fpsr=0x08000012;
  expected.cpu=actual.cpu;std::vector<uint32_t> prefix(words.begin(),words.begin()+48);VectorIrExpected(prefix,expected);
  expected.cpu.insn_addr=ToGuestAddr(words.data()+48);
  struct sigaction action{},previous{};action.sa_sigaction=Fault;action.sa_flags=SA_SIGINFO;
  sigemptyset(&action.sa_mask);ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  active=&actual;fault_seen=0;ExecuteNative(installed,words,actual);EXPECT_EQ(fault_seen,1);Compare(actual.cpu,expected.cpu);
  ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0);active=nullptr;ASSERT_EQ(munmap(area,4096),0);
}
'''+marker)
s=s.replace('''  uint64_t random=0x42194219;
  for(unsigned trial''','''  ScopedExecRegion exec(&code);uint64_t random=0x42194219;
  for(unsigned trial''',1).replace('ExecuteNative(ScopedExecRegion(&code).GetHostCodeAddr(),words,actual)','ExecuteNative(exec.GetHostCodeAddr(),words,actual)',1);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorWideNarrowRejectsInvalidElementWidthsAndShifts) {
  const std::array<uint32_t,1> words{0x0e228020};auto built=BuildArm64Region(words,0x4000);ASSERT_TRUE(built.region);
  ASSERT_FALSE(Verify(*built.region));EXPECT_EQ(built.region->blocks[1].nodes[0].vector_op,VectorOperation::kSmlal);
  auto bad=*built.region;bad.blocks[1].nodes[0].immediate=64;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].width=64;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].shift=1;EXPECT_TRUE(Verify(bad));
  const std::array<uint32_t,1> narrow{0x4f088c20};built=BuildArm64Region(narrow,0x4000);ASSERT_TRUE(built.region);
  ASSERT_FALSE(Verify(*built.region));EXPECT_EQ(built.region->blocks[1].nodes[0].vector_op,VectorOperation::kRshrn2);
  bad=*built.region;bad.blocks[1].nodes[0].shift=0;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].width=64;EXPECT_TRUE(Verify(bad));
}
'''+marker);p.write_text(s)
