from pathlib import Path
b=Path(__file__).parent/'source'
h=b/'lite_translator/include/berberis/lite_translator/precise_fp_lane.h'
p=b/'lite_translator/arm64_to_loongarch64/lite_translate_region.cc';s=p.read_text()
def take(start,end):
 global s
 a=s.index(start);z=s.index(end,a);return s[a:z],a,z
half,a,z=take('  void HalfWidenLane() {','  // These leaf bodies own arithmetic only.')
s=s[:a]+'''  void HalfWidenLane() { PreciseFpLane(as_, {}).HalfWidenLane(32); }
  void HalfNarrowLane() { PreciseFpLane(as_, {}).HalfNarrowLane(32); }

'''+s[z:]
unary,a,z=take('  void EmitUnaryFpLane(unsigned input_width','  bool TranslateUnaryFp(uint32_t insn)')
s=s[:a]+'''  void EmitUnaryFpLane(unsigned input_width, unsigned output_width, bool square_root) {
    PreciseFpLane(as_, {}).EmitUnaryFpLane(input_width, output_width, square_root);
  }

'''+s[z:];p.write_text(s)
# Generalize exact half conversion directly to S or D, avoiding double rounding.
w,z=half.split('  void HalfNarrowLane()',1)
w=w.replace('void HalfWidenLane() {','void HalfWidenLane(unsigned output_width) {\n    const unsigned frac = output_width == 64 ? 52 : 23, bias = output_width == 64 ? 1023 : 127;\n    const uint64_t inf = output_width == 64 ? 0x7ff0000000000000ULL : 0x7f800000;')
w=w.replace('Assembler::t5, 31)', 'Assembler::t5, output_width - 1)').replace('Assembler::t0, 0x7f800000)', 'Assembler::t0, inf)').replace('Assembler::t2, 13)', 'Assembler::t2, frac - 10)').replace('Assembler::t0, 0x7fc00000)', 'Assembler::t0, inf | (uint64_t{1} << (frac - 1)))').replace('Assembler::t1, 112)', 'Assembler::t1, bias - 15)').replace('Assembler::t1, 113)', 'Assembler::t1, bias - 14)').replace('Assembler::t1, 23)', 'Assembler::t1, frac)')
z='  void HalfNarrowLane(unsigned input_width)'+z
z=z.replace(' {\n    MathFpFlushInput(Assembler::t0, 32);',' {\n    const unsigned frac = input_width == 64 ? 52 : 23, bias = input_width == 64 ? 1023 : 127;\n    MathFpFlushInput(Assembler::t0, input_width);',1)
z=z.replace('Assembler::t0, 31, 31)', 'Assembler::t0, input_width - 1, input_width - 1)').replace('Assembler::t0, 30, 0)', 'Assembler::t0, input_width - 2, 0)').replace('Assembler::t3, 0x7f800000)', 'Assembler::t3, input_width == 64 ? 0x7ff0000000000000ULL : 0x7f800000)').replace('Assembler::t0, 22, 22)', 'Assembler::t0, frac - 1, frac - 1)').replace('Assembler::t0, 22, 13)', 'Assembler::t0, frac - 1, frac - 10)').replace('Assembler::t1, 23)', 'Assembler::t1, frac)').replace('Assembler::t1, 22, 0)', 'Assembler::t1, frac - 1, 0)').replace('Assembler::t3, 0x800000)', 'Assembler::t3, uint64_t{1} << frac)').replace('Assembler::t3, 113)', 'Assembler::t3, bias - 14)').replace('Assembler::t3, 126)', 'Assembler::t3, bias + frac - 24)').replace('Assembler::t2, -112)', 'Assembler::t2, 15 - int(bias))').replace('Assembler::t3, 13)', 'Assembler::t3, frac - 10)').replace('Assembler::t3, 0x38800000)', 'Assembler::t3, uint64_t{bias - 14} << frac)')
hs=h.read_text();pos=hs.index(' private:\n  void EmitArithmetic');hs=hs[:pos]+w+z+unary+hs[pos:];h.write_text(hs)
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('  kDiv\n','  kDiv,\n  kConvert\n').replace('  bool operator==(const FpDescriptor&)', '  uint8_t output_width = 0;  // Precision conversion only; node width is input precision.\n  bool high = false;         // Narrow into high half, or widen from high half.\n  bool operator==(const FpDescriptor&)').replace('kSemanticVersion = 15','kSemanticVersion = 16');p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text();marker='  const bool from_general =';i=s.index(marker)
s=s[:i]+'''  constexpr uint32_t scalar_convert[]{0x1e22c000,0x1e624000,0x1e23c000,
                                       0x1e63c000,0x1ee24000,0x1ee2c000};
  constexpr unsigned input_precision[]{32,64,32,64,16,16};
  constexpr unsigned output_precision[]{64,32,16,16,32,64};
  for (unsigned i=0;i<std::size(scalar_convert);++i)
    if ((code & 0xfffffc00u)==scalar_convert[i]) {
      FpDescriptor f; f.operation=FpOperation::kConvert; f.output_width=output_precision[i];
      return Decoded{.kind=Kind::kFloat,.rd=code&31,.rn=(code>>5)&31,
                     .width=input_precision[i],.ra=code&31,.vector=true,.fp=f};
    }
  constexpr uint32_t vector_convert[]{0x0e616800,0x0e617800,0x0e216800,0x0e217800};
  constexpr unsigned vector_input[]{64,32,32,16},vector_output[]{32,64,16,32};
  for(unsigned i=0;i<std::size(vector_convert);++i)
    if ((code & 0xbffffc00u)==vector_convert[i]) {
      FpDescriptor f; f.operation=FpOperation::kConvert; f.output_width=vector_output[i];
      f.lanes=i<2?2:4; f.high=code&(1u<<30);
      return Decoded{.kind=Kind::kFloat,.rd=code&31,.rn=(code>>5)&31,
                     .width=vector_input[i],.ra=code&31,.vector=true,.fp=f};
    }
'''+s[i:]
s=s.replace('} else if (n.width != 32 && n.width != 64)\n', '} else if (n.width != 32 && n.width != 64 &&\n                 !(n.op == Op::kFloat && n.fp.operation == FpOperation::kConvert && n.width == 16))\n')
s=s.replace('f.operation > FpOperation::kDiv','f.operation > FpOperation::kConvert')
marker='        if (f.from_general &&';i=s.index(marker);s=s[:i]+'''        if (f.operation == FpOperation::kConvert) {
          if ((f.output_width != 16 && f.output_width != 32 && f.output_width != 64) ||
              f.output_width == n.width || f.lanes * f.output_width > 128 ||
              f.general || f.from_general || f.indexed || f.pair || f.absolute || f.zero ||
              f.uns || f.exact || f.rounding || f.fractional || f.negate_addend ||
              (f.lanes > 1 && (std::max<unsigned>(n.width,f.output_width) !=
                              2 * std::min<unsigned>(n.width,f.output_width) ||
                               f.lanes * std::max<unsigned>(n.width,f.output_width) != 128)) ||
              (f.high && f.lanes == 1)) return "invalid FP precision conversion";
        } else if (f.output_width || f.high) return "precision fields on other FP operation";
'''+s[i:];p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();s=s.replace('''      case FpOperation::kAbs:
        x.op''','''      case FpOperation::kConvert:
        break;
      case FpOperation::kAbs:
        x.op''',1)
marker='    as_.VxorV(A::vr12, A::vr12, A::vr12);\n    for (unsigned i = 0; i < body.descriptor.lanes; ++i) {'
new='''    const bool conversion = body.descriptor.operation == FpOperation::kConvert;
    const bool narrow = conversion && width > body.descriptor.output_width;
    if (narrow && body.descriptor.high) as_.VorV(A::vr12,A::vr11,A::vr11);
    else as_.VxorV(A::vr12, A::vr12, A::vr12);
    for (unsigned i = 0; i < body.descriptor.lanes; ++i) {
      if (conversion) {
        const unsigned out = body.descriptor.output_width;
        const unsigned input_lane = i + (body.descriptor.high && !narrow ? 64/width : 0);
        as_.VbsrlV(A::vr0,A::vr9,input_lane*(width/8));
        as_.Movfr2grD(A::t0,A::vr0);
        if(width < 64) as_.BstrpickD(A::t0,A::t0,width-1,0);
        PreciseFpLane precise(as_,{});
        if(width==16) precise.HalfWidenLane(out);
        else if(out==16) precise.HalfNarrowLane(width);
        else precise.EmitUnaryFpLane(width,out,false);
        const unsigned output_lane=i+(body.descriptor.high && narrow?64/out:0);
        if(out==64) as_.Vinsgr2vrD(A::vr12,A::t0,output_lane);
        else if(out==32) as_.Vinsgr2vrW(A::vr12,A::t0,output_lane);
        else as_.Vinsgr2vrH(A::vr12,A::t0,output_lane);
        continue;
      }'''
assert marker in s;s=s.replace(marker,new);p.write_text(s)
