from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text()
# Make the general CPU comparison include the newly modeled monitor.
s=s.replace('  EXPECT_EQ(a.insn_addr, b.insn_addr);','''  EXPECT_EQ(a.insn_addr, b.insn_addr);
  EXPECT_EQ(a.reservation_address,b.reservation_address);
  EXPECT_TRUE(a.reservation_value==b.reservation_value);''',1)
# The reference memory transaction checks the entire pair before committing.
start=s.index('class WindowMemory :');idx=s.index('\n private:',start)
s=s[:idx]+'''
  bool CompareExchangePair(uint64_t address,opt::Bits expected,opt::Bits desired,opt::Bits& old) override {
    address&=0x00ffffffffffffffULL;
    if((address&15) || address<begin_ || address-begin_>size_ || 16>size_-(address-begin_))return false;
    std::memcpy(&old,ToHostAddr<void>(address),16);
    if(old==expected)std::memcpy(ToHostAddr<void>(address),&desired,16);
    return true;
  }
'''+s[idx:]
start=s.index('void MemoryReference(');end=s.index('\nTEST(',start);part=s[start:end]
part=part.replace('  WindowMemory memory(data, size);','''  state.slots[opt::kReservationAddressSlot].low=initial.reservation_address;
  state.slots[opt::kReservationLowSlot].low=uint64_t(initial.reservation_value);
  state.slots[opt::kReservationHighSlot].low=uint64_t(initial.reservation_value>>64);
  WindowMemory memory(data, size);''')
part=part.replace('  EXPECT_EQ(state.pc, expected.insn_addr);','''  EXPECT_EQ(state.pc, expected.insn_addr);
  EXPECT_EQ(state.slots[opt::kReservationAddressSlot].low,expected.reservation_address);
  EXPECT_EQ(state.slots[opt::kReservationLowSlot].low,uint64_t(expected.reservation_value));
  EXPECT_EQ(state.slots[opt::kReservationHighSlot].low,uint64_t(expected.reservation_value>>64));''')
s=s[:start]+part+s[end:]
mark='}  // namespace\n}  // namespace berberis'
s=s.replace(mark,r'''
uint32_t ExclusiveLoadWord(unsigned size,bool pair,bool acquire,unsigned rt,unsigned rt2,unsigned rn) {
  return (pair?0x087f0000u:0x085f7c00u)|(size<<30)|(unsigned(acquire)<<15)|(pair?rt2<<10:0)|(rn<<5)|rt;
}
uint32_t ExclusiveStoreWord(unsigned size,bool pair,bool release,unsigned rs,unsigned rt,unsigned rt2,unsigned rn) {
  return (pair?0x08200000u:0x08007c00u)|(size<<30)|(unsigned(release)<<15)|(rs<<16)|(pair?rt2<<10:0)|(rn<<5)|rt;
}
TEST(UnifiedNativeTest, ExclusiveLoadsStoresPairsAndClearMatchMemoryAndState) {
  alignas(16) std::array<uint8_t,64> data;uint64_t random=0x83965249;
  for(bool pair:{false,true})for(unsigned size=pair?2:0;size<4;++size)
    for(bool acquire:{false,true})for(bool release:{false,true})for(unsigned scenario=0;scenario<5;++scenario)
      for(unsigned base:{0u,31u}) {
        // scenario: success, CLREX, changed memory, wrong address, discarded status.
        const unsigned bytes=(1u<<size)*(pair?2:1),rs=scenario==4?31:5;
        std::vector<uint32_t> words{ExclusiveLoadWord(size,pair,acquire,1,2,base),
          scenario==1?0xd5033f5fu:scenario==2?0x39000006u|(base<<5):scenario==3?0x91004000u|(base<<5)|base:0xd503201fu,
          ExclusiveStoreWord(size,pair,release,rs,3,4,base),0xd503201f};
        MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
        for(unsigned trial=0;trial<64;++trial){for(auto& byte:data)byte=Rand(random);
          ThreadState initial{};for(unsigned r=0;r<31;++r)initial.cpu.x[r]=Rand(random);
          initial.cpu.flags=trial&15;
          const auto address=ToGuestAddr(data.data()+16)|0xab00000000000000ULL;
          if(base==31)initial.cpu.sp=address;else initial.cpu.x[base]=address;
          initial.cpu.x[6]=data[16]^255;
          initial.cpu.reservation_address=0x1234;
          initial.cpu.reservation_value=__uint128_t{0x5566778899aabbccULL}<<64;
          const auto original=data;ThreadState expected{};expected.cpu=initial.cpu;
          uint64_t low=0,high=uint64_t(initial.cpu.reservation_value>>64);
          std::memcpy(&low,data.data()+16,std::min(bytes,8u));if(bytes==16)std::memcpy(&high,data.data()+24,8);
          expected.cpu.reservation_value=__uint128_t(low)|(__uint128_t(high)<<64);
          expected.cpu.x[1]=pair && size==2?uint32_t(low):low;
          if(pair)expected.cpu.x[2]=size==2?low>>32:high;
          if(scenario==2)data[16]=initial.cpu.x[6];
          if(scenario==3){if(base==31)expected.cpu.sp+=16;else expected.cpu.x[base]+=16;}
          if(scenario==0 || scenario==4) {
            if(pair){std::memcpy(data.data()+16,&initial.cpu.x[3],1u<<size);std::memcpy(data.data()+16+(1u<<size),&initial.cpu.x[4],1u<<size);}
            else std::memcpy(data.data()+16,&initial.cpu.x[3],bytes);
          }
          expected.cpu.reservation_address=0;if(rs!=31)expected.cpu.x[rs]=scenario==0?0:1;
          expected.cpu.insn_addr=ToGuestAddr(words.data()+4);const auto wanted=data;data=original;
          ThreadState state{};state.cpu=initial.cpu;ExecuteNative(exec.GetHostCodeAddr(),words,state);Compare(state.cpu,expected.cpu);EXPECT_EQ(data,wanted);
          data=original;MemoryReference(words,initial.cpu,expected.cpu,data.data(),data.size());EXPECT_EQ(data,wanted);
        }
      }
}
TEST(UnifiedNativeTest, ExclusiveMonitorInteroperatesWithInterpreterAcrossNativeBoundary) {
  alignas(16) uint64_t data[2]{17,29};
  for(bool pair:{false,true})for(unsigned size=pair?2:0;size<4;++size)for(bool native_load:{false,true}) {
    const std::vector<uint32_t> load{ExclusiveLoadWord(size,pair,true,1,2,0),0xd503201f,0xd503201f,0xd503201f};
    const std::vector<uint32_t> store{ExclusiveStoreWord(size,pair,true,5,3,4,0),0xd503201f,0xd503201f,0xd503201f};
    MachineCode code;TranslationMetrics m;Compile(native_load?load:store,code,m);ScopedExecRegion exec(&code);
    data[0]=17;data[1]=29;ThreadState state{};state.cpu.x[0]=ToGuestAddr(data);state.cpu.x[3]=37;state.cpu.x[4]=41;
    if(native_load){ExecuteNative(exec.GetHostCodeAddr(),load,state);state.cpu.insn_addr=ToGuestAddr(store.data());InterpretInsn(&state);}
    else {state.cpu.insn_addr=ToGuestAddr(load.data());InterpretInsn(&state);ExecuteNative(exec.GetHostCodeAddr(),store,state);}
    EXPECT_EQ(state.cpu.x[5],0u);EXPECT_EQ(state.cpu.reservation_address,0u);
    uint64_t actual=0;std::memcpy(&actual,data,1u<<size);EXPECT_EQ(actual,37u);
    if(pair){actual=0;std::memcpy(&actual,reinterpret_cast<uint8_t*>(data)+(1u<<size),1u<<size);EXPECT_EQ(actual,41u);}
  }
}
TEST(UnifiedNativeTest, ExclusiveMonitorSurvivesFollowingFaultAndStoreFault) {
  const size_t page=sysconf(_SC_PAGESIZE);auto* data=static_cast<uint64_t*>(mmap(nullptr,page*2,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0));
  ASSERT_NE(data,MAP_FAILED);data[0]=17;data[1]=29;
  ASSERT_EQ(mprotect(reinterpret_cast<uint8_t*>(data)+page,page,PROT_NONE),0);
  struct sigaction action{},previous{};action.sa_sigaction=Fault;action.sa_flags=SA_SIGINFO;sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  for(bool pair:{false,true})for(unsigned size=pair?2:0;size<4;++size)for(bool store_fault:{false,true}) {
    ASSERT_EQ(mprotect(data,page,store_fault?PROT_READ:PROT_READ|PROT_WRITE),0);
    std::vector<uint32_t> words{ExclusiveLoadWord(size,pair,true,1,2,0)};
    for(unsigned r=3;r<27;++r)words.push_back(0x91000400u|(r<<5)|r);
    words.push_back(store_fault?ExclusiveStoreWord(size,pair,true,5,3,4,0):0xf940039c);
    MachineCode code;TranslationMetrics m;Compile(words,code,m);ASSERT_GT(m.unified_native_spills,0u);
    const auto installed=GetDefaultCodePoolInstance()->Add(&code);ASSERT_NE(installed,kNullHostCodeAddr);
    ThreadState state{};state.cpu.x[0]=ToGuestAddr(data)|0xab00000000000000ULL;
    state.cpu.x[28]=ToGuestAddr(reinterpret_cast<uint8_t*>(data)+page);
    state.cpu.flags=13;ThreadState expected{};expected.cpu=state.cpu;
    expected.cpu.x[1]=17;if(pair)expected.cpu.x[2]=size==2?0:29;
    for(unsigned r=3;r<27;++r)expected.cpu.x[r]=1;
    expected.cpu.reservation_address=state.cpu.x[0];expected.cpu.reservation_value=17;
    if(pair && size==3)expected.cpu.reservation_value|=__uint128_t{29}<<64;
    expected.cpu.insn_addr=ToGuestAddr(words.data()+25);active=&state;fault_seen=0;
    ExecuteNative(installed,words,state);EXPECT_EQ(fault_seen,1);Compare(state.cpu,expected.cpu);
  }
  active=nullptr;ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0);munmap(data,page*2);
}
TEST(UnifiedNativeTest, ExclusiveContendedIncrementAcrossCores) {
  const std::vector<uint32_t> words{ExclusiveLoadWord(3,false,true,1,0,0),0x91000421,
                                   ExclusiveStoreWord(3,false,true,2,1,0,0),0xd503201f};
  MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
  alignas(64) uint64_t data=0;std::array<std::thread,4> workers;
  for(unsigned i=0;i<4;++i)workers[i]=std::thread([&,i]{PinNativeTestWorker(i);ThreadState state{};state.cpu.x[0]=ToGuestAddr(&data);
    for(unsigned n=0;n<10000;){ExecuteNative(exec.GetHostCodeAddr(),words,state);if(state.cpu.x[2]==0)++n;}});
  for(auto& worker:workers)worker.join();EXPECT_EQ(data,40000u);
}
TEST(UnifiedNativeTest, ExclusivePairRejectsHostWithoutScqBeforeEmission) {
  const std::vector<uint32_t> words{0xc87f0801,0xc8251003,0xd503201f,0xd503201f};
  LiteTranslateParams p;p.enable_unified_native=true;p.enable_integer_ir=true;p.allow_dispatch=false;
  p.target_hwcap=(1UL<<4);p.end_pc=ToGuestAddr(words.data()+4);MachineCode code;
  auto [ok,end]=TryUnifiedNative(ToGuestAddr(words.data()),&code,p);EXPECT_FALSE(ok);EXPECT_EQ(end,ToGuestAddr(words.data()));
}
'''+mark);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();mark='}  // namespace\n}  // namespace berberis::opt'
s=s.replace(mark,r'''
TEST(UnifiedIRTest, ExclusiveMonitorInputsAndRecoveryAreExplicit) {
  const std::array<uint32_t,4> words{0xc85f7c01,0x91000421,0xc8027c01,0xd5033f5f};
  auto built=BuildArm64Region(words,0x1000);ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  for(auto& n:built.region->blocks[1].nodes)if(n.op==Op::kStoreExclusive) {
    EXPECT_EQ(built.region->snapshots[n.snapshot].values[kReservationAddressSlot],n.reservation_in[0]);
    const auto saved=n.reservation_in;n.reservation_in[0]=kInvalid;EXPECT_TRUE(Verify(*built.region));n.reservation_in=saved;
  }
  const std::array<uint32_t,4> ordered{0xc8dffc01,0xc89ffc01,0xd503201f,0xd503201f};
  auto plain=BuildArm64Region(ordered,0x2000);ASSERT_TRUE(plain.region);
  const auto& block=plain.region->blocks[1];
  EXPECT_EQ(block.successors[0].arguments[kReservationAddressSlot],block.parameters[kReservationAddressSlot]);
}
'''+mark);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();mark='TEST_F(MappedAotTest, UnifiedNativeAtomicRelocatesAndKeepsInputs) {'
s=s.replace(mark,r'''
TEST_F(MappedAotTest, UnifiedNativeExclusiveMonitorRelocatesAndClears) {
  const uint32_t words[]{0xc85ffc01,0x91000421,0xc802fc01,0xd503201f};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i){auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    alignas(8) uint64_t data=7;ThreadState state{};state.cpu.x[0]=ToGuestAddr(&data);
    Run(code,Pc(i),state);EXPECT_EQ(data,8u);EXPECT_EQ(state.cpu.x[2],0u);EXPECT_EQ(state.cpu.reservation_address,0u);
    EXPECT_EQ(state.cpu.reservation_value,7u);EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));}
}
'''+mark,1);p.write_text(s)
