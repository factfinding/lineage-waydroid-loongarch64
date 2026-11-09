from remote import *
import json
for src,dst in [('unified_half34_oracle.inc','source/runtime/arm64/unified_half34_oracle.inc'),('work/report.json','evidence/half34-report.json'),('work/provenance.json','evidence/half34-provenance.json')]:
 (BASE/dst).write_bytes(subprocess.check_output(SSH+['cat '+LOG+'/half34/'+src]))
p=BASE/'files.json';f=json.loads(p.read_text());f.append('runtime/arm64/unified_half34_oracle.inc');p.write_text(json.dumps(f,indent=2)+'\n')
p=BASE/'source/runtime/arm64/unified_native_test.cc';s=p.read_text().replace('bool cube = false) {','bool cube = false, bool exhaustive_half = false) {').replace('const unsigned chunk = cube ? 256 : 8;','const unsigned chunk = exhaustive_half ? 4096 : cube ? 256 : 8;')
a=s.index('              state.cpu.v[registers[reg]] |=\n');z=s.index('            }',a)
s=s[:a]+'''              const uint64_t value = exhaustive_half ? (index & 65535) :
                  values[test.width == 16 ? 2 : test.width == 64][index % 128];
              state.cpu.v[registers[reg]] |= __uint128_t{value} << (lane * test.width);
'''+s[z:]
marker='}  // namespace\n}  // namespace berberis';s=s.replace(marker,'''#include "unified_half34_oracle.inc"
TEST(UnifiedNativeTest, EveryHalfEncodingWidensExactlyUnderAllControlModes) {
  unsigned forms=0;
  for(const auto& test:kUnifiedHalf34Oracle) NativeFpOracle(test,kUnifiedHalf34Values,forms,false,true);
  EXPECT_EQ(forms,4u);RecordProperty("forms",forms);
  RecordProperty("native_executions",forms*3*64*65536);
}
'''+marker);p.write_text(s)
