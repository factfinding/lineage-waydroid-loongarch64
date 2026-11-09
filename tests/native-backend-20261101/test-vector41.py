from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturationMatchesIndependentArmOracleAndIr)');z=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturationIgnores',a);c=s[a:z]
c=c.replace('Vector39','Vector41').replace('IntegerVectorSaturationMatches','IntegerVectorVariableShiftMatches').replace('IntegerVectorSaturationExhaustsBytePairsAndStickyQc','IntegerVectorVariableShiftExhaustsAllByteValuesAndCounts').replace('352u','128u').replace('op < 8','op < 4').replace('[16 + op]','[4 + op]').replace('65536u','32768u')
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_vector41.inc"\n#include "unified_vector41_oracle.inc"\n'+c+'''TEST(UnifiedNativeTest, IntegerVectorVariableShiftKeepsLiveSpillsAcrossLoop) {
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r)words.push_back(0x4e224400u|(r<<5)|r); // SSHL .16B
  for(unsigned r=0;r<24;++r)words.push_back(0x6e225400u|(r<<5)|r); // URSHL .16B
  words.push_back(0xd1000529);words.push_back(Cbnz(9,-49));
  MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ASSERT_GT(metrics.unified_native_spills,0u);
  Differential(words,128,true,true,true,true);
}
'''+marker);p.write_text(s)
