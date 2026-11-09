from pathlib import Path
p=Path(__file__).parent/'source/runtime/arm64/aot/mapped_aot_test.cc'
s=p.read_text(); a=s.index('TEST_F(MappedAotTest, UnifiedNativeIntegerExtensionRelocatesAndRecovers)'); b=s.index('TEST_F(MappedAotTest, ArtifactSurvivesFreshExecAndAslr)',a)
t=s[a:b].replace('UnifiedNativeIntegerExtensionRelocatesAndRecovers','UnifiedNativeFlagsRelocateAndRecover')
t=t.replace('0xca010000, 0x93c01c03, 0x38a9c942, 0x91000400','0xab010002, 0x9a812003, 0xf940015f, 0xeb00001f')
t=t.replace('normal.cpu.x[0] = 0x100;', 'normal.cpu.x[0] = UINT64_MAX;')
t=t.replace('normal.cpu.x[10] = ToGuestAddr(&memory);','normal.cpu.x[10] = ToGuestAddr(&memory);\n  normal.cpu.cached_fpcr = 0x1000000;\n  normal.cpu.emulated_fpsr = 0x8000002;')
t=t.replace('EXPECT_EQ(normal.cpu.x[0], 258u);','EXPECT_EQ(normal.cpu.x[0], UINT64_MAX);\n  EXPECT_EQ(normal.cpu.flags, 6u);\n  EXPECT_EQ(normal.cpu.cached_fpcr, 0x1000000u);\n  EXPECT_EQ(normal.cpu.emulated_fpsr, 0x8000002u);')
t=t.replace('EXPECT_EQ(normal.cpu.x[3], 0x0200000000000002ULL);','EXPECT_EQ(normal.cpu.x[3], UINT64_MAX);').replace('EXPECT_EQ(normal.cpu.x[2], uint64_t(-128));','EXPECT_EQ(normal.cpu.x[2], 0u);')
t=t.replace('fault.cpu.x[0] = 100;','fault.cpu.x[0] = 0x7fffffffffffffffULL;').replace('fault.cpu.x[1] = 200;','fault.cpu.x[1] = 1;')
t=t.replace('fault.cpu.x[10] = ToGuestAddr(maps_[0]);','fault.cpu.x[10] = ToGuestAddr(maps_[0]);\n  fault.cpu.cached_fpcr = 0x1000000;\n  fault.cpu.emulated_fpsr = 0x8000002;')
a2=t.index('  EXPECT_EQ(fault.cpu.x[0],'); b2=t.index('  EXPECT_EQ(fault.cpu.insn_addr',a2)
t=t[:a2]+'''  EXPECT_EQ(fault.cpu.x[0], 0x7fffffffffffffffULL);
  EXPECT_EQ(fault.cpu.x[1], 1u);
  EXPECT_EQ(fault.cpu.x[2], 0x8000000000000000ULL);
  EXPECT_EQ(fault.cpu.x[3], 1u);
  EXPECT_EQ(fault.cpu.flags, 9u);
  EXPECT_EQ(fault.cpu.cached_fpcr, 0x1000000u);
  EXPECT_EQ(fault.cpu.emulated_fpsr, 0x8000002u);
'''+t[b2:]
s=s[:b]+t+s[b:];p.write_text(s)
p=Path(__file__).parent/'source/optimizing_translator/include/berberis/optimizing_translator/region_ir.h'
s=p.read_text().replace('// Explicit integer subset: MOVN/Z/K, non-flag ADD/SUB and logical operations,\n// immediate/variable shifts, bitfields/EXTR, MADD/MSUB, ordinary signed/unsigned\n// integer memory including register offsets, and B/CBZ/CBNZ.', '// Explicit integer subset: MOVN/Z/K, ADD/SUB/ADC/SBC and logical operations\n// including flags/extended operands, conditional select/compare, shifts,\n// bitfields/EXTR, MADD/MSUB, ordinary signed/unsigned integer memory including\n// register offsets, B/CBZ/CBNZ/B.cond/TBZ/TBNZ.');p.write_text(s)
