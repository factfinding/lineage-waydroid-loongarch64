from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('  kConvert\n','  kConvert,\n  kCompareFlags\n').replace('  bool operator==(const FpDescriptor&)', '  bool conditional = false;\n  uint8_t fallback_nzcv = 0;\n  bool operator==(const FpDescriptor&)').replace('kSemanticVersion = 16','kSemanticVersion = 17');p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('  kFloat,','  kFloat,\n  kFpSelect,',1)
marker='  constexpr uint32_t scalar_convert[]';i=s.index(marker);s=s[:i]+'''  const bool fp_compare = (code & 0xffa0fc07u) == 0x1e202000u;
  const bool fp_cond_compare = (code & 0xffa00c00u) == 0x1e200400u;
  if ((fp_compare || fp_cond_compare) && ((code >> 22) & 3) < 2) {
    const bool zero = fp_compare && (code & 8);
    if (zero && ((code >> 16) & 31)) return std::nullopt;
    FpDescriptor f; f.operation=FpOperation::kCompareFlags; f.general=true;
    f.zero=zero; f.exact=code&16; f.conditional=fp_cond_compare;
    f.fallback_nzcv=fp_cond_compare?(code&15):0;
    return Decoded{.kind=Kind::kFloat,.rn=(code>>5)&31,.rm=(code>>16)&31,
                   .width=code&(1u<<22)?64u:32u,.set_flags=true,
                   .condition=(code>>12)&15,.fp=f};
  }
  if ((code & 0xff200c00u)==0x1e200c00u && ((code>>22)&3)<2)
    return Decoded{.kind=Kind::kFpSelect,.rd=code&31,.rn=(code>>5)&31,.rm=(code>>16)&31,
                   .width=code&(1u<<22)?64u:32u,.vector=true,.condition=(code>>12)&15};
'''+s[i:]
marker='      } else if (d.kind == Kind::kFloat) {'
s=s.replace(marker,'''      } else if (d.kind == Kind::kFpSelect) {
        auto extract = [&](unsigned reg) {
          return emit(Node{.op=Op::kVectorExtract,.inputs={state[32+reg],kInvalid,kInvalid},
                           .pc=at,.immediate=d.width});
        };
        const auto value=select(condition(d.condition),extract(d.rn),extract(d.rm));
        result=emit(Node{.op=Op::kVectorSplat,.inputs={value,kInvalid,kInvalid},
                         .pc=at,.immediate=64,.width=64});
      } else if (d.kind == Kind::kFloat) {''')
marker='''        result = emit(Node{.op = Op::kFloat,
                           .inputs = {first, state[32 + d.rm], state[32 + d.ra]},'''
new='''        ValueId third=state[32+d.ra];
        if(d.fp.conditional) {
          third=emit(Node{.op=Op::kVectorSplat,.inputs={condition(d.condition),kInvalid,kInvalid},
                          .pc=at,.immediate=64,.width=64});
        }
        result = emit(Node{.op = Op::kFloat,
                           .inputs = {first, state[32 + d.rm], third},'''
assert marker in s;s=s.replace(marker,new)
marker='''                           .fpsr_in = state[kFpsrSlot]});
      } else if (d.kind == Kind::kVectorCopy)''';new='''                           .fpsr_in = state[kFpsrSlot]});
        if(d.set_flags) { state[kNzcvSlot]=result;result=kInvalid; }
      } else if (d.kind == Kind::kVectorCopy)''';assert marker in s;s=s.replace(marker,new)
s=s.replace('f.operation > FpOperation::kConvert','f.operation > FpOperation::kCompareFlags')
s=s.replace('(f.zero && (f.operation < FpOperation::kEq || f.operation > FpOperation::kLe))','(f.zero && f.operation != FpOperation::kCompareFlags &&\n             (f.operation < FpOperation::kEq || f.operation > FpOperation::kLe))')
s=s.replace('(f.general && (f.operation != FpOperation::kToInt || f.lanes != 1))','(f.general && ((f.operation != FpOperation::kToInt && f.operation != FpOperation::kCompareFlags) || f.lanes != 1))')
s=s.replace('(f.exact && f.operation != FpOperation::kRound)','(f.exact && f.operation != FpOperation::kRound && f.operation != FpOperation::kCompareFlags)')
marker='        if (f.operation == FpOperation::kConvert) {';s=s.replace(marker,'''        if(f.operation == FpOperation::kCompareFlags) {
          if(!f.general || f.lanes!=1 || (f.conditional && f.zero) || f.fallback_nzcv>15 ||
             (!f.conditional && f.fallback_nzcv)) return "invalid FP comparison";
        } else if(f.conditional || f.fallback_nzcv) return "FP predicate on other operation";
'''+marker);p.write_text(s)
p=b/'lite_translator/include/berberis/lite_translator/precise_fp_lane.h';s=p.read_text();marker='  void HalfWidenLane(unsigned output_width) {'
s=s.replace(marker,'''  void CompareFlags(unsigned width, bool signaling) {
    MathFpFlushInput(Assembler::t0,width);
    MathFpFlushInput(Assembler::t1,width);
    const unsigned frac=width==64?52:23;
    const uint64_t inf=width==64?0x7ff0000000000000ULL:0x7f800000;
    auto* unordered=as_.MakeLabel();auto* invalid=as_.MakeLabel();
    auto* equal=as_.MakeLabel();auto* less=as_.MakeLabel();auto* done=as_.MakeLabel();
    as_.BstrpickD(Assembler::t2,Assembler::t0,width-2,0);
    as_.BstrpickD(Assembler::t3,Assembler::t1,width-2,0);
    as_.LiOptimized(Assembler::t4,inf);
    as_.Bltu(Assembler::t4,Assembler::t2,*unordered);
    as_.Bltu(Assembler::t4,Assembler::t3,*unordered);
    MathFpOrder(width);
    as_.Beq(Assembler::t3,Assembler::t4,*equal);
    as_.Bltu(Assembler::t3,Assembler::t4,*less);
    as_.LiOptimized(Assembler::t0,2);as_.B(*done);
    as_.Bind(equal);as_.LiOptimized(Assembler::t0,6);as_.B(*done);
    as_.Bind(less);as_.LiOptimized(Assembler::t0,8);as_.B(*done);
    as_.Bind(unordered);
    if(signaling) as_.B(*invalid);
    else {
      for(auto magnitude:{Assembler::t2,Assembler::t3}) {
        auto* next=as_.MakeLabel();as_.Bgeu(Assembler::t4,magnitude,*next);
        as_.BstrpickD(Assembler::t5,magnitude,frac-1,frac-1);
        as_.Beqz(Assembler::t5,*invalid);as_.Bind(next);
      }
      as_.LiOptimized(Assembler::t0,3);as_.B(*done);
    }
    as_.Bind(invalid);as_.Ori(Assembler::t7,Assembler::t7,1);
    as_.LiOptimized(Assembler::t0,3);as_.Bind(done);
  }

'''+marker);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text().replace('      case FpOperation::kConvert:\n','      case FpOperation::kCompareFlags:\n      case FpOperation::kConvert:\n',1)
marker='''      if (body.descriptor.from_general)
        precise.EmitFromGeneral'''
new='''      if (body.descriptor.operation == FpOperation::kCompareFlags) {
        auto* done=as_.MakeLabel();
        if(body.descriptor.conditional) {
          auto* compare=as_.MakeLabel();as_.Bnez(A::t2,*compare);
          as_.LiOptimized(A::t0,body.descriptor.fallback_nzcv);as_.B(*done);
          as_.Bind(compare);
        }
        precise.CompareFlags(width,body.descriptor.exact);
        as_.Bind(done);
      } else if (body.descriptor.from_general)
        precise.EmitFromGeneral'''
assert marker in s;s=s.replace(marker,new);p.write_text(s)
