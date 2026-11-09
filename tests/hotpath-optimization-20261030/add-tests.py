from pathlib import Path
b=Path(__file__).parent/'source/runtime/arm64'
def insert(name,code):
 p=b/name;s=p.read_text();i=s.rindex('}  // namespace');i=s.rindex('}  // namespace',0,i);s=s[:i]+code+'\n'+s[i:];p.write_text(s)
insert('value_ir_loongarch64_test.cc',r'''
TEST(ExtendedValueIRTest, HotpathRegisterCompareBackedges) {
  for (uint32_t cmp : {0xeb1f013fu, 0x6b1f013fu}) {
    auto words = ValueLoop(false);
    words.pop_back();
    words.push_back(cmp);  // CMP X9/W9, ZR, retaining the whole loop value plan.
    words.push_back(0x54000001u | (((0u - words.size()) & 0x7ffff) << 5));
    RequireControlValues(words);
    Check(words, 64, true, true);
  }
  for (uint32_t cmp : {0xeb01001fu, 0x6b01001fu, 0xab01001fu, 0x2b01001fu,
                       0xeb1f03ffu, 0x2b1f03ffu}) {
    std::vector<uint32_t> words;
    for (unsigned r = 0; r < 16; ++r)
      words.push_back(0x91000400u | ((r ? r - 1 : 20) << 5) | r);
    words.push_back(cmp);
    words.push_back(0x9a8b014a);  // CSEL X10,X10,X11,EQ consumes the resulting flags.
    Check(words, 256, false);
  }
}
''')
insert('fp_compare_loongarch64_test.cc',r'''
TEST(ScalarFcvtHotpathTest, PreservesHostFcsrAndGuestState) {
  InitHostEntries();
  for (uint32_t word : {0x1e38002au, 0x1e39002au}) {
    const auto pc = ToGuestAddr(&word);
    LiteTranslateParams p;
    p.end_pc = pc + 4;
    p.allow_dispatch = false;
    MachineCode code;
    ASSERT_TRUE(std::get<0>(TryLiteTranslateRegion(pc, &code, p)));
    ScopedExecRegion exec(&code);
    for (unsigned control = 0; control < 16; ++control)
      for (auto bits : kScalarFcvtValues[0]) {
        ThreadState expected{}, state{};
        state.cpu.v[1] = bits;
        state.cpu.cached_fpcr = ((control & 3) << 22) | ((control >> 2) << 24);
        state.cpu.emulated_fpsr = 0x8000002;
        state.cpu.insn_addr = pc;
        expected.cpu = state.cpu;
        InterpretInsn(&expected);
        SetResidence(state, kOutsideGeneratedCode);
        uint64_t saved, after;
        // All trap enables, varying rounding, and unrelated sticky flags.
        const uint64_t sentinel = (uint64_t{control & 3} << 8) | 0x14001f;
        asm volatile("movfcsr2gr %0, $fcsr0\nmovgr2fcsr $fcsr0, %1"
                     : "=&r"(saved) : "r"(sentinel) : "memory");
        berberis_RunGeneratedCode(&state, AsHostCode(exec.GetHostCodeAddr()));
        asm volatile("movfcsr2gr %0, $fcsr0\nmovgr2fcsr $fcsr0, %1"
                     : "=&r"(after) : "r"(saved) : "memory");
        EXPECT_EQ(after, sentinel);
        EXPECT_EQ(state.cpu.x[10], expected.cpu.x[10]);
        EXPECT_EQ(state.cpu.emulated_fpsr, expected.cpu.emulated_fpsr);
        EXPECT_TRUE(state.cpu.v[1] == expected.cpu.v[1]);
        EXPECT_EQ(state.cpu.insn_addr, pc + 4);
      }
  }
}
''')
insert('fp_ir_writeback_loongarch64_test.cc',r'''
TEST(FpSpanTest, HotpathVectorMemoryBridgesMatchArmPrefixes) {
  for (uint32_t memory : {0x3dc00148u, 0x3cc00148u, 0xad402548u,
                          0x3d800160u, 0x3c800160u, 0xad000d60u}) {
    const std::vector<uint32_t> words = {kFpSpanWords[0][0], memory, kFpSpanWords[0][1]};
    const auto pc = ToGuestAddr(words.data());
    LiteTranslateParams p;
    p.end_pc = pc + words.size() * 4;
    p.allow_dispatch = false;
    p.enable_integer_ir = true;
    TranslationMetrics metrics;
    p.metrics = &metrics;
    InitHostEntries();
    MachineCode code;
    ASSERT_TRUE(std::get<0>(TryLiteTranslateRegion(pc, &code, p)));
    EXPECT_EQ(metrics.fp_environment_entries, 1u);
    EXPECT_EQ(metrics.fp_span_instructions, 2u);
    EXPECT_GE(metrics.fp_bridge_instructions, 1u);
    ScopedExecRegion exec(&code);
    for (unsigned c = 0; c < 8; ++c)
      for (unsigned v = 0; v < 16; ++v) {
        alignas(16) uint64_t data[4] = {1, 2, 3, 4}, output[4]{};
        ThreadState state{};
        memcpy(&state.cpu.v[0], kFpSpanInitial[0][v], 64);
        state.cpu.cached_fpcr = kFpSpanControls[c];
        state.cpu.emulated_fpsr = 0x8000002;
        state.cpu.x[10] = ToGuestAddr(data);
        state.cpu.x[11] = ToGuestAddr(output);
        state.cpu.insn_addr = pc;
        SetResidence(state, kOutsideGeneratedCode);
        uint64_t saved, after;
        const uint64_t sentinel = (uint64_t{c & 3} << 8) | 0x140000;
        asm volatile("movfcsr2gr %0, $fcsr0\nmovgr2fcsr $fcsr0, %1"
                     : "=&r"(saved) : "r"(sentinel) : "memory");
        berberis_RunGeneratedCode(&state, AsHostCode(exec.GetHostCodeAddr()));
        asm volatile("movfcsr2gr %0, $fcsr0\nmovgr2fcsr $fcsr0, %1"
                     : "=&r"(after) : "r"(saved) : "memory");
        EXPECT_EQ(after, sentinel);
        const auto& expected = kFpSpanExpected[0][1][c][v];
        for (unsigned reg = 0; reg < 4; ++reg) {
          EXPECT_EQ(static_cast<uint64_t>(state.cpu.v[reg]), expected[reg * 2]);
          EXPECT_EQ(static_cast<uint64_t>(state.cpu.v[reg] >> 64), expected[reg * 2 + 1]);
        }
        EXPECT_EQ(state.cpu.emulated_fpsr, expected[8]);
        if (!(memory & (1u << 22))) {
          EXPECT_EQ(output[0], kFpSpanExpected[0][0][c][v][0]);
          EXPECT_EQ(output[1], kFpSpanExpected[0][0][c][v][1]);
        }
      }
  }
}
''')
# Extend existing fault test to exercise each independently faulting Q access,
# including the second half and the final member of a pair.
p=b/'fp_ir_writeback_loongarch64_test.cc';s=p.read_text();a=s.index('TEST(FpSpanTest, RealFaultCommits');z=s.index('TEST(FpSpanTest, Asynchronous',a);part=s[a:z]
part=part.replace('TEST(FpSpanTest, RealFaultCommitsFpStateAndRestoresHostEnvironment)', 'TEST(FpSpanTest, HotpathVectorMemoryFaultRestoresState)')
part=part.replace('void* bad = mmap(nullptr, 4096, PROT_NONE', 'void* bad = mmap(nullptr, 8192, PROT_READ | PROT_WRITE')
part=part.replace('  const std::vector<uint32_t> words =', '  ASSERT_EQ(mprotect(static_cast<char*>(bad) + 4096, 4096, PROT_NONE), 0);\n  for (uint32_t memory : {0x3dc00148u, 0x3cc00148u, 0xad402548u}) {\n  const std::vector<uint32_t> words =')
part=part.replace('0xf9400145', 'memory').replace('  ASSERT_EQ(exec.recovery_map().size(), 1u);', '  ASSERT_LE(exec.recovery_map().size(), recovery_points.size());')
part=part.replace('  recovery_points[0] = *exec.recovery_map().begin();', '  unsigned index = 0;\n  for (auto pair : exec.recovery_map()) recovery_points[index++] = pair;\n  for (unsigned offset : {0u, 8u}) {')
part=part.replace('state.cpu.x[10] = ToGuestAddr(bad);','state.cpu.x[10] = ToGuestAddr(static_cast<char*>(bad) + 4096 - offset);')
part=part.replace('  EXPECT_EQ(munmap(bad, 4096), 0);', '  }\n  }\n  EXPECT_EQ(munmap(bad, 8192), 0);')
s=s[:z]+part+s[z:];p.write_text(s)
