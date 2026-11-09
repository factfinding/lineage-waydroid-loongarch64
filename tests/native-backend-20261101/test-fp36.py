from remote import *
import json
for src,dst in [('unified_fp36_oracle.inc','source/runtime/arm64/unified_fp36_oracle.inc'),('work/report.json','evidence/oracle36-report.json'),('work/provenance.json','evidence/oracle36-provenance.json')]:
 (BASE/dst).write_bytes(subprocess.check_output(SSH+['cat '+LOG+'/oracle36/'+src]))
p=BASE/'files.json';f=json.loads(p.read_text());f.append('runtime/arm64/unified_fp36_oracle.inc');p.write_text(json.dumps(f,indent=2)+'\n')
p=BASE/'source/runtime/arm64/unified_ir_test.cc';s=p.read_text().replace('0x1f20fc20u, ', '').replace('EXPECT_FALSE(SupportsArm64(invalid, 0x4000));\n}\n}  // namespace','EXPECT_FALSE(SupportsArm64(invalid, 0x4000)) << std::hex << invalid;\n  // Q=0 scalar shift-shaped bits instead encode valid FNMSUB S0,S1,S0,S31.\n  EXPECT_TRUE(SupportsArm64(0x1f20fc20u,0x4000));\n}\n}  // namespace');marker='}  // namespace\n}  // namespace berberis::opt'
s=s.replace(marker,'''TEST(UnifiedIRTest, FpReductionIsOneAtomicStatusEffectAndRejectsOtherModes) {
  const std::array<uint32_t,1> words{0x6e30f820};
  auto b=BuildArm64Region(words,0x4000); ASSERT_TRUE(b.region);ASSERT_FALSE(Verify(*b.region));
  const auto& n=b.region->blocks[1].nodes[0]; EXPECT_TRUE(n.fp.reduction);
  EXPECT_EQ(n.fp.lanes,1u); EXPECT_EQ(n.width,32u);
  auto bad=*b.region; bad.blocks[1].nodes[0].fp.pair=true; EXPECT_TRUE(Verify(bad));
  bad=*b.region; bad.blocks[1].nodes[0].width=64; EXPECT_TRUE(Verify(bad));
  bad=*b.region; bad.blocks[1].nodes[0].fp.operation=FpOperation::kAdd; EXPECT_TRUE(Verify(bad));
  for(uint32_t invalid:{0x2f00f400u,0x1ea01000u}) EXPECT_FALSE(SupportsArm64(invalid,0x4000));
}
'''+marker);p.write_text(s)
p=BASE/'source/runtime/arm64/unified_native_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis'
s=s.replace(marker,'''#include "unified_fp36_oracle.inc"
TEST(UnifiedNativeTest, FpScalarPairsAndVectorReductionTreeMatchQemu) {
  unsigned forms=0;
  for(const auto& test:kUnifiedFp36Oracle) NativeFpOracle(test,kUnifiedFp36Values,forms);
  EXPECT_EQ(forms,12u);RecordProperty("forms",forms);
  RecordProperty("native_executions",forms*3*16*128);
}
TEST(UnifiedNativeTest, FloatingBitTransfersPreservePayloadAndOtherLanes) {
  unsigned cases=0;
  for(uint32_t opcode:{0x1e204000u,0x1e604000u,0x1ee04000u,0x1e270000u,0x9e670000u,
                       0x1e260000u,0x9e660000u,0x9eaf0000u,0x9eae0000u})
    for(unsigned rd:{0u,1u,31u}) for(unsigned rn:{0u,1u,31u}) {
      SCOPED_TRACE(testing::Message()<<std::hex<<opcode<<" "<<rd<<" "<<rn);
      Differential({opcode|(rn<<5)|rd},64);cases+=64;
    }
  RecordProperty("native_executions",cases);
}
TEST(UnifiedNativeTest, FloatingImmediateEveryBitPatternAndDestination) {
  unsigned cases=0;
  for(unsigned imm=0;imm<256;++imm) for(unsigned rd:{0u,31u}) {
    for(uint32_t base:{0x1e201000u,0x1e601000u,0x1ee01000u}) {
      Differential({base|(imm<<13)|rd},1);++cases;
    }
    for(uint32_t base:{0x0f00f400u,0x4f00f400u,0x6f00f400u}) {
      Differential({base|((imm>>5)<<16)|((imm&31)<<5)|rd},1);++cases;
    }
  }
  EXPECT_EQ(cases,3072u);RecordProperty("native_executions",cases);
}
TEST(UnifiedNativeTest, FpReductionTreeAndBitTransferRecoverAtFault) {
  void* area=mmap(nullptr,4096,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);ASSERT_NE(area,MAP_FAILED);
  // FMAXNMV S0,V1.4S; FMOV V0.D[1],X2; FMOV X3,V0.D[1]; MRS X8,FPSR; fault.
  const std::vector<uint32_t> words{0x6e30c820,0x9eaf0040,0x9eae0003,0xd53b4428,0xf9400149};
  MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);
  auto installed=GetDefaultCodePoolInstance()->Add(&code);
  ThreadState state{};state.cpu.v[1]=__uint128_t{0x3f8000007f800001ULL}|(__uint128_t{0x4040000040000000ULL}<<64);
  state.cpu.x[2]=0x123456789abcdef0ULL;state.cpu.x[9]=123;state.cpu.x[10]=ToGuestAddr(area);
  state.cpu.emulated_fpsr=0x08000002;
  struct sigaction action{},previous{};action.sa_sigaction=Fault;action.sa_flags=SA_SIGINFO;
  sigemptyset(&action.sa_mask);ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  active=&state;fault_seen=0;ExecuteNative(installed,words,state);
  EXPECT_EQ(fault_seen,1);EXPECT_EQ(uint64_t(state.cpu.v[0]),0x40400000u);
  EXPECT_EQ(uint64_t(state.cpu.v[0]>>64),state.cpu.x[2]);EXPECT_EQ(state.cpu.x[3],state.cpu.x[2]);
  EXPECT_EQ(state.cpu.x[8],0x08000003u);EXPECT_EQ(state.cpu.emulated_fpsr,0x08000003u);
  EXPECT_EQ(state.cpu.x[9],123u);EXPECT_EQ(state.cpu.insn_addr,ToGuestAddr(words.data()+4));
  ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0);active=nullptr;ASSERT_EQ(munmap(area,4096),0);
}
'''+marker);p.write_text(s)
p=BASE/'source/runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();marker='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates)';s=s.replace(marker,'''TEST_F(MappedAotTest, UnifiedNativeReductionAndHighLaneTransfersRelocate) {
  const uint32_t words[]{0x6e30c820,0x9eaf0040,0x9eae0003,0xd53b4428,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));
  params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};state.cpu.v[1]=__uint128_t{0x3f8000007f800001ULL}|(__uint128_t{0x4040000040000000ULL}<<64);
    state.cpu.x[2]=0x123456789abcdef0ULL;state.cpu.emulated_fpsr=0x08000002;
    Run(code,Pc(i),state);
    EXPECT_EQ(uint64_t(state.cpu.v[0]),0x40400000u);
    EXPECT_EQ(uint64_t(state.cpu.v[0]>>64),state.cpu.x[2]);EXPECT_EQ(state.cpu.x[3],state.cpu.x[2]);
    EXPECT_EQ(state.cpu.x[8],0x08000003u);EXPECT_EQ(state.cpu.emulated_fpsr,0x08000003u);
    EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+marker);p.write_text(s)
p=BASE/'portable_sanitize_fp.cc';s=p.read_text().replace(' uint64_t random=',' const std::array<uint32_t,4> reduce_words{0x6e30c820,0x9eaf0040,0x9eae0003,0xf9400149};\n auto reduce=BuildArm64Region(reduce_words,0x4000);assert(reduce.region&&!Verify(*reduce.region));\n uint64_t random=');s=s.replace('i%9','i%10').replace(':*fixed.region;auto&',':i%10==8?*fixed.region:*reduce.region;auto&').replace('next()%31','next()%32').replace('case 30:n.fp.fallback_nzcv=next();break;','case 30:n.fp.fallback_nzcv=next();break;\n   case 31:n.fp.reduction=next()%2;break;');p.write_text(s)
