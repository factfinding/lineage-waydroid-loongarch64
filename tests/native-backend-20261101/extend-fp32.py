from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 14','kSemanticVersion = 15').replace('bool negate_addend = false;','bool negate_addend = false;\n  bool from_general = false;  // Integer operand comes from a W/X register, lifted to V128.');assert 'from_general' in s;p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text();marker='  auto fp = arm64::DecodeMathFp(code);';assert marker in s
s=s.replace(marker,'''  const bool from_general = (code & 0x7fbefc00u) == 0x1e220000u;
  const bool fixed_from_general = (code & 0x7fbe0000u) == 0x1e020000u;
  if ((from_general || fixed_from_general) && ((code >> 22) & 3) < 2) {
    const unsigned integer_width = code >> 31 ? 64 : 32;
    const unsigned fractional = fixed_from_general ? 64 - ((code >> 10) & 63) : 0;
    if (fractional > integer_width) return std::nullopt;
    FpDescriptor descriptor;
    descriptor.operation = FpOperation::kFromInt;
    descriptor.uns = code & (1u << 16);
    descriptor.int_width = integer_width;
    descriptor.fractional = fractional;
    descriptor.from_general = true;
    return Decoded{.kind = Kind::kFloat,
                   .rd = code & 31, .rn = (code >> 5) & 31,
                   .width = code & (1u << 22) ? 64u : 32u,
                   .vector = true, .fp = descriptor};
  }
'''+marker)
old='''        result = emit(Node{.op = Op::kFloat,
                           .inputs = {state[32 + d.rn], state[32 + d.rm], state[32 + d.ra]},'''
new='''        ValueId first = state[32 + d.rn];
        if (d.fp.from_general) {
          // Explicit bit transfer gives the FP node a normal allocated vector
          // value; XZR remains zero and never aliases SP or V31.
          first = emit(Node{.op = Op::kVectorSplat,
                            .inputs = {read(d.rn, false, at), kInvalid, kInvalid},
                            .pc = at, .immediate = 64, .width = 64});
        }
        result = emit(Node{.op = Op::kFloat,
                           .inputs = {first, state[32 + d.rm], state[32 + d.ra]},'''
assert old in s;s=s.replace(old,new)
s=s.replace('(f.fractional && f.operation != FpOperation::kFromInt) || f.fractional > n.width)', '(f.fractional && f.operation != FpOperation::kFromInt) ||\n            f.fractional > (f.from_general ? f.int_width : n.width))')
marker='        if (f.negate_addend &&';s=s.replace(marker,'''        if (f.from_general && (f.operation != FpOperation::kFromInt || f.lanes != 1 ||
                               f.general || f.indexed || f.pair || f.negate_addend))
          return "invalid general integer FP source";
'''+marker);p.write_text(s)
p=b/'lite_translator/include/berberis/lite_translator/precise_fp_lane.h';s=p.read_text();marker='\n private:\n  void EmitArithmetic'
s=s.replace(marker,'''
  void EmitFromGeneral(unsigned width, unsigned integer_width, bool uns, unsigned fractional) {
    MathFpInsn x;
    x.op = MathFpOp::kFromInt;
    x.width = width;
    x.int_width = integer_width;
    x.uns = uns;
    x.fractional = fractional;
    EmitArithmetic(x, false, true);
  }
 private:
  void EmitArithmetic''',1)
s=s.replace('void EmitArithmetic(const MathFpInsn& x, bool divide)', 'void EmitArithmetic(const MathFpInsn& x, bool divide, bool from_general = false)')
a=s.index('    if (op == MathFpOp::kFromInt) {');z=s.index('      MathFpCause();\n      as_.Bind(converted);',a)
s=s[:a]+'''    if (op == MathFpOp::kFromInt) {
      auto* ordinary = as_.MakeLabel();
      auto* converted = as_.MakeLabel();
      const unsigned integer_width = from_general ? x.int_width : width;
      auto convert = [&] {
        as_.Movgr2frD(Assembler::vr0, Assembler::t0);
        width == 64 ? as_.FfintDL(Assembler::vr0, Assembler::vr0)
                    : as_.FfintSL(Assembler::vr0, Assembler::vr0);
      };
      if (integer_width == 32) {
        if (x.uns) ZeroExtend32(Assembler::t0);
        else {
          as_.SlliD(Assembler::t0, Assembler::t0, 32);
          as_.SraiD(Assembler::t0, Assembler::t0, 32);
        }
        convert();
      } else {
        if (x.uns) {
          as_.SrliD(Assembler::t3, Assembler::t0, 63);
          as_.Beqz(Assembler::t3, *ordinary);
          // Right shift with sticky low bit preserves the rounding decision
          // for both S and D. Doubling the converted result is exact.
          as_.Andi(Assembler::t3, Assembler::t0, 1);
          as_.SrliD(Assembler::t0, Assembler::t0, 1);
          as_.Or(Assembler::t0, Assembler::t0, Assembler::t3);
          convert();
          MathFpCause();
          width == 64 ? as_.FaddD(Assembler::vr0, Assembler::vr0, Assembler::vr0)
                      : as_.FaddS(Assembler::vr0, Assembler::vr0, Assembler::vr0);
          as_.B(*converted);
        }
        as_.Bind(ordinary);
        convert();
      }
''' + s[z:];p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();s=s.replace('''        lane(A::vr9, i, A::t0);
        if (body.descriptor.zero)''','''        if (body.descriptor.from_general) as_.Movfr2grD(A::t0, A::vr9);
        else lane(A::vr9, i, A::t0);
        if (body.descriptor.zero)''')
s=s.replace('''      if (body.descriptor.operation == FpOperation::kDiv)
        precise.EmitDivide(width);''','''      if (body.descriptor.from_general)
        precise.EmitFromGeneral(width, body.descriptor.int_width, body.descriptor.uns,
                                body.descriptor.fractional);
      else if (body.descriptor.operation == FpOperation::kDiv)
        precise.EmitDivide(width);''');p.write_text(s)
