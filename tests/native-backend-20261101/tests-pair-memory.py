from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text().replace('#include <array>','#include <algorithm>\n#include <array>\n#include <cstring>')
a=s.index('TEST(UnifiedNativeTest, IndexedWritebackMatchesIndependentInterpreter)')
s=s[:a]+'''class WindowMemory : public opt::Memory {
 public:
  WindowMemory(void* data, size_t size) : begin_(ToGuestAddr(data)), size_(size) {}
  bool Load(uint64_t address, unsigned bytes, uint64_t& value) override {
    address &= 0x00ffffffffffffffULL;
    if (address < begin_ || address - begin_ > size_ || bytes > size_ - (address - begin_)) return false;
    value = 0; std::memcpy(&value, ToHostAddr<void>(address), bytes); return true;
  }
  bool Store(uint64_t address, unsigned bytes, uint64_t value) override {
    address &= 0x00ffffffffffffffULL;
    if (address < begin_ || address - begin_ > size_ || bytes > size_ - (address - begin_)) return false;
    std::memcpy(ToHostAddr<void>(address), &value, bytes); return true;
  }
 private:
  uint64_t begin_, size_;
};
void MemoryReference(const std::vector<uint32_t>& words, const CPUState& initial,
                     const CPUState& expected, void* data, size_t size) {
  auto ir = opt::BuildArm64Region(words, ToGuestAddr(words.data())); ASSERT_TRUE(ir.region);
  opt::GuestState state;
  for (unsigned i = 0; i < 31; ++i) state.slots[i].low = initial.x[i];
  state.slots[31].low = initial.sp; state.slots[opt::kNzcvSlot].low = initial.flags;
  WindowMemory memory(data, size);
  ASSERT_EQ(opt::Execute(*ir.region, state, memory).status, opt::ExecuteStatus::kExit);
  for (unsigned i = 0; i < 31; ++i) EXPECT_EQ(state.slots[i].low, expected.x[i]) << i;
  EXPECT_EQ(state.slots[31].low, expected.sp);
  EXPECT_EQ(state.slots[opt::kNzcvSlot].low, expected.flags);
  EXPECT_EQ(state.pc, expected.insn_addr);
}
TEST(UnifiedNativeTest, PairMemoryAndLiteralLoadsMatchIndependentInterpreter) {
  alignas(16) std::array<uint8_t, 512> data;
  for (unsigned i = 0; i < data.size(); ++i) data[i] = (i * 73 + 0x81) & 255;
  for (unsigned opc : {0u, 1u, 2u})
    for (bool load : {false, true})
      for (unsigned mode = 0; mode < 4; ++mode) {
        if (opc == 1 && (!load || !mode)) continue;
        for (int offset : {-4, 0, 3})
          for (unsigned rn : {2u, 31u})
            for (unsigned rt : {0u, 31u}) {
              uint32_t op = 0x28000000u | (opc << 30) | (mode << 23) | (unsigned(load) << 22) |
                            ((uint32_t(offset) & 127) << 15) | (1u << 10) | (rn << 5) | rt;
              std::vector<uint32_t> words{0x91000463, op, 0x91000463, 0x91000463};
              MachineCode code; TranslationMetrics m; Compile(words, code, m); ScopedExecRegion exec(&code);
              auto before = data; ThreadState actual{}, expected{};
              actual.cpu.x[0] = 0x80fedcba98765432ULL; actual.cpu.x[1] = 0x71abcdef98765432ULL;
              actual.cpu.x[2] = actual.cpu.sp = ToGuestAddr(data.data() + 128);
              actual.cpu.flags = 13; actual.cpu.x[3] = 9; expected.cpu = actual.cpu;
              expected.cpu.insn_addr = ToGuestAddr(words.data());
              for (unsigned i = 0; i < words.size(); ++i) InterpretInsn(&expected);
              auto expected_data = data; data = before;
              MemoryReference(words, actual.cpu, expected.cpu, data.data(), data.size());
              EXPECT_EQ(data, expected_data); data = before;
              ExecuteNative(exec.GetHostCodeAddr(), words, actual);
              Compare(actual.cpu, expected.cpu); EXPECT_EQ(data, expected_data); data = before;
            }
      }
  for (unsigned opc = 0; opc < 4; ++opc)
    for (unsigned rt : {0u, 31u}) {
      uint32_t op = 0x18000000u | (opc << 30) | (0x7fffeu << 5) | rt;
      std::vector<uint32_t> words{0x91000463, 0xd503201f, op, 0xd503201f};
      MachineCode code; TranslationMetrics m; Compile(words, code, m); ScopedExecRegion exec(&code);
      ThreadState actual{}, expected{}; actual.cpu.x[0] = 123; expected.cpu = actual.cpu;
      expected.cpu.insn_addr = ToGuestAddr(words.data());
      for (unsigned i = 0; i < words.size(); ++i) InterpretInsn(&expected);
      MemoryReference(words, actual.cpu, expected.cpu, words.data(), words.size() * 4);
      ExecuteNative(exec.GetHostCodeAddr(), words, actual); Compare(actual.cpu, expected.cpu);
    }
  for (uint32_t invalid : {0x68400440u, 0x69400040u, 0xa9c00840u, 0xe9400440u})
    EXPECT_FALSE(opt::SupportsArm64(invalid, 0x4000));
}
TEST(UnifiedNativeTest, PairSecondAccessFaultRetainsRegisterStateAndEarlierStore) {
  auto* area = static_cast<uint8_t*>(mmap(nullptr, 8192, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0));
  ASSERT_NE(area, MAP_FAILED); ASSERT_EQ(mprotect(area + 4096, 4096, PROT_NONE), 0);
  struct sigaction action{}, previous{}; action.sa_sigaction = Fault; action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask); ASSERT_EQ(sigaction(SIGSEGV, &action, &previous), 0);
  for (unsigned opc : {0u, 1u, 2u})
    for (bool load : {false, true}) {
      if (opc == 1 && !load) continue;
      for (unsigned mode : {1u, 2u, 3u})
        for (bool first_fault : {false, true})
          for (unsigned rn : {2u, 31u}) {
            unsigned bytes = opc == 2 ? 8 : 4;
            uint64_t address = ToGuestAddr(area + 4096 - (first_fault ? 0 : bytes));
            uint64_t base = address - (mode == 1 ? 0 : bytes);
            uint32_t op = 0x28000000u | (opc << 30) | (mode << 23) | (unsigned(load) << 22) |
                          (1u << 15) | (1u << 10) | (rn << 5);
            std::vector<uint32_t> words{0x91000400, op, 0x91000400, 0x91000400};
            MachineCode code; TranslationMetrics m; Compile(words, code, m);
            auto installed = GetDefaultCodePoolInstance()->Add(&code); ASSERT_NE(installed, kNullHostCodeAddr);
            uint64_t sentinel = 0x80abcdef12345678ULL; std::memcpy(area + 4096 - bytes, &sentinel, bytes);
            ThreadState state{}; state.cpu.x[0] = 100; state.cpu.x[1] = 200; state.cpu.flags = 13;
            state.cpu.x[2] = state.cpu.sp = base; active = &state; fault_seen = 0;
            ExecuteNative(installed, words, state);
            EXPECT_EQ(fault_seen, 1); EXPECT_EQ(state.cpu.x[0], 101u); EXPECT_EQ(state.cpu.x[1], 200u);
            EXPECT_EQ(state.cpu.x[2], base); EXPECT_EQ(state.cpu.sp, base); EXPECT_EQ(state.cpu.flags, 13u);
            EXPECT_EQ(state.cpu.insn_addr, ToGuestAddr(words.data() + 1));
            uint64_t observed = 0; std::memcpy(&observed, area + 4096 - bytes, bytes);
            uint64_t mask = bytes == 8 ? UINT64_MAX : UINT32_MAX;
            EXPECT_EQ(observed, !load && !first_fault ? 101u : sentinel & mask);
          }
    }
  active = nullptr; ASSERT_EQ(sigaction(SIGSEGV, &previous, nullptr), 0); ASSERT_EQ(munmap(area, 8192), 0);
}
TEST(UnifiedNativeTest, LiteralFaultUsesRelocatedGuestPcAndPreservesDiscardedLoad) {
  auto* area = static_cast<uint8_t*>(mmap(nullptr, 8192, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0));
  ASSERT_NE(area, MAP_FAILED); ASSERT_EQ(mprotect(area + 4096, 4096, PROT_NONE), 0);
  struct sigaction action{}, previous{}; action.sa_sigaction = Fault; action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask); ASSERT_EQ(sigaction(SIGSEGV, &action, &previous), 0);
  for (unsigned rt : {0u, 31u}) {
    std::vector<uint32_t> words{0x91000400, 0x58000000u | (1024u << 5) | rt, 0x91000400, 0xd503201f};
    MachineCode code; TranslationMetrics m; Compile(words, code, m);
    auto installed = GetDefaultCodePoolInstance()->Add(&code); ASSERT_NE(installed, kNullHostCodeAddr);
    std::memcpy(area, words.data(), words.size() * 4);
    ThreadState state{}; state.cpu.x[0] = 100; state.cpu.insn_addr = ToGuestAddr(area);
    active = &state; fault_seen = 0; SetResidence(state, kOutsideGeneratedCode);
    berberis_RunGeneratedCode(&state, AsHostCode(installed));
    EXPECT_EQ(fault_seen, 1); EXPECT_EQ(state.cpu.x[0], 101u);
    EXPECT_EQ(state.cpu.insn_addr, ToGuestAddr(area + 4));
  }
  active = nullptr; ASSERT_EQ(sigaction(SIGSEGV, &previous, nullptr), 0); ASSERT_EQ(munmap(area, 8192), 0);
}
''' +s[a:]
# Add reference execution to the existing writeback matrix after interpreting.
a=s.index('TEST(UnifiedNativeTest, IndexedWritebackMatchesIndependentInterpreter)');z=s.index('TEST(UnifiedNativeTest, FailedIndexedAccess',a)
part=s[a:z];target='              ExecuteNative(exec.GetHostCodeAddr(), words, actual);'
# clang-format changed indentation in prior source; locate independently.
needle='ExecuteNative(exec.GetHostCodeAddr(), words, actual);'
part=part.replace(needle,'''MemoryReference(words, actual.cpu, expected.cpu, data.data(), data.size());
              EXPECT_EQ(data, expected_data); data = before;
              ExecuteNative(exec.GetHostCodeAddr(), words, actual);''');s=s[:a]+part+s[z:];p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();a=s.rfind('}  // namespace')
# Place within the last anonymous namespace end (two adjacent closings).
a=s.rfind('}  // namespace',0,a)
s=s[:a]+'''TEST(UnifiedIRTest, PairFaultSnapshotsDeferRegistersButKeepCommittedMemory) {
  for (bool load : {false, true})
    for (unsigned mode : {1u, 2u, 3u}) {
      uint32_t op = 0xa8000000u | (mode << 23) | (unsigned(load) << 22) |
                    (1u << 15) | (1u << 10) | (2u << 5);
      std::vector<uint32_t> words{0x91000400, op, 0x91000400, 0xd503201f};
      auto ir = BuildArm64Region(words, 0x4000); ASSERT_TRUE(ir.region); ASSERT_FALSE(Verify(*ir.region));
      BoundedMemory mem; mem.bytes.fill(0xab);
      GuestState state; state.slots[0].low = 100; state.slots[1].low = 200;
      const uint64_t base = mem.base + 56 - (mode == 1 ? 0 : 8); state.slots[2].low = base;
      auto result = Execute(*ir.region, state, mem);
      EXPECT_EQ(result.status, ExecuteStatus::kMemoryFault); EXPECT_EQ(result.fault_address, mem.base + 64);
      EXPECT_EQ(state.pc, 0x4004u); EXPECT_EQ(state.slots[0].low, 101u); EXPECT_EQ(state.slots[1].low, 200u);
      EXPECT_EQ(state.slots[2].low, base);
      uint64_t first; ASSERT_TRUE(mem.Load(mem.base + 56, 8, first));
      EXPECT_EQ(first, load ? 0xababababababababULL : 101u);
    }
}
''' +s[a:];p.write_text(s)
