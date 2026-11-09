from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text().replace('''  // Both data sets contain the same 293 supported math forms. Their remaining
  // CRC/high-lane FMOV/FP16 entries are outside this increment.''','''  // The normal data set additionally covers the newly admitted FCVTN/FCVTN2
  // half conversions. Keep exact counts so rejection cannot hide coverage loss.''').replace('EXPECT_EQ(ordinary_forms, 293u);','EXPECT_EQ(ordinary_forms, 295u);')
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'''#include "fp_compare_oracle.inc"
TEST(UnifiedNativeTest, FpNzcvCompareAndConditionalFormsMatchIndependentQemu) {
  unsigned forms=0,executions=0;
  for(const auto& test:kCompareOracle) {
    ++forms; uint64_t hash=14695981039346656037ULL;
    for(unsigned alias=0;alias<3;++alias) {
      const std::vector<uint32_t> words{test.code[alias],0xd503201f,0xd503201f,0xd503201f};
      MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);
      ASSERT_EQ(metrics.unified_native_regions,1u);ScopedExecRegion exec(&code);
      for(unsigned fz=0;fz<2;++fz) for(unsigned l=0;l<26;++l) for(unsigned r=0;r<26;++r) {
        if(test.conditional && r!=(l*7+3)%26) continue;
        for(unsigned flags=0;flags<(test.conditional?16u:1u);++flags) {
          ThreadState state{};
          const auto lhs=kCompareValues[test.width==64][l],rhs=kCompareValues[test.width==64][r];
          for(unsigned n:{0u,1u,31u}) memcpy(&state.cpu.v[n],&lhs,8);
          for(unsigned m:{2u,30u}) memcpy(&state.cpu.v[m],&rhs,8);
          state.cpu.flags=flags;state.cpu.cached_fpcr=fz<<24;state.cpu.emulated_fpsr=0x08000002;
          const CPUState initial=state.cpu;
          uint32_t saved,observed;constexpr uint32_t sentinel=0x001f0300;
          asm volatile("movfcsr2gr %0, $fcsr0\\nmovgr2fcsr $fcsr0, %1":"=&r"(saved):"r"(sentinel):"memory");
          ExecuteNative(exec.GetHostCodeAddr(),words,state);
          asm volatile("movfcsr2gr %0, $fcsr0\\nmovgr2fcsr $fcsr0, %1":"=&r"(observed):"r"(saved):"memory");
          ASSERT_EQ(observed,sentinel);ASSERT_EQ(state.cpu.cached_fpcr,initial.cached_fpcr);
          ASSERT_EQ(memcmp(state.cpu.v,initial.v,sizeof(state.cpu.v)),0);
          ASSERT_EQ(memcmp(state.cpu.x,initial.x,sizeof(state.cpu.x)),0);
          ASSERT_EQ(state.cpu.insn_addr,ToGuestAddr(words.data()+words.size()));
          hash=(hash^(uint64_t{state.cpu.flags}<<28))*1099511628211ULL;
          hash=(hash^state.cpu.emulated_fpsr)*1099511628211ULL;++executions;
        }
      }
    }
    ASSERT_EQ(hash,test.hash)<<test.name;
  }
  EXPECT_EQ(forms,136u);EXPECT_EQ(executions,351936u);
  RecordProperty("forms",forms);RecordProperty("native_executions",executions);
}
TEST(UnifiedNativeTest, FpConditionalSelectAllConditionsCopiesBitsWithoutExceptions) {
  unsigned executions=0;
  for(unsigned width:{32u,64u}) for(unsigned cond=0;cond<16;++cond)
    for(unsigned alias=0;alias<4;++alias) {
      const unsigned rd=alias==3?31:alias==1?1:alias==2?2:0;
      const std::vector<uint32_t> words{0x1e220c20u|((width==64?1u:0u)<<22)|(cond<<12)|rd,
                                       0xd503201f,0xd503201f,0xd503201f};
      MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ScopedExecRegion exec(&code);
      for(unsigned flags=0;flags<16;++flags) for(unsigned seed=0;seed<26;++seed) {
        ThreadState state{},expected{};
        state.cpu.v[1]=(__uint128_t{UINT64_MAX}<<64)|kCompareValues[width==64][seed];
        state.cpu.v[2]=(__uint128_t{0x1234567812345678ULL}<<64)|kCompareValues[width==64][(seed*7+3)%26];
        state.cpu.flags=flags;state.cpu.cached_fpcr=0x03c00000;state.cpu.emulated_fpsr=0x08000012;
        expected.cpu=state.cpu;expected.cpu.insn_addr=ToGuestAddr(words.data());
        for(unsigned i=0;i<words.size();++i) InterpretInsn(&expected);
        ExecuteNative(exec.GetHostCodeAddr(),words,state);Compare(state.cpu,expected.cpu);++executions;
      }
    }
  EXPECT_EQ(executions,53248u);RecordProperty("native_executions",executions);
}
TEST(UnifiedNativeTest, FpConditionalCompareSkipsExceptionsAndRecoversFlagsAtFault) {
  void* area=mmap(nullptr,4096,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);ASSERT_NE(area,MAP_FAILED);
  const std::vector<uint32_t> words{0x1e222020,0x1e240478,0x1e664ca0,0xd53b4428,0xf9400149};
  MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);
  auto installed=GetDefaultCodePoolInstance()->Add(&code);
  struct sigaction action{},previous{};action.sa_sigaction=Fault;action.sa_flags=SA_SIGINFO;
  sigemptyset(&action.sa_mask);ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  for(bool equal:{false,true}) {
    ThreadState state{};state.cpu.v[1]=0x3f800000;state.cpu.v[2]=equal?0x3f800000:0x40000000;
    state.cpu.v[3]=0x7f800001;state.cpu.v[4]=1;state.cpu.v[5]=0x1111222233334444ULL;state.cpu.v[6]=0x5555666677778888ULL;
    state.cpu.cached_fpcr=1u<<24;state.cpu.emulated_fpsr=0x08000002;
    state.cpu.x[9]=123;state.cpu.x[10]=ToGuestAddr(area);active=&state;fault_seen=0;
    ExecuteNative(installed,words,state);
    EXPECT_EQ(fault_seen,1);EXPECT_EQ(state.cpu.flags,equal?3u:8u);
    EXPECT_EQ(state.cpu.emulated_fpsr,equal?0x08000083u:0x08000002u);
    EXPECT_EQ(state.cpu.x[8],state.cpu.emulated_fpsr);
    EXPECT_EQ(state.cpu.v[0],state.cpu.v[equal?6:5]);EXPECT_EQ(state.cpu.x[9],123u);
    EXPECT_EQ(state.cpu.insn_addr,ToGuestAddr(words.data()+4));
  }
  ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0);active=nullptr;ASSERT_EQ(munmap(area,4096),0);
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, FpCompareHasIndependentIntegerFlagsAndStatusResults) {
  const std::array<uint32_t,4> words{0x1e222020,0x1e240478,0x1e664ca0,0xf9400149};
  auto built=BuildArm64Region(words,0x4000);ASSERT_TRUE(built.region);const auto& r=*built.region;
  ASSERT_FALSE(Verify(r));const auto& block=r.blocks[1];
  EXPECT_EQ(block.nodes[0].fp.operation,FpOperation::kCompareFlags);
  EXPECT_EQ(r.values[block.nodes[0].output].type,Type::kI64);
  EXPECT_EQ(r.values[block.nodes[0].fpsr_out].type,Type::kI64);
  auto bad=r;bad.blocks[1].nodes[0].fp.general=false;EXPECT_TRUE(Verify(bad));
  bad=r;bad.blocks[1].nodes[0].fp.fallback_nzcv=16;EXPECT_TRUE(Verify(bad));
  for(uint32_t reserved:{0x1ee22020u,0x1e222028u,0x1ee20c20u}) EXPECT_FALSE(SupportsArm64(reserved,0x4000));
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();marker='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates)';s=s.replace(marker,'''TEST_F(MappedAotTest, UnifiedNativeConditionalFpFlagsAndSelectionRelocate) {
  const uint32_t words[]{0x1e222020,0x1e240478,0x1e664ca0,0xd53b4428,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    for(bool equal:{false,true}) {
      ThreadState state{};state.cpu.v[1]=0x3f800000;state.cpu.v[2]=equal?0x3f800000:0x40000000;
      state.cpu.v[3]=0x7f800001;state.cpu.v[4]=1;
      state.cpu.v[5]=0x1111222233334444ULL;state.cpu.v[6]=0x5555666677778888ULL;
      state.cpu.cached_fpcr=1u<<24;state.cpu.emulated_fpsr=0x08000002;Run(code,Pc(i),state);
      EXPECT_EQ(state.cpu.flags,equal?3u:8u);EXPECT_EQ(state.cpu.emulated_fpsr,equal?0x08000083u:0x08000002u);
      EXPECT_EQ(state.cpu.x[8],state.cpu.emulated_fpsr);EXPECT_EQ(state.cpu.v[0],state.cpu.v[equal?6:5]);
      EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
    }
  }
}

'''+marker);p.write_text(s)
