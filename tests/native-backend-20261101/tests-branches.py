from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text().replace('#include "berberis/runtime_primitives/runtime_library.h"','#include "berberis/runtime_primitives/runtime_library.h"\n#include "berberis/runtime_primitives/translation_cache.h"')
a=s.index('TEST(UnifiedNativeTest, RandomIntegerProgramsMatchIndependentInterpreter)')
s=s[:a]+'''TEST(UnifiedNativeTest, CallsAndIndirectBranchesReadTargetsBeforeLinkUpdate) {
  for (uint32_t opcode : {0xd61f0000u, 0xd63f0000u, 0xd65f0000u})
    for (unsigned rn : {0u, 1u, 2u, 30u, 31u}) {
      uint32_t branch = opcode | (rn << 5);
      Differential({0x91000442, 0xb10004c6, 0x9100054a, branch}, 128);
    }
  Differential({0x91000442, 0xb10004c6, 0x9100054a, 0x94000004}, 128);
  // An internal BL records a relocatable return PC and carries dirty state.
  Differential({0x94000002, 0x91000442, 0x910004c6, 0x9100054a}, 128);
}
TEST(UnifiedNativeTest, IndirectDispatchUsesLiveCacheAndHonorsPendingSignals) {
  static std::vector<uint32_t> target{0x91000400, 0x91000400, 0x91000400, 0x91000400};
  std::vector<uint32_t> caller{0x91000400, 0x91000400, 0x91000400, 0xd63f00a0}; // blr x5
  auto* cache = TranslationCache::GetInstance(); const auto pc = ToGuestAddr(target.data());
  cache->InvalidateGuestRange(pc, pc + target.size() * 4);
  LiteTranslateParams p; p.enable_unified_native = true; p.enable_integer_ir = true; p.allow_dispatch = true;
  p.end_pc = ToGuestAddr(caller.data() + caller.size());
  MachineCode code; ASSERT_TRUE(std::get<0>(TryUnifiedNative(ToGuestAddr(caller.data()), &code, p)));
  ScopedExecRegion exec(&code);
  for (unsigned increment : {1u, 2u}) {
    for (auto& word : target) word = 0x91000000u | (increment << 10);
    MachineCode child; TranslationMetrics m; Compile(target, child, m); ScopedExecRegion child_exec(&child);
    auto* entry = cache->AddAndLockForTranslation(pc, 0); ASSERT_NE(entry, nullptr);
    cache->SetTranslatedAndUnlock(pc, entry, target.size() * 4, GuestCodeEntry::Kind::kLiteOptimized,
        {child_exec.GetHostCodeAddr(), static_cast<uint32_t>(child.install_size())});
    for (bool pending : {false, true})
      for (uint64_t tag : {uint64_t{0}, 0xab00000000000000ULL}) {
        ThreadState state{}; state.cpu.x[5] = pc | tag; state.cpu.flags = 13;
        if (pending) state.pending_signals_status.store(kPendingSignalsPresent);
        ExecuteNative(exec.GetHostCodeAddr(), caller, state);
        EXPECT_EQ(state.cpu.x[0], pending ? 3u : 3u + 4 * increment);
        EXPECT_EQ(state.cpu.x[30], ToGuestAddr(caller.data() + caller.size()));
        EXPECT_EQ(state.cpu.insn_addr, (pc | tag) + (pending ? 0 : 16));
        EXPECT_EQ(state.cpu.flags, 13u);
      }
    EXPECT_TRUE(cache->InvalidateGuestRange(pc, pc + target.size() * 4));
    // Invalidation must take effect without recompiling the caller or retaining
    // a stale native pointer; the untranslated entry leaves execution at target.
    ThreadState invalidated{}; invalidated.cpu.x[5] = pc;
    ExecuteNative(exec.GetHostCodeAddr(), caller, invalidated);
    EXPECT_EQ(invalidated.cpu.x[0], 3u); EXPECT_EQ(invalidated.cpu.insn_addr, pc);
  }
}
''' +s[a:];p.write_text(s)
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();a=s.index('TEST_F(MappedAotTest, UnifiedNativeFlagsRelocateAndRecover)')
s=s[:a]+'''TEST_F(MappedAotTest, UnifiedNativePcRelativeMemoryAndCallRelocate) {
  // ADR x5,.; ADRP x6,.; LDR x7, literal at pc+20; BL outside this unit.
  const uint32_t words[]{0x10000005, 0x90000006, 0x58000067, 0x94000008};
  ASSERT_TRUE(aot::WriteAt(source_, words, sizeof(words), 4096));
  const uint64_t literal = 0x80abcdef12345678ULL;
  ASSERT_TRUE(aot::WriteAt(source_, &literal, sizeof(literal), 4116));
  params_.enable_unified_native = true; Build();
  auto image = MappedAotImage::Open(output_, source_, params_, &error_); ASSERT_NE(image, nullptr) << error_;
  for (unsigned i = 0; i < 2; ++i) {
    HostCodePiece code{}; size_t coverage = 0; ASSERT_TRUE(image->Lookup(4096, Pc(i), &code, &coverage));
    ThreadState state{}; Run(code, Pc(i), state);
    EXPECT_EQ(state.cpu.x[5], Pc(i)); EXPECT_EQ(state.cpu.x[6], Pc(i) & ~GuestAddr{4095});
    EXPECT_EQ(state.cpu.x[7], literal); EXPECT_EQ(state.cpu.x[30], Pc(i) + 16);
    EXPECT_EQ(state.cpu.insn_addr, Pc(i) + 44);
  }
}
TEST_F(MappedAotTest, UnifiedNativePairSecondFaultAfterRelocation) {
  const uint32_t words[]{0x91000400, 0xa8c10540, 0x91000400, 0xd503201f}; // ldp x0,x1,[x10],#16
  ASSERT_TRUE(aot::WriteAt(source_, words, sizeof(words), 4096));
  params_.enable_unified_native = true; Build();
  auto image = MappedAotImage::Open(output_, source_, params_, &error_); ASSERT_NE(image, nullptr) << error_;
  HostCodePiece code{}; size_t coverage = 0; ASSERT_TRUE(image->Lookup(4096, Pc(1), &code, &coverage));
  aot::Header header; aot::Unit unit; aot::Recovery recovery;
  ASSERT_TRUE(aot::ReadAt(output_, &header, sizeof(header), 0));
  ASSERT_TRUE(aot::ReadAt(output_, &unit, sizeof(unit), header.index_offset)); ASSERT_EQ(unit.recovery, 2u);
  ASSERT_TRUE(aot::ReadAt(output_, &recovery, sizeof(recovery), unit.recovery_offset + sizeof(recovery)));
  aot_fault = code.code + recovery.fault;
  aot_recovery = GetDefaultCodePoolInstance()->FindRecoveryCode(aot_fault);
  ASSERT_EQ(aot_recovery, code.code + recovery.target);
  auto* memory = static_cast<uint8_t*>(mmap(nullptr, 8192, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0));
  ASSERT_NE(memory, MAP_FAILED); ASSERT_EQ(mprotect(memory + 4096, 4096, PROT_NONE), 0);
  ThreadState state{}; state.cpu.x[0] = 100; state.cpu.x[1] = 200; state.cpu.x[10] = ToGuestAddr(memory + 4088);
  struct sigaction action{}, previous{}; action.sa_sigaction = AotRecover; action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask); aot_fault_seen = 0; ASSERT_EQ(sigaction(SIGSEGV, &action, &previous), 0);
  Run(code, Pc(1), state); ASSERT_EQ(sigaction(SIGSEGV, &previous, nullptr), 0);
  EXPECT_EQ(aot_fault_seen, 1); EXPECT_EQ(state.cpu.x[0], 101u); EXPECT_EQ(state.cpu.x[1], 200u);
  EXPECT_EQ(state.cpu.x[10], ToGuestAddr(memory + 4088)); EXPECT_EQ(state.cpu.insn_addr, Pc(1) + 4);
  ASSERT_EQ(munmap(memory, 8192), 0);
}
''' +s[a:];p.write_text(s)
