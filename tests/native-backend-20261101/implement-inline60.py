from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kStateSlots = 70','kStateSlots = 71').replace('kSemanticVersion = 42','kSemanticVersion = 43')
s=s.replace('constexpr unsigned kNzcvSlot', 'constexpr unsigned kThreadPointerSlot=70;\nconstexpr unsigned kNzcvSlot',1);p.write_text(s)
p=b/'optimizing_translator/include/berberis/optimizing_translator/recovery_map.h';s=p.read_text().replace('kFormatVersion = 2','kFormatVersion = 3');p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('  kClearExclusive,','  kClearExclusive,\n  kThreadPointer,',1)
s=s.replace('  if (code == 0xd503201f) return Decoded{.kind = Kind::kNop};', '''  // Match the runtime's no-PAC/BTI user-mode policy for architectural hints.
  if((code&0xfffff01fu)==0xd503201fu)return Decoded{.kind=Kind::kNop};
  if((code&0xffffffe0u)==0xd53bd040u || (code&0xffffffe0u)==0xd51bd040u)
    return Decoded{.kind=Kind::kThreadPointer,.rd=code&31,.store=!(code&(1u<<21))};''',1)
mark='      } else if (d.kind == Kind::kClearExclusive) {'
s=s.replace(mark,'''      } else if(d.kind==Kind::kThreadPointer) {
        if(d.store)state[kThreadPointerSlot]=read(d.rd,false,at);else result=state[kThreadPointerSlot];
'''+mark,1);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text().replace('int Home(unsigned slot) {','int Home(unsigned slot) {\n  if(slot==kThreadPointerSlot)return offsetof(ThreadState,tls);',1)
mark='  if (needs_lsx && !(hwcap & HWCAP_LOONGARCH_LSX)) return {false, start};'
s=s.replace(mark,mark+'''
  for(const auto& b:built.region->blocks)for(const auto& n:b.nodes) {
    if(n.op==Op::kCrc32 && !(hwcap&HWCAP_LOONGARCH_CRC32))return {false,start};
    if(n.op==Op::kAtomic && n.immediate!=0 && n.access_bytes>=4 && !(hwcap&HWCAP_LOONGARCH_LAM))return {false,start};
  }
''',1);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text().replace('{0xd5033f5fu, 0xd4200000u, 0xffffffffu, 0xf8408421u, 0xc85f7c20u, 0xd69f03e0u}',
'{0xd4200000u, 0xffffffffu, 0xf8408421u, 0x487f0820u, 0xd69f03e0u}');p.write_text(s)
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();mark='}  // namespace\n}  // namespace berberis'
s=s.replace(mark,r'''
TEST(UnifiedNativeTest, ThreadPointerReadsWritesAllRegistersAndZero) {
  for(unsigned source=0;source<32;++source)for(unsigned dest=0;dest<32;++dest) {
    const std::vector<uint32_t> words{0xd51bd040u|source,0xd53bd040u|dest,0xd53bd05f,0xd503201f};
    MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
    ThreadState state{};for(unsigned r=0;r<31;++r)state.cpu.x[r]=0xab1234567800ULL+r;
    state.tls=0x9876543210;ThreadState expected{};expected.cpu=state.cpu;
    const uint64_t value=source==31?0:state.cpu.x[source];if(dest!=31)expected.cpu.x[dest]=value;
    expected.cpu.insn_addr=ToGuestAddr(words.data()+4);
    ExecuteNative(exec.GetHostCodeAddr(),words,state);Compare(state.cpu,expected.cpu);EXPECT_EQ(state.tls,value);
  }
}
TEST(UnifiedNativeTest, ThreadPointerReadDependsOnThreadAndRecoversDirtyWrites) {
  const std::vector<uint32_t> words{0xd53bd041,0xd51bd042,0x91000463,0xf9400004};
  MachineCode code;TranslationMetrics m;Compile(words,code,m);
  const auto installed=GetDefaultCodePoolInstance()->Add(&code);
  void* bad=mmap(nullptr,4096,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);ASSERT_NE(bad,MAP_FAILED);
  struct sigaction action{},previous{};action.sa_sigaction=Fault;action.sa_flags=SA_SIGINFO;sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  for(unsigned i=0;i<32;++i){ThreadState state{};state.tls=0x1234567800ULL+i;state.cpu.x[0]=ToGuestAddr(bad);state.cpu.x[2]=0x9876543200ULL+i;
    active=&state;fault_seen=0;ExecuteNative(installed,words,state);EXPECT_EQ(fault_seen,1);
    EXPECT_EQ(state.cpu.x[1],0x1234567800ULL+i);EXPECT_EQ(state.tls,state.cpu.x[2]);EXPECT_EQ(state.cpu.x[3],1u);
    EXPECT_EQ(state.cpu.insn_addr,ToGuestAddr(words.data()+3));}
  active=nullptr;ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0);munmap(bad,4096);
}
TEST(UnifiedNativeTest, EveryArchitecturalHintUsesExistingRuntimePolicy) {
  for(unsigned imm=0;imm<128;++imm)Differential({0x91000400,0xd503201fu|(imm<<5),0x91000421,0xd503201f},16);
}
TEST(UnifiedNativeTest, OptionalHostAtomicAndCrcInstructionsRequireCapabilities) {
  for(uint32_t word:{0x1ac14000u,0xf8210002u}) {
    const std::vector<uint32_t> words{word,0xd503201f,0xd503201f,0xd503201f};
    LiteTranslateParams p;p.enable_unified_native=true;p.enable_integer_ir=true;p.allow_dispatch=false;p.target_hwcap=(1UL<<4);
    p.end_pc=ToGuestAddr(words.data()+4);MachineCode code;auto [ok,end]=TryUnifiedNative(ToGuestAddr(words.data()),&code,p);
    EXPECT_FALSE(ok);EXPECT_EQ(end,ToGuestAddr(words.data()));
  }
}
'''+mark);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();mark='TEST_F(MappedAotTest, UnifiedNativeExclusiveMonitorRelocatesAndClears) {'
s=s.replace(mark,r'''
TEST_F(MappedAotTest, UnifiedNativeThreadPointerUsesCurrentActivationAfterRelocation) {
  const uint32_t words[]{0xd53bd040,0xd51bd041,0xd53bd042,0xd503201f};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i){auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};state.tls=0x1234567800ULL+i;state.cpu.x[1]=0x9876543200ULL+i;
    Run(code,Pc(i),state);EXPECT_EQ(state.cpu.x[0],0x1234567800ULL+i);EXPECT_EQ(state.tls,state.cpu.x[1]);
    EXPECT_EQ(state.cpu.x[2],state.tls);EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));}
}
'''+mark,1);p.write_text(s)
