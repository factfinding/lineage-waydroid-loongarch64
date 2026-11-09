from pathlib import Path
b=Path(__file__).resolve().parent;p=b/'source/lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();old='''    const V vector =
        load ? (output && output->kind == LocationKind::kVector ? VectorPhysical(output->index)
                                                                : A::vr0)
             : VectorInput(n.inputs[1], A::vr0);''';assert old in s
s=s.replace(old,'''    bool delayed_commit = false;
    if (load && n.access_bytes > 8 && output) {
      for (unsigned slot = 0; slot < kStateSlots; ++slot) {
        const auto id = region_.snapshots[n.snapshot].values[slot];
        if (plan_.locations[id] && SameLocation(*plan_.locations[id], *output)) delayed_commit = true;
      }
    }
    const V vector =
        load ? (output && output->kind == LocationKind::kVector && !delayed_commit
                    ? VectorPhysical(output->index) : A::vr0)
             : VectorInput(n.inputs[1], A::vr0);''')
s=s.replace('''    // The destination never aliases any pre-access recovery source.''','''    // A coalesced Q destination is committed only after BOTH accesses finish;
    // the dedicated scratch vector preserves its pre-access recovery source.''')
s=s.replace('''    if (load && output && output->kind == LocationKind::kSpill) WriteVector(*output, vector);''','''    if (load && output && (output->kind == LocationKind::kSpill || delayed_commit))
      WriteVector(*output, vector);''')
p.write_text(s)
p=b/'source/optimizing_translator/include/berberis/optimizing_translator/native_allocation.h';s=p.read_text().replace('''// Snapshot/exit uses keep even unchanged dirty parameters alive. Faulting outputs cannot alias live
// pre-access values.''','''// Snapshot/exit uses keep even unchanged dirty parameters alive. Dying operands
// can share results only for lowerings that read before writing; memory outputs
// commit after the final faulting access, with Q loads staged when necessary.''');p.write_text(s)
# Independent before/after phase interference checking permits legal read-then-write
# reuse, while still checking the entire pre-access snapshot simultaneously.
p=b/'source/runtime/arm64/unified_ir_test.cc';s=p.read_text();s=s.replace('''    for (unsigned point = 0; point <= block.nodes.size(); ++point) {
      std::vector<ValueId> live;''','''    for (unsigned phase = 0; phase <= block.nodes.size()*2; ++phase) {
      const unsigned point = phase/2;
      std::vector<ValueId> live;''',1).replace('''            value.definition > int(point) || last[id] < int(point) || !loc ||''','''            value.definition*2+1 > int(phase) || last[id]*2 < int(phase) || !loc ||''',1)
s=s.replace('''  // values, and live outputs retain distinct slots through their final use.''','''  // values retain distinct slots before reads and after writes; dying operands
  // may share a result slot only across those two phases.''');p.write_text(s)
