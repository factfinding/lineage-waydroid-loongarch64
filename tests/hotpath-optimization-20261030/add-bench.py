from pathlib import Path
p=Path(__file__).parent/'source/runtime/arm64/fp_ir_writeback_loongarch64_test.cc'
s=p.read_text().replace('#include <pthread.h>', '#include <linux/perf_event.h>\n#include <sys/ioctl.h>\n#include <sys/syscall.h>\n#include <pthread.h>')
code=r'''
TEST(HotpathCostTest, FixedInputsAndRetiredInstructions) {
  if (!getenv("BERBERIS_HOTPATH_BENCH")) GTEST_SKIP() << "Opt-in CPU microbenchmark";
  InitHostEntries();
  const std::vector<std::vector<uint32_t>> fixtures = {
      // Actual libMmoron e8ecc, excluding its outgoing BL.
      {0x3dc017e1,0x3d8003e0,0xd10143a0,0xd10143a1,0x6e21dc02,0x3cdb03a1,
       0x3dc01be0,0x4e20cc22,0xad418fe0,0x3dc002c1,0x4e23cc22,0x3dc002a1,
       0x4e20cc22,0xad408fe0,0x3dc00281,0x4e23cc22,0x3dc00261,0x4e20cc22,0x3c9903a2},
      // Actual graphics search loop, replacing its final RET with region exit.
      {0xf9402008,0xb4000168,0x6b09015f,0x5400012d,0xf9401808,0x8b0b0908,
       0xb840450b,0x6b01017f,0x540000e0,0x11000529,0x6b09015f,0x54ffff61,
       0x12800008,0x2a0803e0},
      // The observed FCVTZU W8,S0 instruction, repeated to amortize entry cost.
      std::vector<uint32_t>(32, 0x1e390008),
      {0xd503201f}};
  perf_event_attr attr{};
  attr.size = sizeof(attr);
  attr.type = PERF_TYPE_HARDWARE;
  attr.config = PERF_COUNT_HW_INSTRUCTIONS;
  attr.disabled = 1;
  attr.exclude_kernel = attr.exclude_hv = 1;
  attr.read_format = PERF_FORMAT_TOTAL_TIME_ENABLED | PERF_FORMAT_TOTAL_TIME_RUNNING;
  const int fd = syscall(__NR_perf_event_open, &attr, 0, -1, -1, 0);
  ASSERT_GE(fd, 0);
  for (unsigned fixture = 0; fixture < fixtures.size(); ++fixture) {
    const auto& words = fixtures[fixture];
    const auto pc = ToGuestAddr(words.data());
    LiteTranslateParams p;
    p.end_pc = pc + words.size() * 4;
    p.allow_dispatch = false;
    p.enable_integer_ir = true;
    TranslationMetrics metrics;
    p.metrics = &metrics;
    MachineCode code;
    ASSERT_TRUE(std::get<0>(TryLiteTranslateRegion(pc, &code, p)));
    ScopedExecRegion exec(&code);
    alignas(16) uint64_t memory[64];
    std::fill(std::begin(memory), std::end(memory), 0x3f0000003f000000ULL);
    uint32_t search[256];
    std::fill(std::begin(search), std::end(search), 123);
    uint64_t object[16]{};
    object[6] = ToGuestAddr(search);
    object[8] = 1;
    ThreadState initial{};
    for (unsigned r = 0; r < 32; ++r)
      initial.cpu.v[r] = (__uint128_t{0x3f0000003f000000ULL} << 64) | 0x3f0000003f000000ULL;
    initial.cpu.sp = ToGuestAddr(memory);
    initial.cpu.x[29] = ToGuestAddr(memory + 32);
    for (unsigned r = 19; r <= 22; ++r) initial.cpu.x[r] = ToGuestAddr(memory + 20);
    initial.cpu.x[0] = ToGuestAddr(object);
    initial.cpu.x[1] = 789;
    initial.cpu.x[10] = 256;
    if (fixture == 2) initial.cpu.v[0] = 0x4b800001;  // positive integer >= 2^23.
    ThreadState expected{};
    expected.cpu = initial.cpu;
    expected.cpu.insn_addr = pc;
    for (unsigned n = 0; expected.cpu.insn_addr < p.end_pc; ++n) {
      ASSERT_LT(n, 4096u);
      InterpretInsn(&expected);
    }
    ThreadState state{};
    state.cpu = initial.cpu;
    state.cpu.insn_addr = pc;
    SetResidence(state, kOutsideGeneratedCode);
    berberis_RunGeneratedCode(&state, AsHostCode(exec.GetHostCodeAddr()));
    Compare(state.cpu, expected.cpu);
    for (unsigned round = 0; round < 7; ++round) {
      timespec before{}, after{};
      ioctl(fd, PERF_EVENT_IOC_RESET, 0);
      ioctl(fd, PERF_EVENT_IOC_ENABLE, 0);
      clock_gettime(CLOCK_THREAD_CPUTIME_ID, &before);
      constexpr unsigned calls = 20000;
      for (unsigned n = 0; n < calls; ++n) {
        // Only loop inputs change across calls; avoid whole-CPUState copies.
        state.cpu.x[0] = initial.cpu.x[0];
        state.cpu.x[1] = initial.cpu.x[1];
        state.cpu.x[9] = state.cpu.x[11] = 0;
        state.cpu.insn_addr = pc;
        SetResidence(state, kOutsideGeneratedCode);
        berberis_RunGeneratedCode(&state, AsHostCode(exec.GetHostCodeAddr()));
      }
      clock_gettime(CLOCK_THREAD_CPUTIME_ID, &after);
      ioctl(fd, PERF_EVENT_IOC_DISABLE, 0);
      uint64_t counts[3]{};
      ASSERT_EQ(read(fd, counts, sizeof(counts)), sizeof(counts));
      ASSERT_EQ(counts[1], counts[2]);
      auto ns = (after.tv_sec-before.tv_sec)*1000000000LL+after.tv_nsec-before.tv_nsec;
      printf("HOTPATH_COST {\"fixture\":%u,\"round\":%u,\"calls\":%u,\"instructions\":%llu,\"cpu_ns\":%lld,\"bytes\":%u,\"fp_entries\":%u}\n",
             fixture,round,calls,(unsigned long long)counts[0],(long long)ns,
             unsigned(code.install_size()),unsigned(metrics.fp_environment_entries));
    }
  }
  close(fd);
}
'''
i=s.rindex('}  // namespace');i=s.rindex('}  // namespace',0,i);s=s[:i]+code+'\n'+s[i:];p.write_text(s)
