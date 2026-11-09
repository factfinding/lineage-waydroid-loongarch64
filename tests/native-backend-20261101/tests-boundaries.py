from pathlib import Path
p=Path(__file__).parent/'source/runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IndirectDispatchUsesLiveCacheAndHonorsPendingSignals)')
s=s[:a]+'''TEST(UnifiedNativeTest, IndirectTargetSurvivesSpillsAndLinkMaterialization) {
  std::vector<uint32_t> words;
  for (unsigned r = 0; r < 31; ++r) words.push_back(0x91000000u | ((r + 1) << 10) | (r << 5) | r);
  words.push_back(0xd63f03c0); // blr x30, target must be captured before overwriting LR
  MachineCode code; TranslationMetrics m; Compile(words, code, m);
  ASSERT_GT(m.unified_native_spills, 0u); Differential(words, 128);
}
''' +s[a:]
a=s.index('TEST(UnifiedNativeTest, UnsupportedPrefixRejectsWithoutEmissionAndDefaultStaysOff)')
s=s[:a]+'''TEST(UnifiedNativeTest, FaultAfterIndirectNativeChainUsesCalleeActivationAndPc) {
  std::vector<uint32_t> caller{0x91000400, 0x91000400, 0x91000400, 0xd63f00a0};
  std::vector<uint32_t> callee{0x91000400, 0xf9400146, 0x91000400, 0xd503201f};
  auto* bad = mmap(nullptr, 4096, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); ASSERT_NE(bad, MAP_FAILED);
  MachineCode child; TranslationMetrics m; Compile(callee, child, m);
  auto child_code = GetDefaultCodePoolInstance()->Add(&child); ASSERT_NE(child_code, kNullHostCodeAddr);
  auto pc = ToGuestAddr(callee.data()); auto* cache = TranslationCache::GetInstance();
  cache->InvalidateGuestRange(pc, pc + callee.size() * 4);
  auto* entry = cache->AddAndLockForTranslation(pc, 0); ASSERT_NE(entry, nullptr);
  cache->SetTranslatedAndUnlock(pc, entry, callee.size() * 4, GuestCodeEntry::Kind::kLiteOptimized,
                               {child_code, static_cast<uint32_t>(child.install_size())});
  LiteTranslateParams p; p.enable_unified_native = true; p.enable_integer_ir = true; p.allow_dispatch = true;
  p.end_pc = ToGuestAddr(caller.data() + caller.size()); MachineCode code;
  ASSERT_TRUE(std::get<0>(TryUnifiedNative(ToGuestAddr(caller.data()), &code, p))); ScopedExecRegion exec(&code);
  ThreadState state{}; state.cpu.x[0] = 100; state.cpu.x[5] = pc; state.cpu.x[6] = 77;
  state.cpu.x[10] = ToGuestAddr(bad); state.cpu.flags = 11; active = &state; fault_seen = 0;
  struct sigaction action{}, previous{}; action.sa_sigaction = Fault; action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask); ASSERT_EQ(sigaction(SIGSEGV, &action, &previous), 0);
  ExecuteNative(exec.GetHostCodeAddr(), caller, state);
  ASSERT_EQ(sigaction(SIGSEGV, &previous, nullptr), 0); active = nullptr;
  EXPECT_EQ(fault_seen, 1); EXPECT_EQ(state.cpu.x[0], 104u); EXPECT_EQ(state.cpu.x[6], 77u);
  EXPECT_EQ(state.cpu.x[30], ToGuestAddr(caller.data() + caller.size()));
  EXPECT_EQ(state.cpu.insn_addr, pc + 4); EXPECT_EQ(state.cpu.flags, 11u);
  EXPECT_TRUE(cache->InvalidateGuestRange(pc, pc + callee.size() * 4)); ASSERT_EQ(munmap(bad, 4096), 0);
}
''' +s[a:];p.write_text(s)
p=Path(__file__).parent/'source/optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('// bitfields/EXTR, MADD/MSUB, ordinary signed/unsigned integer memory including\n// register offsets, B/CBZ/CBNZ/B.cond/TBZ/TBNZ.', '''// bitfields/EXTR, multiply/long/high multiply, signed/unsigned division,
// reverse/count-leading operations, ADR/ADRP, scalar/pair/literal memory,
// scalar/pair pre/post writeback, and direct/indirect branches/calls/returns.''');p.write_text(s)
p=Path(__file__).parent/'source/optimizing_translator/README.txt';s=p.read_text();s+='''
Integer/control completion increment (native22, pending validation at edit time)
The shared IR now models UDIV/SDIV (zero divisor returns zero, signed minimum
/-1 wraps), long/high multiply, RBIT/REV/REV16/REV32/CLZ/CLS, ADR/ADRP,
ordinary pre/post-index writeback, LDP/STP/LDPSW/LDNP/STNP and scalar literals.
NOP and literal PRFM have no architectural effect. Constrained-unpredictable
base/destination writeback overlaps and duplicate pair-load destinations are
explicitly rejected, rather than assigned arbitrary semantics. LDPSW has no
non-temporal encoding. SIMD literals/pairs and other effects remain pending.

PC-address nodes derive the guest instruction PC from the current region root;
ADRP masks its page at execution, so relocation need not preserve page offset.
Pair memory uses two ordered scalar effects. Neither load result nor base
writeback is published before both succeed; an already completed first store
is not undone if the second access faults. Both recovery recipes preserve the
pre-instruction registers, while the effect chain preserves the earlier store.

BL/BLR set SSA X30 to PC+4. BR/BLR/RET have an explicit dynamic exit target,
kept live through allocation. It is captured before state publication, including
BLR X30 and spilled targets. The activation is removed before live two-level
TranslationCache dispatch. Pending signals bypass dispatch. Table references
are symbolic for AOT and invalidation replaces live slots normally. This does
not implement guest syscalls, helper-in-region calls, PAC authentication,
nested guest signal delivery, or return-cache optimization. IR semantic v8;
the IR is not persisted and existing build-id/parameter artifact keys remain.
''';p.write_text(s)
