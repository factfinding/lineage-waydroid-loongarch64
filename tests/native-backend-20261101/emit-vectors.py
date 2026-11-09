from pathlib import Path
p=Path(__file__).parent/'source/lite_translator/arm64_to_loongarch64/unified_native.cc'
s=p.read_text().replace('using R = loongarch64::Register;', 'using R = loongarch64::Register;\nusing V = loongarch64::SimdRegister;')
a=s.index('constexpr auto kNativeSlots =');z=s.index('static_assert(CPUState',a)
s=s[:a]+'''// vr0/vr1 are scratch, vr4..vr8 belong to Lite's fixed cache, and
// vr24..vr31 are host ABI-preserved. Helpers are not admitted in this region.
constexpr std::array<V, 15> kVectorRegisters = {A::vr9, A::vr10, A::vr11, A::vr12, A::vr13,
                                               A::vr14, A::vr15, A::vr16, A::vr17, A::vr18,
                                               A::vr19, A::vr20, A::vr21, A::vr22, A::vr23};
V VectorPhysical(unsigned index) {
  for (auto r : kVectorRegisters)
    if (r.GetPhysicalIndex() == index) return r;
  UNREACHABLE();
}
constexpr auto kNativeSlots = [] {
  std::array<unsigned, 65> slots{};
  for (unsigned i = 0; i < slots.size(); ++i) slots[i] = i;
  return slots;
}();
'''+s[z:]
s=s.replace('  CHECK_LT(slot, 32u);', '  if (slot >= 32 && slot < 64)\n    return offsetof(ThreadState, cpu) + offsetof(CPUState, v) + (slot - 32) * 16;\n  CHECK_LT(slot, 32u);')
s=s.replace('return a.kind == b.kind && a.index == b.index;', 'return a.kind == b.kind && a.type == b.type && a.index == b.index;')
a=s.index('  void ParallelCopy(')
s=s[:a]+'''  void ReadVector(const ValueLocation& loc, V dst) {
    CHECK(loc.type == Type::kV128);
    switch (loc.kind) {
      case LocationKind::kHome: as_.Vld(dst, A::s8, Home(loc.index)); break;
      case LocationKind::kVector:
        if (dst != VectorPhysical(loc.index)) as_.VorV(dst, VectorPhysical(loc.index), VectorPhysical(loc.index));
        break;
      case LocationKind::kSpill: as_.Vld(dst, A::sp, loc.index); break;
      case LocationKind::kConstant:
        as_.LiOptimized(A::t1, loc.constant.low);
        as_.Vinsgr2vrD(dst, A::t1, 0);
        as_.LiOptimized(A::t1, loc.constant.high);
        as_.Vinsgr2vrD(dst, A::t1, 1);
        break;
      default: UNREACHABLE();
    }
  }
  V VectorInput(ValueId id, V scratch) {
    const auto& loc = *plan_.locations[id];
    if (loc.kind == LocationKind::kVector) return VectorPhysical(loc.index);
    ReadVector(loc, scratch);
    return scratch;
  }
  void WriteVector(const ValueLocation& loc, V src) {
    CHECK(loc.type == Type::kV128);
    if (loc.kind == LocationKind::kHome) as_.Vst(src, A::s8, Home(loc.index));
    else if (loc.kind == LocationKind::kSpill) as_.Vst(src, A::sp, loc.index);
    else if (loc.kind == LocationKind::kVector) {
      if (src != VectorPhysical(loc.index)) as_.VorV(VectorPhysical(loc.index), src, src);
    } else UNREACHABLE();
  }
  void Copy(const ValueLocation& src, const ValueLocation& dst) {
    CHECK(src.type == dst.type);
    if (src.type == Type::kV128) {
      if (dst.kind == LocationKind::kVector) ReadVector(src, VectorPhysical(dst.index));
      else if (src.kind == LocationKind::kVector) WriteVector(dst, VectorPhysical(src.index));
      else { ReadVector(src, A::vr0); WriteVector(dst, A::vr0); }
    } else {
      if (dst.kind == LocationKind::kGpr) Read(src, Physical(dst.index));
      else if (src.kind == LocationKind::kGpr) Write(dst, Physical(src.index));
      else { Read(src, A::t0); Write(dst, A::t0); }
    }
  }
'''+s[a:]
a=s.index('          if (destinations[s].kind == LocationKind::kGpr)');z=s.index('          pending[s] = false;',a)
s=s[:a]+'          Copy(sources[s], destinations[s]);\n'+s[z:]
s=s.replace('      Read(destinations[s], A::t0);\n      as_.StD(A::t0, A::sp, plan_.spill_bytes);', '''      ValueLocation temporary{LocationKind::kSpill, destinations[s].type, plan_.spill_bytes, {}};
      Copy(destinations[s], temporary);''')
s=s.replace('sources[t] = {LocationKind::kSpill, Type::kI64, plan_.spill_bytes, {}};', 'sources[t] = temporary;')
a=s.index('  void Emit(const Node& n, const Block&)')
s=s[:a]+'''  void RecoveryPoint(const Node& n) {
    auto record = LowerRecovery(region_, n.snapshot, plan_.locations, 1,
                                as_.pc(), as_.pc() + 4, {32, 32, frame_});
    CHECK(record);
    auto* label = as_.MakeLabel();
    recoveries_.push_back({label, *record});
    as_.SetRecoveryPoint(label);
  }
  void VectorMemory(const Node& n, const std::optional<ValueLocation>& output) {
    Read(*plan_.locations[n.inputs[0]], A::t0);
    as_.BstrpickD(A::t0, A::t0, 55, 0);
    const bool load = n.op == Op::kVectorLoad;
    const V vector = load ? (output && output->kind == LocationKind::kVector
                                 ? VectorPhysical(output->index) : A::vr0)
                          : VectorInput(n.inputs[1], A::vr0);
    // Use two individually recoverable scalar accesses for Q. The memory
    // contract, including partial stores across a fault, matches the IR oracle.
    // The destination never aliases any pre-access recovery source.
    for (unsigned offset = 0; offset < n.access_bytes; offset += 8) {
      if (!load) {
        if (offset) { as_.VbsrlV(A::vr1, vector, 8); as_.Movfr2grD(A::t1, A::vr1); }
        else as_.Movfr2grD(A::t1, vector);
      }
      RecoveryPoint(n);
      switch (std::min(8u, unsigned(n.access_bytes))) {
        case 1: if (load) as_.LdBU(A::t1, A::t0, offset); else as_.StB(A::t1, A::t0, offset); break;
        case 2: if (load) as_.LdHU(A::t1, A::t0, offset); else as_.StH(A::t1, A::t0, offset); break;
        case 4: if (load) as_.LdWU(A::t1, A::t0, offset); else as_.StW(A::t1, A::t0, offset); break;
        case 8: if (load) as_.LdD(A::t1, A::t0, offset); else as_.StD(A::t1, A::t0, offset); break;
      }
      if (load) {
        if (!offset) as_.VxorV(vector, vector, vector);
        as_.Vinsgr2vrD(vector, A::t1, offset / 8);
      }
    }
    if (load && output && output->kind == LocationKind::kSpill) WriteVector(*output, vector);
  }
  void VectorValue(const Node& n, const ValueLocation& output) {
    if (n.op == Op::kVectorExtract) {
      const V input = VectorInput(n.inputs[0], A::vr0);
      const unsigned bit = n.shift * n.immediate;
      const R dst = output.kind == LocationKind::kGpr ? Physical(output.index) : A::t0;
      if (bit >= 64) { as_.VbsrlV(A::vr1, input, 8); as_.Movfr2grD(dst, A::vr1); }
      else as_.Movfr2grD(dst, input);
      if (n.immediate != 64) as_.BstrpickD(dst, dst, bit % 64 + n.immediate - 1, bit % 64);
      if (output.kind == LocationKind::kSpill) Write(output, dst);
      return;
    }
    const V dst = output.kind == LocationKind::kVector ? VectorPhysical(output.index) : A::vr0;
    if (n.op == Op::kVectorInsert) {
      ReadVector(*plan_.locations[n.inputs[0]], dst);
      R input = Input(n.inputs[1], A::t0);
      switch (n.immediate) {
        case 8: as_.Vinsgr2vrB(dst, input, n.shift); break;
        case 16: as_.Vinsgr2vrH(dst, input, n.shift); break;
        case 32: as_.Vinsgr2vrW(dst, input, n.shift); break;
        case 64: as_.Vinsgr2vrD(dst, input, n.shift); break;
      }
    } else {
      R input = Input(n.inputs[0], A::t0);
      switch (n.immediate) {
        case 8: as_.Vreplgr2vrB(dst, input); break;
        case 16: as_.Vreplgr2vrH(dst, input); break;
        case 32: as_.Vreplgr2vrW(dst, input); break;
        case 64: as_.Vreplgr2vrD(dst, input); break;
      }
      if (n.width == 64) as_.Vinsgr2vrD(dst, A::zero, 1);
    }
    if (output.kind == LocationKind::kSpill) WriteVector(output, dst);
  }
'''+s[a:]
s=s.replace('    R dst = output && output->kind', '''    if (n.op == Op::kVectorLoad || n.op == Op::kVectorStore) {
      VectorMemory(n, output);
      return;
    }
    if (n.op == Op::kVectorInsert || n.op == Op::kVectorExtract || n.op == Op::kVectorSplat) {
      VectorValue(n, *output);
      return;
    }
    R dst = output && output->kind''',1)
s=s.replace('  auto allocation = opt::AllocateNative(*built.region, registers);', '''  std::array<unsigned, kVectorRegisters.size()> vector_registers;
  for (unsigned i = 0; i < vector_registers.size(); ++i)
    vector_registers[i] = kVectorRegisters[i].GetPhysicalIndex();
  const bool has_vector_nodes = std::any_of(built.region->values.begin(), built.region->values.end(),
                                          [](const auto& v) { return v.type == Type::kV128 && v.definition >= 0; });
  const unsigned long hwcap = p.target_hwcap ? *p.target_hwcap : getauxval(AT_HWCAP);
  // Vector stores may read only parameters, without defining a V128 SSA result.
  bool needs_lsx = has_vector_nodes;
  for (const auto& b : built.region->blocks)
    for (const auto& n : b.nodes)
      needs_lsx |= n.op == Op::kVectorStore || n.op == Op::kVectorExtract;
  if (needs_lsx && !(hwcap & HWCAP_LOONGARCH_LSX)) return {false, start};
  auto allocation = opt::AllocateNative(*built.region, registers, vector_registers);''')
p.write_text(s)
