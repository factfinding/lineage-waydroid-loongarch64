from pathlib import Path
p=Path(__file__).parent/'source/runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text()
a=s.index('TEST_F(MappedAotTest, UnifiedNativeEstimateTableSurvivesFreshExec)');z=s.index('TEST_F(MappedAotTest, ZygoteForkBeforeFirstCacheUseCanConsumeAot)',a)
c=s[a:z].replace('UnifiedNativeEstimateTableSurvivesFreshExec','UnifiedNativeVectorOperationsAesTablesSurviveFreshExec').replace('0x6ea1d820, 0xd53b4423, 0xd503201f, 0x14000001','0x4e284820, 0x4e286802, 0x4e285823, 0x14000001').replace('BERBERIS_AOT_NATIVE_FP_TEST','BERBERIS_AOT_NATIVE_AES_TEST').replace('aot-native-fp','aot-native-aes')
s=s[:z]+c+s[z:]
s=s.replace('''  const bool native_fp = getenv("BERBERIS_AOT_NATIVE_FP_TEST") != nullptr;''','''  const bool native_fp = getenv("BERBERIS_AOT_NATIVE_FP_TEST") != nullptr;
  const bool native_aes = getenv("BERBERIS_AOT_NATIVE_AES_TEST") != nullptr;''',1).replace('params.enable_unified_native = native_fp;','params.enable_unified_native = native_fp || native_aes;',1)
mark='''  if (native_fp) {
    EXPECT_EQ''';assert mark in s
s=s.replace(mark,'''  if(native_aes) {
    EXPECT_EQ(state.cpu.v[0],~__uint128_t{0}/255*0x63);EXPECT_EQ(state.cpu.v[2],state.cpu.v[0]);
    EXPECT_EQ(state.cpu.v[3],~__uint128_t{0}/255*0x52);
    EXPECT_EQ(state.cpu.insn_addr,pc+16);
  } else if (native_fp) {
    EXPECT_EQ''',1)
p.write_text(s)
