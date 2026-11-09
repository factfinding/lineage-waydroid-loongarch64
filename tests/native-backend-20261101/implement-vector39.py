from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text();s=s.replace('kSemanticVersion = 21','kSemanticVersion = 22')
start=s.index('enum class VectorOperation');end=s.index('constexpr bool VectorBinary',start)
ops=['Sqadd','Uqadd','Sqsub','Uqsub','Sqabs','Sqneg','Suqadd','Usqadd']
chunk=s[start:end];names=[x.strip().rstrip(',') for x in chunk.splitlines()[2:-2]]
assert 'kNone' not in names and 'kCount' not in names,names
s=s[:start]+'enum class VectorOperation : uint8_t {\n  kNone,\n'+''.join('  '+n+',\n' for n in sorted(names+['k'+o for o in ops]))+'  kCount\n};\nconstexpr bool VectorSaturates(VectorOperation op) {\n  return '+ ' ||\n         '.join('op == VectorOperation::k'+o for o in ops)+';\n}\n'+s[end:]
s=s.replace('return op == VectorOperation::kAdd ||', 'return op == VectorOperation::kSqadd || op == VectorOperation::kUqadd ||\n         op == VectorOperation::kSqsub || op == VectorOperation::kUqsub ||\n         op == VectorOperation::kAdd ||',1)
s=s.replace('return op == VectorOperation::kAsra ||','return op == VectorOperation::kSuqadd || op == VectorOperation::kUsqadd ||\n         op == VectorOperation::kAsra ||',1);p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text();s=s.replace('if (node.op == Op::kFloat) {','if (node.op == Op::kFloat ||\n          (node.op == Op::kVectorAlu && VectorSaturates(node.vector_op))) {',1)
s=s.replace('.vector_op = d.vector_op});','.vector_op = d.vector_op,\n                           .fpsr_in = VectorSaturates(d.vector_op) ? state[kFpsrSlot] : kInvalid});',1)
s=s.replace('} else if (n.op == Op::kVectorSplat || n.op == Op::kVectorAlu) {','} else if (n.op == Op::kVectorAlu) {\n        if (n.width != 8 && n.width != 16 && n.width != 32 && n.width != 64 && n.width != 128)\n          return "invalid vector width";\n      } else if (n.op == Op::kVectorSplat) {',1)
s=s.replace('n.access_bytes || n.signed_load)\n          return "invalid vector semantics";','n.immediate > n.width || (n.width < 64 &&\n              (!VectorSaturates(op) || n.width != n.immediate)) ||\n            n.access_bytes || n.signed_load)\n          return "invalid vector semantics";',1)
s=s.replace('} else if (n.fp != FpDescriptor{} || n.fpcr_in != kInvalid || n.fpsr_in != kInvalid ||','''} else if (n.op == Op::kVectorAlu && VectorSaturates(n.vector_op)) {
        if (n.fp != FpDescriptor{} || n.fpcr_in != kInvalid) return "FP control on saturation";
        if (n.fpsr_in != fp_effect || !use(n.fpsr_in, Type::kI64))
          return "broken saturation status order";
        if (!define(n.fpsr_out, Type::kI64, b, i)) return "invalid saturation status result";
        available[n.fpsr_out] = true;
        fp_effect = n.fpsr_out;
      } else if (n.fp != FpDescriptor{} || n.fpcr_in != kInvalid || n.fpsr_in != kInvalid ||''',1)
s=s.replace('''          for (unsigned i = 0; i < lanes; ++i) {
            const uint64_t a = lane(0, i), b = lane(1, i), c = lane(2, i);''','''          bool saturated = false;
          auto clamp = [&](const __int128 value, bool uns) -> uint64_t {
            const __int128 lo = uns ? 0 : -(__int128{1} << (bits - 1));
            const __int128 hi = uns ? __int128(mask) : (__int128{1} << (bits - 1)) - 1;
            saturated |= value < lo || value > hi;
            return std::min(hi, std::max(lo, value));
          };
          for (unsigned i = 0; i < lanes; ++i) {
            const uint64_t a = lane(0, i), b = lane(1, i), c = lane(2, i);''',1)
s=s.replace('''            switch (op) {
              case V::kAdd:''','''            switch (op) {
              case V::kSqadd: v = clamp(signed_value(a) + signed_value(b), false); break;
              case V::kUqadd: v = clamp(__int128(a) + b, true); break;
              case V::kSqsub: v = clamp(signed_value(a) - signed_value(b), false); break;
              case V::kUqsub: v = clamp(__int128(a) - b, true); break;
              case V::kSqabs: v = clamp(a & sign ? -signed_value(a) : signed_value(a), false); break;
              case V::kSqneg: v = clamp(-signed_value(a), false); break;
              case V::kSuqadd: v = clamp(signed_value(c) + a, false); break;
              case V::kUsqadd: v = clamp(__int128(c) + signed_value(a), true); break;
              case V::kAdd:''',1)
s=s.replace('''          break;
        }
        case Op::kVectorExtract:''','''          if (VectorSaturates(op))
            values[n.fpsr_out] = {values[n.fpsr_in].low | (saturated ? uint64_t{1} << 27 : 0), 0};
          break;
        }
        case Op::kVectorExtract:''',1);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();start=s.index('  void VectorAlu(');end=s.index('  struct FpBody',start);c=s[start:end]
c=c.replace('const ValueLocation& output','const std::optional<ValueLocation>& output',1).replace('output.kind == LocationKind::kVector ? VectorPhysical(output.index)','output && output->kind == LocationKind::kVector ? VectorPhysical(output->index)',1)
c=c.replace('''    switch (op) {
      case O::kAdd:''','''    switch (op) {
      case O::kSqadd:
      case O::kUqadd:
      case O::kSqsub:
      case O::kUqsub: {
        constexpr Binary sadd[]{&A::VsaddB, &A::VsaddH, &A::VsaddW, &A::VsaddD};
        constexpr Binary uadd[]{&A::VsaddBu, &A::VsaddHu, &A::VsaddWu, &A::VsaddDu};
        constexpr Binary ssub[]{&A::VssubB, &A::VssubH, &A::VssubW, &A::VssubD};
        constexpr Binary usub[]{&A::VssubBu, &A::VssubHu, &A::VssubWu, &A::VssubDu};
        const bool plus = op == O::kSqadd || op == O::kUqadd;
        const auto sat = op == O::kSqadd ? sadd[size] : op == O::kUqadd ? uadd[size] :
                         op == O::kSqsub ? ssub[size] : usub[size];
        (as_.*sat)(dst, lhs, rhs);
        (as_.*(plus ? add[size] : sub[size]))(A::vr2, lhs, rhs);
        (as_.*eq[size])(A::vr2, A::vr2, dst);
        as_.VnorV(A::vr2, A::vr2, A::vr2);
        break;
      }
      case O::kSqneg: {
        constexpr Binary sat[]{&A::VssubB, &A::VssubH, &A::VssubW, &A::VssubD};
        as_.VxorV(A::vr1, A::vr1, A::vr1);
        (as_.*sat[size])(dst, A::vr1, lhs);
        (as_.*sub[size])(A::vr2, A::vr1, lhs);
        (as_.*eq[size])(A::vr2, A::vr2, dst);
        as_.VnorV(A::vr2, A::vr2, A::vr2);
        break;
      }
      case O::kSqabs:
        (as_.*asr[size])(A::vr2, lhs, n.immediate - 1);
        as_.VxorV(dst, lhs, A::vr2);
        (as_.*sub[size])(dst, dst, A::vr2);
        constant(A::vr2, uint64_t{1} << (n.immediate - 1));
        (as_.*eq[size])(A::vr2, dst, A::vr2);
        (as_.*add[size])(dst, dst, A::vr2);
        break;
      case O::kSuqadd:
        constant(A::vr1, (uint64_t{1} << (n.immediate - 1)) - 1);
        (as_.*sub[size])(A::vr3, A::vr1, old);
        (as_.*ltu[size])(A::vr1, A::vr3, lhs);
        (as_.*add[size])(dst, old, lhs);
        constant(A::vr0, (uint64_t{1} << (n.immediate - 1)) - 1);
        as_.VbitselV(dst, dst, A::vr0, A::vr1);
        as_.VorV(A::vr2, A::vr1, A::vr1);
        break;
      case O::kUsqadd:
        (as_.*asr[size])(A::vr1, lhs, n.immediate - 1);
        (as_.*add[size])(dst, old, lhs);
        (as_.*ltu[size])(A::vr0, dst, old);
        (as_.*ltu[size])(A::vr2, old, dst);
        as_.VbitselV(A::vr2, A::vr0, A::vr2, A::vr1);
        as_.VnorV(A::vr0, A::vr1, A::vr1);
        as_.VbitselV(dst, dst, A::vr0, A::vr2);
        break;
      case O::kAdd:''',1)
c=c.replace('''    if (n.width == 64) as_.Vinsgr2vrD(dst, A::zero, 1);
    if (output.kind == LocationKind::kSpill) WriteVector(output, dst);''','''    if (VectorSaturates(op) && plan_.locations[n.fpsr_out]) {
      // Reduce only architecturally active elements. Inactive scalar/high lanes
      // may saturate in LSX but must never set the guest cumulative QC bit.
      as_.Movfr2grD(A::t0, A::vr2);
      if (n.width < 64) as_.BstrpickD(A::t0, A::t0, n.width - 1, 0);
      if (n.width == 128) {
        as_.VbsrlV(A::vr2, A::vr2, 8);
        as_.Movfr2grD(A::t1, A::vr2);
        as_.Or(A::t0, A::t0, A::t1);
      }
      as_.Sltu(A::t0, A::zero, A::t0);
      as_.SlliD(A::t0, A::t0, 27);
      Read(*plan_.locations[n.fpsr_in], A::t1);
      as_.Or(A::t0, A::t0, A::t1);
      Write(*plan_.locations[n.fpsr_out], A::t0);
    }
    if (n.width < 64) {
      as_.Movfr2grD(A::t0, dst);
      as_.BstrpickD(A::t0, A::t0, n.width - 1, 0);
      as_.VxorV(dst, dst, dst);
      as_.Vinsgr2vrD(dst, A::t0, 0);
    } else if (n.width == 64) as_.Vinsgr2vrD(dst, A::zero, 1);
    if (output && output->kind == LocationKind::kSpill) WriteVector(*output, dst);''',1)
s=s[:start]+c+s[end:];s=s.replace('VectorAlu(n, *output);','VectorAlu(n, output);',1);p.write_text(s)
