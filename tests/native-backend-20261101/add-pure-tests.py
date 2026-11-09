from pathlib import Path
p=Path(__file__).parent/'source/runtime/arm64/unified_native_test.cc'
s=p.read_text().replace('void Differential(const std::vector<uint32_t>& words, unsigned trials) {', '''class NoMemory : public opt::Memory {
 public:
  bool Load(uint64_t, unsigned, uint64_t&) override { ADD_FAILURE(); return false; }
  bool Store(uint64_t, unsigned, uint64_t) override { ADD_FAILURE(); return false; }
};
void Differential(const std::vector<uint32_t>& words, unsigned trials) {''')
s=s.replace('  ScopedExecRegion exec(&code);\n  uint64_t seed', '''  ScopedExecRegion exec(&code);
  auto ir = opt::BuildArm64Region(words, ToGuestAddr(words.data()));
  ASSERT_TRUE(ir.region);
  NoMemory memory;
  uint64_t seed''',1)
s=s.replace('    actual.cpu.x[9] = trial % 7 + 1;', '''    constexpr uint64_t extremes[] = {0, 1, UINT64_MAX, 0x8000000000000000ULL,
                                     0x7fffffffffffffffULL, 0xffffffff, 0x80000000, 0x7fffffff};
    actual.cpu.x[0] = extremes[trial % 8];
    actual.cpu.x[1] = extremes[(trial + 3) % 8];
    actual.cpu.x[9] = trial % 7 + 1;''',1)
s=s.replace('    expected.cpu = actual.cpu;\n    expected.cpu.insn_addr', '''    opt::GuestState reference;
    for (unsigned r = 0; r < 31; ++r) reference.slots[r].low = actual.cpu.x[r];
    reference.slots[31].low = actual.cpu.sp;
    ASSERT_EQ(opt::Execute(*ir.region, reference, memory).status, opt::ExecuteStatus::kExit);
    expected.cpu = actual.cpu;
    expected.cpu.insn_addr''',1)
s=s.replace('    Compare(actual.cpu, expected.cpu);\n  }\n}\nTEST(UnifiedNativeTest, Random', '''    Compare(actual.cpu, expected.cpu);
    for (unsigned r = 0; r < 31; ++r) EXPECT_EQ(reference.slots[r].low, expected.cpu.x[r]) << r;
    EXPECT_EQ(reference.slots[31].low, expected.cpu.sp);
    EXPECT_EQ(reference.pc, expected.cpu.insn_addr);
  }
}
TEST(UnifiedNativeTest, Random''',1)
a=s.index('TEST(UnifiedNativeTest, RealSpillsPreserveAllLiveValues)')
s=s[:a]+'''TEST(UnifiedNativeTest, ShiftedLogicalArithmeticAndVariableShifts) {
  for (unsigned wide = 0; wide < 2; ++wide)
    for (unsigned kind = 0; kind < 4; ++kind)
      for (unsigned amount : {0u, 1u, 15u, 31u, wide ? 63u : 7u}) {
        for (unsigned opc = 0; opc < 3; ++opc)
          for (unsigned invert = 0; invert < 2; ++invert) {
            uint32_t base = (wide << 31) | 0x0a000000u | (opc << 29) | (kind << 22) |
                            (invert << 21) | (1u << 16) | (amount << 10);
            Differential({base | 2, base | 0, base | 33, base | 31}, 16);
          }
        if (kind < 3)
          for (unsigned sub = 0; sub < 2; ++sub) {
            uint32_t base = (wide << 31) | (sub << 30) | 0x0b000000u | (kind << 22) |
                            (1u << 16) | (amount << 10);
            Differential({base | 2, base | 0, base | 33, base | 31}, 16);
          }
        uint32_t variable = (wide << 31) | 0x1ac02000u | (kind << 10) | (1u << 16);
        Differential({variable | 2, variable | 0, variable | 33, variable | 31}, 16);
      }
}
TEST(UnifiedNativeTest, LogicalImmediateEncodingMatrix) {
  for (unsigned wide = 0; wide < 2; ++wide)
    for (unsigned n = 0; n <= wide; ++n)
      for (unsigned imms = 0; imms < 64; ++imms)
        for (unsigned immr : {0u, 1u, 7u, 15u, 31u, 63u}) {
          const unsigned pattern = (n << 6) | ((~imms) & 63);
          unsigned len = 0;
          for (unsigned p = pattern; p > 1; p >>= 1) ++len;
          const bool valid = len >= 1 && (imms & ((1u << len) - 1)) != ((1u << len) - 1);
          for (unsigned opc = 0; opc < 3; ++opc) {
            uint32_t code = (wide << 31) | (opc << 29) | 0x12000000u | (n << 22) |
                            (immr << 16) | (imms << 10);
            ASSERT_EQ(opt::SupportsArm64(code, 0x1000), valid);
            if (valid) Differential({code | 2, code | 0, code | 33, code | 31}, 8);
          }
        }
}
TEST(UnifiedNativeTest, BitfieldsExtractAndMultiplyAliases) {
  for (unsigned wide = 0; wide < 2; ++wide) {
    unsigned width = wide ? 64 : 32;
    for (unsigned r = 0; r < width; ++r)
      for (unsigned s = 0; s < width; ++s)
        for (unsigned opc = 0; opc < 3; ++opc) {
          uint32_t code = (wide << 31) | (opc << 29) | 0x13000000u | (wide << 22) |
                          (r << 16) | (s << 10);
          Differential({code | 2, code | 0, code | 33, code | 31}, 4);
        }
    for (unsigned amount = 0; amount < width; ++amount) {
      uint32_t code = (wide << 31) | (wide << 22) | 0x13800000u | (1u << 16) | (amount << 10);
      Differential({code | 2, code | 0, code | 33, code | 31}, 8);
    }
    for (unsigned sub = 0; sub < 2; ++sub)
      for (unsigned ra : {0u, 1u, 2u, 31u}) {
        uint32_t code = (wide << 31) | 0x1b000000u | (sub << 15) | (1u << 16) | (ra << 10);
        Differential({code | 2, code | 0, code | 33, code | 31}, 16);
      }
  }
}
TEST(UnifiedNativeTest, InvalidEncodingsRemainRejected) {
  for (uint32_t word : {0x0b008000u, 0x0bc00000u, 0x0a008000u, 0x12400000u,
                        0x13808000u, 0x13c00000u, 0xf9800000u, 0xb9c00000u, 0x38200800u})
    EXPECT_FALSE(opt::SupportsArm64(word, 0x1000)) << std::hex << word;
}
''' +s[a:]
a=s.index('void Interrupt(int)')
s=s[:a]+'''TEST(UnifiedNativeTest, IndexedSignedMemoryMatchesIndependentInterpreter) {
  alignas(16) std::array<uint8_t, 512> data;
  for (unsigned i = 0; i < data.size(); ++i) data[i] = (i * 73 + 0x81) & 255;
  for (unsigned size = 0; size < 4; ++size)
    for (unsigned opc = 1; opc < 4; ++opc) {
      if ((opc == 2 && size == 3) || (opc == 3 && size >= 2)) continue;
      for (unsigned extend : {2u, 3u, 6u, 7u})
        for (unsigned scaled = 0; scaled < 2; ++scaled) {
          uint32_t load = (size << 30) | 0x38200800u | (opc << 22) | (extend << 13) |
                          (scaled << 12) | (1u << 16) | (2u << 5);
          std::vector<uint32_t> words{0x91000463, load, load | 1, load | 2};
          MachineCode code;
          TranslationMetrics metrics;
          Compile(words, code, metrics);
          ScopedExecRegion exec(&code);
          for (uint64_t index : {uint64_t{0}, uint64_t{3}, uint64_t{0xffffffff00000003ULL}}) {
            if (extend != 2 && index > 3) continue;
            ThreadState actual{}, expected{};
            actual.cpu.x[1] = index;
            actual.cpu.x[2] = ToGuestAddr(data.data() + 128);
            // Restore base/index between accesses; the last load aliases its base.
            actual.cpu.x[3] = 9;
            expected.cpu = actual.cpu;
            expected.cpu.insn_addr = ToGuestAddr(words.data());
            // Separate aliases to avoid using loaded bytes as the next address.
            // Run one indexed load plus three pure operations per trial instead.
            words[2] = 0x91000463; words[3] = 0x91000463;
            // The compiled source must agree, so compile this stable program below.
            (void)expected;
          }
        }
    }
}
''' +s[a:]
# Replace provisional memory test body with stable per-alias compilation.
a=s.index('TEST(UnifiedNativeTest, IndexedSignedMemoryMatchesIndependentInterpreter)');z=s.index('void Interrupt(int)',a)
s=s[:a]+'''TEST(UnifiedNativeTest, IndexedSignedMemoryMatchesIndependentInterpreter) {
  alignas(16) std::array<uint8_t, 512> data;
  for (unsigned i = 0; i < data.size(); ++i) data[i] = (i * 73 + 0x81) & 255;
  for (unsigned size = 0; size < 4; ++size)
    for (unsigned opc = 1; opc < 4; ++opc) {
      if ((opc == 2 && size == 3) || (opc == 3 && size >= 2)) continue;
      for (unsigned extend : {2u, 3u, 6u, 7u})
        for (unsigned scaled = 0; scaled < 2; ++scaled)
          for (unsigned rd : {0u, 1u, 2u, 31u}) {
            uint32_t load = (size << 30) | 0x38200800u | (opc << 22) | (extend << 13) |
                            (scaled << 12) | (1u << 16) | (2u << 5) | rd;
            std::vector<uint32_t> words{0x91000463, load, 0x91000463, 0x91000463};
            MachineCode code;
            TranslationMetrics metrics;
            Compile(words, code, metrics);
            ScopedExecRegion exec(&code);
            for (uint64_t index : {uint64_t{0}, uint64_t{3}, uint64_t{0xffffffff00000003ULL}, UINT64_MAX}) {
              if ((extend == 3 || extend == 7) && index > 3 && index != UINT64_MAX) continue;
              if (extend == 2 && index == UINT64_MAX) continue;
              ThreadState actual{}, expected{};
              actual.cpu.x[1] = index;
              actual.cpu.x[2] = ToGuestAddr(data.data() + 128);
              actual.cpu.x[3] = 9;
              expected.cpu = actual.cpu;
              expected.cpu.insn_addr = ToGuestAddr(words.data());
              for (unsigned i = 0; i < words.size(); ++i) InterpretInsn(&expected);
              ExecuteNative(exec.GetHostCodeAddr(), words, actual);
              Compare(actual.cpu, expected.cpu);
            }
          }
    }
}
TEST(UnifiedNativeTest, UnsupportedTailDoesNotSplitExistingRegion) {
  std::vector<uint32_t> words{0x8b0e010f, 0x910009d1, 0x394005f0, 0x394001ef, 0xeb11015f};
  LiteTranslateParams p;
  p.enable_unified_native = true;
  p.enable_integer_ir = true;
  p.end_pc = ToGuestAddr(words.data() + words.size());
  MachineCode code;
  EXPECT_FALSE(std::get<0>(TryUnifiedNative(ToGuestAddr(words.data()), &code, p)));
  EXPECT_EQ(code.install_size(), 0u);
  EXPECT_TRUE(code.code_references().empty());
}
''' +s[z:]
p.write_text(s)
