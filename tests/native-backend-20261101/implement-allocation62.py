from pathlib import Path
b=Path(__file__).resolve().parent;sroot=b/'source'
p=sroot/'optimizing_translator/native_allocation.cc';p.write_text((b/'allocator62.cc').read_text())
p=sroot/'optimizing_translator/include/berberis/optimizing_translator/native_allocation.h';s=p.read_text().replace('  uint32_t spill_bytes = 0;', '  // Last required node position in the defining block, including fault snapshots.\n  std::vector<int> last_use;\n  uint32_t spill_bytes = 0;');a=s.index('// Per-block linear scan');e=s.index('// Snapshot/exit uses',a);s=s[:a]+'''// Region-wide interference allocation with CFG edge affinities and shared spill
// coloring. Register banks are not partitioned into fixed parameter/result halves.
// Call-spanning values prefer preserved registers. Snapshot uses participate in
// interference; edge copies are coalesced only when locations do not conflict.
'''+s[e:];p.write_text(s)
p=sroot/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 43','kSemanticVersion = 44');p.write_text(s)
p=sroot/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();pos=s.index('  void Float(const Node& n)');s=s[:pos]+'''  bool PreserveRegister(unsigned reg, Type type, const Node& n, const Block& block,
                        bool include_current) const {
    const int point = &n - block.nodes.data();
    for (ValueId id = 0; id < region_.values.size(); ++id) {
      const auto& value = region_.values[id];
      if (value.type != type || &region_.blocks[value.block] != &block ||
          value.definition >= point || !plan_.locations[id]) continue;
      const auto& loc = *plan_.locations[id];
      if (loc.index == reg && loc.kind == (type == Type::kV128 ? LocationKind::kVector : LocationKind::kGpr) &&
          (include_current ? plan_.last_use[id] >= point : plan_.last_use[id] > point)) return true;
    }
    return false;
  }
'''+s[pos:];s=s.replace('void Float(const Node& n)', 'void Float(const Node& n, const Block& block)')
a=s.index('    // Explicit local-call clobber boundary.');e=s.index('    as_.StD(A::ra',a)
s=s[:a]+'''    // Source staging is complete. Preserve only values needed after this call;
    // dead inputs and as-yet uncomputed outputs do not own a live register.
    std::array<bool, 7> scalar_live{};
    std::array<bool, 8> vector_live{};
    for (unsigned i = 0; i < 7; ++i) {
      scalar_live[i] = PreserveRegister(kRegisters[8+i].GetPhysicalIndex(), Type::kI64, n, block, false);
      if (scalar_live[i]) as_.StD(kRegisters[8+i], A::sp, base+i*8);
    }
    for (unsigned i = 0; i < 8; ++i) {
      vector_live[i] = PreserveRegister(kVectorRegisters[i].GetPhysicalIndex(), Type::kV128, n, block, false);
      if (vector_live[i]) as_.Vst(kVectorRegisters[i], A::sp, base+64+i*16);
    }
'''+s[e:]
s=s.replace('for (unsigned i = 0; i < 7; ++i) as_.LdD(kRegisters[8 + i], A::sp, base + i * 8);', 'for (unsigned i = 0; i < 7; ++i) if (scalar_live[i]) as_.LdD(kRegisters[8 + i], A::sp, base + i * 8);').replace('for (unsigned i = 0; i < 8; ++i) as_.Vld(kVectorRegisters[i], A::sp, base + 64 + i * 16);','for (unsigned i = 0; i < 8; ++i) if (vector_live[i]) as_.Vld(kVectorRegisters[i], A::sp, base + 64 + i * 16);')
s=s.replace('void Atomic(const Node& n, const std::optional<ValueLocation>& output)', 'void Atomic(const Node& n, const Block& block, const std::optional<ValueLocation>& output)').replace('void ExclusiveStore(const Node& n, const std::optional<ValueLocation>& output)', 'void ExclusiveStore(const Node& n, const Block& block, const std::optional<ValueLocation>& output)')
s=s.replace('''    auto locations = plan_.locations;
    for (unsigned i = 0; i < 7; ++i) {
      const auto reg = kRegisters[8 + i];
      as_.StD(reg, A::sp, base + 8 * i);''','''    auto locations = plan_.locations;
    std::array<bool, 7> scalar_live{};
    for (unsigned i = 0; i < 7; ++i) {
      const auto reg = kRegisters[8 + i];
      scalar_live[i] = PreserveRegister(reg.GetPhysicalIndex(), Type::kI64, n, block, true);
      if (!scalar_live[i]) continue;
      as_.StD(reg, A::sp, base + 8 * i);''')
s=s.replace('for (unsigned i = 0; i < 7; ++i) as_.LdD(kRegisters[8 + i], A::sp, base + 8 * i);', 'for (unsigned i = 0; i < 7; ++i) if (scalar_live[i]) as_.LdD(kRegisters[8 + i], A::sp, base + 8 * i);')
s=s.replace('void Emit(const Node& n, const Block&)', 'void Emit(const Node& n, const Block& block)').replace('Float(n);', 'Float(n, block);').replace('Atomic(n, output);','Atomic(n, block, output);').replace('ExclusiveStore(n, output);','ExclusiveStore(n, block, output);');p.write_text(s)
