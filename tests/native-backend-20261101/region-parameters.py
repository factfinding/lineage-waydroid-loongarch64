from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/native_allocation.cc';s=p.read_text();needle='  for (const auto& b : r.blocks) {\n    std::vector<int> last(r.values.size(), -1), uses(r.values.size());'
assert needle in s
s=s.replace(needle,'''  // Keep a small, stable set of incoming architectural parameters across the
  // whole region, including blocks which merely forward them. A local reuse
  // heuristic would evict a loop accumulator in an intervening compare block.
  std::vector<int> parameter_slot(r.values.size(), -1);
  for (const auto& b : r.blocks)
    for (unsigned s = 0; s < kStateSlots; ++s) parameter_slot[b.parameters[s]] = s;
  std::array<unsigned, kStateSlots> scores{};
  auto score = [&](ValueId v) {
    if (v != kInvalid && parameter_slot[v] >= 0) ++scores[parameter_slot[v]];
  };
  for (const auto& b : r.blocks) {
    score(b.condition);
    for (const auto& n : b.nodes)
      if (n.op == Op::kLoad || n.op == Op::kStore || live[n.output])
        for (auto v : n.inputs) score(v);
  }
  std::vector<unsigned> ranked;
  for (unsigned s = 0; s < kStateSlots; ++s)
    if ((s < 32 || s == kNzcvSlot) && scores[s]) ranked.push_back(s);
  std::stable_sort(ranked.begin(), ranked.end(), [&](unsigned a, unsigned b) { return scores[a] > scores[b]; });
  std::array<bool, kStateSlots> cache_parameters{};
  // Reserve half the allocatable registers for local SSA results and flag
  // expressions. This is a bounded policy, not global interval coalescing.
  for (unsigned i = 0; i < std::min(ranked.size(), regs.size() / 2); ++i) cache_parameters[ranked[i]] = true;
  for (const auto& b : r.blocks) {
    std::vector<int> last(r.values.size(), -1);''')
s=s.replace('        ++uses[v];\n','')
s=s.replace('      if ((slot < 32 || slot == kNzcvSlot) && uses[id] >= 2) allocate(id, -1);','      if (&b != &r.blocks.front() && cache_parameters[slot] && last[id] >= 0) allocate(id, -1);')
p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text().replace('      const auto& snap = region_.snapshots[n.snapshot];\n','');p.write_text(s)
p=b/'optimizing_translator/include/berberis/optimizing_translator/native_allocation.h';s=p.read_text().replace('// Per-block linear scan with real activation spills. Architectural homes form\n// the block-entry ABI; every outgoing edge publishes its arguments in parallel.','// Per-block linear scan with activation spills and a bounded region-wide set\n// of cached parameters. Internal edges copy assigned locations in parallel.').replace('// Snapshot uses participate in liveness. Faulting outputs cannot alias live','// Snapshot/exit uses keep even unchanged dirty parameters alive. Faulting outputs cannot alias live');p.write_text(s)
p=b/'optimizing_translator/README.txt';s=p.read_text().replace('constants and explicit scratch constraints. Edges publish architectural state\nthrough parallel copies before entering the next block. This conservative block\nABI does not yet retain allocation across block boundaries. Native fault stubs','constants and explicit scratch constraints. A bounded region-wide choice of\nparameters stays in assigned registers/spills through internal parallel-copy\nedges, even through forwarding-only blocks. Only external entry imports homes;\nexits, pending signals and faults publish them. Unchanged dirty parameters must\nremain live through snapshots/exits. Internal copies handle register, spill and\nhome cycles using a private activation temporary. This is not full global\ninterval allocation/coalescing. Native fault stubs');p.write_text(s)
