from remote import *
import json
for src,dst in [('unified_fp32_oracle.inc','source/runtime/arm64/unified_fp32_oracle.inc'),('work/report.json','evidence/oracle32-report.json'),('work/provenance.json','evidence/oracle32-provenance.json')]:
 (BASE/dst).write_bytes(subprocess.check_output(SSH+['cat '+LOG+'/oracle32/'+src]))
p=BASE/'files.json';f=json.loads(p.read_text());f.append('runtime/arm64/unified_fp32_oracle.inc');p.write_text(json.dumps(f,indent=2)+'\n')
p=BASE/'source/runtime/arm64/unified_native_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis';assert s.count(marker)==1
s=s.replace(marker,'''#include "unified_fp32_oracle.inc"
TEST(UnifiedNativeTest, GeneralIntegerToFloatEveryScaleMatchesQemu) {
  unsigned forms = 0;
  for (const auto& test : kUnifiedFp32Oracle) NativeFpOracle(test, kUnifiedFp32Values, forms);
  EXPECT_EQ(forms, 392u);
  RecordProperty("forms", forms);
  RecordProperty("native_executions", forms * 3 * 16 * 128);
}
TEST(UnifiedNativeTest, GeneralIntegerToFloatPreservesSourceAndRecoversRoundedResultAtFault) {
  void* area = mmap(nullptr,4096,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
  ASSERT_NE(area,MAP_FAILED);
  // SCVTF S0,X1; UCVTF D31,XZR; MRS X8,FPSR; fault LDR X9,[X10].
  const std::vector<uint32_t> words{0x9e220020,0x9e6303ff,0xd53b4428,0xf9400149};
  MachineCode code; TranslationMetrics metrics; Compile(words,code,metrics);
  auto installed=GetDefaultCodePoolInstance()->Add(&code);
  ThreadState state{};
  state.cpu.x[1]=0x7fffffffffffffffULL;
  state.cpu.x[9]=123; state.cpu.x[10]=ToGuestAddr(area);
  state.cpu.sp=0x123456789;
  state.cpu.v[31]=~__uint128_t{0};
  state.cpu.cached_fpcr=3u<<22; // Toward zero: largest float below 2^63.
  state.cpu.emulated_fpsr=0x08000002;
  struct sigaction action{}, previous{};
  action.sa_sigaction=Fault; action.sa_flags=SA_SIGINFO; sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  active=&state; fault_seen=0; ExecuteNative(installed,words,state);
  EXPECT_EQ(fault_seen,1);
  EXPECT_EQ(uint64_t(state.cpu.v[0]),0x5effffffu);
  EXPECT_EQ(uint64_t(state.cpu.v[0]>>64),0u);
  EXPECT_EQ(state.cpu.v[31],0u);
  EXPECT_EQ(state.cpu.x[1],0x7fffffffffffffffULL);
  EXPECT_EQ(state.cpu.sp,0x123456789u);
  EXPECT_EQ(state.cpu.x[8],0x08000012u);
  EXPECT_EQ(state.cpu.emulated_fpsr,0x08000012u);
  EXPECT_EQ(state.cpu.cached_fpcr,3u<<22);
  EXPECT_EQ(state.cpu.x[9],123u);
  EXPECT_EQ(state.cpu.insn_addr,ToGuestAddr(words.data()+3));
  ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0); active=nullptr;
  ASSERT_EQ(munmap(area,4096),0);
}
'''+marker);p.write_text(s)
p=BASE/'source/runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt'
s=s.replace(marker,'''TEST(UnifiedIRTest, GeneralIntegerToFloatUsesTypedTransferAndRejectsBadScale) {
  const std::array<uint32_t,1> words{0x9e030020}; // UCVTF S0,X1,#64.
  auto built=BuildArm64Region(words,0x4000); ASSERT_TRUE(built.region);
  const auto& r=*built.region; ASSERT_FALSE(Verify(r));
  const auto& block=r.blocks[1];
  ASSERT_EQ(block.nodes.size(),2u);
  EXPECT_EQ(block.nodes[0].op,Op::kVectorSplat);
  EXPECT_EQ(block.nodes[0].inputs[0],block.parameters[1]);
  EXPECT_EQ(block.nodes[1].inputs[0],block.nodes[0].output);
  EXPECT_TRUE(block.nodes[1].fp.from_general);
  EXPECT_EQ(block.nodes[1].fp.int_width,64u);
  EXPECT_EQ(block.nodes[1].fp.fractional,64u);
  auto bad=r; bad.blocks[1].nodes[1].fp.int_width=32; EXPECT_TRUE(Verify(bad));
  bad=r; bad.blocks[1].nodes[1].fp.lanes=2; EXPECT_TRUE(Verify(bad));
  bad=r; bad.blocks[1].nodes[1].fp.operation=FpOperation::kDiv; EXPECT_TRUE(Verify(bad));
  for(uint32_t invalid:{0x1e020020u,0x1ea20020u,0x1ee20020u,0x9ea30020u})
    EXPECT_FALSE(SupportsArm64(invalid,0x4000));
}
'''+marker);p.write_text(s)
p=BASE/'source/runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();marker='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates)'
s=s.replace(marker,'''TEST_F(MappedAotTest, UnifiedNativeGeneralIntegerFpWidthsAndScaleRelocate) {
  // UCVTF S0,X1,#64; SCVTF D2,W1; UCVTF D31,XZR; MRS X9,FPSR.
  const uint32_t words[]{0x9e030020,0x1e620022,0x9e6303ff,0xd53b4429,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));
  params_.enable_unified_native=true; BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);
    ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{}; size_t coverage=0;
    ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{}; state.cpu.x[1]=UINT64_MAX;
    state.cpu.emulated_fpsr=0x08000002;
    Run(code,Pc(i),state);
    EXPECT_EQ(uint64_t(state.cpu.v[0]),0x3f800000u);
    EXPECT_EQ(uint64_t(state.cpu.v[0]>>64),0u);
    EXPECT_EQ(uint64_t(state.cpu.v[2]),0xbff0000000000000ULL);
    EXPECT_EQ(uint64_t(state.cpu.v[2]>>64),0u);
    EXPECT_EQ(state.cpu.v[31],0u);
    EXPECT_EQ(state.cpu.x[1],UINT64_MAX);
    EXPECT_EQ(state.cpu.x[9],0x08000012u);
    EXPECT_EQ(state.cpu.emulated_fpsr,0x08000012u);
    EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+marker);p.write_text(s)
p=BASE/'portable_sanitize_fp.cc';s=p.read_text();s=s.replace('uint64_t random=','const std::array<uint32_t,4> general_words{0x9e030020,0x1e620022,0x9e6303ff,0xf9400020};\n auto general=BuildArm64Region(general_words,0x4000);assert(general.region&&!Verify(*general.region));\n uint64_t random=');s=s.replace('i%5==0?*b.region:i%5==1?*vectors.region:i%5==2?*fp.region:i%5==3?*control.region:*fused.region','i%6==0?*b.region:i%6==1?*vectors.region:i%6==2?*fp.region:i%6==3?*control.region:i%6==4?*fused.region:*general.region').replace('next()%26','next()%27').replace('case 25:n.fp.negate_addend=next()%2;break;','case 25:n.fp.negate_addend=next()%2;break;\n   case 26:n.fp.from_general=next()%2;break;');p.write_text(s)
