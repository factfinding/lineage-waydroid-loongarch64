from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();mark='}  // namespace\n}  // namespace berberis'
s=s.replace(mark,r'''
uint32_t AtomicWord(unsigned op,unsigned size,unsigned order,unsigned rs,unsigned rt,unsigned rn) {
  if(op==0)return 0x08a07c00u|(size<<30)|((order&1)<<22)|((order>>1)<<15)|(rs<<16)|(rn<<5)|rt;
  const unsigned field=op==1?8:op==2?0:op-2;
  return 0x38200000u|(size<<30)|((order&1)<<23)|((order>>1)<<22)|(rs<<16)|(field<<12)|(rn<<5)|rt;
}
TEST(UnifiedNativeTest, AtomicAllWidthsOrdersAliasesAndByteNeighbors) {
  alignas(16) std::array<uint8_t,32> data;
  uint64_t seed=0x698674329;
  for(unsigned op=0;op<6;++op)for(unsigned size=0;size<4;++size)for(unsigned order=0;order<4;++order)
    for(const auto regs:std::array<std::array<unsigned,3>,10>{{{0,1,2},{0,0,2},{2,1,2},{0,2,2},{2,2,2},
                                                           {31,1,2},{0,31,2},{31,31,2},{0,1,31},{31,31,31}}}) {
      const unsigned rs=regs[0],rt=regs[1],rn=regs[2],bytes=1u<<size;
      const std::vector<uint32_t> words{AtomicWord(op,size,order,rs,rt,rn),0x91000463,0xd503201f,0xd503201f};
      MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
      for(unsigned trial=0;trial<64;++trial) {
        for(auto& byte:data)byte=Rand(seed);
        ThreadState initial{};for(unsigned r=0;r<31;++r)initial.cpu.x[r]=Rand(seed);
        initial.cpu.flags=Rand(seed)&15;
        const auto address=ToGuestAddr(data.data()+8+(trial%(4/bytes?4/bytes:1))*bytes)|0xab00000000000000ULL;
        if(rn==31)initial.cpu.sp=address;else initial.cpu.x[rn]=address;
        const unsigned pos=(address&0x00ffffffffffffffULL)-ToGuestAddr(data.data());
        uint64_t old=0,operand=rs==31?0:initial.cpu.x[rs],desired=rt==31?0:initial.cpu.x[rt];
        const uint64_t mask=size==3?UINT64_MAX:((uint64_t{1}<<(bytes*8))-1);
        if(op==0 && trial%2==0)std::memcpy(data.data()+pos,&operand,bytes);
        std::memcpy(&old,data.data()+pos,bytes);operand&=mask;desired&=mask;
        auto wanted=data;uint64_t value=old;
        switch(op){case 0:if(old==operand)value=desired;break;case 1:value=operand;break;
          case 2:value=old+operand;break;case 3:value=old&~operand;break;case 4:value=old^operand;break;case 5:value=old|operand;break;}
        std::memcpy(wanted.data()+pos,&value,bytes);
        ThreadState expected{};expected.cpu=initial.cpu;const unsigned rd=op==0?rs:rt;
        if(rd!=31)expected.cpu.x[rd]=old;++expected.cpu.x[3];expected.cpu.insn_addr=ToGuestAddr(words.data()+4);
        const auto original=data;ThreadState state{};state.cpu=initial.cpu;
        ExecuteNative(exec.GetHostCodeAddr(),words,state);Compare(state.cpu,expected.cpu);EXPECT_EQ(data,wanted);
        data=original;MemoryReference(words,initial.cpu,expected.cpu,data.data(),data.size());EXPECT_EQ(data,wanted);
      }
    }
}
TEST(UnifiedNativeTest, AtomicContentionAndSubwordNeighbors) {
  for(unsigned size=0;size<4;++size) {
    alignas(16) std::array<uint8_t,16> data;data.fill(0xa5);const unsigned offset=size<2?1u<<size:8;
    std::memset(data.data()+offset,0,1u<<size);
    const std::vector<uint32_t> words{AtomicWord(2,size,3,1,2,0),0xd503201f,0xd503201f,0xd503201f};
    MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
    std::array<std::thread,4> workers;std::array<uint64_t,4> sums{};
    for(unsigned i=0;i<4;++i)workers[i]=std::thread([&,i]{ThreadState state{};state.cpu.x[0]=ToGuestAddr(data.data()+offset);state.cpu.x[1]=1;
      for(unsigned j=0;j<10000;++j){ExecuteNative(exec.GetHostCodeAddr(),words,state);sums[i]+=state.cpu.x[2];}});
    for(auto& worker:workers)worker.join();uint64_t result=0;std::memcpy(&result,data.data()+offset,1u<<size);
    const uint64_t mask=size==3?UINT64_MAX:((uint64_t{1}<<((1u<<size)*8))-1);EXPECT_EQ(result,40000u&mask);
    for(unsigned i=0;i<data.size();++i)if(i<offset || i>=offset+(1u<<size))EXPECT_EQ(data[i],0xa5u);
    uint64_t expected_sum=0;for(unsigned i=0;i<40000;++i)expected_sum+=i&mask;
    EXPECT_EQ(sums[0]+sums[1]+sums[2]+sums[3],expected_sum);
  }
}
TEST(UnifiedNativeTest, AtomicFaultRestoresBorrowedRegistersSpillsAndOriginalDestination) {
  const size_t page=sysconf(_SC_PAGESIZE);
  auto* data=static_cast<uint64_t*>(mmap(nullptr,page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0));
  ASSERT_NE(data,MAP_FAILED);*data=7;
  struct sigaction action{},previous{};action.sa_sigaction=Fault;action.sa_flags=SA_SIGINFO;sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  for(unsigned op=0;op<6;++op)for(unsigned size=0;size<4;++size)for(int protection:{PROT_NONE,PROT_READ}) {
    ASSERT_EQ(mprotect(data,page,protection),0);
    std::vector<uint32_t> words;for(unsigned r=1;r<30;++r)words.push_back(0x91000400u|(r<<5)|r);
    words.push_back(AtomicWord(op,size,3,1,2,0));
    MachineCode code;TranslationMetrics m;Compile(words,code,m);ASSERT_GT(m.unified_native_spills,0u);ScopedExecRegion exec(&code);
    ThreadState state{};state.cpu.x[0]=ToGuestAddr(data)|0xab00000000000000ULL;state.cpu.x[1]=6;
    state.cpu.flags=13;state.cpu.cached_fpcr=0x01400000;state.cpu.emulated_fpsr=0x8000012;
    for(unsigned r=0;r<32;++r)state.cpu.v[r]=~__uint128_t{0};
    ThreadState expected{};expected.cpu=state.cpu;for(unsigned r=1;r<30;++r)++expected.cpu.x[r];
    expected.cpu.insn_addr=ToGuestAddr(words.data()+29);active=&state;fault_seen=0;
    ExecuteNative(exec.GetHostCodeAddr(),words,state);EXPECT_EQ(fault_seen,1);Compare(state.cpu,expected.cpu);
  }
  active=nullptr;ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0);munmap(data,page);
}
TEST(UnifiedNativeTest, AtomicUnalignedAccessExitsBeforeAnyWrite) {
  alignas(16) std::array<uint8_t,32> data;data.fill(0xa5);
  for(unsigned op=0;op<6;++op)for(unsigned size=1;size<4;++size) {
    const std::vector<uint32_t> words{0x91000463,AtomicWord(op,size,3,1,2,0),0xd503201f,0xd503201f};
    MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
    ThreadState state{};state.cpu.x[0]=ToGuestAddr(data.data()+1);state.cpu.x[1]=7;state.cpu.x[2]=9;
    ThreadState expected{};expected.cpu=state.cpu;expected.cpu.x[3]=1;expected.cpu.insn_addr=ToGuestAddr(words.data()+1);
    ExecuteNative(exec.GetHostCodeAddr(),words,state);Compare(state.cpu,expected.cpu);
    for(auto byte:data)EXPECT_EQ(byte,0xa5u);
  }
}
'''+mark);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();mark='}  // namespace\n}  // namespace berberis::opt'
s=s.replace(mark,r'''
TEST(UnifiedIRTest, AtomicEffectsRequireSnapshotWidthAndOrderedMemoryChain) {
  const std::array<uint32_t,4> words{0xf8210002,0xc8a27c01,0xd503201f,0xd503201f};
  auto built=BuildArm64Region(words,0x1000);ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  auto& nodes=built.region->blocks[1].nodes;
  for(auto& n:nodes)if(n.op==Op::kAtomic){auto saved=n;
    n.snapshot=kInvalid;EXPECT_TRUE(Verify(*built.region));n=saved;
    n.access_bytes=16;EXPECT_TRUE(Verify(*built.region));n=saved;
    n.immediate=6;EXPECT_TRUE(Verify(*built.region));n=saved;
    n.shift=4;EXPECT_TRUE(Verify(*built.region));n=saved;
    n.inputs[2]=kInvalid;EXPECT_TRUE(Verify(*built.region));n=saved;}
}
'''+mark);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();mark='TEST_F(MappedAotTest, UnifiedNativeRuntimeBoundarySymbolRelocates) {'
s=s.replace(mark,r'''
TEST_F(MappedAotTest, UnifiedNativeAtomicRelocatesAndKeepsInputs) {
  const uint32_t words[]{0xf8210002,0x91000463,0xd503201f,0xd503201f};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i){auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    alignas(8) uint64_t data=7;ThreadState state{};state.cpu.x[0]=ToGuestAddr(&data);state.cpu.x[1]=5;
    Run(code,Pc(i),state);EXPECT_EQ(data,12u);EXPECT_EQ(state.cpu.x[2],7u);EXPECT_EQ(state.cpu.x[1],5u);
    EXPECT_EQ(state.cpu.x[3],1u);EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));}
}
'''+mark,1);p.write_text(s)
