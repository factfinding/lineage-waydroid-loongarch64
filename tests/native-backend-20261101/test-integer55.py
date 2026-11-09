from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text()
mark='}  // namespace\n}  // namespace berberis'
assert mark in s
s=s.replace(mark,r'''
#include "unified_integer55.inc"
uint32_t Crc55Reference(uint64_t crc, uint64_t data, unsigned bytes, bool castagnoli) {
  uint32_t result=crc;
  const uint32_t polynomial=castagnoli?0x82f63b78u:0xedb88320u;
  for(unsigned byte=0;byte<bytes;++byte) {
    result^=data&255;data>>=8;
    for(unsigned bit=0;bit<8;++bit)result=result&1?(result>>1)^polynomial:result>>1;
  }
  return result;
}
TEST(UnifiedNativeTest, IntegerCrcMatchesIndependentArmOracle) {
  for(unsigned form=0;form<8;++form) {
    const std::vector<uint32_t> words{kInteger55Codes[form],0xd503201f,0xd503201f,0x14000001};
    MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
    auto built=opt::BuildArm64Region(words,ToGuestAddr(words.data()));ASSERT_TRUE(built.region);
    for(unsigned trial=0;trial<1024;++trial) {
      const auto& row=kCrc55Oracle[form*1024+trial];
      ASSERT_EQ(Crc55Reference(row[0],row[1],1u<<(form%4),form>=4),row[2]);
      ThreadState actual{},expected{};actual.cpu.x[0]=row[0];actual.cpu.x[1]=row[1];
      actual.cpu.flags=trial&15;actual.cpu.cached_fpcr=0x1000000;actual.cpu.emulated_fpsr=0x8000012;
      for(unsigned v=0;v<32;++v)actual.cpu.v[v]=__uint128_t{row[0]}<<64|row[1];
      expected.cpu=actual.cpu;expected.cpu.x[0]=row[2];expected.cpu.insn_addr=ToGuestAddr(words.data()+4);
      opt::GuestState ref;for(unsigned r=0;r<31;++r)ref.slots[r].low=actual.cpu.x[r];
      for(unsigned r=0;r<32;++r)ref.slots[32+r]={uint64_t(actual.cpu.v[r]),uint64_t(actual.cpu.v[r]>>64)};
      ref.slots[opt::kNzcvSlot].low=actual.cpu.flags;ref.slots[opt::kFpcrSlot].low=actual.cpu.cached_fpcr;ref.slots[opt::kFpsrSlot].low=actual.cpu.emulated_fpsr;
      NoMemory memory;auto result=opt::Execute(*built.region,ref,memory,16);ASSERT_EQ(result.status,opt::ExecuteStatus::kExit);EXPECT_EQ(ref.slots[0].low,row[2]);
      ExecuteNative(exec.GetHostCodeAddr(),words,actual);Compare(actual.cpu,expected.cpu);
    }
  }
  RecordProperty("native_qemu_cases",8192);
}
TEST(UnifiedNativeTest, IntegerCrcAliasesZeroRegistersAndUnusedMessageBits) {
  constexpr unsigned aliases[][3]={{0,1,2},{1,1,2},{2,1,2},{3,3,3},{31,1,2},{0,31,2},{0,1,31},{31,31,31},{30,29,28},{28,30,30}};
  for(unsigned form=0;form<8;++form)for(const auto& alias:aliases) {
    unsigned rd=alias[0],rn=alias[1],rm=alias[2];
    uint32_t word=(kInteger55Codes[form]&0xffe0fc00u)|rd|(rn<<5)|(rm<<16);
    const std::vector<uint32_t> words{word,0xd503201f,0xd503201f,0x14000001};
    MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
    uint64_t seed=0x5390293;
    for(unsigned trial=0;trial<128;++trial) {
      ThreadState actual{},expected{};for(unsigned r=0;r<31;++r)actual.cpu.x[r]=Rand(seed);
      actual.cpu.sp=Rand(seed);actual.cpu.flags=trial&15;actual.cpu.emulated_fpsr=0x8000012;
      expected.cpu=actual.cpu;
      if(rd!=31)expected.cpu.x[rd]=Crc55Reference(rn==31?0:actual.cpu.x[rn],rm==31?0:actual.cpu.x[rm],1u<<(form%4),form>=4);
      expected.cpu.insn_addr=ToGuestAddr(words.data()+4);
      ExecuteNative(exec.GetHostCodeAddr(),words,actual);Compare(actual.cpu,expected.cpu);
    }
  }
}
TEST(UnifiedNativeTest, IntegerCrcSpillLoopRecoversAtFollowingPageFault) {
  void* bad=mmap(nullptr,4096,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);ASSERT_NE(bad,MAP_FAILED);
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r)words.push_back((kInteger55Codes[r%8]&0xffe0fc00u)|r|(r<<5)|(26<<16));
  words.push_back(0xd1000739); // sub x25,x25,#1
  words.push_back(Cbnz(25,-25));
  words.push_back(0xf9400380); // ldr x0,[x28]
  MachineCode code;TranslationMetrics m;Compile(words,code,m);ASSERT_GT(m.unified_native_spills,0u);
  auto installed=GetDefaultCodePoolInstance()->Add(&code);ASSERT_NE(installed,kNullHostCodeAddr);
  struct sigaction action{},previous{};action.sa_sigaction=Fault;action.sa_flags=SA_SIGINFO;sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  for(unsigned trial=0;trial<16;++trial) {
    ThreadState actual{},expected{};
    for(unsigned r=0;r<31;++r)actual.cpu.x[r]=0xfedcba9876543210ULL+r+trial;
    actual.cpu.x[25]=3;actual.cpu.x[28]=ToGuestAddr(bad);actual.cpu.flags=11;expected.cpu=actual.cpu;
    for(unsigned round=0;round<3;++round)for(unsigned r=0;r<24;++r)
      expected.cpu.x[r]=Crc55Reference(expected.cpu.x[r],expected.cpu.x[26],1u<<(r%4),r%8>=4);
    expected.cpu.x[25]=0;expected.cpu.insn_addr=ToGuestAddr(words.data()+26);
    active=&actual;fault_seen=0;ExecuteNative(installed,words,actual);EXPECT_EQ(fault_seen,1);Compare(actual.cpu,expected.cpu);
  }
  ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0);active=nullptr;ASSERT_EQ(munmap(bad,4096),0);
}
TEST(UnifiedNativeTest, IntegerFixedWidenShiftAllRegistersAndAliases) {
  for(unsigned form=8;form<14;++form)for(unsigned rn=0;rn<32;++rn)for(unsigned rd=0;rd<32;++rd) {
    const uint32_t word=(kInteger55Codes[form]&0xfffffc00u)|(rn<<5)|rd;
    Differential({word,0xd503201f,0xd503201f,0x14000001},8,true,true,true,true);
  }
  RecordProperty("native_interpreter_ir_cases",6*32*32*8);
}
TEST(UnifiedNativeTest, IntegerGuestIdentityAndNonfaultingPrefetch) {
  const std::vector<uint32_t> words{0xd53b00e0,0xd53b0021,0xd5380002,0xd53be003,
      0xf98003e0,0xf8800020,0xf8a26820,0xd50b7b20,0xd50b7e20,0x14000001};
  MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
  ThreadState state{};state.cpu.sp=UINT64_MAX;ExecuteNative(exec.GetHostCodeAddr(),words,state);
  EXPECT_EQ(state.cpu.x[0],0x10u);EXPECT_EQ(state.cpu.x[1],0x8444c004u);EXPECT_EQ(state.cpu.x[2],0x410fd034u);EXPECT_EQ(state.cpu.x[3],19200000u);
  EXPECT_EQ(state.cpu.insn_addr,ToGuestAddr(words.data()+words.size()));
}
TEST(UnifiedNativeTest, IntegerUnprivilegedMemoryWidthsAndSigns) {
  for(unsigned size=0;size<4;++size)for(unsigned opc=1;opc<4;++opc) {
    if((opc==2&&size==3)||(opc==3&&size>=2))continue;
    uint64_t data=0xfedcba98876580ffULL,output=0;
    const std::vector<uint32_t> words{(size<<30)|(opc<<22)|0x38000820u,(size<<30)|0x38000840u,0xd503201f,0x14000001};
    MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
    ThreadState state{};state.cpu.x[1]=ToGuestAddr(&data);state.cpu.x[2]=ToGuestAddr(&output);
    ExecuteNative(exec.GetHostCodeAddr(),words,state);
    const unsigned bits=8u<<size;const uint64_t mask=bits==64?UINT64_MAX:(uint64_t{1}<<bits)-1;
    uint64_t expected=data&mask;
    if(opc>=2){const uint64_t sign=uint64_t{1}<<(bits-1);expected=(expected^sign)-sign;}
    if(opc==3)expected=uint32_t(expected);
    EXPECT_EQ(state.cpu.x[0],expected);EXPECT_EQ(output,data&mask);
  }
}
'''+mark);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();mark='}  // namespace\n}  // namespace berberis::opt'
s=s.replace(mark,r'''
TEST(UnifiedIRTest, IntegerCrcRejectsReservedWidthsAndMalformedMetadata) {
  for(uint32_t bad:{0x9ac04020u,0x1ac04c20u,0x2ee13820u,0x6ee13820u})
    EXPECT_FALSE(BuildArm64Region(std::array<uint32_t,1>{bad},0x4000).region);
  auto built=BuildArm64Region(std::array<uint32_t,1>{0x9ac14c00u},0x4000);ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  auto& n=built.region->blocks[1].nodes.back();ASSERT_EQ(n.op,Op::kCrc32);
  n.width=64;EXPECT_TRUE(Verify(*built.region));n.width=32;n.access_bytes=3;EXPECT_TRUE(Verify(*built.region));n.access_bytes=8;n.immediate=2;EXPECT_TRUE(Verify(*built.region));
}
'''+mark);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();mark='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates) {'
s=s.replace(mark,r'''
TEST_F(MappedAotTest, UnifiedNativeIntegerCrcAndFixedWidenRelocate) {
  const uint32_t words[]{0x1ac14000,0x2e213862,0xd53be004,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};state.cpu.x[1]=1;state.cpu.v[3]=0x0101010101010101ULL;Run(code,Pc(i),state);
    EXPECT_EQ(state.cpu.x[0],0x77073096u);EXPECT_EQ(state.cpu.x[4],19200000u);
    EXPECT_EQ(state.cpu.v[2],(__uint128_t{0x0100010001000100ULL}<<64)|0x0100010001000100ULL);
    EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+mark,1);p.write_text(s)
