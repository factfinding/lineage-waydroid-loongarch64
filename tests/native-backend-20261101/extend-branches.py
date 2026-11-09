from pathlib import Path
import json,shutil
b=Path(__file__).parent;s=b/'source'
for n in json.loads((b/'files.json').read_text()):
 p=b/'checkpoint-native19'/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(s/n,p)
p=s/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';x=p.read_text().replace('  ValueId condition = kInvalid;', '  ValueId condition = kInvalid;\n  ValueId dynamic_target = kInvalid;  // External indirect branch; read before link-register update.')
x=x.replace('kSemanticVersion = 7','kSemanticVersion = 8');p.write_text(x)
p=s/'optimizing_translator/region_ir.cc';x=p.read_text().replace('  kBranch,','  kBranch,\n  kBranchRegister,',1).replace('  bool set_flags = false, writeback = false, postindex = false;','  bool set_flags = false, writeback = false, postindex = false, link = false;')
x=x.replace('  if ((code & 0xfc000000u) == 0x14000000u) {','  if ((code & 0x7c000000u) == 0x14000000u) {',1)
x=x.replace('return Decoded{.kind = Kind::kBranch, .target = pc + ((imm ^ 0x2000000u) - 0x2000000u) * 4};', '''return Decoded{.kind = Kind::kBranch, .target = pc + ((imm ^ 0x2000000u) - 0x2000000u) * 4,
                   .link = bool(code >> 31)};''',1)
a=x.index('  if ((code & 0x7e000000u) == 0x34000000u)')
x=x[:a]+'''  if ((code & 0xfffffc1fu) == 0xd61f0000u || (code & 0xfffffc1fu) == 0xd63f0000u ||
      (code & 0xfffffc1fu) == 0xd65f0000u)
    return Decoded{.kind = Kind::kBranchRegister, .rn = (code >> 5) & 31,
                   .link = (code & 0xfffffc1fu) == 0xd63f0000u};
''' +x[a:]
x=x.replace('return kind == Kind::kBranch ||', 'return kind == Kind::kBranch || kind == Kind::kBranchRegister ||',1)
x=x.replace('      if (d->target >= pc && d->target < end) leaders.insert(d->target);','      if (d->kind != Kind::kBranchRegister && d->target >= pc && d->target < end) leaders.insert(d->target);',1)
x=x.replace('        if (d.kind == Kind::kConditionalBranch) {', '''        if (d.kind == Kind::kBranchRegister) block.dynamic_target = read(d.rn, false, at);
        if (d.link) state[30] = emit(Node{.op = Op::kPcAddress, .pc = at, .immediate = 4});
        if (d.kind == Kind::kConditionalBranch) {''',1)
x=x.replace('        } else\n          block.successors.push_back(edge(d.target, state));', '''        } else if (d.kind == Kind::kBranchRegister)
          block.successors.push_back(Edge{kInvalid, 0, state});
        else
          block.successors.push_back(edge(d.target, state));''',1)
x=x.replace('    if (block.successors.size() !=', '''    if (block.dynamic_target != kInvalid &&
        (!use(block.dynamic_target, Type::kI64) || block.condition != kInvalid ||
         block.successors.size() != 1 || block.successors[0].target != kInvalid))
      return "invalid indirect terminator";
    if (block.successors.size() !=''',1)
x=x.replace('      materialize(edge.arguments, edge.exit_pc);', '      materialize(edge.arguments, block.dynamic_target == kInvalid ? edge.exit_pc : values[block.dynamic_target].low);',1);p.write_text(x)
p=s/'optimizing_translator/native_allocation.cc';x=p.read_text().replace('    root(b.condition);','    root(b.condition);\n    root(b.dynamic_target);',1).replace('    score(b.condition);','    score(b.condition);\n    score(b.dynamic_target);',1).replace('    use(b.condition, b.nodes.size());','    use(b.condition, b.nodes.size());\n    use(b.dynamic_target, b.nodes.size());',1);p.write_text(x)
p=s/'lite_translator/arm64_to_loongarch64/unified_native.cc';x=p.read_text().replace('      if (block.condition != kInvalid) {','''      if (block.dynamic_target != kInvalid) {
        // Materialization may overwrite homes or use t0/t1. Keep the original
        // target in an activation-private slot, disjoint from the copy-cycle temporary.
        Read(*plan_.locations[block.dynamic_target], A::t0);
        as_.StD(A::t0, A::sp, plan_.spill_bytes + 24);
        Materialize(Locations(block.successors[0].arguments));
        as_.LdD(A::s7, A::sp, plan_.spill_bytes + 24);
        as_.AddiD(A::sp, A::sp, frame_);
        IndirectDispatch();
      } else if (block.condition != kInvalid) {''',1)
a=x.index('  static bool SameLocation')
x=x[:a]+'''  void IndirectDispatch() {
    if (params_.allow_dispatch && config::kLinkJumpsBetweenRegions) {
      auto* pending = as_.MakeLabel();
      as_.LdBU(A::t0, A::s8, offsetof(ThreadState, pending_signals_status));
      as_.AddiD(A::t1, A::zero, kPendingSignalsPresent);
      as_.Beq(A::t0, A::t1, *pending);
      uint64_t table = params_.symbolic_references ? 0
          : reinterpret_cast<uint64_t>(TranslationCache::GetInstance()->main_table_ptr());
      Reference(A::t0, table, CodeReferenceKind::kDispatchTable, 0);
      // Match the authoritative table's low-48-bit key, preserving the full
      // guest target in s7. Read live slots so invalidation remains effective.
      as_.BstrpickD(A::t1, A::s7, 47, 24);
      as_.AlslD(A::t0, A::t1, A::t0, 3); as_.LdD(A::t0, A::t0, 0);
      as_.BstrpickD(A::t1, A::s7, 23, 0);
      as_.AlslD(A::t0, A::t1, A::t0, 3); as_.LdD(A::t0, A::t0, 0);
      as_.Jirl(A::zero, A::t0, 0); as_.Bind(pending);
    }
    Reference(A::t0, kEntryExitGeneratedCode, CodeReferenceKind::kHostAddress, kEntryExitGeneratedCode);
    as_.Jirl(A::zero, A::t0, 0);
  }
''' +x[a:]
x=x.replace('    if ((word & 0xfc000000u) == 0x14000000u) {','''    const uint32_t register_branch = word & 0xfffffc1fu;
    if (register_branch == 0xd61f0000u || register_branch == 0xd63f0000u || register_branch == 0xd65f0000u) break;
    if ((word & 0x7c000000u) == 0x14000000u) {''',1);p.write_text(x)
p=s/'runtime/arm64/unified_ir_test.cc';x=p.read_text().replace('0xf8408420u, 0xc85f7c20u, 0xd65f03c0u','0xf8408421u, 0xc85f7c20u, 0xd69f03e0u');p.write_text(x)
