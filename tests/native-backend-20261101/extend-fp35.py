from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text();assert 'kSemanticVersion = 17' in s;p.write_text(s.replace('kSemanticVersion = 17','kSemanticVersion = 18'))
p=b/'optimizing_translator/region_ir.cc';s=p.read_text();marker='  auto fp = arm64::DecodeMathFp(code);';assert s.count(marker)==1
s=s.replace(marker,'''  const bool fixed_to_general = (code & 0x7fbe0000u) == 0x1e180000u;
  const bool fixed_to_vector = (code & 0x8f80fc00u) == 0x0f00fc00u && ((code >> 19) & 12);
  if (fixed_to_general || fixed_to_vector) {
    const unsigned width = code & (1u << 22) ? 64 : 32;
    const bool scalar = code & (1u << 28), q = code & (1u << 30);
    if (fixed_to_general ? ((code >> 22) & 3) >= 2 : ((scalar || width == 64) && !q))
      return std::nullopt;
    FpDescriptor f;
    f.operation = FpOperation::kToInt;
    f.general = fixed_to_general;
    f.int_width = fixed_to_general ? (code >> 31 ? 64 : 32) : width;
    f.fractional = fixed_to_general ? 64 - ((code >> 10) & 63)
                                    : 2 * width - ((code >> 16) & 127);
    if (f.fractional > f.int_width) return std::nullopt;
    f.rounding = 3;
    f.uns = code & (1u << (fixed_to_general ? 16 : 29));
    f.lanes = fixed_to_general || scalar ? 1 : (q ? 128 : 64) / width;
    return Decoded{.kind = Kind::kFloat,
                   .rd = code & 31, .rn = (code >> 5) & 31, .width = width,
                   .vector = !fixed_to_general, .fp = f};
  }
'''+marker)
s=s.replace('(f.fractional && f.operation != FpOperation::kFromInt) ||\n            f.fractional > (f.from_general ? f.int_width : n.width)', '''(f.fractional && f.operation != FpOperation::kFromInt &&
             (f.operation != FpOperation::kToInt || f.rounding != 3)) ||
            f.fractional > ((f.from_general || f.operation == FpOperation::kToInt) ? f.int_width : n.width) ||
            (f.operation == FpOperation::kToInt && !f.general && f.int_width != n.width)''')
p.write_text(s)
p=b/'lite_translator/include/berberis/lite_translator/precise_fp_lane.h';s=p.read_text();marker='  void MathFpToInt(const MathFpInsn& x) {';assert s.count(marker)==1
s=s.replace(marker,'''  // Fixed-point conversion truncates the mathematically scaled significand.
  // Do not scale in host FP: overflow there would raise spurious OFC/IXC and
  // may hide whether conversion itself saturates. Input FZ was handled above.
  void MathFpFixedToInt(const MathFpInsn& x) {
    const unsigned width = x.width, frac = width == 64 ? 52 : 23, bias = width == 64 ? 1023 : 127;
    auto* nan = as_.MakeLabel();
    auto* tiny = as_.MakeLabel();
    auto* left = as_.MakeLabel();
    auto* bounds = as_.MakeLabel();
    auto* overflow = as_.MakeLabel();
    auto* valid = as_.MakeLabel();
    auto* negative = as_.MakeLabel();
    auto* flags = as_.MakeLabel();
    auto* done = as_.MakeLabel();
    as_.SrliD(Assembler::t2, Assembler::t0, width - 1);
    as_.BstrpickD(Assembler::t1, Assembler::t0, width - 2, 0);
    as_.Move(Assembler::t8, Assembler::zero);
    as_.Move(Assembler::t0, Assembler::zero);
    as_.Beqz(Assembler::t1, *done);
    as_.LiOptimized(Assembler::t3, width == 64 ? 0x7ff0000000000000ULL : 0x7f800000);
    as_.Bltu(Assembler::t3, Assembler::t1, *nan);
    as_.SrliD(Assembler::t3, Assembler::t1, frac);
    as_.AddiD(Assembler::t3, Assembler::t3, int(x.fractional) - int(bias));
    as_.Blt(Assembler::t3, Assembler::zero, *tiny);
    as_.LiOptimized(Assembler::t4, 64);
    as_.Bgeu(Assembler::t3, Assembler::t4, *overflow);
    as_.BstrpickD(Assembler::t0, Assembler::t1, frac - 1, 0);
    as_.LiOptimized(Assembler::t4, uint64_t{1} << frac);
    as_.Or(Assembler::t0, Assembler::t0, Assembler::t4);
    as_.AddiD(Assembler::t3, Assembler::t3, -int(frac));
    as_.Bge(Assembler::t3, Assembler::zero, *left);
    as_.SubD(Assembler::t3, Assembler::zero, Assembler::t3);
    as_.SrlD(Assembler::t1, Assembler::t0, Assembler::t3);
    as_.SllD(Assembler::t4, Assembler::t1, Assembler::t3);
    as_.Xor(Assembler::t8, Assembler::t0, Assembler::t4);
    as_.Sltu(Assembler::t8, Assembler::zero, Assembler::t8);
    as_.Move(Assembler::t0, Assembler::t1);
    as_.B(*bounds);
    as_.Bind(left);
    as_.SllD(Assembler::t0, Assembler::t0, Assembler::t3);
    as_.Bind(bounds);
    if (x.uns) {
      as_.Bnez(Assembler::t2, *overflow);
      if (x.int_width == 32) {
        as_.LiOptimized(Assembler::t4, UINT32_MAX);
        as_.Bltu(Assembler::t4, Assembler::t0, *overflow);
      }
    } else {
      as_.LiOptimized(Assembler::t4, uint64_t{1} << (x.int_width - 1));
      as_.Bnez(Assembler::t2, *negative);
      as_.Bgeu(Assembler::t0, Assembler::t4, *overflow);
      as_.B(*valid);
      as_.Bind(negative);
      as_.Bltu(Assembler::t4, Assembler::t0, *overflow);
      as_.SubD(Assembler::t0, Assembler::zero, Assembler::t0);
    }
    as_.Bind(valid);
    as_.Bind(flags);
    as_.SlliD(Assembler::t8, Assembler::t8, 4);
    as_.Or(Assembler::t7, Assembler::t7, Assembler::t8);
    as_.B(*done);
    as_.Bind(tiny);
    as_.LiOptimized(Assembler::t8, 1);
    as_.B(*flags);
    as_.Bind(overflow);
    as_.Ori(Assembler::t7, Assembler::t7, 1);
    auto* negative_bound = as_.MakeLabel();
    as_.Bnez(Assembler::t2, *negative_bound);
    as_.LiOptimized(Assembler::t0, x.uns ? (x.int_width == 64 ? UINT64_MAX : UINT32_MAX)
                                        : (uint64_t{1} << (x.int_width - 1)) - 1);
    as_.B(*done);
    as_.Bind(negative_bound);
    as_.LiOptimized(Assembler::t0, x.uns ? 0 : uint64_t{1} << (x.int_width - 1));
    as_.B(*done);
    as_.Bind(nan);
    as_.Ori(Assembler::t7, Assembler::t7, 1);
    as_.Move(Assembler::t0, Assembler::zero);
    as_.Bind(done);
    if (x.int_width == 32) ZeroExtend32(Assembler::t0);
  }
  void MathFpToInt(const MathFpInsn& x) {
    if (x.fractional) {
      MathFpFixedToInt(x);
      return;
    }''');p.write_text(s)
