from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();s=s.replace('actual.cpu.emulated_fpsr = 0x8000002;','actual.cpu.emulated_fpsr = vector_edges && !(trial & 1) ? 0x12 : 0x8000002;',1)
marker='}  // namespace\n}  // namespace berberis';assert marker in s
s=s.replace(marker,'''#include "unified_vector39.inc"
TEST(UnifiedNativeTest, IntegerVectorSaturationMatchesInterpreterAndStatusChain) {
  unsigned encodings=0;
  for(const auto& test:kUnifiedVector39Cases)for(uint32_t word:test.words) {
    SCOPED_TRACE(testing::Message()<<test.name<<" word="<<std::hex<<word);
    Differential({word,0xd53b4427,0xd503201f,0xd503201f},64,true,true,true,true);
    ++encodings;if(HasFatalFailure())return;
  }
  EXPECT_EQ(encodings,352u);RecordProperty("native_encodings",encodings);
  RecordProperty("native_executions",encodings*64);
}
TEST(UnifiedNativeTest, IntegerVectorSaturationExhaustsBytePairsAndStickyQc) {
  unsigned executions=0;
  for(unsigned op=0;op<8;++op) {
    const auto& test=kUnifiedVector39Cases[16+op]; // 16B vector forms
    SCOPED_TRACE(test.name);
    std::vector<uint32_t> words{test.words[0],0xd503201f,0xd503201f,0xd503201f};
    MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ScopedExecRegion exec(&code);
    for(unsigned a=0;a<256;++a)for(unsigned base=0;base<256;base+=16)for(unsigned sticky=0;sticky<2;++sticky) {
      ThreadState actual{},expected{};
      for(unsigned lane=0;lane<16;++lane) {
        actual.cpu.v[1]|=__uint128_t(a)<<(lane*8);
        actual.cpu.v[2]|=__uint128_t(base+lane)<<(lane*8);
      }
      actual.cpu.v[0]=actual.cpu.v[2];actual.cpu.emulated_fpsr=0x12|(sticky<<27);
      expected.cpu=actual.cpu;expected.cpu.insn_addr=ToGuestAddr(words.data());
      for(unsigned i=0;i<words.size();++i)InterpretInsn(&expected);
      ExecuteNative(exec.GetHostCodeAddr(),words,actual);++executions;
      ASSERT_EQ(actual.cpu.v[0],expected.cpu.v[0])<<a<<" "<<base<<" "<<sticky;
      ASSERT_EQ(actual.cpu.emulated_fpsr,expected.cpu.emulated_fpsr)<<a<<" "<<base<<" "<<sticky;
    }
  }
  EXPECT_EQ(executions,65536u);RecordProperty("native_executions",executions);
  RecordProperty("active_lane_comparisons",executions*16);
}
TEST(UnifiedNativeTest, IntegerVectorSaturationIgnoresInactiveLanesAndPreservesDeadResultStatus) {
  // All inactive bytes saturate; the participating low byte/half/word/64 bits do not.
  for(unsigned bits:{8u,16u,32u,64u})for(bool scalar:{false,true}) {
    if(!scalar && bits!=64)continue;
    uint32_t word=scalar ? (bits==8?0x5e220c20:bits==16?0x5e620c20:bits==32?0x5ea20c20:0x5ee20c20) : 0x0e220c20;
    std::vector<uint32_t> words{word,0xd53b4427,0xd503201f,0xd503201f};
    MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ScopedExecRegion exec(&code);
    ThreadState actual{},expected{};const __uint128_t mask=(__uint128_t{1}<<bits)-1;
    actual.cpu.v[1]=~mask;actual.cpu.v[2]=~mask;actual.cpu.emulated_fpsr=0x12;
    // -1 + -1 does not saturate; set inactive lanes to signed maxima instead.
    actual.cpu.v[1]=(__uint128_t{0x7f7f7f7f7f7f7f7fULL}<<64)|0x7f7f7f7f7f7f7f7fULL;
    if(scalar) {const uint64_t laneMax=(uint64_t{1}<<(bits-1))-1;actual.cpu.v[1]=0;
      for(unsigned i=0;i<128/bits;++i)actual.cpu.v[1]|=__uint128_t(laneMax)<<(i*bits);}
    actual.cpu.v[1]&=~mask;actual.cpu.v[2]=actual.cpu.v[1];
    expected.cpu=actual.cpu;expected.cpu.insn_addr=ToGuestAddr(words.data());
    for(unsigned i=0;i<words.size();++i)InterpretInsn(&expected);
    ExecuteNative(exec.GetHostCodeAddr(),words,actual);Compare(actual.cpu,expected.cpu);
    EXPECT_EQ(actual.cpu.emulated_fpsr,0x12u);EXPECT_EQ(actual.cpu.x[7],0x12u);
  }
  // The vector result is overwritten, but the first operation's QC is observable.
  Differential({0x4e220c20,0x6e201c00,0xd53b4427,0xd503201f},128,true,true,true,true);
  // Writing FPSR kills the old effect, then a new saturation starts a new chain.
  Differential({0x4e220c20,0xd51b443f,0x7e203820,0xd53b4427},128,true,true,true,true);
}
TEST(UnifiedNativeTest, IntegerVectorSaturationRecoversSpilledValuesAndQcAtPageFault) {
  void* area=mmap(nullptr,4096,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);ASSERT_NE(area,MAP_FAILED);
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r)words.push_back(0x4e220c00u|(r<<5)|r);
  for(unsigned r=0;r<24;++r)words.push_back(0x6e203800u|(r<<5)|r);
  words.push_back(0xf9400380);
  MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ASSERT_GT(metrics.unified_native_spills,0u);
  auto installed=GetDefaultCodePoolInstance()->Add(&code);
  ThreadState actual{},expected{};uint64_t random=0x39193919;
  for(auto& v:actual.cpu.v)v=(__uint128_t{Rand(random)}<<64)|Rand(random);
  actual.cpu.x[28]=ToGuestAddr(area);actual.cpu.flags=11;actual.cpu.emulated_fpsr=0x12;
  expected.cpu=actual.cpu;expected.cpu.insn_addr=ToGuestAddr(words.data());
  for(unsigned i=0;i<48;++i)InterpretInsn(&expected);
  struct sigaction action{},previous{};action.sa_sigaction=Fault;action.sa_flags=SA_SIGINFO;
  sigemptyset(&action.sa_mask);ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  active=&actual;fault_seen=0;ExecuteNative(installed,words,actual);EXPECT_EQ(fault_seen,1);Compare(actual.cpu,expected.cpu);
  ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0);active=nullptr;ASSERT_EQ(munmap(area,4096),0);
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';assert marker in s
s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorSaturationHasOrderedStatusAndNoFpControl) {
  const std::array<uint32_t,2> words{0x5e220c20,0x7e203820};auto built=BuildArm64Region(words,0x4000);
  ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  auto& nodes=built.region->blocks[1].nodes;ASSERT_EQ(nodes.size(),2u);
  EXPECT_EQ(nodes[0].width,8u);EXPECT_EQ(nodes[0].fpsr_in,built.region->blocks[1].parameters[kFpsrSlot]);
  EXPECT_EQ(nodes[1].fpsr_in,nodes[0].fpsr_out);EXPECT_EQ(nodes[0].fpcr_in,kInvalid);
  auto bad=*built.region;bad.blocks[1].nodes[0].fpsr_in=kInvalid;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[1].fpsr_in=bad.blocks[1].parameters[kFpsrSlot];EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].fpsr_out=kInvalid;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].fpcr_in=bad.blocks[1].parameters[kFpcrSlot];EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].immediate=16;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].vector_op=VectorOperation::kAdd;EXPECT_TRUE(Verify(bad));
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();marker='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates)';assert marker in s
s=s.replace(marker,'''TEST_F(MappedAotTest, UnifiedNativeVectorOperationsSaturationKeepsStickyStatusAfterRelocation) {
  const uint32_t words[]{0x5e220c20,0x6e201c00,0xd53b4427,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};state.cpu.v[1]=127;state.cpu.v[2]=1;state.cpu.emulated_fpsr=0x12;
    Run(code,Pc(i),state);EXPECT_EQ(state.cpu.v[0],0u);EXPECT_EQ(state.cpu.x[7],0x08000012u);
    EXPECT_EQ(state.cpu.emulated_fpsr,0x08000012u);EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+marker);p.write_text(s)
