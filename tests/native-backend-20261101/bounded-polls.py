from pathlib import Path
b=Path(__file__).parent/'source';p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text().replace('  void EdgeExit(const Block&, const Edge& edge) {','  void EdgeExit(const Block& block, const Edge& edge) {')
a=s.index('    // Poll before overwriting source locations.');z=s.index('    Transfer(values, edge.target);',a)
s=s[:a]+'''    // Every cycle contains a non-forward edge. Strictly forward edges visit
    // at most source.size() guest instructions before a poll or external exit;
    // TryUnifiedNative bounds that source to 64 words and admits no helpers.
    // Synchronous memory faults still use their exact pre-access snapshots.
    if (edge.exit_pc <= block.pc) {
      auto* resume = as_.MakeLabel();
      as_.LdBU(A::t0, A::s8, offsetof(ThreadState, pending_signals_status));
      as_.AddiD(A::t1, A::zero, kPendingSignalsPresent);
      as_.Bne(A::t0, A::t1, *resume);
      Materialize(values);
      Exit(edge.exit_pc, false);
      as_.Bind(resume);
    }
'''+s[z:];p.write_text(s)
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, UnsupportedPrefixRejectsWithoutEmissionAndDefaultStaysOff)')
s=s[:a]+'''TEST(UnifiedNativeTest, PendingSignalIsBoundedAcrossMaximumForwardChain) {
  for (bool backedge : {false, true}) {
    std::vector<uint32_t> words;
    for (unsigned i = 0; i < 32; ++i) {
      words.push_back(0x91000400);  // add x0,x0,#1
      words.push_back(0x14000001);  // b next
    }
    if (backedge) words.back() = 0x17ffffc1;  // b root, -63 words
    MachineCode code;
    TranslationMetrics m;
    Compile(words, code, m);
    ScopedExecRegion exec(&code);
    ThreadState state{};
    state.cpu.flags = 13;
    state.pending_signals_status.store(kPendingSignalsPresent);
    ExecuteNative(exec.GetHostCodeAddr(), words, state);
    EXPECT_EQ(state.cpu.x[0], 32u);
    EXPECT_EQ(state.cpu.flags, 13u);
    EXPECT_EQ(state.cpu.insn_addr, ToGuestAddr(words.data() + (backedge ? 0 : 64)));
  }
}
TEST(UnifiedNativeTest, AsyncSignalAcrossForwardChainExitsAtLoopBoundary) {
  std::vector<uint32_t> words;
  for (unsigned i = 0; i < 32; ++i) {
    words.push_back(0x91000400);
    words.push_back(0x14000001);
  }
  words.back() = 0x17ffffc1;
  MachineCode code;
  TranslationMetrics m;
  Compile(words, code, m);
  ScopedExecRegion exec(&code);
  ThreadState state{};
  active = &state;
  struct sigaction action{}, previous{};
  action.sa_handler = Interrupt;
  sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGUSR1, &action, &previous), 0);
  pthread_t target = pthread_self();
  std::thread sender([target] {
    std::this_thread::sleep_for(std::chrono::milliseconds(2));
    pthread_kill(target, SIGUSR1);
  });
  ExecuteNative(exec.GetHostCodeAddr(), words, state);
  sender.join();
  ASSERT_EQ(sigaction(SIGUSR1, &previous, nullptr), 0);
  active = nullptr;
  EXPECT_GT(state.cpu.x[0], 0u);
  EXPECT_EQ(state.cpu.x[0] % 32, 0u);
  EXPECT_EQ(state.cpu.insn_addr, ToGuestAddr(words.data()));
}
'''+s[a:];p.write_text(s)
p=b/'optimizing_translator/README.txt';s=p.read_text();s+='''
Pending-signal polling in the native subset
Internal non-forward edges poll before transferring arguments. Every cycle
contains such an edge; a forward-only path spans at most 64 guest words, then
reaches a poll or an external exit. This bounds asynchronous deferral without
polling each forward edge. Faulting memory operations retain exact snapshots.
This is not a claim of complete guest signal delivery/sigreturn validation.
''';p.write_text(s)
