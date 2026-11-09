from remote import *
import json
for src,dst in [('unified_fp35_oracle.inc','source/runtime/arm64/unified_fp35_oracle.inc'),('work/report.json','evidence/oracle35-report.json'),('work/provenance.json','evidence/oracle35-provenance.json')]:
 (BASE/dst).write_bytes(subprocess.check_output(SSH+['cat '+LOG+'/oracle35/'+src]))
p=BASE/'files.json';f=json.loads(p.read_text());f.append('runtime/arm64/unified_fp35_oracle.inc');p.write_text(json.dumps(f,indent=2)+'\n')
p=BASE/'source/lite_translator/include/berberis/lite_translator/precise_fp_lane.h';s=p.read_text().replace('as_.Blt(Assembler::t3, Assembler::zero, *tiny);','as_.SrliD(Assembler::t4, Assembler::t3, 63);\n    as_.Bnez(Assembler::t4, *tiny);').replace('as_.Bge(Assembler::t3, Assembler::zero, *left);','as_.SrliD(Assembler::t4, Assembler::t3, 63);\n    as_.Beqz(Assembler::t4, *left);');p.write_text(s)
p=BASE/'source/runtime/arm64/unified_native_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis';assert s.count(marker)==1
s=s.replace(marker,'''#include "unified_fp35_oracle.inc"
TEST(UnifiedNativeTest, FloatToFixedIntegerEveryScaleMatchesQemu) {
  unsigned forms = 0;
  for (const auto& test : kUnifiedFp35Oracle) NativeFpOracle(test, kUnifiedFp35Values, forms);
  EXPECT_EQ(forms, 832u);
  RecordProperty("forms", forms);
  RecordProperty("native_executions", forms * 3 * 16 * 128);
}
TEST(UnifiedNativeTest, FloatToFixedIntegerRecoversMixedDestinationsAndStatusAtFault) {
  void* area = mmap(nullptr,4096,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
  ASSERT_NE(area,MAP_FAILED);
  // FCVTZS W0,D1,#1; FCVTZU X2,D3,#64; FCVTZS V4.4S,V5.4S,#32.
  const std::vector<uint32_t> words{0x1e58fc20,0x9e590062,0x4f20fca4,0xd53b4428,0xf9400149};
  MachineCode code; TranslationMetrics metrics; Compile(words,code,metrics);
  auto installed=GetDefaultCodePoolInstance()->Add(&code);
  ThreadState state{};
  state.cpu.v[1]=0xc1d0000000100000ULL; // -2^30 - .25: truncation to INT_MIN is valid.
  state.cpu.v[3]=0x3ff0000000000000ULL; // 1 * 2^64 saturates with IOC.
  state.cpu.v[5]=__uint128_t{0x3e800000be800000ULL} | (__uint128_t{0x000000017f800000ULL}<<64);
  state.cpu.x[9]=123; state.cpu.x[10]=ToGuestAddr(area); state.cpu.sp=0x123456789;
  state.cpu.cached_fpcr=1u<<22; state.cpu.emulated_fpsr=0x08000002;
  struct sigaction action{}, previous{};
  action.sa_sigaction=Fault; action.sa_flags=SA_SIGINFO; sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  active=&state; fault_seen=0; ExecuteNative(installed,words,state);
  EXPECT_EQ(fault_seen,1);
  EXPECT_EQ(state.cpu.x[0],0x80000000u);
  EXPECT_EQ(state.cpu.x[2],UINT64_MAX);
  EXPECT_EQ(uint64_t(state.cpu.v[4]),0x40000000c0000000ULL);
  EXPECT_EQ(uint64_t(state.cpu.v[4]>>64),0x7fffffffu);
  EXPECT_EQ(state.cpu.x[8],0x08000013u);
  EXPECT_EQ(state.cpu.emulated_fpsr,0x08000013u);
  EXPECT_EQ(state.cpu.cached_fpcr,1u<<22);
  EXPECT_EQ(state.cpu.x[9],123u); EXPECT_EQ(state.cpu.sp,0x123456789u);
  EXPECT_EQ(state.cpu.insn_addr,ToGuestAddr(words.data()+4));
  ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0); active=nullptr;
  ASSERT_EQ(munmap(area,4096),0);
}
'''+marker);p.write_text(s)
p=BASE/'source/runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt'
s=s.replace(marker,'''TEST(UnifiedIRTest, FixedIntegerConversionValidatesPrecisionScaleAndRounding) {
  const std::array<uint32_t,1> words{0x9e590020}; // FCVTZU X0,D1,#64.
  auto built=BuildArm64Region(words,0x4000); ASSERT_TRUE(built.region);
  const auto& r=*built.region; ASSERT_FALSE(Verify(r));
  const auto& n=r.blocks[1].nodes[0];
  EXPECT_EQ(n.op,Op::kFloat); EXPECT_TRUE(n.fp.general);
  EXPECT_EQ(n.fp.int_width,64u); EXPECT_EQ(n.fp.fractional,64u);
  EXPECT_EQ(n.fp.rounding,3u);
  auto bad=r; bad.blocks[1].nodes[0].fp.int_width=32; EXPECT_TRUE(Verify(bad));
  bad=r; bad.blocks[1].nodes[0].fp.rounding=0; EXPECT_TRUE(Verify(bad));
  bad=r; bad.blocks[1].nodes[0].fp.fractional=65; EXPECT_TRUE(Verify(bad));
  for(uint32_t invalid:{0x1e180020u,0x1ed8fc20u,0x0f40fc20u,0x1f20fc20u,0x0f10fc20u})
    EXPECT_FALSE(SupportsArm64(invalid,0x4000));
}
'''+marker);p.write_text(s)
p=BASE/'source/runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();marker='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates)'
s=s.replace(marker,'''TEST_F(MappedAotTest, UnifiedNativeFloatToFixedDestinationsAndStatusRelocate) {
  const uint32_t words[]{0x1e58fc20,0x9e590062,0x4f20fca4,0xd53b4428,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));
  params_.enable_unified_native=true; BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);
    ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{}; size_t coverage=0;
    ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};
    state.cpu.v[1]=0xc1d0000000100000ULL;
    state.cpu.v[3]=0x3ff0000000000000ULL;
    state.cpu.v[5]=__uint128_t{0x3e800000be800000ULL} | (__uint128_t{0x000000017f800000ULL}<<64);
    state.cpu.emulated_fpsr=0x08000002;
    Run(code,Pc(i),state);
    EXPECT_EQ(state.cpu.x[0],0x80000000u);
    EXPECT_EQ(state.cpu.x[2],UINT64_MAX);
    EXPECT_EQ(uint64_t(state.cpu.v[4]),0x40000000c0000000ULL);
    EXPECT_EQ(uint64_t(state.cpu.v[4]>>64),0x7fffffffu);
    EXPECT_EQ(state.cpu.x[8],0x08000013u);
    EXPECT_EQ(state.cpu.emulated_fpsr,0x08000013u);
    EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+marker);p.write_text(s)
