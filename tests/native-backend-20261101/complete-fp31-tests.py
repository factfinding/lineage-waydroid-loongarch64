from remote import *
import json
for src,dst in [('unified_fp31_oracle.inc','source/runtime/arm64/unified_fp31_oracle.inc'),('work/report.json','evidence/oracle31-report.json'),('work/provenance.json','evidence/oracle31-provenance.json')]:
 data=subprocess.check_output(SSH+['cat '+LOG+'/oracle31/'+src]);(BASE/dst).write_bytes(data)
p=BASE/'files.json';files=json.loads(p.read_text());name='runtime/arm64/unified_fp31_oracle.inc'
if name not in files:files.append(name)
p.write_text(json.dumps(files,indent=2)+'\n')
p=BASE/'source/runtime/arm64/aot/mapped_aot_test.cc';s=p.read_text();marker='TEST_F(MappedAotTest, UnifiedNativeEstimateTableAddressRelocates)'
assert 'UnifiedNativeScalarFusedSignsAndDivideRelocate' not in s
s=s.replace(marker,'''TEST_F(MappedAotTest, UnifiedNativeScalarFusedSignsAndDivideRelocate) {
  // Four distinct fused sign combinations share inputs but not semantic routines.
  // A subsequent divide by zero must update FPSR while preserving their results.
  const uint32_t words[]{0x1f420c20, 0x1f428c24, 0x1f620c27, 0x1f628c2b,
                         0x1e6618a8, 0xd53b4429, 0x14000001};
  ASSERT_TRUE(aot::WriteAt(source_, words, sizeof(words), 4096));
  params_.enable_unified_native = true;
  BuildUnified(words);
  for (unsigned i = 0; i < 2; ++i) {
    auto image = MappedAotImage::Open(output_, source_, params_, &error_);
    ASSERT_NE(image, nullptr) << error_;
    HostCodePiece code{};
    size_t coverage = 0;
    ASSERT_TRUE(image->Lookup(4096, Pc(i), &code, &coverage));
    ThreadState state{};
    state.cpu.v[1] = 0x3ff0000000000000ULL;
    state.cpu.v[2] = 0x4000000000000000ULL;
    state.cpu.v[3] = 0x4008000000000000ULL;
    state.cpu.v[5] = 0x3ff0000000000000ULL;
    state.cpu.emulated_fpsr = 0x08000000;
    Run(code, Pc(i), state);
    const unsigned regs[]{0,4,7,11,8};
    const uint64_t values[]{0x4014000000000000ULL,0x3ff0000000000000ULL,
        0xc014000000000000ULL,0xbff0000000000000ULL,0x7ff0000000000000ULL};
    for (unsigned r = 0; r < 5; ++r) {
      EXPECT_EQ(uint64_t(state.cpu.v[regs[r]]), values[r]);
      EXPECT_EQ(uint64_t(state.cpu.v[regs[r]] >> 64), 0u);
    }
    EXPECT_EQ(state.cpu.x[9], 0x08000002u);
    EXPECT_EQ(state.cpu.emulated_fpsr, 0x08000002u);
    EXPECT_EQ(state.cpu.insn_addr, Pc(i) + sizeof(words));
  }
}

'''+marker);p.write_text(s)
p=BASE/'portable_sanitize_fp.cc';s=p.read_text().replace('uint64_t random=','const std::array<uint32_t,4> fused_words{0x1f420c20,0x1f628c24,0x1e6618a4,0xf9400020};\n auto fused=BuildArm64Region(fused_words,0x4000);assert(fused.region&&!Verify(*fused.region));\n uint64_t random=');s=s.replace('i%4==0?*b.region:i%4==1?*vectors.region:i%4==2?*fp.region:*control.region','i%5==0?*b.region:i%5==1?*vectors.region:i%5==2?*fp.region:i%5==3?*control.region:*fused.region').replace('next()%25','next()%26').replace('case 24:n.fp.fractional=next();break;','case 24:n.fp.fractional=next();break;\n   case 25:n.fp.negate_addend=next()%2;break;');p.write_text(s)
p=BASE/'generate-fp31-oracle.py';s=p.read_text().replace('Independently assemble and execute all S/D vector FCVTZS/FCVTZU forms.','Independently assemble and execute scalar fused and S/D divide special-value cubes.');p.write_text(s)
