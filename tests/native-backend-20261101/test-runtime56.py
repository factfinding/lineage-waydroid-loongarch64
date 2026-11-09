from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text()
s=s.replace('#include <pthread.h>','#include <pthread.h>\n#include <cerrno>\n#include "berberis/guest_os_primitives/guest_thread.h"')
s=s.replace('                        0xf9800000u,','                        0xf8a00800u,  // Reserved prefetch register extension.')
mark='}  // namespace\n}  // namespace berberis'
s=s.replace(mark,r'''
class NativeRuntimeThread {
 public:
  NativeRuntimeThread() : thread(GuestThread::CreateForTest(CreateThreadState())) {
    CHECK(thread);state=thread->state();state->thread=thread;
    SetResidence(*state,kOutsideGeneratedCode);
  }
  ~NativeRuntimeThread(){GuestThread::Destroy(thread);}
  GuestThread* thread;
  ThreadState* state;
};
uint64_t NativeCounterNow() {
  auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
  return (__uint128_t{uint64_t(ns)}*19200000)/1000000000;
}
TEST(UnifiedNativeTest, RuntimeSyscallMaterializesDirtyScalarVectorAndSpillState) {
  NativeRuntimeThread thread;
  for(unsigned nr:{172u,64u,0xffffu}) {
    std::vector<uint32_t> words;
    for(unsigned r=1;r<25;++r)if(r!=8)words.push_back(0x91000400u|(r<<5)|r);
    for(unsigned r=0;r<24;++r)words.push_back(0x6e201c00u|(r<<16)|(r<<5)|r); // EOR vR,vR,vR.
    words.push_back(0xd4000001);
    MachineCode code;TranslationMetrics m;Compile(words,code,m);ASSERT_GT(m.unified_native_spills,0u);
    ScopedExecRegion exec(&code);auto& state=*thread.state;state.cpu={};
    for(unsigned r=0;r<31;++r)state.cpu.x[r]=0x12345678+r;
    state.cpu.x[8]=nr;state.cpu.x[0]=UINT64_MAX;
    // write(-1,0,0) must fail without reading the arbitrary guest address.
    state.cpu.x[1]=UINT64_MAX;state.cpu.x[2]=UINT64_MAX;
    state.cpu.flags=11;state.cpu.cached_fpcr=0x01c00000;state.cpu.emulated_fpsr=0x08000090;
    for(unsigned r=0;r<32;++r)state.cpu.v[r]=~__uint128_t{0};
    ThreadState expected{};expected.cpu=state.cpu;
    for(unsigned r=1;r<25;++r)if(r!=8)++expected.cpu.x[r];
    for(unsigned r=0;r<24;++r)expected.cpu.v[r]=0;
    expected.cpu.x[0]=nr==172?uint64_t(getpid()):uint64_t(nr==64?-EBADF:-ENOSYS);
    expected.cpu.insn_addr=ToGuestAddr(words.data()+words.size());
    errno=EDOM;ExecuteNative(exec.GetHostCodeAddr(),words,state);
    EXPECT_EQ(errno,EDOM);EXPECT_EQ(GetResidence(state),kOutsideGeneratedCode);
    Compare(state.cpu,expected.cpu);
  }
}
TEST(UnifiedNativeTest, RuntimeCounterPreservesAllOtherStateAndZeroRegister) {
  NativeRuntimeThread thread;
  for(uint32_t base:{0xd53be020u,0xd53be040u})for(unsigned rt=0;rt<32;++rt) {
    const std::vector<uint32_t> words{0x91000400,0x91000421,0x6e221c42,base|rt};
    MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
    auto& state=*thread.state;state.cpu={};
    for(unsigned r=0;r<31;++r)state.cpu.x[r]=0x1234567800ULL+r;
    for(unsigned r=0;r<32;++r)state.cpu.v[r]=~__uint128_t{0};
    state.cpu.flags=11;state.cpu.emulated_fpsr=0x8000012;
    ThreadState expected{};expected.cpu=state.cpu;++expected.cpu.x[0];++expected.cpu.x[1];expected.cpu.v[2]=0;
    const uint64_t lower=NativeCounterNow();ExecuteNative(exec.GetHostCodeAddr(),words,state);const uint64_t upper=NativeCounterNow();
    if(rt!=31){EXPECT_GE(state.cpu.x[rt],lower);EXPECT_LE(state.cpu.x[rt],upper);expected.cpu.x[rt]=state.cpu.x[rt];}
    expected.cpu.insn_addr=ToGuestAddr(words.data()+4);Compare(state.cpu,expected.cpu);
  }
}
TEST(UnifiedNativeTest, RuntimeBoundaryStopsBeforeUnsupportedTail) {
  const std::vector<uint32_t> words{0x91000400,0x91000421,0xd503201f,0xd53be042,0xffffffff};
  LiteTranslateParams p;p.enable_unified_native=true;p.enable_integer_ir=true;p.allow_dispatch=false;
  p.end_pc=ToGuestAddr(words.data()+words.size());TranslationMetrics m;p.metrics=&m;MachineCode code;
  InitHostEntries();auto [ok,end]=TryUnifiedNative(ToGuestAddr(words.data()),&code,p);
  ASSERT_TRUE(ok);EXPECT_EQ(end,ToGuestAddr(words.data()+4));EXPECT_EQ(m.unified_native_regions,1u);
}
TEST(UnifiedNativeTest, RuntimeInstructionInvalidationKeepsOperandBeforeMaterialization) {
  NativeRuntimeThread thread;
  alignas(64) std::array<uint32_t,32> target{};
  const auto pc=ToGuestAddr(target.data());auto* cache=TranslationCache::GetInstance();
  cache->InvalidateGuestRange(pc,pc+128);auto* entry=cache->AddAndLockForTranslation(pc,0);ASSERT_NE(entry,nullptr);
  cache->SetTranslatedAndUnlock(pc,entry,4,GuestCodeEntry::Kind::kLiteTranslated,{kEntryStop,0});
  const std::vector<uint32_t> words{0x91000400,0x91000421,0x91000442,0xd50b7520};
  MachineCode code;TranslationMetrics m;Compile(words,code,m);ScopedExecRegion exec(&code);
  auto& state=*thread.state;state.cpu={};state.cpu.x[0]=pc-1;state.cpu.x[1]=77;state.cpu.x[2]=88;
  ExecuteNative(exec.GetHostCodeAddr(),words,state);
  EXPECT_EQ(state.cpu.x[0],pc);EXPECT_EQ(state.cpu.x[1],78u);EXPECT_EQ(state.cpu.x[2],89u);
  EXPECT_NE(cache->GetHostCodePtr(pc)->load(),kEntryStop);EXPECT_EQ(state.cpu.insn_addr,ToGuestAddr(words.data()+4));
  cache->InvalidateGuestRange(pc,pc+128);
}
'''+mark);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();mark='}  // namespace\n}  // namespace berberis::opt'
s=s.replace(mark,r'''
TEST(UnifiedIRTest, RuntimeTerminatorsExposeStateAndRejectMalformedEffects) {
  const std::array<uint32_t,4> words{0x91000400,0x91000421,0x91000442,0xd53be047};
  auto built=BuildArm64Region(words,0x4000);ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  auto& block=built.region->blocks[1];EXPECT_EQ(block.runtime,RuntimeOperation::kReadCounter);
  EXPECT_EQ(block.runtime_pc,0x400cu);EXPECT_EQ(block.successors[0].target,kInvalid);
  auto saved=block.runtime_operand;block.runtime_operand=kInvalid;EXPECT_TRUE(Verify(*built.region));block.runtime_operand=saved;
  block.runtime_pc+=4;EXPECT_TRUE(Verify(*built.region));block.runtime_pc-=4;
  GuestState state;BoundedMemory memory;EXPECT_EQ(Execute(*built.region,state,memory).status,ExecuteStatus::kRuntimeBoundary);
  EXPECT_EQ(state.pc,0x400cu);EXPECT_EQ(state.slots[0].low,1u);
}
'''+mark);p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();mark='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates) {'
s=s.replace(mark,r'''
TEST_F(MappedAotTest, UnifiedNativeRuntimeBoundarySymbolRelocates) {
  const uint32_t words[]{0x91000400,0x91000421,0xd503201f,0xd53be05f};
  ASSERT_TRUE(aot::WriteAt(source_,words,sizeof(words),4096));params_.enable_unified_native=true;BuildUnified(words);
  for(unsigned i=0;i<2;++i) {
    auto image=MappedAotImage::Open(output_,source_,params_,&error_);ASSERT_NE(image,nullptr)<<error_;
    HostCodePiece code{};size_t coverage=0;ASSERT_TRUE(image->Lookup(4096,Pc(i),&code,&coverage));
    ThreadState state{};state.cpu.x[0]=10;state.cpu.x[1]=20;Run(code,Pc(i),state);
    EXPECT_EQ(state.cpu.x[0],11u);EXPECT_EQ(state.cpu.x[1],21u);EXPECT_EQ(state.cpu.insn_addr,Pc(i)+sizeof(words));
  }
}

'''+mark,1);p.write_text(s)
