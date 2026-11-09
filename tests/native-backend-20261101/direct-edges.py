from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/native_allocation.cc';s=p.read_text();s=s.replace('        if (values[slot] != b.parameters[slot]) use(values[slot], point);','''        // Incoming register/spill parameters can now be dirty across an
        // internal edge. A snapshot/exit must keep even unchanged ones alive.
        // Do not count these architectural obligations as profitable cache uses.
        last[values[slot]] = std::max(last[values[slot]], point);''');p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text()
a=s.index('    for (unsigned b = 1; b < region_.blocks.size(); ++b) {');z=s.index('      for (const auto& n : block.nodes) Emit(n, block);',a)
s=s[:a]+'''    // Only an external entry imports homes. Internal edges pass the block
    // arguments directly into their assigned locations, including root loops.
    Transfer(Locations(region_.blocks[0].successors[0].arguments), 1);
    for (unsigned b = 1; b < region_.blocks.size(); ++b) {
      const auto& block = region_.blocks[b];
      as_.Bind(labels_[b]);
'''+s[z:]
a=s.index('  void Materialize(');z=s.index('  void Flags(',a)
s=s[:a]+'''  static bool SameLocation(const ValueLocation& a, const ValueLocation& b) {
    return a.kind == b.kind && a.index == b.index;
  }
  void Write(const ValueLocation& dst, R src) {
    if (dst.kind == LocationKind::kHome) StoreHome(dst.index, src);
    else if (dst.kind == LocationKind::kSpill) as_.StD(src, A::sp, dst.index);
    else if (dst.kind == LocationKind::kGpr) {
      if (Physical(dst.index) != src) as_.Move(Physical(dst.index), src);
    } else UNREACHABLE();
  }
  void ParallelCopy(std::array<ValueLocation, kStateSlots> sources,
                    const std::array<ValueLocation, kStateSlots>& destinations) {
    std::array<bool, kStateSlots> pending{};
    unsigned left = 0;
    for (unsigned s : kNativeSlots)
      if (!SameLocation(sources[s], destinations[s])) {
        pending[s] = true;
        ++left;
      }
    while (left) {
      bool progress = false;
      for (unsigned s : kNativeSlots)
        if (pending[s]) {
          bool needed = false;
          for (unsigned t : kNativeSlots)
            if (pending[t] && t != s && SameLocation(sources[t], destinations[s])) needed = true;
          if (needed) continue;
          if (destinations[s].kind == LocationKind::kGpr)
            Read(sources[s], Physical(destinations[s].index));
          else if (sources[s].kind == LocationKind::kGpr)
            Write(destinations[s], Physical(sources[s].index));
          else {
            Read(sources[s], A::t0);
            Write(destinations[s], A::t0);
          }
          pending[s] = false;
          --left;
          progress = true;
        }
      if (progress) continue;
      unsigned s = 0;
      while (!pending[s]) ++s;
      Read(destinations[s], A::t0);
      as_.StD(A::t0, A::sp, plan_.spill_bytes);
      for (unsigned t : kNativeSlots)
        if (pending[t] && SameLocation(sources[t], destinations[s]))
          sources[t] = {LocationKind::kSpill, Type::kI64, plan_.spill_bytes, {}};
    }
  }
  void Materialize(const std::array<ValueLocation, kStateSlots>& slots) {
    std::array<ValueLocation, kStateSlots> homes;
    for (unsigned s : kNativeSlots) homes[s] = {LocationKind::kHome, SlotType(s), s, {}};
    ParallelCopy(slots, homes);
  }
  std::array<ValueLocation, kStateSlots> Locations(const StateValues& values) {
    std::array<ValueLocation, kStateSlots> result;
    for (unsigned s = 0; s < kStateSlots; ++s) result[s] = *plan_.locations[values[s]];
    return result;
  }
  void Transfer(const std::array<ValueLocation, kStateSlots>& sources, BlockId target) {
    ParallelCopy(sources, Locations(region_.blocks[target].parameters));
  }
  void EdgeExit(const Block& block, const Edge& edge) {
    const auto values = Locations(edge.arguments);
    if (edge.target == kInvalid) {
      Materialize(values);
      Exit(edge.exit_pc, true);
      return;
    }
    // Poll before overwriting source locations. Only the pending-signal side
    // publishes homes; the hot path transfers arguments without round trips.
    auto* resume = as_.MakeLabel();
    as_.LdBU(A::t0, A::s8, offsetof(ThreadState, pending_signals_status));
    as_.AddiD(A::t1, A::zero, kPendingSignalsPresent);
    as_.Bne(A::t0, A::t1, *resume);
    Materialize(values);
    Exit(edge.exit_pc, false);
    as_.Bind(resume);
    Transfer(values, edge.target);
    as_.B(*labels_[edge.target]);
  }
'''+s[z:]
s=s.replace('  void EdgeExit(const Block& block, const Edge& edge) {','  void EdgeExit(const Block&, const Edge& edge) {')
a=s.index('      auto allocation = plan_.locations;');z=s.index('      auto record = LowerRecovery(',a)
s=s[:a]+'''      // Parameters may be dirty after direct internal edge transfer. Their
      // allocated locations, kept live through the snapshot, are authoritative.
      const auto& allocation = plan_.locations;
      const auto& snap = region_.snapshots[n.snapshot];
'''+s[z:]
# Emit no longer needs the block after removing stale-home recovery override.
s=s.replace('  void Emit(const Node& n, const Block& b) {','  void Emit(const Node& n, const Block&) {')
p.write_text(s)
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();pos=s.index('TEST(UnifiedNativeTest, UnsupportedTailDoesNotSplitExistingRegion)')
s=s[:pos]+'''TEST(UnifiedNativeTest, FaultAfterLoopRestoresUnchangedDirtyBlockParameters) {
  void* bad = mmap(nullptr, 4096, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  ASSERT_NE(bad, MAP_FAILED);
  // A loop dirties x0 and NZCV. The faulting block caches both incoming values
  // for uses after the load; its unchanged parameters must not use stale homes.
  std::vector<uint32_t> words{0xd2800049, 0xb1000400, 0xd1000529, Cbnz(9, -2),
                              0xf940039f, 0x8b000003, 0x9a818005, 0x8b000004};
  MachineCode code;
  TranslationMetrics metrics;
  Compile(words, code, metrics);
  auto installed = GetDefaultCodePoolInstance()->Add(&code);
  ASSERT_NE(installed, kNullHostCodeAddr);
  struct sigaction action{}, previous{};
  action.sa_sigaction = Fault;
  action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGSEGV, &action, &previous), 0);
  for (uint64_t value : {uint64_t{0}, UINT64_MAX, uint64_t{0x7ffffffffffffffeULL}}) {
    ThreadState state{}, expected{};
    state.cpu.x[0] = value;
    state.cpu.x[28] = ToGuestAddr(bad);
    state.cpu.flags = 15;
    expected.cpu = state.cpu;
    expected.cpu.insn_addr = ToGuestAddr(words.data());
    for (unsigned i = 0; expected.cpu.insn_addr != ToGuestAddr(words.data() + 4); ++i) {
      ASSERT_LT(i, 16u);
      InterpretInsn(&expected);
    }
    active = &state;
    fault_seen = 0;
    ExecuteNative(installed, words, state);
    EXPECT_EQ(fault_seen, 1);
    Compare(state.cpu, expected.cpu);
  }
  ASSERT_EQ(sigaction(SIGSEGV, &previous, nullptr), 0);
  active = nullptr;
  ASSERT_EQ(munmap(bad, 4096), 0);
}
'''+s[pos:];p.write_text(s)
