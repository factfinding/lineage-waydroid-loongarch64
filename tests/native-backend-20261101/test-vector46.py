from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturationMatchesIndependentArmOracleAndIr)');z=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturationIgnores',a);c=s[a:z]
c=c.replace('Vector39','Vector46').replace('IntegerVectorSaturationMatches','IntegerVectorSaturatingVariableShiftMatches').replace('IntegerVectorSaturationExhaustsBytePairsAndStickyQc','IntegerVectorSaturatingVariableShiftExhaustsByteValuesAndCounts').replace('352u','176u').replace('op < 8','op < 4').replace('[16 + op]','[8 + op]').replace('65536u','32768u')
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_vector46.inc"\n#include "unified_vector46_oracle.inc"\n'+c+'''TEST(UnifiedNativeTest, IntegerVectorSaturatingVariableShiftKeepsSpillsAndStatusAcrossLoop) {
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r)words.push_back((kUnifiedVector46Cases[8].words[0]&~0x3ffu)|(r<<5)|r);
  for(unsigned r=0;r<24;++r)words.push_back((kUnifiedVector46Cases[11].words[0]&~0x3ffu)|(r<<5)|r);
  words.push_back(0xd1000529);words.push_back(Cbnz(9,-49));
  MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ASSERT_GT(metrics.unified_native_spills,0u);
  ScopedExecRegion exec(&code);uint64_t random=0x46194619;
  for(unsigned trial=0;trial<128;++trial){ThreadState actual{},expected{};
    for(auto& v:actual.cpu.v)v=(__uint128_t{Rand(random)}<<64)|Rand(random);
    actual.cpu.x[9]=trial%7+1;actual.cpu.emulated_fpsr=0x12|((trial&1)<<27);expected.cpu=actual.cpu;
    VectorIrExpected(words,expected);ExecuteNative(exec.GetHostCodeAddr(),words,actual);Compare(actual.cpu,expected.cpu);
  }
}
'''+marker);p.write_text(s)
