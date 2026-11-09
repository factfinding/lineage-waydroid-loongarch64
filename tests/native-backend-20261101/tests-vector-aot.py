from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();anchor='TEST_F(MappedAotTest, UnifiedNativeIndirectDispatchTableRelocates) {'
new='''TEST_F(MappedAotTest, UnifiedNativeVectorLiteralAndPartialWriteRelocate) {
  // LDR Q31,literal; INS V31.D[1],X0; STR Q31,[X10]; B outside unit.
  const uint32_t words[]{0x9c0000bf, 0x4e181c1f, 0x3d80015f, 0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_, words, sizeof(words), 4096));
  const uint64_t literal[]{0x80abcdef12345678ULL, 0x123456789abcdef0ULL};
  ASSERT_TRUE(aot::WriteAt(source_, literal, sizeof(literal), 4116));
  params_.enable_unified_native = true;
  BuildUnified(words);
  for (unsigned i = 0; i < 2; ++i) {
    auto image = MappedAotImage::Open(output_, source_, params_, &error_);
    ASSERT_NE(image, nullptr) << error_;
    HostCodePiece code{};
    size_t coverage = 0;
    ASSERT_TRUE(image->Lookup(4096, Pc(i), &code, &coverage));
    uint64_t output[2]{};
    ThreadState state{};
    state.cpu.x[0] = 0x87654321 + i;
    state.cpu.x[10] = ToGuestAddr(output);
    Run(code, Pc(i), state);
    EXPECT_EQ(output[0], literal[0]);
    EXPECT_EQ(output[1], state.cpu.x[0]);
    EXPECT_EQ(uint64_t(state.cpu.v[31]), literal[0]);
    EXPECT_EQ(uint64_t(state.cpu.v[31] >> 64), state.cpu.x[0]);
    EXPECT_EQ(state.cpu.insn_addr, Pc(i) + 16);
  }
}
TEST_F(MappedAotTest, UnifiedNativeVectorSecondHalfFaultAfterRelocation) {
  const uint32_t words[]{0x4e181c00, 0x3cc10540, 0x91000400, 0xd503201f};
  ASSERT_TRUE(aot::WriteAt(source_, words, sizeof(words), 4096));
  params_.enable_unified_native = true;
  BuildUnified(words);
  auto image = MappedAotImage::Open(output_, source_, params_, &error_);
  ASSERT_NE(image, nullptr) << error_;
  HostCodePiece code{};
  size_t coverage = 0;
  ASSERT_TRUE(image->Lookup(4096, Pc(1), &code, &coverage));
  aot::Header header;
  aot::Unit unit;
  aot::Recovery recovery;
  ASSERT_TRUE(aot::ReadAt(output_, &header, sizeof(header), 0));
  ASSERT_TRUE(aot::ReadAt(output_, &unit, sizeof(unit), header.index_offset));
  ASSERT_EQ(unit.recovery, 2u);
  ASSERT_TRUE(aot::ReadAt(output_, &recovery, sizeof(recovery), unit.recovery_offset + sizeof(recovery)));
  aot_fault = code.code + recovery.fault;
  aot_recovery = GetDefaultCodePoolInstance()->FindRecoveryCode(aot_fault);
  ASSERT_EQ(aot_recovery, code.code + recovery.target);
  auto* memory = static_cast<uint8_t*>(mmap(nullptr, 8192, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0));
  ASSERT_NE(memory, MAP_FAILED);
  ASSERT_EQ(mprotect(memory + 4096, 4096, PROT_NONE), 0);
  ThreadState state{};
  state.cpu.x[0] = 0x87654321;
  state.cpu.v[0] = (__uint128_t{0x11111111} << 64) | 0xfedcba98;
  state.cpu.x[10] = ToGuestAddr(memory + 4088);
  struct sigaction action{}, previous{};
  action.sa_sigaction = AotRecover;
  action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask);
  aot_fault_seen = 0;
  ASSERT_EQ(sigaction(SIGSEGV, &action, &previous), 0);
  Run(code, Pc(1), state);
  ASSERT_EQ(sigaction(SIGSEGV, &previous, nullptr), 0);
  EXPECT_EQ(aot_fault_seen, 1);
  EXPECT_EQ(uint64_t(state.cpu.v[0]), 0xfedcba98u);
  EXPECT_EQ(uint64_t(state.cpu.v[0] >> 64), 0x87654321u);
  EXPECT_EQ(state.cpu.x[10], ToGuestAddr(memory + 4088));
  EXPECT_EQ(state.cpu.insn_addr, Pc(1) + 4);
  ASSERT_EQ(munmap(memory, 8192), 0);
}
'''
assert anchor in s;s=s.replace(anchor,new+anchor);p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();anchor='TEST(UnifiedIRTest, VerifierRejectsBadDominanceTypesEffectsAndSnapshots) {'
new='''TEST(UnifiedIRTest, TypedVectorLanesMemoryAndMalformedGraphs) {
  CheckInterpreter({0x4e181c00, 0x4e183c02, 0x4e080c43, 0x0e010404}, 256);
  const uint32_t words[]{0x4e181c00, 0x3cc10420, 0x3c800020};
  auto built = BuildArm64Region(words, 0x4000);
  ASSERT_TRUE(built.region);
  ASSERT_FALSE(Verify(*built.region));
  unsigned insert = 0, load = 0, store = 0;
  const auto& nodes = built.region->blocks[1].nodes;
  for (unsigned i = 0; i < nodes.size(); ++i) {
    if (nodes[i].op == Op::kVectorInsert) insert = i;
    if (nodes[i].op == Op::kVectorLoad) load = i;
    if (nodes[i].op == Op::kVectorStore) store = i;
  }
  for (unsigned mutation = 0; mutation < 7; ++mutation) {
    auto bad = *built.region;
    auto& n = bad.blocks[1].nodes;
    switch (mutation) {
      case 0: n[insert].immediate = 24; break;
      case 1: n[insert].shift = 2; break;
      case 2: n[insert].inputs[0] = bad.blocks[1].parameters[0]; break;
      case 3: n[load].access_bytes = 32; break;
      case 4: n[load].width = 64; break;
      case 5: n[store].inputs[1] = bad.blocks[1].parameters[0]; break;
      case 6: n[load].signed_load = true; break;
    }
    EXPECT_TRUE(Verify(bad)) << mutation;
  }
  // Only the upper Q half faults. Prior lane insertion survives, and post-index
  // writeback plus the new Q destination are both withheld.
  BoundedMemory memory;
  GuestState state;
  state.slots[0].low = 0x12345678;
  state.slots[1].low = memory.base + memory.bytes.size() - 8;
  state.slots[32] = {0xfedcba98, 0x11111111};
  const auto address = state.slots[1].low;
  auto result = Execute(*built.region, state, memory);
  EXPECT_EQ(result.status, ExecuteStatus::kMemoryFault);
  EXPECT_EQ(result.fault_address, memory.base + memory.bytes.size());
  EXPECT_EQ(state.slots[1].low, address);
  EXPECT_EQ(state.slots[32].low, 0xfedcba98u);
  EXPECT_EQ(state.slots[32].high, 0x12345678u);
  EXPECT_EQ(state.pc, 0x4004u);
}
'''
assert anchor in s;s=s.replace(anchor,new+anchor);p.write_text(s)
p=b/'optimizing_translator/README.txt';s=p.read_text().replace('SIMD literals/pairs and other effects remain pending.','SIMD literals/pairs are described in the later vector increment below.').replace('nested guest signal delivery, or return-cache optimization. IR semantic v9;','nested guest signal delivery, or return-cache optimization. IR semantic v10;');s+='''
Vector allocation and memory increment (validation tracked in dated artifacts)
V128 results have their own register bank (vr9..vr23) and 16-byte-aligned spill
bank, disjoint from scalar spills for all blocks. vr0/vr1 are scratch; Lite's
vr4..vr8 and host-preserved vr24..vr31 remain reserved. Parallel copies and
fault/exit materialization now include V0..V31 and preserve both halves.
Scalar FP/SIMD B/H/S/D/Q loads clear unused upper bits; stores read the selected
low bytes. Ordinary offsets, pre/post writeback, indexed, pair and literal
forms have typed effects. V31 is never treated as ZR; equal scalar-base/vector
numbers are not writeback overlap. Q uses two ordered scalar accesses, each
with recovery metadata; a second-half fault defers the register/base update
and does not undo a completed first-half store. Coalescing Q to one LSX load
is a separate optimization requiring equivalent recovery/memory guarantees.
DUP/INS/UMOV/SMOV use semantic splat/insert/extract nodes. Partial insertion
consumes the old V128 destination. Narrow splat results clear the upper half.
The emitter rejects vector regions before publication when target LSX is absent.
This does not complete vector arithmetic, structure/lane memory, FP semantics,
helper calls, guest signal delivery or the full backend. Default remains OFF.
''';p.write_text(s)
