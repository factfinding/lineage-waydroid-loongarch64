from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text()
s=s.replace('constexpr unsigned kStateSlots = 67;  // X0..30, SP, V0..31, NZCV, FPCR, FPSR.',
'''constexpr unsigned kStateSlots = 70;  // Registers, FP state and software exclusive monitor.
constexpr unsigned kReservationAddressSlot=67,kReservationLowSlot=68,kReservationHighSlot=69;''')
s=s.replace('  kAtomic,','  kAtomic,\n  kStoreExclusive,\n  kAlignmentCheck,',1)
s=s.replace('op == Op::kBarrier || op == Op::kAtomic;',
            'op == Op::kBarrier || op == Op::kAtomic || op == Op::kStoreExclusive || op == Op::kAlignmentCheck;',1)
s=s.replace('op != Op::kBarrier;','op != Op::kBarrier && op != Op::kAlignmentCheck;',1)
s=s.replace('  ValueId fpcr_in = kInvalid, fpsr_in = kInvalid, fpsr_out = kInvalid;',
'''  ValueId fpcr_in = kInvalid, fpsr_in = kInvalid, fpsr_out = kInvalid;
  std::array<ValueId,3> reservation_in{kInvalid,kInvalid,kInvalid};''',1)
s=s.replace('constexpr std::array<ValueId, 5> Inputs','constexpr std::array<ValueId, 8> Inputs')
s=s.replace('n.inputs[2], n.fpcr_in, n.fpsr_in};','n.inputs[2], n.fpcr_in, n.fpsr_in,n.reservation_in[0],n.reservation_in[1],n.reservation_in[2]};',1)
s=s.replace('kSemanticVersion = 41','kSemanticVersion = 42')
mark='  // Reference executor is sequential; callers may observe the ordered effect.'
s=s.replace(mark,'''  // Implementations that model a 16-byte cell must commit both halves or
  // neither. The generic scalar interface cannot promise this transaction.
  virtual bool CompareExchangePair(uint64_t, Bits, Bits, Bits&) {return false;}
'''+mark,1);p.write_text(s)
p=b/'optimizing_translator/include/berberis/optimizing_translator/recovery_map.h';s=p.read_text().replace('kFormatVersion = 1','kFormatVersion = 2');p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('  kAtomic,','  kAtomic,\n  kExclusiveLoad,\n  kExclusiveStore,\n  kClearExclusive,',1)
mark='  // LSE scalar compare/exchange'
s=s.replace(mark,'''  if((code&0xfffff0ffu)==0xd503305fu)return Decoded{.kind=Kind::kClearExclusive};
  const bool exclusive_load=(code&0x3f7f7c00u)==0x085f7c00u;
  const bool exclusive_pair_load=(code&0x3f7f0000u)==0x087f0000u;
  const bool exclusive_store=(code&0x3f607c00u)==0x08007c00u;
  const bool exclusive_pair_store=(code&0x3f600000u)==0x08200000u;
  if(exclusive_load || exclusive_pair_load || exclusive_store || exclusive_pair_store) {
    const bool pair=exclusive_pair_load || exclusive_pair_store;
    const unsigned size=code>>30,rt=code&31,rt2=(code>>10)&31,rs=(code>>16)&31;
    if(pair && (size<2 || (exclusive_pair_load && rt==rt2)))return std::nullopt;
    return Decoded{.kind=(exclusive_load || exclusive_pair_load)?Kind::kExclusiveLoad:Kind::kExclusiveStore,
                   .rd=(exclusive_load || exclusive_pair_load)?rt:rs,.rn=(code>>5)&31,.rm=rt,
                   .bytes=(1u<<size)*(pair?2:1),.opcode=(code>>15)&1,.ra=rt2,.vector=pair};
  }
'''+mark,1)
s=s.replace('return op == Op::kAtomic || op == Op::kLoad',
            'return op == Op::kStoreExclusive || op == Op::kAlignmentCheck || op == Op::kAtomic || op == Op::kLoad',1)
s=s.replace('    case Op::kAtomic:\n','    case Op::kStoreExclusive:\n    case Op::kAtomic:\n',1)
s=s.replace('    case Op::kLoad:\n','    case Op::kAlignmentCheck:\n    case Op::kLoad:\n',1)
mark='      } else if (d.kind == Kind::kAtomic) {'
assert mark in s
s=s.replace(mark,'''      } else if(d.kind==Kind::kClearExclusive) {
        state[kReservationAddressSlot]=constant(0,at);
      } else if(d.kind==Kind::kExclusiveLoad) {
        const auto address=read(d.rn,true,at);
        emit(Node{.op=Op::kAlignmentCheck,.inputs={address,kInvalid,kInvalid},.pc=at,
                  .access_bytes=uint8_t(d.bytes)},false);
        const auto low=emit(Node{.op=Op::kLoad,.inputs={address,kInvalid,kInvalid},.pc=at,
                                 .access_bytes=uint8_t(std::min(d.bytes,8u))});
        auto high=state[kReservationHighSlot];
        if(d.bytes==16)high=emit(Node{.op=Op::kLoad,
                                     .inputs={imm(Op::kAdd,address,8),kInvalid,kInvalid},.pc=at,.access_bytes=8});
        if(d.opcode)emit(Node{.op=Op::kBarrier,.pc=at,.immediate=15,.shift=1},false);
        state[kReservationAddressSlot]=address;state[kReservationLowSlot]=low;state[kReservationHighSlot]=high;
        result=d.vector && d.bytes==8?imm(Op::kAnd,low,UINT32_MAX):low;
        if(d.vector && d.ra!=31)state[d.ra]=d.bytes==16?high:imm(Op::kLsr,low,32);
      } else if(d.kind==Kind::kExclusiveStore) {
        auto low=read(d.rm,false,at),high=d.vector?read(d.ra,false,at):constant(0,at);
        if(d.vector && d.bytes==8){low=raw(Op::kOr,imm(Op::kAnd,low,UINT32_MAX),imm(Op::kShl,high,32));high=constant(0,at);}
        result=emit(Node{.op=Op::kStoreExclusive,.inputs={read(d.rn,true,at),low,high},
                         .pc=at,.access_bytes=uint8_t(d.bytes),.shift=uint8_t(d.opcode),
                         .reservation_in={state[kReservationAddressSlot],state[kReservationLowSlot],state[kReservationHighSlot]}});
        state[kReservationAddressSlot]=constant(0,at);
'''+mark,1)
# Pair flags are a decoder aid, not a vector architectural destination.
s=s.replace('if (result != kInvalid &&\n          (d.vector ||',
'''if (result != kInvalid &&
          ((d.vector && d.kind!=Kind::kExclusiveLoad && d.kind!=Kind::kExclusiveStore) ||''',1)
s=s.replace('state[(d.vector ? 32 : 0) + d.rd] = result;',
'''state[((d.vector && d.kind!=Kind::kExclusiveLoad && d.kind!=Kind::kExclusiveStore)?32:0)+d.rd] = result;''',1)
mark='      if (n.op == Op::kCondition &&'
s=s.replace(mark,'''      if(n.op==Op::kStoreExclusive) {
        if(n.width!=64 || n.immediate || n.shift>1 || n.signed_load)return "invalid exclusive store";
        for(auto id:n.reservation_in)if(!use(id,Type::kI64))return "invalid exclusive monitor input";
      } else if(n.reservation_in!=std::array<ValueId,3>{kInvalid,kInvalid,kInvalid})return "monitor on unrelated node";
      if(n.op==Op::kAlignmentCheck && (n.width!=64 || n.immediate || n.shift || n.signed_load))
        return "invalid alignment check";
'''+mark,1)
s=s.replace('!(vector_memory && n.access_bytes == 16)',
            '!((vector_memory || n.op==Op::kStoreExclusive || n.op==Op::kAlignmentCheck) && n.access_bytes == 16)',1)
mark='        case Op::kAtomic:'
s=s.replace(mark,'''        case Op::kAlignmentCheck:
          if(input(0)&(n.access_bytes-1)) {
            const auto& snap=r.snapshots[n.snapshot];materialize(snap.values,snap.pc);
            return {ExecuteStatus::kMemoryFault,n.snapshot,input(0)};
          }
          break;
        case Op::kStoreExclusive: {
          result=1;
          if(input(0)!=values[n.reservation_in[0]].low)break;
          Bits expected{values[n.reservation_in[1]].low,values[n.reservation_in[2]].low},old{};
          bool ok;
          if(n.access_bytes==16) {
            ok=!(input(0)&15) && memory.CompareExchangePair(input(0),expected,{input(1),input(2)},old);
            result=old==expected?0:1;
          } else {
            ok=memory.Atomic(input(0),n.access_bytes,0,expected.low,input(1),old.low);
            const auto mask=n.access_bytes==8?UINT64_MAX:((uint64_t{1}<<(n.access_bytes*8))-1);
            result=old.low==(expected.low&mask)?0:1;
          }
          if(!ok){const auto& snap=r.snapshots[n.snapshot];materialize(snap.values,snap.pc);
                  return {ExecuteStatus::kMemoryFault,n.snapshot,input(0)};}
          break;
        }
'''+mark,1);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text()
s=s.replace('if (n.op == Op::kAtomic) return true;', 'if (n.op == Op::kAtomic || n.op==Op::kStoreExclusive) return true;',1)
mark='int Home(unsigned slot) {'
s=s.replace(mark,mark+'''
  if(slot==kReservationAddressSlot)return offsetof(ThreadState,cpu.reservation_address);
  if(slot==kReservationLowSlot)return offsetof(ThreadState,cpu.reservation_value);
  if(slot==kReservationHighSlot)return offsetof(ThreadState,cpu.reservation_value)+8;''',1)
s=s.replace('if (slot >= kFpcrSlot)','if (slot == kFpcrSlot || slot == kFpsrSlot)')
mark='  void Emit(const Node& n, const Block&) {'
s=s.replace(mark,r'''
  void ExclusiveStore(const Node& n,const std::optional<ValueLocation>& output) {
    const unsigned base=plan_.spill_bytes+32+(HasFloatingPoint(region_)?kFpScratchBytes:0);
    auto locations=plan_.locations;
    for(unsigned i=0;i<7;++i){const auto reg=kRegisters[8+i];as_.StD(reg,A::sp,base+8*i);
      for(auto& loc:locations)if(loc && loc->kind==LocationKind::kGpr && loc->index==reg.GetPhysicalIndex())
        *loc={LocationKind::kSpill,Type::kI64,base+8*i,{}};}
    auto record=LowerRecovery(region_,n.snapshot,locations,1,as_.pc(),as_.pc()+4,{32,32,frame_});
    CHECK(record);auto* recover=as_.MakeLabel();recoveries_.push_back({recover,*record});
    auto* fail=as_.MakeLabel();auto* done=as_.MakeLabel();auto* retry=as_.MakeLabel();
    Read(*locations[n.inputs[0]],A::t0);Read(*locations[n.reservation_in[0]],A::t1);
    as_.Bne(A::t0,A::t1,*fail);as_.BstrpickD(A::t0,A::t0,55,0);
    if(n.access_bytes>1){as_.Andi(A::t3,A::t0,n.access_bytes-1);as_.Bnez(A::t3,*recover);}
    Read(*locations[n.reservation_in[1]],A::t1);Read(*locations[n.reservation_in[2]],A::t2);
    Read(*locations[n.inputs[1]],A::t3);Read(*locations[n.inputs[2]],A::t4);
    as_.Dbar(0);
    if(n.access_bytes<4) {
      as_.LiOptimized(A::t7,n.access_bytes==1?255:65535);as_.And(A::t1,A::t1,A::t7);as_.And(A::t3,A::t3,A::t7);
      as_.Andi(A::t8,A::t0,3);as_.SlliD(A::t8,A::t8,3);as_.LiOptimized(A::t2,~UINT64_C(3));as_.And(A::t0,A::t0,A::t2);
      as_.Bind(retry);as_.SetRecoveryPoint(recover);as_.LlW(A::t5,A::t0);
      as_.BstrpickD(A::t5,A::t5,31,0);as_.SrlW(A::t6,A::t5,A::t8);as_.And(A::t6,A::t6,A::t7);
      as_.Bne(A::t6,A::t1,*fail);
      as_.SllW(A::t4,A::t3,A::t8);as_.SllW(A::t2,A::t7,A::t8);as_.Andn(A::t2,A::t5,A::t2);as_.Or(A::t2,A::t2,A::t4);
      as_.SetRecoveryPoint(recover);as_.ScW(A::t2,A::t0);as_.Beqz(A::t2,*retry);
    } else {
      if(n.access_bytes==4){as_.BstrpickD(A::t1,A::t1,31,0);as_.BstrpickD(A::t3,A::t3,31,0);}
      as_.Bind(retry);as_.SetRecoveryPoint(recover);
      if(n.access_bytes==4){as_.LlW(A::t5,A::t0);as_.BstrpickD(A::t5,A::t5,31,0);}else as_.LlD(A::t5,A::t0);
      if(n.access_bytes==16){as_.SetRecoveryPoint(recover);as_.LdD(A::t6,A::t0,8);as_.Bne(A::t6,A::t2,*fail);}
      as_.Bne(A::t5,A::t1,*fail);as_.Move(A::t7,A::t3);as_.SetRecoveryPoint(recover);
      if(n.access_bytes==16)as_.ScQ(A::t7,A::t4,A::t0);
      else if(n.access_bytes==8)as_.ScD(A::t7,A::t0);else as_.ScW(A::t7,A::t0);
      as_.Beqz(A::t7,*retry);
    }
    as_.Dbar(0);as_.Move(A::t1,A::zero);as_.B(*done);
    as_.Bind(fail);as_.LiOptimized(A::t1,1);as_.Bind(done);
    for(unsigned i=0;i<7;++i)as_.LdD(kRegisters[8+i],A::sp,base+8*i);
    if(output)Write(*output,A::t1);
  }
''' +mark,1)
mark='    if (n.op == Op::kAtomic) {'
s=s.replace(mark,'''    if(n.op==Op::kStoreExclusive){ExclusiveStore(n,output);return;}
    if(n.op==Op::kAlignmentCheck) {
      Read(*plan_.locations[n.inputs[0]],A::t0);as_.Andi(A::t0,A::t0,n.access_bytes-1);
      auto record=LowerRecovery(region_,n.snapshot,plan_.locations,1,as_.pc(),as_.pc()+4,{32,32,frame_});
      CHECK(record);auto* label=as_.MakeLabel();recoveries_.push_back({label,*record});as_.Bnez(A::t0,*label);return;
    }
'''+mark,1)
mark='  if (needs_lsx && !(hwcap & HWCAP_LOONGARCH_LSX)) return {false, start};'
s=s.replace(mark,mark+'''
  for(const auto& b:built.region->blocks)for(const auto& n:b.nodes)
    if(n.op==Op::kStoreExclusive && n.access_bytes==16 && !(hwcap&(1UL<<15)))return {false,start};
''',1);p.write_text(s)
