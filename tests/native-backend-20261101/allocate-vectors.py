from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/native_allocation.h';s=p.read_text().replace('std::span<const unsigned> registers);','std::span<const unsigned> registers,\n                                               std::span<const unsigned> vector_registers = {});');s=s.replace('// Per-block linear scan','// GPR and vector banks are disjoint. V128 spills are 16-byte aligned.\n// An empty vector bank spills vector results; it never aliases scalar locations.\n// Per-block linear scan');p.write_text(s)
p=b/'optimizing_translator/native_allocation.cc';s=p.read_text().replace('std::span<const unsigned> regs) {','std::span<const unsigned> regs,\n                                                std::span<const unsigned> vector_regs) {')
s=s.replace('  NativeAllocation out;', '''  unique.clear();
  for (auto reg : vector_regs)
    if (reg >= 32 || !unique.insert(reg).second) return std::nullopt;
  NativeAllocation out;''')
s=s.replace('// Compute scalar liveness backwards','// Compute typed-value liveness backwards')
s=s.replace('  std::vector<unsigned> ranked;','  std::vector<unsigned> ranked, vector_ranked;')
s=s.replace('  std::stable_sort(\n', '''  for (unsigned s = 32; s < 64; ++s)
    if (scores[s]) vector_ranked.push_back(s);
  std::stable_sort(vector_ranked.begin(), vector_ranked.end(),
                   [&](unsigned a, unsigned b) { return scores[a] > scores[b]; });
  std::stable_sort(
''',1)
s=s.replace('  for (const auto& b : r.blocks) {\n    std::vector<int> last', '''  for (unsigned i = 0; i < std::min(vector_ranked.size(), vector_regs.size() / 2); ++i)
    cache_parameters[vector_ranked[i]] = true;
  for (const auto& b : r.blocks) {
    std::vector<int> last''')
s=s.replace('    uint32_t spills = 0;', '    std::vector<ValueId> vector_occupied(vector_regs.size(), kInvalid);\n    uint32_t spills = 0;')
a=s.index('    auto allocate =');z=s.index('    for (unsigned slot',a)
s=s[:a]+'''    auto allocate = [&](ValueId id, int point) {
      const auto type = r.values[id].type;
      const bool vector = type == Type::kV128;
      auto bank = vector ? vector_regs : regs;
      auto& owners = vector ? vector_occupied : occupied;
      for (unsigned i = 0; i < bank.size(); ++i) {
        if (owners[i] != kInvalid && last[owners[i]] < point) owners[i] = kInvalid;
        if (owners[i] == kInvalid) {
          owners[i] = id;
          out.locations[id] = ValueLocation{vector ? LocationKind::kVector : LocationKind::kGpr,
                                             type, bank[i], {}};
          return;
        }
      }
      const unsigned bytes = vector ? 16 : 8;
      spills = (spills + bytes - 1) & ~(bytes - 1);
      out.locations[id] = ValueLocation{LocationKind::kSpill, type, spills, {}};
      spills += bytes;
      ++out.spilled_values;
    };
'''+s[z:]
s=s.replace('out.spill_bytes = std::max(out.spill_bytes, spills);','out.spill_bytes = std::max(out.spill_bytes, (spills + 15) & ~15u);')
p.write_text(s)
