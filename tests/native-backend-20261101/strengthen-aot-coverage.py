from pathlib import Path
p=Path(__file__).parent/'source/runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text().replace('#include "berberis/guest_state/guest_state.h"','#include "berberis/guest_state/guest_state.h"\n#include "berberis/lite_translator/unified_native.h"')
a=s.index('  GuestAddr Pc(unsigned i = 0)')
s=s[:a]+'''  void BuildUnified(std::span<const uint32_t> words) {
    // Prove this exact symbolic unit is accepted by the new emitter, and cap
    // artifact units to the same boundary. A legacy-success fallback must not
    // make a test named UnifiedNative appear to establish native coverage.
    auto probe_params = params_;
    probe_params.source = GuestCodeView{0x11000,
        std::span(reinterpret_cast<const uint8_t*>(words.data()), words.size_bytes())};
    probe_params.end_pc = 0x11000 + words.size_bytes();
    probe_params.target_hwcap = getauxval(AT_HWCAP); probe_params.symbolic_references = true;
    MachineCode probe; probe.RecordCodeReferences(true);
    ASSERT_TRUE(std::get<0>(TryUnifiedNative(0x11000, &probe, probe_params)));
    AotBuildOptions options; options.params = params_; options.region_bytes = words.size_bytes();
    ASSERT_TRUE(BuildMappedAot(source_, output_, options, &stats_, &error_)) << error_;
  }
''' +s[a:]
# Strengthen every existing UnifiedNative fixture to prove symbolic acceptance.
a=s.index('TEST_F(MappedAotTest, UnifiedNativeRelocates')
z=s.index('TEST_F(',s.index('TEST_F(MappedAotTest, UnifiedNativeFlags',a)+10)
part=s[a:z].replace('  Build();','  BuildUnified(words);');s=s[:a]+part+s[z:]
a=s.index('TEST_F(MappedAotTest, UnifiedNativePairSecondFaultAfterRelocation)')
s=s[:a]+'''TEST_F(MappedAotTest, UnifiedNativeIndirectDispatchTableRelocates) {
  const uint32_t words[]{0x91000400, 0x91000400, 0x91000400, 0xd63f00a0};
  ASSERT_TRUE(aot::WriteAt(source_, words, sizeof(words), 4096));
  params_.enable_unified_native = true; params_.allow_dispatch = true; BuildUnified(words);
  auto image = MappedAotImage::Open(output_, source_, params_, &error_); ASSERT_NE(image, nullptr) << error_;
  auto* cache = TranslationCache::GetInstance();
  for (unsigned i = 0; i < 2; ++i) {
    HostCodePiece code{}; size_t coverage = 0; ASSERT_TRUE(image->Lookup(4096, Pc(i), &code, &coverage));
    auto target = Pc(i) + 128; ASSERT_TRUE(cache->SetStop(target));
    ThreadState state{}; state.cpu.x[0] = 100; state.cpu.x[5] = target;
    Run(code, Pc(i), state);
    EXPECT_EQ(state.cpu.x[0], 103u); EXPECT_EQ(state.cpu.x[30], Pc(i) + 16);
    EXPECT_EQ(state.cpu.insn_addr, target); cache->TestingClearStop(target);
  }
}
''' +s[a:];p.write_text(s)
