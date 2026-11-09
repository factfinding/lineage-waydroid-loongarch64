from pathlib import Path
base=Path(__file__).resolve().parent/'source'
p=base/'optimizing_translator/region_ir.cc'
s=p.read_text();needle='''    auto emit = [&](Node node, bool result = true) {
      if (result) node.output = value(ResultType(node), b, block.nodes.size());'''
replacement='''    auto definition = [&](ValueId id) -> const Node* {
      if (id == kInvalid || r.values[id].definition < 0) return nullptr;
      const auto& v = r.values[id];
      return &r.blocks[v.block].nodes[v.definition];
    };
    auto is_constant = [&](ValueId id, uint64_t bits) {
      const auto* d = definition(id);
      return d && d->op == Op::kConstant && d->immediate == bits;
    };
    auto zero_extended_word = [&](ValueId id) {
      const auto* d = definition(id);
      if (!d) return false;
      if (d->op == Op::kConstant) return d->immediate <= UINT32_MAX;
      if (d->op == Op::kAnd && is_constant(d->inputs[1], UINT32_MAX)) return true;
      // Only integer operations whose width denotes the result width. In
      // particular FP width denotes its input, not a general integer result.
      switch (d->op) {
        case Op::kAdd: case Op::kSub: case Op::kAnd: case Op::kOr:
        case Op::kXor: case Op::kNot: case Op::kShl: case Op::kLsr:
        case Op::kAsr: case Op::kRor: case Op::kMul:
          return d->width == 32;
        default: return false;
      }
    };
    auto emit = [&](Node node, bool result = true) {
      ValueId identity = kInvalid;
      if (node.op == Op::kAdd || node.op == Op::kOr || node.op == Op::kXor) {
        if (is_constant(node.inputs[0], 0)) identity = node.inputs[1];
        if (is_constant(node.inputs[1], 0)) identity = node.inputs[0];
      } else if (node.op == Op::kSub && is_constant(node.inputs[1], 0)) {
        identity = node.inputs[0];
      } else if (node.op == Op::kAnd && is_constant(node.inputs[1], UINT32_MAX) &&
                 zero_extended_word(node.inputs[0])) {
        identity = node.inputs[0];
      }
      if (result && identity != kInvalid &&
          (node.width == 64 || zero_extended_word(identity))) return identity;
      if (result) node.output = value(ResultType(node), b, block.nodes.size());'''
assert needle in s;s=s.replace(needle,replacement);p.write_text(s)
p=base/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text()
needle='bool HasAtomic(const Region& r) {'
s=s.replace(needle,'''bool NeedsHardwareFpEnvironment(const Region& r) {
  for (const auto& b : r.blocks)
    for (const auto& n : b.nodes)
      if (n.op == Op::kFloat && n.fp.operation != FpOperation::kToInt) return true;
  return false;
}
'''+needle)
s=s.replace('if (HasFloatingPoint(region_)) {\n      as_.Movfcsr2gr', 'if (NeedsHardwareFpEnvironment(region_)) {\n      as_.Movfcsr2gr',1)
s=s.replace('if (known_fpcr_ == fpcr) return;','if (!NeedsHardwareFpEnvironment(region_) || known_fpcr_ == fpcr) return;',1)
s=s.replace('if (!HasFloatingPoint(region_)) return;','if (!NeedsHardwareFpEnvironment(region_)) return;',1)
start=s.index('    // ARM RMode 0,1,2,3 -> host');end=s.index('    arm64::MathFpInsn x;',start)
s=s[:start]+'    if (NeedsHardwareFpEnvironment(region_)) {\n'+s[start:end]+'    }\n'+s[end:]
# Spilled integer destinations use the precise integer-only body. Other fast
# conversions below do not read or modify host FCSR.
start=s.index('  bool ScalarToIntFast');end=s.index('  bool VectorFloatFast',start);t=s[start:end]
t=t.replace('    if (!output || output->kind == LocationKind::kGpr) {','    if (output && output->kind != LocationKind::kGpr) return false;\n    {',1)
a=t.index('    EnsureFpEnvironment(n.fpcr_in);\n    // All admitted values');z=t.index('    as_.Bind(slow);',a)
t=t[:a]+t[z:]
s=s[:start]+t+s[end:]
start=s.index('  bool VectorFloatFast');end=s.index('  void Float(',start);t=s[start:end]
t=t.replace('    as_.Movfcsr2gr(A::t0);\n', '    as_.Movfcsr2gr(A::t0);\n    // Reuse this cause snapshot; repeated FCSR reads serialize arithmetic.\n    // The cold call uses the same slot for ra only after leaving this path.\n    as_.StW(A::t0, A::sp, FpBase() + 280);\n',1)
# Replace the remaining second FCSR read only.
pos=t.index('    // Reject underflow');t=t[:pos]+t[pos:].replace('as_.Movfcsr2gr(A::t0);','as_.LdWU(A::t0, A::sp, FpBase() + 280);',1)
t=t.replace('as_.Movfcsr2gr(A::t1);','as_.LdWU(A::t1, A::sp, FpBase() + 280);',1)
s=s[:start]+t+s[end:];p.write_text(s)
p=base/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text();assert 'kSemanticVersion = 54' in s;p.write_text(s.replace('kSemanticVersion = 54','kSemanticVersion = 55'))
print('Implemented native73')
