from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();s=s.replace('''                  bool conditions = true,
                  bool spans = true) {''','''                  bool conditions = true,
                  bool spans = true,
                  bool vector_edges = false) {''',1)
marker='''    opt::GuestState reference;
'''
s=s.replace(marker,'''    if (vector_edges && trial < 16) {
      constexpr uint64_t edges[]{0,UINT64_MAX,0x8080808080808080ULL,0x7f7f7f7f7f7f7f7fULL,
        0x8000800080008000ULL,0x7fff7fff7fff7fffULL,0x8000000080000000ULL,0x7fffffff7fffffffULL,
        0x8000000000000000ULL,0x7fffffffffffffffULL,0x0101010101010101ULL,0xfefefefefefefefeULL,
        0x0102030405060708ULL,0x8877665544332211ULL,0x0001000200030004ULL,0xfffeffff7fff8000ULL};
      for(unsigned r=0;r<32;++r)
        actual.cpu.v[r]=(__uint128_t{edges[(trial+r*3+7)%16]}<<64)|edges[(trial+r*7)%16];
    }
'''+marker,1)
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'''#include "unified_vector38.inc"
TEST(UnifiedNativeTest, IntegerVectorArithmeticLogicShiftAndPermuteMatchIndependentInterpreter) {
  unsigned encodings=0;
  for(const auto& test:kUnifiedVector38Cases)for(uint32_t word:test.words) {
    SCOPED_TRACE(testing::Message()<<test.name<<" word="<<std::hex<<word);
    Differential({word,0xd503201f,0xd503201f,0xd503201f},32,true,true,true,true);++encodings;
    if(HasFatalFailure()) return;
  }
  EXPECT_EQ(encodings,11656u);RecordProperty("native_encodings",encodings);
  RecordProperty("native_executions",encodings*32);
}
TEST(UnifiedNativeTest, IntegerVectorLiveBanksSpillsAndLoopEdgesPreserveFullResults) {
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r) words.push_back(0x4e228400u|(r<<5)|r); // ADD .16B
  for(unsigned r=0;r<24;++r) words.push_back(0x6e601c00u|(((r+1)%24)<<16)|(r<<5)|r); // BSL
  words.push_back(0xd1000529);words.push_back(Cbnz(9,-49));
  MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);
  ASSERT_GT(metrics.unified_native_spills,0u);
  Differential(words,32,true,true,true,true);
}
TEST(UnifiedNativeTest, IntegerVectorDirtySpilledValuesRecoverAtRealPageFault) {
  void* area=mmap(nullptr,4096,PROT_NONE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);ASSERT_NE(area,MAP_FAILED);
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r)words.push_back(0x4e228400u|(r<<5)|r);
  for(unsigned r=0;r<24;++r)words.push_back(0x6e601c00u|(((r+1)%24)<<16)|(r<<5)|r);
  words.push_back(0xf9400380);
  MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ASSERT_GT(metrics.unified_native_spills,0u);
  auto installed=GetDefaultCodePoolInstance()->Add(&code);
  ThreadState actual{},expected{};uint64_t random=0x38193819;
  for(auto& v:actual.cpu.v)v=(__uint128_t{Rand(random)}<<64)|Rand(random);
  actual.cpu.x[28]=ToGuestAddr(area);actual.cpu.flags=11;actual.cpu.emulated_fpsr=0x08000012;
  expected.cpu=actual.cpu;expected.cpu.insn_addr=ToGuestAddr(words.data());
  for(unsigned i=0;i<48;++i)InterpretInsn(&expected);
  struct sigaction action{},previous{};action.sa_sigaction=Fault;action.sa_flags=SA_SIGINFO;
  sigemptyset(&action.sa_mask);ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  active=&actual;fault_seen=0;ExecuteNative(installed,words,actual);EXPECT_EQ(fault_seen,1);Compare(actual.cpu,expected.cpu);
  ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0);active=nullptr;ASSERT_EQ(munmap(area,4096),0);
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorNodesRemainTypedAndRejectUnsafeMetadata) {
  const std::array<uint32_t,1> words{0x4e228420};auto built=BuildArm64Region(words,0x4000);
  ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));const auto& n=built.region->blocks[1].nodes[0];
  EXPECT_EQ(n.op,Op::kVectorAlu);EXPECT_EQ(n.vector_op,VectorOperation::kAdd);EXPECT_EQ(n.immediate,8u);
  EXPECT_EQ(n.width,128u);EXPECT_EQ(n.fpsr_out,kInvalid);
  auto bad=*built.region;bad.blocks[1].nodes[0].immediate=7;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].vector_op=VectorOperation::kNone;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].vector_op=VectorOperation::kClz;bad.blocks[1].nodes[0].immediate=64;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].vector_op=VectorOperation::kShl;bad.blocks[1].nodes[0].shift=8;EXPECT_TRUE(Verify(bad));
  bad=*built.region;bad.blocks[1].nodes[0].vector_op=VectorOperation::kZip1;bad.blocks[1].nodes[0].width=64;bad.blocks[1].nodes[0].immediate=64;EXPECT_TRUE(Verify(bad));
  for(uint32_t invalid:{0x0ee28420u,0x4ee29c20u,0x4ee04820u,0x2e000420u})
    EXPECT_FALSE(SupportsArm64(invalid,0x4000))<<std::hex<<invalid;
}
'''+marker);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();marker='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates)';s=s.replace(marker,'''TEST_F(MappedAotTest, UnifiedNativeVectorOperationsRelocateWithoutGuestRegisterHomes) {
  // ADD V0.16B,V1.16B,V2.16B; NOT V3.16B,V0.16B; EXT V4.16B,V0.16B,V3.16B,#8.
  const uint32_t words[]{0x4e228420,0x6e205803,0x6e034004,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};state.cpu.v[1]=__uint128_t{0x0101010101010101ULL}|(__uint128_t{0x0202020202020202ULL}<<64);
    state.cpu.v[2]=__uint128_t{0x0303030303030303ULL}|(__uint128_t{0x0404040404040404ULL}<<64);
    Run(code,Pc(i),state);
    EXPECT_EQ(uint64_t(state.cpu.v[0]),0x0404040404040404ULL);EXPECT_EQ(uint64_t(state.cpu.v[0]>>64),0x0606060606060606ULL);
    EXPECT_EQ(state.cpu.v[3],~state.cpu.v[0]);EXPECT_EQ(uint64_t(state.cpu.v[4]),0x0606060606060606ULL);
    EXPECT_EQ(uint64_t(state.cpu.v[4]>>64),0xfbfbfbfbfbfbfbfbULL);EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+marker);p.write_text(s)
p=Path(__file__).parent/'portable_sanitize_fp.cc';s=p.read_text().replace(' uint64_t random=',' const std::array<uint32_t,4> simd_words{0x4e228420,0x6e205803,0x6e034004,0xf9400149};\n auto simd=BuildArm64Region(simd_words,0x4000);assert(simd.region&&!Verify(*simd.region));\n uint64_t random=');s=s.replace('i%11','i%12').replace(':*structure.region;auto&',':i%12==10?*structure.region:*simd.region;auto&').replace('next()%32','next()%33').replace('case 31:n.fp.reduction=next()%2;break;','case 31:n.fp.reduction=next()%2;break;\n   case 32:n.vector_op=static_cast<VectorOperation>(next()%316);break;');p.write_text(s)
