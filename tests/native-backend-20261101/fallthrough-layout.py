from pathlib import Path
import json,shutil
base=Path(__file__).parent;b=base/'source'
for n in json.loads((base/'files.json').read_text()):
 p=base/'checkpoint-native16'/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(b/n,p)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text()
a=s.index('        auto* nonzero = as_.MakeLabel();');z=s.index('    costs_.Area(CodeArea::kRecovery);',a)
s=s[:a]+'''        const unsigned fallthrough = block.successors[1].target == b + 1 ? 1 : 0;
        const unsigned side = 1 - fallthrough;
        auto* label = as_.MakeLabel();
        if (side) as_.Bne(condition, A::zero, *label);
        else as_.Beq(condition, A::zero, *label);
        side_exits_.push_back({label, b, side});
        EdgeExit(block, block.successors[fallthrough], block.successors[fallthrough].target == b + 1);
      } else
        EdgeExit(block, block.successors[0], block.successors[0].target == b + 1);
    }
    // Keep normal fallthrough contiguous. Side edges retain their own parallel
    // copies, while pending-signal materialization is always out of the hot path.
    costs_.Area(CodeArea::kControl);
    for (const auto& side : side_exits_) {
      as_.Bind(side.label);
      const auto& block = region_.blocks[side.block];
      EdgeExit(block, block.successors[side.edge]);
    }
    for (const auto& pending : pending_exits_) {
      as_.Bind(pending.label);
      Materialize(pending.values);
      Exit(pending.pc, false);
    }
'''+s[z:]
s=s.replace('  void EdgeExit(const Block& block, const Edge& edge) {','  void EdgeExit(const Block& block, const Edge& edge, bool fallthrough = false) {')
a=s.index('    if (edge.exit_pc <= block.pc) {');z=s.index('  void Condition(',a)
s=s[:a]+'''    if (edge.exit_pc <= block.pc) {
      auto* pending = as_.MakeLabel();
      as_.LdBU(A::t0, A::s8, offsetof(ThreadState, pending_signals_status));
      as_.AddiD(A::t1, A::zero, kPendingSignalsPresent);
      as_.Beq(A::t0, A::t1, *pending);
      pending_exits_.push_back({pending, edge.exit_pc, values});
    }
    Transfer(values, edge.target);
    if (!fallthrough) as_.B(*labels_[edge.target]);
  }
'''+s[z:]
s=s.replace('    if (n.inputs[0] == hardware_flags_) {','''    if (params_.enable_lbt_conditions && n.inputs[0] == hardware_flags_ &&
        (params_.enable_lbt_flag_spans || n.pc == hardware_flags_pc_ || n.pc == hardware_flags_pc_ + 4)) {''')
s=s.replace('      hardware_flags_ = n.output;', '      hardware_flags_ = n.output;\n      hardware_flags_pc_ = n.pc;')
s=s.replace('  ValueId hardware_flags_ = kInvalid;', '  ValueId hardware_flags_ = kInvalid;\n  uint64_t hardware_flags_pc_ = 0;')
s=s.replace('  std::vector<Recovery> recoveries_;','''  std::vector<Recovery> recoveries_;
  struct SideExit { A::Label* label; unsigned block, edge; };
  struct PendingExit { A::Label* label; uint64_t pc; std::array<ValueLocation, kStateSlots> values; };
  std::vector<SideExit> side_exits_;
  std::vector<PendingExit> pending_exits_;''')
p.write_text(s)
p=b/'runtime/arm64/unified_native_test.cc';s=p.read_text().replace('             bool lbt = true) {', '             bool lbt = true, bool conditions = true, bool spans = true) {',1).replace('  p.enable_lbt = lbt;','  p.enable_lbt = lbt;\n  p.enable_lbt_conditions = conditions;\n  p.enable_lbt_flag_spans = spans;',1)
s=s.replace('void Differential(const std::vector<uint32_t>& words, unsigned trials, bool lbt = true) {','void Differential(const std::vector<uint32_t>& words, unsigned trials, bool lbt = true, bool conditions = true, bool spans = true) {').replace('  Compile(words, code, m, lbt);','  Compile(words, code, m, lbt, conditions, spans);',1)
a=s.index('TEST(UnifiedNativeTest, FlagAndBitBranchesAcrossJoinsAndLoops)')
s=s[:a]+'''TEST(UnifiedNativeTest, ConditionReuseControlsAndFlagPreservingSpans) {
  for (bool reuse : {false, true})
    for (bool spans : {false, true})
      for (unsigned cc = 0; cc < 16; ++cc) {
        uint32_t select = 0x9a810000u | (cc << 12);
        Differential({0xeb01001f, 0x910004e7, select | 3, select | 4}, 256, true, reuse, spans);
      }
}
'''+s[a:];p.write_text(s)
p=b/'optimizing_translator/README.txt';s=p.read_text()+'''
The emitter lays out a CFG successor in fallthrough order when possible.
Other edge copies are separate control stubs; rare pending-signal publication
is out of line and polled with a normally-not-taken branch. Recovery locations
are captured before any edge copies and do not depend on emission order.
Condition and flag-span reuse switches are honored by the new lowering too.
''';p.write_text(s)
