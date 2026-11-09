from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();a=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturatingNarrowingMatchesIndependentArmOracleAndIr)');z=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturatingNarrowIgnores',a);c=s[a:z].replace('Vector43','Vector44').replace('IntegerVectorSaturatingNarrowingMatches','IntegerVectorSaturatingImmediateShiftMatches').replace('4140u','3552u')
a2=c.index('        if (trial < 128)');z2=c.index('        actual.cpu.emulated_fpsr',a2)
inputs=(b.parent/'vector44-input-generator.txt').read_text().replace('unsigned word=words[i],bits=8','unsigned bits=8').replace('U ', 'uint64_t ').replace('(U)', '(uint64_t)').replace('src[r*2]=src[r*2+1]=0;','actual.cpu.v[r]=0;').replace('src[r*2+bit/64]|=v<<(bit%64);','actual.cpu.v[r]|=__uint128_t(v)<<bit;');c=c[:a2]+inputs+'\n'+c[z2:]
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'#include "unified_vector44.inc"\n#include "unified_vector44_oracle.inc"\n'+c+'''TEST(UnifiedNativeTest, IntegerVectorSaturatingImmediateShiftKeepsSpillsAndStatusAcrossLoop) {
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r)words.push_back((kUnifiedVector44Cases[49].words[0]&~0x3ffu)|(r<<5)|r);
  for(unsigned r=0;r<24;++r)words.push_back((kUnifiedVector44Cases[64].words[0]&~0x3ffu)|(r<<5)|r);
  words.push_back(0xd1000529);words.push_back(Cbnz(9,-49));
  MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ASSERT_GT(metrics.unified_native_spills,0u);
  ScopedExecRegion exec(&code);uint64_t random=0x44194419;
  for(unsigned trial=0;trial<128;++trial){ThreadState actual{},expected{};
    for(auto& v:actual.cpu.v)v=(__uint128_t{Rand(random)}<<64)|Rand(random);
    actual.cpu.x[9]=trial%7+1;actual.cpu.emulated_fpsr=0x12|((trial&1)<<27);expected.cpu=actual.cpu;
    VectorIrExpected(words,expected);ExecuteNative(exec.GetHostCodeAddr(),words,actual);Compare(actual.cpu,expected.cpu);
  }
}
'''+marker);p.write_text(s)
