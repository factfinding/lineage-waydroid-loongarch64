from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();mark='}  // namespace\n}  // namespace berberis'
assert mark in s
s=s.replace(mark,r'''
TEST(UnifiedNativeTest, MemoryTagsPreserveNoMteContractAndZeroExactGranules) {
  alignas(32) std::array<uint8_t,256> data;
  for(unsigned opc=0;opc<4;++opc)for(unsigned mode=0;mode<4;++mode)
    for(unsigned rn:{0u,1u,31u})for(unsigned rt:{0u,1u,31u})
      for(int offset:{-32,0,16,32})for(unsigned residue:{0u,16u}) {
        if(mode==0 && opc!=1 && offset)continue;
        const uint32_t word=0xd9200000u|(opc<<22)|((unsigned(offset/16)&511)<<12)|(mode<<10)|(rn<<5)|rt;
        const std::vector<uint32_t> words{0x91000463,word,0xd503201f,0xd503201f};
        MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
        ThreadState initial{};
        for(unsigned r=0;r<31;++r)initial.cpu.x[r]=0xfc1234567800ULL+r;
        initial.cpu.flags=11;
        const auto base=ToGuestAddr(data.data()+96+residue)|0xab00000000000000ULL;
        if(rn==31)initial.cpu.sp=base;else initial.cpu.x[rn]=base;
        ThreadState expected{};expected.cpu=initial.cpu;++expected.cpu.x[3];
        if(mode==0 && opc==1 && rt!=31)expected.cpu.x[rt]&=~UINT64_C(0x0f00000000000000);
        if(mode==0 && opc==3 && rt!=31)expected.cpu.x[rt]=0;
        if(mode==1 || mode==3){if(rn==31)expected.cpu.sp=base+offset;else expected.cpu.x[rn]=base+offset;}
        expected.cpu.insn_addr=ToGuestAddr(words.data()+4);
        std::array<uint8_t,256> wanted;wanted.fill(0xa5);
        if(mode && (opc==1 || opc==3)) {
          const unsigned begin=96+residue+(mode==1?0:offset);
          std::fill(wanted.begin()+begin,wanted.begin()+begin+(opc==3?32:16),0);
        }
        for(unsigned engine=0;engine<3;++engine) {
          data.fill(0xa5);ThreadState state{};state.cpu=initial.cpu;
          if(engine==0)ExecuteNative(exec.GetHostCodeAddr(),words,state);
          else if(engine==1) {
            state.cpu.insn_addr=ToGuestAddr(words.data());
            for(unsigned i=0;i<4;++i)InterpretInsn(&state);
          } else {MemoryReference(words,initial.cpu,expected.cpu,data.data(),data.size());state.cpu=expected.cpu;}
          SCOPED_TRACE(engine);Compare(state.cpu,expected.cpu);EXPECT_EQ(data,wanted);
        }
      }
}
TEST(UnifiedNativeTest, MemoryTagSecondGranuleFaultRetainsSpillsAndDefersWriteback) {
  const size_t page=sysconf(_SC_PAGESIZE);
  auto* data=static_cast<uint8_t*>(mmap(nullptr,page*2,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0));
  ASSERT_NE(data,MAP_FAILED);ASSERT_EQ(mprotect(data+page,page,PROT_NONE),0);
  struct sigaction action{},previous{};action.sa_sigaction=Fault;action.sa_flags=SA_SIGINFO;sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  for(unsigned mode:{1u,2u,3u}) {
    std::vector<uint32_t> words;
    for(unsigned r=1;r<30;++r)words.push_back(0x91000400u|(r<<5)|r);
    words.push_back(0xd9e01000u|(mode<<10)); // STZ2G x0,[x0],#16 / offset / pre.
    MachineCode code;TranslationMetrics m;Compile(words,code,m);ASSERT_GT(m.unified_native_spills,0u);
    ScopedExecRegion exec(&code);ASSERT_EQ(exec.recovery_map().size(),4u);
    ThreadState state{};state.cpu.x[0]=ToGuestAddr(data+page-(mode==1?16:32))|0xab00000000000000ULL;
    state.cpu.flags=13;ThreadState expected{};expected.cpu=state.cpu;
    for(unsigned r=1;r<30;++r)expected.cpu.x[r]=1;
    expected.cpu.insn_addr=ToGuestAddr(words.data()+29);
    std::memset(data+page-32,0xa5,32);active=&state;fault_seen=0;
    ExecuteNative(exec.GetHostCodeAddr(),words,state);
    EXPECT_EQ(fault_seen,1);Compare(state.cpu,expected.cpu);
    for(unsigned i=0;i<16;++i){EXPECT_EQ(data[page-32+i],0xa5u);EXPECT_EQ(data[page-16+i],0u);}
  }
  active=nullptr;ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0);munmap(data,page*2);
}
TEST(UnifiedNativeTest, OrderedMemoryWidthsAliasesAndZeroRegister) {
  alignas(16) std::array<uint8_t,32> data;
  for(unsigned size=0;size<4;++size)for(bool load:{false,true})
    for(unsigned rn:{0u,1u,31u})for(unsigned rt:{0u,1u,31u}) {
      uint32_t word=(load?0x08dffc00u:0x089ffc00u)|(size<<30)|(rn<<5)|rt;
      const std::vector<uint32_t> words{0x91000442,word,0xd503201f,0xd503201f};
      MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
      data.fill(0xa5);ThreadState initial{};initial.cpu.x[0]=0x123456789abcdef0;initial.cpu.x[1]=~initial.cpu.x[0];
      if(rn==31)initial.cpu.sp=ToGuestAddr(data.data())|0xab00000000000000ULL;
      else initial.cpu.x[rn]=ToGuestAddr(data.data())|0xab00000000000000ULL;
      ThreadState expected{};expected.cpu=initial.cpu;expected.cpu.x[2]=1;
      auto wanted=data;uint64_t value=0;
      if(load){std::memcpy(&value,data.data(),1u<<size);if(rt!=31)expected.cpu.x[rt]=value;}
      else {value=rt==31?0:initial.cpu.x[rt];std::memcpy(wanted.data(),&value,1u<<size);}
      expected.cpu.insn_addr=ToGuestAddr(words.data()+4);
      ThreadState state{};state.cpu=initial.cpu;ExecuteNative(exec.GetHostCodeAddr(),words,state);
      Compare(state.cpu,expected.cpu);EXPECT_EQ(data,wanted);
      data.fill(0xa5);MemoryReference(words,initial.cpu,expected.cpu,data.data(),data.size());EXPECT_EQ(data,wanted);
    }
}
TEST(UnifiedNativeTest, OrderedMemoryReleaseAcquireMessagePassing) {
  const std::vector<uint32_t> producer{0xf9000020,0xc89ffc62,0xd503201f,0xd503201f}; // STR x0,[x1]; STLR x2,[x3]
  const std::vector<uint32_t> consumer{0xc8dffc20,0xf9400062,0xd503201f,0xd503201f}; // LDAR x0,[x1]; LDR x2,[x3]
  MachineCode pc,cc;TranslationMetrics pm,cm;Compile(producer,pc,pm);Compile(consumer,cc,cm);
  ScopedExecRegion pe(&pc),ce(&cc);alignas(64) uint64_t data=0;alignas(64) uint64_t flag=0;
  std::atomic<unsigned> acknowledged{0};std::atomic<bool> failed{false};
  std::thread writer([&]{ThreadState state{};state.cpu.x[1]=ToGuestAddr(&data);state.cpu.x[3]=ToGuestAddr(&flag);
    for(unsigned i=1;i<=10000;++i){while(acknowledged.load(std::memory_order_acquire)!=i-1)std::this_thread::yield();
      state.cpu.x[0]=i;state.cpu.x[2]=i;ExecuteNative(pe.GetHostCodeAddr(),producer,state);}});
  ThreadState state{};state.cpu.x[1]=ToGuestAddr(&flag);state.cpu.x[3]=ToGuestAddr(&data);
  for(unsigned i=1;i<=10000;++i){do{ExecuteNative(ce.GetHostCodeAddr(),consumer,state);}while(state.cpu.x[0]!=i);
    if(state.cpu.x[2]!=i)failed.store(true);acknowledged.store(i,std::memory_order_release);}
  writer.join();EXPECT_FALSE(failed.load());
}
'''+mark);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();mark='}  // namespace\n}  // namespace berberis::opt'
s=s.replace(mark,r'''
TEST(UnifiedIRTest, OrderedMemoryBarriersAreOnTheCorrectSideOfAccess) {
  const std::array<uint32_t,4> words{0xc89ffc20,0xc8dffc62,0xd503201f,0xd503201f};
  auto r=BuildArm64Region(words,0x1000);ASSERT_TRUE(r.region);ASSERT_FALSE(Verify(*r.region));
  std::vector<Op> effects;for(const auto& n:r.region->blocks[1].nodes)if(HasMemoryEffect(n.op))effects.push_back(n.op);
  const std::vector<Op> expected{Op::kBarrier,Op::kStore,Op::kLoad,Op::kBarrier};EXPECT_EQ(effects,expected);
}
TEST(UnifiedIRTest, MemoryTagBlockEncodingsRejectReservedImmediate) {
  for(unsigned opc:{0u,2u,3u})EXPECT_FALSE(SupportsArm64(0xd9201000u|(opc<<22),0x1000));
  EXPECT_TRUE(SupportsArm64(0xd9601000u,0x1000));
}
'''+mark);p.write_text(s)
p=b/'runtime/arm64/runtime_library_loongarch64_test.cc';s=p.read_text();mark='TEST(LoongArch64RuntimeLibraryTest, LiteMteZeroStoresHaveRecoveryPoints) {'
s=s.replace(mark,r'''
TEST(LoongArch64RuntimeLibraryTest, LiteMteTwoGranulesStartAtSixteenByteBoundary) {
  constexpr std::array<uint32_t,1> words{0xd9e00820}; // STZ2G x0,[x1].
  alignas(32) std::array<uint8_t,64> data;data.fill(0xa5);
  ThreadState state{};state.cpu.x[1]=ToGuestAddr(data.data()+16);
  TranslateAndRun(words,&state);
  for(unsigned i=0;i<64;++i)EXPECT_EQ(data[i],i>=16 && i<48?0u:0xa5u)<<i;
}
'''+mark);p.write_text(s)
