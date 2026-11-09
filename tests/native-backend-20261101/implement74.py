from pathlib import Path
import json
b=Path(__file__).resolve().parent;root=b/'source'
p=root/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text();s=s.replace('  uint8_t condition_width = 64;','  bool is_return = false;  // RET hint; still resolves the current live dispatch slot.\n  uint8_t condition_width = 64;');s=s.replace('kSemanticVersion = 55','kSemanticVersion = 56');p.write_text(s)
p=root/'optimizing_translator/region_ir.cc';s=p.read_text();s=s.replace('postindex = false, link = false;','postindex = false, link = false, is_return = false;');s=s.replace('.link = (code & 0xfffffc1fu) == 0xd63f0000u};','.link = (code & 0xfffffc1fu) == 0xd63f0000u,\n                   .is_return = (code & 0xfffffc1fu) == 0xd65f0000u};')
s=s.replace('        if (d.kind == Kind::kBranchRegister) block.dynamic_target = read(d.rn, false, at);','''        if (d.kind == Kind::kBranchRegister) {
          block.dynamic_target = read(d.rn, false, at);
          block.is_return = d.is_return;
        }''')
s=s.replace('    if (block.dynamic_target != kInvalid &&','    if (block.is_return && block.dynamic_target == kInvalid) return "return hint without target";\n    if (block.dynamic_target != kInvalid &&',1);p.write_text(s)
p=root/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text()
needle='unsigned FrameBytes(const Region& r, const NativeAllocation& plan) {\n'
s=s.replace(needle,needle+'''  // A small leaf with no spills, memory effects or cyclic home copies needs
  // neither private temporaries nor a recovery frame. Keep all other cases
  // on the general frame path, including software arithmetic flags.
  if (!plan.spill_bytes && r.blocks.size() == 2 && r.snapshots.empty()) {
    const auto& block = r.blocks[1];
    bool leaf = block.runtime == RuntimeOperation::kNone;
    for (const auto& n : block.nodes)
      if (HasMemoryEffect(n.op) || n.op == Op::kFloat || n.op == Op::kAddFlags ||
          n.op == Op::kSubFlags) leaf = false;
    for (const auto& edge : block.successors) {
      if (edge.target != kInvalid) leaf = false;
      for (unsigned slot = 0; slot < kStateSlots; ++slot) {
        const auto& loc = *plan.locations[edge.arguments[slot]];
        if (loc.kind == LocationKind::kHome && loc.index != slot) leaf = false;
      }
    }
    if (leaf) return 0;
  }
''')
s=s.replace('    as_.AddiD(A::sp, A::sp, -int(frame_));','    if (frame_) as_.AddiD(A::sp, A::sp, -int(frame_));')
s=s.replace('as_.AddiD(A::sp, A::sp, frame_);','if (frame_) as_.AddiD(A::sp, A::sp, frame_);')
s=s.replace('        IndirectDispatch();','        IndirectDispatch(block.is_return);')
s=s.replace('  void IndirectDispatch() {','  void IndirectDispatch(bool is_return) {')
needle='''      uint64_t table =
          params_.symbolic_references'''
assert needle in s
s=s.replace(needle,'''      const bool cache_return = is_return && params_.enable_return_cache;
      constexpr size_t cache_offset = offsetof(ThreadState, return_cache);
      static_assert(cache_offset + sizeof(ThreadState::return_cache) <= 2048);
      if (cache_return) {
        auto* miss = as_.MakeLabel();
        as_.BstrpickD(A::t4, A::s7, 47, 24);
        as_.LdD(A::t3, A::s8, cache_offset);
        as_.LdD(A::t2, A::s8, cache_offset + 8);
        as_.Bne(A::t3, A::t4, *miss);
        as_.BstrpickD(A::t1, A::s7, 23, 0);
        as_.AlslD(A::t1, A::t1, A::t2, 3);
        as_.LdD(A::t0, A::t1, 0);
        as_.Jirl(A::zero, A::t0, 0);
        as_.Bind(miss);
      }
      uint64_t table =
          params_.symbolic_references''',1)
# Preserve the directory pointer for return-cache fill; slots always remain live.
needle='''      as_.LdD(A::t0, A::t0, 0);
      as_.BstrpickD(A::t1, A::s7, 23, 0);'''
s=s.replace(needle,'''      as_.LdD(A::t0, A::t0, 0);
      if (cache_return) as_.Move(A::t2, A::t0);
      as_.BstrpickD(A::t1, A::s7, 23, 0);''',1)
needle='''      as_.LdD(A::t0, A::t0, 0);
      as_.Jirl(A::zero, A::t0, 0);
      as_.Bind(pending);'''
replacement='''      as_.LdD(A::t0, A::t0, 0);
      if (cache_return) {
        auto* dispatch = as_.MakeLabel();
        Reference(A::t3, kEntryNotTranslated, CodeReferenceKind::kHostAddress, kEntryNotTranslated);
        as_.Beq(A::t0, A::t3, *dispatch);
        // Retain only allocated directory pages, whose lifetime matches the
        // translation cache. Never cache an executable address or default page.
        as_.StD(A::t2, A::s8, cache_offset + 8);
        as_.StD(A::t4, A::s8, cache_offset);
        as_.Bind(dispatch);
      }
      as_.Jirl(A::zero, A::t0, 0);
      as_.Bind(pending);'''
assert needle in s;s=s.replace(needle,replacement,1)
# Avoid register copies for stores: source registers are immutable until access.
s=s.replace('      if (n.op == Op::kStore) Read(*plan_.locations[n.inputs[1]], A::t1);','      const R stored = n.op == Op::kStore ? Input(n.inputs[1], A::t1) : A::t1;')
a=s.index('      const R stored');z=s.index('    } else if (n.op == Op::kCrc32)',a);t=s[a:z]
for op in ['StB','StH','StW','StD']:t=t.replace('as_.'+op+'(A::t1, A::t0, 0)','as_.'+op+'(stored, A::t0, 0)')
s=s[:a]+t+s[z:]
# The link-register PC expression often fits one immediate addition.
a=s.index('    } else if (n.op == Op::kPcAddress) {');z=s.index('    } else if (n.op == Op::kReverseBits',a)
s=s[:a]+'''    } else if (n.op == Op::kPcAddress) {
      const int64_t delta = static_cast<int64_t>(n.pc - region_.source_begin + n.immediate);
      if (!n.shift && delta >= -2048 && delta <= 2047) {
        as_.AddiD(dst, A::s7, delta);
      } else {
        as_.AddiD(dst, A::s7, n.pc - region_.source_begin);
        if (n.shift) {
          as_.SrliD(dst, dst, 12);
          as_.SlliD(dst, dst, 12);
        }
        as_.LiOptimized(A::t1, n.immediate);
        as_.AddD(dst, dst, A::t1);
      }
'''+s[z:]
p.write_text(s)
n='runtime/arm64/return_cache_loongarch64_test.cc';p=root/n;s=p.read_text();s=s.replace('public ::testing::Test {','public ::testing::TestWithParam<bool> {',1);s=s.replace('    p.enable_integer_ir = true;','    p.enable_integer_ir = true;\n    p.enable_unified_native = GetParam();',1);s=s.replace('TEST_F(ReturnCacheTest,','TEST_P(ReturnCacheTest,');s=s.replace('}  // namespace\n}  // namespace berberis','INSTANTIATE_TEST_SUITE_P(Backends, ReturnCacheTest, ::testing::Bool());\n}  // namespace\n}  // namespace berberis');p.write_text(s)
files=json.loads((b/'files.json').read_text());assert n not in files;files.append(n);(b/'files.json').write_text(json.dumps(files,indent=2)+'\n')
print('Implemented native74 including both-backend return-cache tests')
