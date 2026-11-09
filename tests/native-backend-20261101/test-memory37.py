from remote import *
import json,re
for src,dst in [('unified_memory37.inc','source/runtime/arm64/unified_memory37.inc'),('work/report.json','evidence/memory37-report.json')]:
 (BASE/dst).write_bytes(subprocess.check_output(SSH+['cat '+LOG+'/memory37/'+src]))
p=BASE/'files.json';f=json.loads(p.read_text());f.append('runtime/arm64/unified_memory37.inc');p.write_text(json.dumps(f,indent=2)+'\n')
p=BASE/'source/runtime/arm64/unified_native_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'''#include "unified_memory37.inc"
TEST(UnifiedNativeTest, StructureAndLaneMemoryAllLegalFormsMatchIndependentInterpreter) {
  for(const auto& test:kUnifiedMemory37Cases) {
    SCOPED_TRACE(test.name);VectorMemoryDifferential(test.code,true);
  }
  RecordProperty("native_encodings",std::size(kUnifiedMemory37Cases));
}
TEST(UnifiedNativeTest, StructureEveryAccessFaultRetainsDirtySpilledRegistersAndCommittedStores) {
  auto* area=static_cast<uint8_t*>(mmap(nullptr,8192,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0));
  ASSERT_NE(area,MAP_FAILED);ASSERT_EQ(mprotect(area+4096,4096,PROT_NONE),0);
  struct sigaction action{},previous{};action.sa_sigaction=Fault;action.sa_flags=SA_SIGINFO;
  sigemptyset(&action.sa_mask);ASSERT_EQ(sigaction(SIGSEGV,&action,&previous),0);
  unsigned executions=0;
  for(const auto& fault:kUnifiedMemory37Faults) {
    const auto& test=kUnifiedMemory37Cases[fault.index];SCOPED_TRACE(test.name);
    std::vector<uint32_t> words;
    for(unsigned r=0;r<32;++r) words.push_back(VectorCopy(3,3,r&1,r,r));
    words.push_back(test.code);words.push_back(0xd503201f);
    MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);
    ASSERT_GT(metrics.unified_native_spills,0u);
    auto installed=GetDefaultCodePoolInstance()->Add(&code);
    for(unsigned cut=0;cut<fault.bytes;cut+=fault.access) {
      SCOPED_TRACE(cut);ThreadState actual{},expected{};
      for(unsigned r=0;r<31;++r)actual.cpu.x[r]=0x12345678+r;
      for(unsigned r=0;r<32;++r)actual.cpu.v[r]=(__uint128_t{0xfedcba9876543210ULL+r}<<64)|(0x876543210abcdefULL+r);
      actual.cpu.x[2]=ToGuestAddr(area+4096-cut);actual.cpu.flags=13;
      expected.cpu=actual.cpu;expected.cpu.insn_addr=ToGuestAddr(words.data());
      for(unsigned i=0;i<32;++i)InterpretInsn(&expected);
      std::array<uint8_t,128> reference_data{};reference_data.fill(0x5a);
      ThreadState reference{};reference.cpu=expected.cpu;reference.cpu.x[2]=ToGuestAddr(reference_data.data()+32);
      InterpretInsn(&reference);
      std::memset(area,0x5a,4096);active=&actual;fault_seen=0;
      ExecuteNative(installed,words,actual);EXPECT_EQ(fault_seen,1);Compare(actual.cpu,expected.cpu);
      if(!(test.code&(1u<<22)))EXPECT_EQ(std::memcmp(area+4096-cut,reference_data.data()+32,cut),0);
      ++executions;
    }
  }
  RecordProperty("native_faults",executions);
  ASSERT_EQ(sigaction(SIGSEGV,&previous,nullptr),0);active=nullptr;ASSERT_EQ(munmap(area,8192),0);
}
'''+marker);p.write_text(s)
p=BASE/'source/runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, StructureMemoryRejectsReservedFormsAndDelaysDestinationPublication) {
  // LD4 V30.16B..V1.16B,[X2],#64: one snapshot per byte; none publishes partial vectors.
  const std::array<uint32_t,1> words{0x4cdf005e};
  auto b=BuildArm64Region(words,0x4000);ASSERT_TRUE(b.region);ASSERT_FALSE(Verify(*b.region));
  ASSERT_EQ(b.region->snapshots.size(),64u);
  for(const auto& snapshot:b.region->snapshots)
    for(unsigned i=0;i<kStateSlots;++i)
      EXPECT_EQ(snapshot.values[i],b.region->blocks[1].parameters[i]);
  for(uint32_t invalid:{0x0c600000u,0x0c401000u,0x0c400c00u,0x0d401400u,0x0d408800u,0x0d409400u,0x0d40d000u,0x0d00c000u})
    EXPECT_FALSE(SupportsArm64(invalid,0x4000))<<std::hex<<invalid;
}
'''+marker);p.write_text(s)
entries=dict((json.loads(name),int(code,16)) for name,code in re.findall(r'\{("[^"\n]+"),(0x[0-9a-f]+)\}',(BASE/'source/runtime/arm64/unified_memory37.inc').read_text()))
ld=entries['ld4 {v30.4s,v31.4s,v0.4s,v1.4s},[x2],#64'];st=entries['st4 {v30.4s,v31.4s,v0.4s,v1.4s},[x2],#64']|(1<<5)
p=BASE/'source/runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();marker='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates)';s=s.replace(marker,'''TEST_F(MappedAotTest, UnifiedNativeStructureWraparoundAndPostindexRelocate) {
  const uint32_t words[]{LD_CODE,ST_CODE,0xd503201f,0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));
  params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    std::array<uint32_t,16> input{},output{};for(unsigned j=0;j<16;++j)input[j]=0x12345600+j;
    ThreadState state{};state.cpu.x[2]=ToGuestAddr(input.data());state.cpu.x[3]=ToGuestAddr(output.data());
    Run(code,Pc(i),state);EXPECT_EQ(input,output);
    EXPECT_EQ(state.cpu.x[2],ToGuestAddr(input.data())+64);EXPECT_EQ(state.cpu.x[3],ToGuestAddr(output.data())+64);
    for(unsigned r=0;r<4;++r)for(unsigned lane=0;lane<4;++lane)
      EXPECT_EQ(uint32_t(state.cpu.v[(30+r)&31]>>(lane*32)),input[lane*4+r]);
    EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''.replace('LD_CODE',hex(ld)).replace('ST_CODE',hex(st))+marker);p.write_text(s)
p=BASE/'portable_sanitize_fp.cc';s=p.read_text().replace(' uint64_t random=',' const std::array<uint32_t,4> structure_words{0x4cdf005e,0x4c9f007e,0x4ddfc05e,0xf9400149};\n auto structure=BuildArm64Region(structure_words,0x4000);assert(structure.region&&!Verify(*structure.region));\n uint64_t random=');s=s.replace('i%10','i%11').replace(':*reduce.region;auto&',':i%11==9?*reduce.region:*structure.region;auto&');p.write_text(s)
