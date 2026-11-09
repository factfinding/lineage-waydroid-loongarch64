from pathlib import Path
b=Path(__file__).parent/'source';p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text();mark='#include "unified_vector39.inc"'
helper='''#include "unified_vector39_oracle.inc"
void VectorIrExpected(const std::vector<uint32_t>& words, ThreadState& expected) {
  auto ir=opt::BuildArm64Region(words,ToGuestAddr(words.data()));ASSERT_TRUE(ir.region);
  opt::GuestState state;NoMemory memory;
  for(unsigned i=0;i<31;++i)state.slots[i].low=expected.cpu.x[i];state.slots[31].low=expected.cpu.sp;
  for(unsigned i=0;i<32;++i)state.slots[32+i]={uint64_t(expected.cpu.v[i]),uint64_t(expected.cpu.v[i]>>64)};
  state.slots[opt::kNzcvSlot].low=expected.cpu.flags;state.slots[opt::kFpcrSlot].low=expected.cpu.cached_fpcr;
  state.slots[opt::kFpsrSlot].low=expected.cpu.emulated_fpsr;
  auto result=opt::Execute(*ir.region,state,memory);ASSERT_EQ(result.status,opt::ExecuteStatus::kExit);
  for(unsigned i=0;i<31;++i)expected.cpu.x[i]=state.slots[i].low;expected.cpu.sp=state.slots[31].low;
  for(unsigned i=0;i<32;++i)expected.cpu.v[i]=__uint128_t(state.slots[32+i].low)|(__uint128_t(state.slots[32+i].high)<<64);
  expected.cpu.flags=state.slots[opt::kNzcvSlot].low;expected.cpu.cached_fpcr=state.slots[opt::kFpcrSlot].low;
  expected.cpu.emulated_fpsr=state.slots[opt::kFpsrSlot].low;expected.cpu.insn_addr=state.pc;
}
'''
s=s.replace(mark,mark+'\n'+helper,1)
a=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturationMatchesInterpreterAndStatusChain)');z=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturationExhausts',a)
s=s[:a]+'''TEST(UnifiedNativeTest, IntegerVectorSaturationMatchesIndependentArmOracleAndIr) {
  unsigned index=0;
  for(const auto& test:kUnifiedVector39Cases)for(uint32_t word:test.words) {
    SCOPED_TRACE(testing::Message()<<test.name<<" word="<<std::hex<<word);
    std::vector<uint32_t> words{word,0xd503201f,0xd503201f,0xd503201f};
    MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ScopedExecRegion exec(&code);
    uint64_t random=0x39193919,hash=14695981039346656037ULL;
    for(unsigned trial=0;trial<256;++trial){ThreadState actual{},expected{};
      for(unsigned r=0;r<32;++r){const uint64_t lo=Rand(random),hi=Rand(random);actual.cpu.v[r]=__uint128_t(lo)|(__uint128_t(hi)<<64);}
      if(trial<16)for(unsigned r=0;r<32;++r)actual.cpu.v[r]=__uint128_t(kVector39Edges[(trial+r*7)%16])|(__uint128_t(kVector39Edges[(trial+r*3+7)%16])<<64);
      actual.cpu.emulated_fpsr=0x12|((trial&1)<<27);expected.cpu=actual.cpu;VectorIrExpected(words,expected);
      ExecuteNative(exec.GetHostCodeAddr(),words,actual);Compare(actual.cpu,expected.cpu);
      for(auto v:actual.cpu.v){hash=(hash^uint64_t(v))*1099511628211ULL;hash=(hash^uint64_t(v>>64))*1099511628211ULL;}
      hash=(hash^actual.cpu.emulated_fpsr)*1099511628211ULL;
    }
    ASSERT_EQ(hash,kVector39Hashes[index])<<index;++index;
  }
  EXPECT_EQ(index,352u);RecordProperty("native_encodings",index);RecordProperty("native_executions",index*256);
}
'''+s[z:]
a=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturationExhausts');z=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturationIgnores',a);c=s[a:z]
c=c.replace('SCOPED_TRACE(test.name);','SCOPED_TRACE(test.name);\n    uint64_t hash=14695981039346656037ULL;',1)
import re
c=re.sub(r'expected.cpu.insn_addr = ToGuestAddr\(words.data\(\)\);\s*for \(unsigned i = 0; i < words.size\(\); \+\+i\) InterpretInsn\(&expected\);','VectorIrExpected(words,expected);',c)
# Use exact source formatted extraction check below.
needle='''      }
  }
  EXPECT_EQ(executions'''
assert needle in c
c=c.replace(needle,'''        hash=(hash^uint64_t(actual.cpu.v[0]))*1099511628211ULL;
        hash=(hash^uint64_t(actual.cpu.v[0]>>64))*1099511628211ULL;
        hash=(hash^actual.cpu.emulated_fpsr)*1099511628211ULL;
      }
    EXPECT_EQ(hash,kVector39ExhaustiveHashes[op]);
  }
  EXPECT_EQ(executions''',1)
assert 'InterpretInsn' not in c
s=s[:a]+c+s[z:]
a=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturationIgnores');z=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturationRecovers',a);c=s[a:z]
c=c.replace('''      expected.cpu.insn_addr = ToGuestAddr(words.data());
      for (unsigned i = 0; i < words.size(); ++i) InterpretInsn(&expected);''','''      VectorIrExpected(words,expected);''',1)
start=c.index('  // The vector result is overwritten');c=c[:start]+'''  for(const std::vector<uint32_t>& words : {std::vector<uint32_t>{0x4e220c20,0x6e201c00,0xd53b4427,0xd503201f},
       std::vector<uint32_t>{0x4e220c20,0xd51b443f,0x7e203820,0xd53b4427}}) {
    MachineCode code;TranslationMetrics metrics;Compile(words,code,metrics);ScopedExecRegion exec(&code);
    ThreadState actual{},expected{};actual.cpu.v[1]=127;actual.cpu.v[2]=1;actual.cpu.emulated_fpsr=0x12;
    expected.cpu=actual.cpu;VectorIrExpected(words,expected);ExecuteNative(exec.GetHostCodeAddr(),words,actual);
    Compare(actual.cpu,expected.cpu);EXPECT_EQ(actual.cpu.emulated_fpsr,0x08000000u|(words[1]==0x6e201c00?0x12:0));
  }
}
'''
# Second USQADD b0,b1 after SQADD b0=127+127 unsigned no saturation -> clear.
c=c.replace('EXPECT_EQ(actual.cpu.emulated_fpsr,0x08000000u|(words[1]==0x6e201c00?0x12:0));','EXPECT_EQ(actual.cpu.emulated_fpsr,words[1]==0x6e201c00?0x08000012u:0u);')
assert 'InterpretInsn' not in c;s=s[:a]+c+s[z:]
a=s.index('TEST(UnifiedNativeTest, IntegerVectorSaturationRecovers');c=s[a:]
c=c.replace('''  expected.cpu.insn_addr = ToGuestAddr(words.data());
  for (unsigned i = 0; i < 48; ++i) InterpretInsn(&expected);''','''  std::vector<uint32_t> prefix(words.begin(),words.begin()+48);
  VectorIrExpected(prefix,expected);
  expected.cpu.insn_addr=ToGuestAddr(words.data()+48);''',1);assert 'InterpretInsn' not in c;s=s[:a]+c
p.write_text(s)
