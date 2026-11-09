from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 38','kSemanticVersion = 39')
s=s.replace('struct Block {','enum class RuntimeOperation : uint8_t { kNone, kSyscall, kReadCounter, kInvalidateInstructionLine };\nstruct Block {')
s=s.replace('  uint8_t condition_width = 64;','  uint8_t condition_width = 64;\n  RuntimeOperation runtime = RuntimeOperation::kNone;\n  ValueId runtime_operand = kInvalid;\n  uint64_t runtime_pc = 0;')
s=s.replace('bool SupportsArm64(', 'bool IsArm64RuntimeBoundary(uint32_t word);\nbool SupportsArm64(')
s=s.replace('kUnsupportedFloatingPoint };','kUnsupportedFloatingPoint, kRuntimeBoundary };')
assert 'kRuntimeBoundary' in s;p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('  kCrc32,','  kCrc32,\n  kRuntime,',1)
mark='  // CRC always writes a W result; only the message width depends on sf.'
assert mark in s
s=s.replace(mark,'''  if((code&0xffe0001fu)==0xd4000001u)
    return Decoded{.kind=Kind::kRuntime,.opcode=unsigned(RuntimeOperation::kSyscall)};
  if((code&0xffffffe0u)==0xd53be020u || (code&0xffffffe0u)==0xd53be040u)
    return Decoded{.kind=Kind::kRuntime,.rd=code&31,.opcode=unsigned(RuntimeOperation::kReadCounter)};
  if((code&0xffffffe0u)==0xd50b7520u) {
    if((code&31)==31)return Decoded{.kind=Kind::kNop};
    return Decoded{.kind=Kind::kRuntime,.rn=code&31,.opcode=unsigned(RuntimeOperation::kInvalidateInstructionLine)};
  }
'''+mark,1)
s=s.replace('return kind == Kind::kBranch ||','return kind == Kind::kRuntime || kind == Kind::kBranch ||',1)
mark='bool SupportsArm64(uint32_t word, uint64_t pc) {'
s=s.replace(mark,'''bool IsArm64RuntimeBoundary(uint32_t word) {
  const auto d=Decode(word,0);
  return d && d->kind==Kind::kRuntime;
}
'''+mark,1)
s=s.replace('if (d->kind != Kind::kBranchRegister && d->target >= pc', 'if (d->kind != Kind::kRuntime && d->kind != Kind::kBranchRegister && d->target >= pc',1)
mark='      } else if (!IsBranch(d.kind)) {'
assert mark in s
s=s.replace(mark,'''      } else if(d.kind==Kind::kRuntime) {
        block.runtime=static_cast<RuntimeOperation>(d.opcode);
        block.runtime_pc=at;
        block.runtime_operand=block.runtime==RuntimeOperation::kInvalidateInstructionLine?
                              read(d.rn,false,at):constant(block.runtime==RuntimeOperation::kReadCounter?d.rd:0,at);
        // The ABI handler owns this instruction and may reenter translated
        // code, deliver a signal or invalidate the current code object.
        // Publish all state and leave the native activation before tail entry.
        block.successors.push_back(Edge{kInvalid,at,state});
        break;
'''+mark,1)
mark='    if (block.dynamic_target != kInvalid &&'
s=s.replace(mark,'''    if(block.runtime!=RuntimeOperation::kNone) {
      if(block.runtime>RuntimeOperation::kInvalidateInstructionLine ||
         !use(block.runtime_operand,Type::kI64) || block.dynamic_target!=kInvalid ||
         block.condition!=kInvalid || block.successors.size()!=1 ||
         block.successors[0].target!=kInvalid || block.runtime_pc!=block.successors[0].exit_pc ||
         block.runtime_pc<block.pc || block.runtime_pc>=r.source_end || block.runtime_pc%4)
        return "invalid runtime terminator";
    } else if(block.runtime_operand!=kInvalid || block.runtime_pc)
      return "runtime fields on ordinary block";
'''+mark,1)
mark='      return {ExecuteStatus::kExit};'
assert s.count(mark)==1
s=s.replace(mark,'''      // Reference execution never calls guest/host ABI services.
      return {block.runtime==RuntimeOperation::kNone?ExecuteStatus::kExit:ExecuteStatus::kRuntimeBoundary};''',1);p.write_text(s)
p=b/'optimizing_translator/native_allocation.cc';s=p.read_text().replace('root(b.dynamic_target);','root(b.dynamic_target);\n    root(b.runtime_operand);').replace('score(b.dynamic_target);','score(b.dynamic_target);\n    score(b.runtime_operand);').replace('use(b.dynamic_target, b.nodes.size());','use(b.dynamic_target, b.nodes.size());\n    use(b.runtime_operand, b.nodes.size());');p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text()
mark='      if (block.dynamic_target != kInvalid) {'
s=s.replace(mark,'''      if(block.runtime!=RuntimeOperation::kNone) {
        Read(*plan_.locations[block.runtime_operand],A::t0);
        as_.StD(A::t0,A::sp,plan_.spill_bytes+24);
        Materialize(Locations(block.successors[0].arguments));
        as_.LdD(A::a1,A::sp,plan_.spill_bytes+24);
        LiteRuntimeOperation operation=LiteRuntimeOperation::kSyscall;
        if(block.runtime==RuntimeOperation::kReadCounter)operation=LiteRuntimeOperation::kReadCounter;
        if(block.runtime==RuntimeOperation::kInvalidateInstructionLine)operation=LiteRuntimeOperation::kInvalidateInstructionLine;
        as_.LiOptimized(A::a2,static_cast<uint64_t>(operation));
        as_.AddiD(A::s7,A::s7,block.runtime_pc-region_.source_begin);
        as_.AddiD(A::sp,A::sp,frame_);
        auto* entry=params_.allow_dispatch && config::kLinkJumpsBetweenRegions?
                    berberis_entry_LiteRuntime:berberis_entry_LiteRuntimeAndExit;
        const auto address=reinterpret_cast<uint64_t>(entry);
        Reference(A::t0,address,CodeReferenceKind::kHostAddress,address);
        as_.Jirl(A::zero,A::t0,0);
      } else if (block.dynamic_target != kInvalid) {''',1)
s=s.replace('    words.push_back(word);','    words.push_back(word);\n    if(opt::IsArm64RuntimeBoundary(word))break;',1);p.write_text(s)
# Keep tests of genuinely unsupported opcodes rather than asserting a new
# supported SVC remains missing. BRK still uses the exception boundary path.
for name in ['runtime/arm64/unified_native_test.cc','runtime/arm64/unified_ir_test.cc']:
 p=b/name;s=p.read_text().replace('0xd4000001','0xd4200000');p.write_text(s)
