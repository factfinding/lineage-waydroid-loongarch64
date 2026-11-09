from pathlib import Path
root=Path(__file__).parent/'source'
p=root/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('  kFloat,','  kFloat,\n  kWriteFpcr,\n  kWriteFpsr,').replace('kSemanticVersion = 12','kSemanticVersion = 13');p.write_text(s)
p=root/'optimizing_translator/region_ir.cc';s=p.read_text()
s=s.replace('  kFpRead,', '  kFpRead,\n  kFpWrite,')
a='  auto fp = arm64::DecodeMathFp(code);';assert a in s
s=s.replace(a,'''  if ((code & 0xffffffe0u) == 0xd51b4400u || (code & 0xffffffe0u) == 0xd51b4420u)
    return Decoded{.kind = Kind::kFpWrite, .rd = code & 31,
                   .opcode = (code >> 5) & 1};
'''+a)
s=s.replace('    case Op::kReverseBits:\n', '    case Op::kWriteFpcr:\n    case Op::kWriteFpsr:\n    case Op::kReverseBits:\n',1)
a='      } else if (d.kind == Kind::kFpRead) {';assert a in s
s=s.replace(a,'''      } else if (d.kind == Kind::kFpWrite) {
        state[d.opcode ? kFpsrSlot : kFpcrSlot] = emit(Node{
            .op = d.opcode ? Op::kWriteFpsr : Op::kWriteFpcr,
            .inputs = {read(d.rd, false, at), kInvalid, kInvalid}, .pc = at, .width = 32});
'''+a)
s=s.replace('    ValueId fp_effect = block.parameters[kFpsrSlot];','    ValueId fp_effect = block.parameters[kFpsrSlot];\n    ValueId fp_control = block.parameters[kFpcrSlot];')
s=s.replace('      if (n.op == Op::kBarrier &&', '''      if ((n.op == Op::kWriteFpcr || n.op == Op::kWriteFpsr) &&
          (n.width != 32 || n.immediate || n.shift || n.access_bytes)) return "invalid FP state write";
      if (n.op == Op::kBarrier &&''')
s=s.replace('        if (n.fpsr_in != fp_effect)', '        if (n.fpcr_in != fp_control) return "broken FP control order";\n        if (n.fpsr_in != fp_effect)')
s=s.replace('          if (snap.pc != n.pc || snap.values[kMemorySlot] != effect)', '''          if (snap.values[kFpcrSlot] != fp_control || snap.values[kFpsrSlot] != fp_effect)
            return "snapshot loses FP state";
          if (snap.pc != n.pc || snap.values[kMemorySlot] != effect)''')
s=s.replace('        available[n.output] = true;', '''        available[n.output] = true;
        if (n.op == Op::kWriteFpcr) fp_control = n.output;
        if (n.op == Op::kWriteFpsr) fp_effect = n.output;''')
s=s.replace('      if (edge.arguments[kFpsrSlot] != fp_effect)', '      if (edge.arguments[kFpcrSlot] != fp_control) return "edge loses FP control";\n      if (edge.arguments[kFpsrSlot] != fp_effect)')
s=s.replace('        case Op::kInsert16:', '        case Op::kWriteFpcr:\n        case Op::kWriteFpsr:\n          result = input(0) & UINT32_MAX;\n          break;\n        case Op::kInsert16:')
p.write_text(s)
p=root/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();a='    if (n.op == Op::kBarrier) {';assert a in s;s=s.replace(a,'''    if (n.op == Op::kWriteFpcr || n.op == Op::kWriteFpsr) {
      Read(*plan_.locations[n.inputs[0]], dst);
    } else if (n.op == Op::kBarrier) {''');p.write_text(s)
p=root/'runtime/arm64/unified_native_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis\n';assert s.endswith(marker)
new=r'''
TEST(UnifiedNativeTest, ExplicitFpControlAndStatusWritesOrderArithmeticAcrossBranches) {
  // Set upward rounding, force an inexact operation, clear status, restore
  // round-to-nearest, then force invalid. All state remains SSA across B.
  const std::vector<uint32_t> words{0xd51b4400, 0x1e222823, 0xd53b4424, 0xd51b443f,
    0x14000001, 0xd51b441f, 0x6e26dca7, 0xd53b4428, 0xd53b4409};
  MachineCode code;
  TranslationMetrics metrics;
  Compile(words, code, metrics);
  ScopedExecRegion exec(&code);
  ThreadState actual{};
  actual.cpu.x[0] = 1u << 22; // Round +inf.
  actual.cpu.v[1] = 0x3f800000; // 1.0f.
  actual.cpu.v[2] = 0x33800000; // 2^-24: half an ulp at 1.0.
  actual.cpu.v[5] = __uint128_t{0x7f8000007f800000ULL} << 64 | 0x7f8000007f800000ULL;
  actual.cpu.emulated_fpsr = 0x08000002;
  ExecuteNative(exec.GetHostCodeAddr(), words, actual);
  EXPECT_EQ(uint64_t(actual.cpu.v[3]), 0x3f800001u);
  EXPECT_EQ(uint64_t(actual.cpu.v[3] >> 64), 0u);
  EXPECT_EQ(actual.cpu.x[4], 0x08000012u);
  EXPECT_EQ(actual.cpu.x[8], 1u);
  EXPECT_EQ(actual.cpu.emulated_fpsr, 1u);
  EXPECT_EQ(actual.cpu.x[9], 0u);
  EXPECT_EQ(actual.cpu.cached_fpcr, 0u);
  EXPECT_EQ(uint64_t(actual.cpu.v[7]), 0x7fc000007fc00000ULL);
  EXPECT_EQ(uint64_t(actual.cpu.v[7] >> 64), 0x7fc000007fc00000ULL);
}
TEST(UnifiedNativeTest, FpStateWritesTruncateAndRecoverAtMemoryFault) {
  void* area = mmap(nullptr, 4096, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  ASSERT_NE(area, MAP_FAILED);
  const std::vector<uint32_t> words{0xd51b4400, 0xd51b4421, 0xf9400043, 0xd503201f};
  MachineCode code;
  TranslationMetrics metrics;
  Compile(words, code, metrics);
  auto installed = GetDefaultCodePoolInstance()->Add(&code);
  ThreadState actual{};
  actual.cpu.x[0] = 0xdeadbeef03c00000ULL;
  actual.cpu.x[1] = 0xdeadbeef08000093ULL;
  actual.cpu.x[2] = ToGuestAddr(area);
  actual.cpu.x[3] = 0x76543210;
  struct sigaction action{}, previous{};
  action.sa_sigaction = Fault; action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask);
  ASSERT_EQ(sigaction(SIGSEGV, &action, &previous), 0);
  active = &actual; fault_seen = 0;
  ExecuteNative(installed, words, actual);
  EXPECT_EQ(fault_seen, 1);
  EXPECT_EQ(actual.cpu.x[3], 0x76543210u);
  EXPECT_EQ(actual.cpu.cached_fpcr, 0x03c00000u);
  EXPECT_EQ(actual.cpu.emulated_fpsr, 0x08000093u);
  EXPECT_EQ(actual.cpu.insn_addr, ToGuestAddr(words.data()+2));
  ASSERT_EQ(sigaction(SIGSEGV, &previous, nullptr), 0);
  active = nullptr;
  ASSERT_EQ(munmap(area, 4096), 0);
}
''';s=s[:-len(marker)]+new+marker;p.write_text(s)
p=root/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt\n';assert s.endswith(marker)
new=r'''
TEST(UnifiedIRTest, FpControlStatusWritesAreExplicitAndSnapshotsCannotUseStaleValues) {
  const std::array<uint32_t,4> words{0xd51b4400,0xd51b4421,0xf9400043,0xd53b4404};
  auto built = BuildArm64Region(words,0x4000);
  ASSERT_TRUE(built.region);
  const auto& r=*built.region;
  ASSERT_FALSE(Verify(r));
  GuestState state;
  state.slots[0].low=0xdeadbeef03c00000ULL;
  state.slots[1].low=0xdeadbeef08000093ULL;
  BoundedMemory memory;
  state.slots[2].low=memory.base+64;
  EXPECT_EQ(Execute(r,state,memory).status,ExecuteStatus::kMemoryFault);
  EXPECT_EQ(state.slots[kFpcrSlot].low,0x03c00000u);
  EXPECT_EQ(state.slots[kFpsrSlot].low,0x08000093u);
  auto bad=r;
  bad.snapshots[0].values[kFpcrSlot]=r.blocks[1].parameters[kFpcrSlot];
  EXPECT_TRUE(Verify(bad));
  bad=r;
  bad.snapshots[0].values[kFpsrSlot]=r.blocks[1].parameters[kFpsrSlot];
  EXPECT_TRUE(Verify(bad));
}
''';s=s[:-len(marker)]+new+marker;p.write_text(s)
print('Explicit FPCR/FPSR writes, sequencing and exact snapshot validation added')
