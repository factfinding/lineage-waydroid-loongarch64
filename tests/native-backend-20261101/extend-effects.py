from pathlib import Path
import shutil,json
b=Path(__file__).parent;s=b/'source'
for n in json.loads((b/'files.json').read_text()):
 p=b/'checkpoint-native22'/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(s/n,p)
p=s/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';x=p.read_text().replace('  kLoad,','  kBarrier,\n  kLoad,',1).replace('kSemanticVersion = 8','kSemanticVersion = 9')
x=x.replace('struct Snapshot {','''constexpr bool HasMemoryEffect(Op op) {
  return op == Op::kLoad || op == Op::kStore || op == Op::kBarrier;
}
constexpr bool HasScalarResult(Op op) { return op != Op::kStore && op != Op::kBarrier; }
struct Snapshot {''',1)
x=x.replace('  virtual bool Store(uint64_t address, unsigned bytes, uint64_t value) = 0;', '''  virtual bool Store(uint64_t address, unsigned bytes, uint64_t value) = 0;
  // Reference executor is sequential; callers may observe the ordered effect.
  // kind: 0 DSB, 1 DMB, 2 ISB. This callback cannot fault or alter guest state.
  virtual void Barrier(unsigned, unsigned) {}''',1);p.write_text(x)
p=s/'optimizing_translator/region_ir.cc';x=p.read_text().replace('  kNop,','  kNop,\n  kBarrier,\n  kNzcv,',1)
a=x.index('  if (code == 0xd503201f)')
x=x[:a]+'''  const uint32_t barrier = code & 0xfffff0ffu;
  if (barrier == 0xd503309fu || barrier == 0xd50330bfu || barrier == 0xd50330dfu)
    return Decoded{.kind = Kind::kBarrier, .immediate = (code >> 8) & 15,
                   .opcode = barrier == 0xd503309fu ? 0u : barrier == 0xd50330bfu ? 1u : 2u};
  if ((code & 0xffffffe0u) == 0xd53b4200u || (code & 0xffffffe0u) == 0xd51b4200u)
    return Decoded{.kind = Kind::kNzcv, .rd = code & 31, .opcode = (code & (1u << 21)) ? 0u : 1u};
''' +x[a:]
x=x.replace('    case Op::kPcAddress:\n      return 0;', '    case Op::kPcAddress:\n    case Op::kBarrier:\n      return 0;',1)
# Existing IsMemory means a faulting access; barriers use a token without a recovery snapshot.
x=x.replace('      if (IsMemory(node.op)) {','      if (HasMemoryEffect(node.op)) {',1)
x=x.replace('        node.snapshot = r.snapshots.size();\n        r.snapshots.push_back({node.pc, state});', '''        if (IsMemory(node.op)) {
          node.snapshot = r.snapshots.size();
          r.snapshots.push_back({node.pc, state});
        }''',1)
x=x.replace('      } else if (d.kind == Kind::kMove) {', '''      } else if (d.kind == Kind::kBarrier) {
        emit(Node{.op = Op::kBarrier, .pc = at, .immediate = d.immediate, .shift = uint8_t(d.opcode)}, false);
      } else if (d.kind == Kind::kNzcv) {
        if (d.opcode) {
          ValueId bits = raw(Op::kLsr, read(d.rd, false, at), constant(28, at));
          state[kNzcvSlot] = raw(Op::kAnd, bits, constant(15, at));
        } else result = raw(Op::kShl, state[kNzcvSlot], constant(28, at));
      } else if (d.kind == Kind::kMove) {''',1)
x=x.replace('      if (n.op == Op::kPcAddress &&', '''      if (n.op == Op::kBarrier && (n.immediate > 15 || n.shift > 2 || n.width != 64 || n.access_bytes || n.snapshot != kInvalid))
        return "invalid barrier";
      if (n.op == Op::kPcAddress &&''',1)
x=x.replace('      if (IsMemory(n.op)) {\n        if (n.access_bytes', '      if (HasMemoryEffect(n.op)) {\n        if (IsMemory(n.op) && (n.access_bytes',1)
x=x.replace('            n.access_bytes != 8)\n          return "invalid memory width";', '            n.access_bytes != 8))\n          return "invalid memory width";',1)
x=x.replace('            n.snapshot >= r.snapshots.size())','            (IsMemory(n.op) && n.snapshot >= r.snapshots.size()))',1)
a=x.index('        const auto& snap = r.snapshots[n.snapshot];', x.index('std::optional<std::string> Verify'))
z=x.index('        if (!define(n.memory_out',a)
part=x[a:z];x=x[:a]+'        if (IsMemory(n.op)) {\n'+part+'        }\n'+x[z:]
x=x.replace('      if (n.op != Op::kStore) {','      if (HasScalarResult(n.op)) {',1).replace('return "store has scalar result";','return "effect-only operation has scalar result";',1)
a=x.index('        case Op::kLoad:\n        case Op::kStore: {',x.index('ExecuteResult Execute'))
x=x[:a]+'''        case Op::kBarrier:
          memory.Barrier(n.shift, n.immediate);
          values[n.memory_out] = {values[n.memory_in].low + 1, 0};
          break;
''' +x[a:];p.write_text(x)
p=s/'optimizing_translator/native_allocation.cc';x=p.read_text().replace('i->op == Op::kLoad || i->op == Op::kStore ||','HasMemoryEffect(i->op) ||').replace('n.op == Op::kLoad || n.op == Op::kStore ||','HasMemoryEffect(n.op) ||').replace('n.op != Op::kLoad && n.op != Op::kStore &&','!HasMemoryEffect(n.op) &&');p.write_text(x)
p=s/'lite_translator/arm64_to_loongarch64/unified_native.cc';x=p.read_text().replace('const bool memory = n.op == Op::kLoad || n.op == Op::kStore;', 'const bool memory = HasMemoryEffect(n.op);',1)
x=x.replace('    if (memory) {\n      Read(', '''    if (n.op == Op::kBarrier) {
      if (n.shift == 2) as_.Ibar(0); else as_.Dbar(0);
    } else if (memory) {
      Read(''',1);p.write_text(x)
p=s/'runtime/arm64/unified_ir_test.cc';x=p.read_text().replace('{0xd5033bbfu, 0xd4000001u,','{0xd5033f5fu, 0xd4000001u,');p.write_text(x)
