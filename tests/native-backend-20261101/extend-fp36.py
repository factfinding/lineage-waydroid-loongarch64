from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 18','kSemanticVersion = 19').replace('  bool conditional = false;','  bool reduction = false;  // Pairwise tree over four S lanes, producing one S result.\n  bool conditional = false;');p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('  kVectorCopy,','  kVectorCopy,\n  kVectorImmediate,')
marker='  const bool from_general =';assert s.count(marker)==1
s=s.replace(marker,'''  // FP bit transfers have no numerical conversion or FP status effects.
  const uint32_t move = code & 0xfffffc00u;
  if (move == 0x1e204000u || move == 0x1e604000u || move == 0x1ee04000u ||
      move == 0x1e270000u || move == 0x9e670000u || move == 0x1e260000u ||
      move == 0x9e660000u || move == 0x9eaf0000u || move == 0x9eae0000u) {
    const bool high = move == 0x9eaf0000u || move == 0x9eae0000u;
    const bool to_general = move == 0x1e260000u || move == 0x9e660000u || move == 0x9eae0000u;
    const bool from_general = move == 0x1e270000u || move == 0x9e670000u || move == 0x9eaf0000u;
    const unsigned bits = move == 0x1ee04000u ? 16 : (code & (1u << 22)) || high ? 64 : 32;
    return Decoded{.kind = Kind::kVectorCopy, .immediate = bits,
                   .rd = code & 31, .rn = (code >> 5) & 31, .width = high ? 128u : 64u,
                   .shift = high ? 1u : 0u,
                   .opcode = to_general ? 4u : from_general ? (high ? 2u : 7u) : 6u,
                   .vector = !to_general};
  }
  const bool scalar_immediate = (code & 0xff201fe0u) == 0x1e201000u && ((code >> 22) & 3) != 2;
  const bool vector_immediate = (code & 0xbff8fc00u) == 0x0f00f400u ||
                                (code & 0xfff8fc00u) == 0x6f00f400u;
  if (scalar_immediate || vector_immediate) {
    const unsigned bits = scalar_immediate ? (((code >> 22) & 3) == 3 ? 16 : code & (1u << 22) ? 64 : 32)
                                           : code & (1u << 29) ? 64 : 32;
    const unsigned imm8 = scalar_immediate ? (code >> 13) & 255
                                           : (((code >> 16) & 7) << 5) | ((code >> 5) & 31);
    const unsigned frac = bits == 16 ? 10 : bits == 32 ? 23 : 52, exponent_bits = bits - frac - 1;
    const uint64_t b = (imm8 >> 6) & 1;
    const uint64_t exponent = ((1 - b) << (exponent_bits - 1)) |
                              ((b ? (uint64_t{1} << (exponent_bits - 3)) - 1 : 0) << 2) |
                              ((imm8 >> 4) & 3);
    const uint64_t value = (uint64_t{imm8 >> 7} << (bits - 1)) | (exponent << frac) |
                            (uint64_t{imm8 & 15} << (frac - 4));
    return Decoded{.kind = Kind::kVectorImmediate, .immediate = value, .rd = code & 31,
                   .width = scalar_immediate || !(code & (1u << 30)) ? 64u : 128u,
                   .bytes = scalar_immediate ? 64u : bits, .vector = true};
  }
  const uint32_t reduce = code & 0xfffffc00u, pair = code & 0xffbffc00u;
  if (reduce == 0x6e30f800u || reduce == 0x6eb0f800u || reduce == 0x6e30c800u || reduce == 0x6eb0c800u ||
      pair == 0x7e30f800u || pair == 0x7eb0f800u || pair == 0x7e30c800u || pair == 0x7eb0c800u) {
    FpDescriptor f;
    f.operation = code & (1u << 23) ? (code & (1u << 12) ? FpOperation::kMin : FpOperation::kMinNum)
                                    : (code & (1u << 12) ? FpOperation::kMax : FpOperation::kMaxNum);
    f.reduction = !(code & (1u << 28));
    f.pair = !f.reduction;
    return Decoded{.kind = Kind::kFloat, .rd = code & 31, .rn = (code >> 5) & 31,
                   .width = code & (1u << 22) ? 64u : 32u, .vector = true, .fp = f};
  }
'''+marker)
s=s.replace('      } else if (d.kind == Kind::kVectorCopy) {','''      } else if (d.kind == Kind::kVectorImmediate) {
        result = emit(Node{.op = Op::kVectorSplat,
                           .inputs = {constant(d.immediate, at), kInvalid, kInvalid},
                           .pc = at, .immediate = d.bytes, .width = uint8_t(d.width)});
      } else if (d.kind == Kind::kVectorCopy) {''')
s=s.replace('d.opcode == 1 || d.opcode == 2\n', 'd.opcode == 1 || d.opcode == 2 || d.opcode == 7\n')
s=s.replace('} else if (d.opcode == 6) {','''} else if (d.opcode == 6 || d.opcode == 7) {
          if (d.opcode == 7 && d.immediate < 64)
            input = imm(Op::kAnd, input, (uint64_t{1} << d.immediate) - 1);''')
marker='        if (f.operation == FpOperation::kCompareFlags) {'
s=s.replace(marker,'''        if (f.reduction && (n.width != 32 || f.lanes != 1 || f.general || f.from_general ||
                             f.pair || f.indexed || f.zero || f.absolute || f.uns || f.exact ||
                             f.rounding || f.fractional || f.negate_addend || f.conditional ||
                             (f.operation != FpOperation::kMin && f.operation != FpOperation::kMax &&
                              f.operation != FpOperation::kMinNum && f.operation != FpOperation::kMaxNum)))
          return "invalid FP reduction";
'''+marker);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();s=s.replace('for (unsigned i = 0; i < body.descriptor.lanes; ++i)', 'for (unsigned i = 0; i < (body.descriptor.reduction ? 3u : body.descriptor.lanes); ++i)')
s=s.replace('''      if (body.descriptor.pair) {''','''      if (body.descriptor.reduction) {
        const V source = i < 2 ? A::vr9 : A::vr12;
        const unsigned first = i < 2 ? 2 * i : 0;
        lane(source, first, A::t0);
        lane(source, first + 1, A::t1);
      } else if (body.descriptor.pair) {''')
s=s.replace('''      if (width == 64 || x.general)
        as_.Vinsgr2vrD''','''      if (body.descriptor.reduction && i == 2) {
        as_.VxorV(A::vr12, A::vr12, A::vr12);
        as_.Vinsgr2vrW(A::vr12, A::t0, 0);
      } else if (width == 64 || x.general)
        as_.Vinsgr2vrD''');p.write_text(s)
