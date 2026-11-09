from remote import *
import json
for src,dst in [('unified_fp33_oracle.inc','source/runtime/arm64/unified_fp33_oracle.inc'),('work/report.json','evidence/oracle33-report.json'),('work/provenance.json','evidence/oracle33-provenance.json')]:
 (BASE/dst).write_bytes(subprocess.check_output(SSH+['cat '+LOG+'/oracle33/'+src]))
p=BASE/'files.json';f=json.loads(p.read_text());f.append('runtime/arm64/unified_fp33_oracle.inc');p.write_text(json.dumps(f,indent=2)+'\n')
p=BASE/'source/runtime/arm64/unified_native_test.cc';s=p.read_text().replace('template <typename Oracle>\nvoid NativeFpOracle','template <typename Oracle, size_t Rows>\nvoid NativeFpOracle').replace('const uint64_t (&values)[2][128]','const uint64_t (&values)[Rows][128]')
s=s.replace('''    for (unsigned control = 0; control < 16; ++control)
      for (unsigned block = 0; block < 16; ++block)''','''    for (unsigned control = 0; control < (Rows == 3 ? 64u : 16u); ++control)
      for (unsigned block = 0; block < 16; ++block)''',1)
s=s.replace('values[test.width == 64][index % 128]', 'values[test.width == 16 ? 2 : test.width == 64][index % 128]')
s=s.replace('((control & 3) << 22) | ((control >> 2) << 24)', '((control & 3) << 22) | (((control >> 2) & 7) << 24) | ((control >> 5) << 19)')
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'''#include "unified_fp33_oracle.inc"
TEST(UnifiedNativeTest, PrecisionConversionsMatchQemuIncludingAlternativeHalfAndFz16) {
  unsigned forms=0;
  for(const auto& test:kUnifiedFp33Oracle) NativeFpOracle(test,kUnifiedFp33Values,forms);
  EXPECT_EQ(forms,14u);
  RecordProperty("forms",forms); RecordProperty("native_executions",forms*3*64*128);
}
TEST(UnifiedNativeTest, PrecisionConversionRecoversDirectDoubleToHalfAndStatusAtFault) {
  void* area=mmap(nullptr,4096,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
  ASSERT_NE(area,MAP_FAILED);
  // FCVT H0,D1; FCVT D2,H0; MRS X8,FPSR; fault LDR X9,[X10].
  const std::vector<uint32_t> words{0x1e63c020,0x1ee2c002,0xd53b4428,0xf9400149};
  MachineCode code; TranslationMetrics metrics; Compile(words,code,metrics);
  auto installed=GetDefaultCodePoolInstance()->Add(&code);
  ThreadState state{};
  // Just below an H midpoint, but S conversion would round up to the midpoint.
  state.cpu.v[1]=0x3ff002003fffffffULL;
  state.cpu.x[9]=123;state.cpu.x[10]=ToGuestAddr(area);
  state.cpu.emulated_fpsr=0x08000002;
  struct sigaction action{},previous{};action.sa_sigaction=Fault;action.sa_flags=SA_SIGINFO;
  sigemptyset(&action.sa_mask); ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  active=&state;fault_seen=0;ExecuteNative(installed,words,state);
  EXPECT_EQ(fault_seen,1);
  EXPECT_EQ(uint64_t(state.cpu.v[0]),0x3c01u);
  EXPECT_EQ(uint64_t(state.cpu.v[0]>>64),0u);
  EXPECT_EQ(uint64_t(state.cpu.v[2]),0x3ff0040000000000ULL);
  EXPECT_EQ(uint64_t(state.cpu.v[2]>>64),0u);
  EXPECT_EQ(state.cpu.emulated_fpsr,0x08000012u); EXPECT_EQ(state.cpu.x[8],0x08000012u);
  EXPECT_EQ(state.cpu.x[9],123u);EXPECT_EQ(state.cpu.insn_addr,ToGuestAddr(words.data()+3));
  ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0);active=nullptr;ASSERT_EQ(munmap(area,4096),0);
}
'''+marker)
# Use a value immediately below the midpoint between odd 0x3c01 and even 0x3c02;
# direct conversion chooses odd, while an intermediate S midpoint chooses even.
s=s.replace('0x3ff002003fffffffULL','0x3ff005ffffffffffULL')
p.write_text(s)
p=BASE/'source/runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, PrecisionConversionKeepsOldHalfAndRejectsInvalidLayouts) {
  const std::array<uint32_t,1> words{0x4e616820};
  auto built=BuildArm64Region(words,0x4000);ASSERT_TRUE(built.region);
  const auto& r=*built.region;ASSERT_FALSE(Verify(r));
  const auto& n=r.blocks[1].nodes[0];
  EXPECT_EQ(n.fp.operation,FpOperation::kConvert);EXPECT_EQ(n.width,64u);
  EXPECT_EQ(n.fp.output_width,32u);EXPECT_TRUE(n.fp.high);
  EXPECT_EQ(n.inputs[2],r.blocks[1].parameters[32]);
  auto bad=r;bad.blocks[1].nodes[0].fp.output_width=16;EXPECT_TRUE(Verify(bad));
  bad=r;bad.blocks[1].nodes[0].fp.lanes=1;EXPECT_TRUE(Verify(bad));
  bad=r;bad.blocks[1].nodes[0].fp.operation=FpOperation::kMul;EXPECT_TRUE(Verify(bad));
}
'''+marker);p.write_text(s)
p=BASE/'source/runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();marker='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates)';s=s.replace(marker,'''TEST_F(MappedAotTest, UnifiedNativePrecisionConversionsRelocateAndPreserveLowHalf) {
  // FCVTN2 V0.4S,V1.2D; FCVTL2 V2.2D,V0.4S; FCVT H3,D4; MRS X9,FPSR.
  const uint32_t words[]{0x4e616820,0x4e617802,0x1e63c083,0xd53b4429,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));
  params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};state.cpu.v[0]=0xdeadbeef12345678ULL;
    state.cpu.v[1]=(__uint128_t{0x4000000000000000ULL}<<64)|0x3ff0000000000000ULL;
    state.cpu.v[4]=0x3ff005ffffffffffULL;state.cpu.emulated_fpsr=0x08000002;
    Run(code,Pc(i),state);
    EXPECT_EQ(uint64_t(state.cpu.v[0]),0xdeadbeef12345678ULL);
    EXPECT_EQ(uint64_t(state.cpu.v[0]>>64),0x400000003f800000ULL);
    EXPECT_EQ(state.cpu.v[2],state.cpu.v[1]);
    EXPECT_EQ(uint64_t(state.cpu.v[3]),0x3c01u);EXPECT_EQ(uint64_t(state.cpu.v[3]>>64),0u);
    EXPECT_EQ(state.cpu.x[9],0x08000012u);EXPECT_EQ(state.cpu.emulated_fpsr,0x08000012u);
    EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+marker);p.write_text(s)
