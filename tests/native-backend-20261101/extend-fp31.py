from pathlib import Path
root=Path(__file__).parent/'source'
p=root/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('  kFromInt\n','  kFromInt,\n  kDiv\n').replace('uint8_t rounding = 0, int_width = 32, fractional = 0;','uint8_t rounding = 0, int_width = 32, fractional = 0;\n  bool negate_addend = false;').replace('kSemanticVersion = 13','kSemanticVersion = 14');assert 'kDiv\n' in s;p.write_text(s)
p=root/'optimizing_translator/region_ir.cc';s=p.read_text();a='  auto fp = arm64::DecodeMathFp(code);';assert a in s
s=s.replace(a,'''  // A64 fused scalar family: FPNeg applies to operands before FPMulAdd,
  // including their NaN sign/payload. Ra is an independent vector source.
  if ((code & 0xff000000u) == 0x1f000000u && ((code >> 22) & 3) < 2) {
    const bool negate_addend = code & (1u << 21);
    const bool negate_multiplicand = negate_addend != bool(code & (1u << 15));
    FpDescriptor descriptor;
    descriptor.operation = negate_multiplicand ? FpOperation::kFms : FpOperation::kFma;
    descriptor.negate_addend = negate_addend;
    return Decoded{.kind = Kind::kFloat, .rd = code & 31, .rn = (code >> 5) & 31,
        .rm = (code >> 16) & 31, .width = (code & (1u << 22)) ? 64u : 32u,
        .ra = (code >> 10) & 31, .vector = true, .fp = descriptor};
  }
  if (((code & 0xff20fc00u) == 0x1e201800u && ((code >> 22) & 3) < 2) ||
      ((code & 0xbfa0fc00u) == 0x2e20fc00u &&
       (!(code & (1u << 22)) || (code & (1u << 30))))) {
    const unsigned width = code & (1u << 22) ? 64 : 32;
    const unsigned lanes = code & (1u << 28) ? 1 : (code & (1u << 30) ? 128 : 64) / width;
    return Decoded{.kind = Kind::kFloat, .rd = code & 31, .rn = (code >> 5) & 31,
        .rm = (code >> 16) & 31, .width = width, .ra = code & 31, .vector = true,
        .fp = {FpOperation::kDiv, uint8_t(lanes)}};
  }
'''+a)
s=s.replace('// Scalar S/D binary operations. Division and FP16 are not admitted here.','// Remaining scalar S/D binary operations. Division is decoded above; FP16 is excluded.')
s=s.replace('                   .width = fp.width,\n                   .vector', '                   .width = fp.width,\n                   .ra = fp.rd,\n                   .vector')
s=s.replace('.inputs = {state[32 + d.rn], state[32 + d.rm], state[32 + d.rd]}', '.inputs = {state[32 + d.rn], state[32 + d.rm], state[32 + d.ra]}')
s=s.replace('f.operation > FpOperation::kFromInt', 'f.operation > FpOperation::kDiv')
a='        if (n.fpcr_in != fp_control)';assert a in s
s=s.replace(a,'''        if (f.negate_addend && (f.lanes != 1 || f.indexed || f.pair || f.general ||
             (f.operation != FpOperation::kFma && f.operation != FpOperation::kFms)))
          return "invalid fused addend negation";
'''+a);p.write_text(s)
p=root/'lite_translator/include/berberis/lite_translator/precise_fp_lane.h';s=p.read_text();a='  void Emit(const MathFpInsn& x) {\n    CHECK(Supports(x.op));';assert a in s
s=s.replace(a,'''  void Emit(const MathFpInsn& x) { EmitArithmetic(x, false); }
  void EmitDivide(unsigned width) {
    MathFpInsn x;
    x.op = MathFpOp::kMul; // Binary classification and shared NaN/tininess handling.
    x.width = width;
    EmitArithmetic(x, true);
  }
 private:
  void EmitArithmetic(const MathFpInsn& x, bool divide) {
    CHECK(Supports(x.op));
    CHECK(!divide || x.op == MathFpOp::kMul);''')
a='''            width == 64 ? as_.FmulD(Assembler::vr0, Assembler::vr0, Assembler::vr1)
                        : as_.FmulS(Assembler::vr0, Assembler::vr0, Assembler::vr1);''';assert a in s
s=s.replace(a,'''            if (divide)
              width == 64 ? as_.FdivD(Assembler::vr0, Assembler::vr0, Assembler::vr1)
                          : as_.FdivS(Assembler::vr0, Assembler::vr0, Assembler::vr1);
            else
'''+a,1);p.write_text(s)
p=root/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();a='      case FpOperation::kMul:';assert a in s;s=s.replace(a,'      case FpOperation::kDiv:\n'+a,1)
a='''      PreciseFpLane(as_, [&](R reg, uint64_t address) {
        Reference(reg, address, CodeReferenceKind::kHostAddress, address);
      }).Emit(x);''';assert a in s
s=s.replace(a,'''      if (body.descriptor.negate_addend) {
        as_.LiOptimized(A::t3, uint64_t{1} << (width - 1));
        as_.Xor(A::t2, A::t2, A::t3);
      }
      PreciseFpLane precise(as_, [&](R reg, uint64_t address) {
        Reference(reg, address, CodeReferenceKind::kHostAddress, address);
      });
      if (body.descriptor.operation == FpOperation::kDiv) precise.EmitDivide(width);
      else precise.Emit(x);''');p.write_text(s)
print('Scalar fused operands and S/D division connected; IR v14')
