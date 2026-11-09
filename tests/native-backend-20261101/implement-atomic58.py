from pathlib import Path
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text()
s=s.replace('  kBarrier,\n  kLoad,','  kBarrier,\n  kAtomic,\n  kLoad,')
s=s.replace('         op == Op::kBarrier;','         op == Op::kBarrier || op == Op::kAtomic;',1)
s=s.replace('kSemanticVersion = 40','kSemanticVersion = 41')
mark='  // Reference executor is sequential; callers may observe the ordered effect.'
s=s.replace(mark,'''  // Sequential reference model only. Production lowering uses host atomic
  // operations. Failure must leave the addressed cell unchanged.
  virtual bool Atomic(uint64_t address, unsigned bytes, unsigned operation,
                      uint64_t operand, uint64_t desired, uint64_t& old) {
    if((address&(bytes-1)) || !Load(address,bytes,old))return false;
    const uint64_t mask=bytes==8?UINT64_MAX:((uint64_t{1}<<(bytes*8))-1);
    old&=mask;operand&=mask;desired&=mask;
    if(operation==0 && old!=operand)return true;
    uint64_t value=desired;
    if(operation==1)value=operand;
    if(operation==2)value=old+operand;
    if(operation==3)value=old&~operand;
    if(operation==4)value=old^operand;
    if(operation==5)value=old|operand;
    return Store(address,bytes,value&mask);
  }
'''+mark,1);p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('  kMteMemory,','  kMteMemory,\n  kAtomic,',1)
mark='  // Existing user-mode MTE policy:'
assert mark in s
s=s.replace(mark,'''  // LSE scalar compare/exchange, exchange, add and bitwise RMW.
  // Inputs remain SSA values even when architectural source/destination alias.
  const bool cas=(code&0x3fa07c00u)==0x08a07c00u;
  const bool exchange_add=(code&0x3f207c00u)==0x38200000u;
  const bool bitwise=(code&0x3f20cc00u)==0x38200000u && ((code>>12)&3);
  if(cas || exchange_add || bitwise) {
    const unsigned rs=(code>>16)&31,rt=code&31;
    const unsigned operation=cas?0:exchange_add?((code&0x8000)?1:2):2+((code>>12)&3);
    const unsigned acquire=(code>>(cas?22:23))&1,release=(code>>(cas?15:22))&1;
    return Decoded{.kind=Kind::kAtomic,.rd=cas?rs:rt,.rn=(code>>5)&31,.rm=rs,
                   .bytes=1u<<(code>>30),.opcode=operation,.ra=rt,.imms=acquire|(release<<1)};
  }
'''+mark,1)
s=s.replace('return op == Op::kLoad || op == Op::kStore || op == Op::kVectorLoad || op == Op::kVectorStore;',
'''return op == Op::kAtomic || op == Op::kLoad || op == Op::kStore || op == Op::kVectorLoad || op == Op::kVectorStore;''',1)
s=s.replace('    case Op::kSelect:\n','    case Op::kAtomic:\n    case Op::kSelect:\n',1)
mark='      } else if (d.kind == Kind::kMteMemory) {'
assert mark in s
s=s.replace(mark,'''      } else if(d.kind==Kind::kAtomic) {
        result=emit(Node{.op=Op::kAtomic,
                         .inputs={read(d.rn,true,at),read(d.rm,false,at),
                                  d.opcode==0?read(d.ra,false,at):constant(0,at)},
                         .pc=at,.immediate=d.opcode,.access_bytes=uint8_t(d.bytes),
                         .shift=uint8_t(d.imms)});
'''+mark,1)
mark='      if (n.op == Op::kCondition &&'
s=s.replace(mark,'''      if(n.op==Op::kAtomic && (n.width!=64 || n.immediate>5 || n.shift>3 || n.signed_load))
        return "invalid atomic semantics";
'''+mark,1)
mark='        case Op::kBarrier:'
s=s.replace(mark,'''        case Op::kAtomic:
          if(!memory.Atomic(input(0),n.access_bytes,n.immediate,input(1),input(2),result)) {
            const auto& snap=r.snapshots[n.snapshot];materialize(snap.values,snap.pc);
            return {ExecuteStatus::kMemoryFault,n.snapshot,input(0)};
          }
          break;
'''+mark,1);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text()
mark='constexpr unsigned kFpScratchBytes = 288;'
s=s.replace(mark,'''bool HasAtomic(const Region& r) {
  for(const auto& b:r.blocks)for(const auto& n:b.nodes)if(n.op==Op::kAtomic)return true;
  return false;
}
'''+mark,1)
s=s.replace('(HasFloatingPoint(r) ? kFpScratchBytes : 0) + 15)',
            '(HasFloatingPoint(r) ? kFpScratchBytes : 0) + (HasAtomic(r)?64:0) + 15)',1)
mark='  void Emit(const Node& n, const Block&) {'
assert mark in s
s=s.replace(mark,r'''
  void Atomic(const Node& n,const std::optional<ValueLocation>& output) {
    const unsigned base=plan_.spill_bytes+32+(HasFloatingPoint(region_)?kFpScratchBytes:0);
    // This lowering owns t2..t8 temporarily. Save their current SSA values in
    // the activation and rewrite the recovery recipe before clobbering them.
    auto locations=plan_.locations;
    for(unsigned i=0;i<7;++i) {
      const auto reg=kRegisters[8+i];as_.StD(reg,A::sp,base+8*i);
      for(auto& loc:locations)if(loc && loc->kind==LocationKind::kGpr && loc->index==reg.GetPhysicalIndex())
        *loc={LocationKind::kSpill,Type::kI64,base+8*i,{}};
    }
    auto record=LowerRecovery(region_,n.snapshot,locations,1,as_.pc(),as_.pc()+4,{32,32,frame_});
    CHECK(record);auto* recover=as_.MakeLabel();recoveries_.push_back({recover,*record});
    Read(*locations[n.inputs[0]],A::t0);as_.BstrpickD(A::t0,A::t0,55,0);
    Read(*locations[n.inputs[1]],A::t1);Read(*locations[n.inputs[2]],A::t2);
    // An unaligned atomic must not be changed into a containing-word access.
    // Exit with its pre-instruction state for the established fault path.
    if(n.access_bytes>1){as_.Andi(A::t3,A::t0,n.access_bytes-1);as_.Bnez(A::t3,*recover);}
    auto* retry=as_.MakeLabel();auto* done=as_.MakeLabel();
    const bool cas=n.immediate==0;
    as_.Dbar(0);
    if(n.access_bytes>=4 && !cas) {
      if(n.immediate==3){as_.LiOptimized(A::t3,UINT64_MAX);as_.Xor(A::t1,A::t1,A::t3);}
      as_.SetRecoveryPoint(recover);
      const bool w=n.access_bytes==4;
      switch(n.immediate) {
        case 1:w?as_.AmswapDbW(A::t5,A::t1,A::t0):as_.AmswapDbD(A::t5,A::t1,A::t0);break;
        case 2:w?as_.AmaddDbW(A::t5,A::t1,A::t0):as_.AmaddDbD(A::t5,A::t1,A::t0);break;
        case 3:w?as_.AmandDbW(A::t5,A::t1,A::t0):as_.AmandDbD(A::t5,A::t1,A::t0);break;
        case 4:w?as_.AmxorDbW(A::t5,A::t1,A::t0):as_.AmxorDbD(A::t5,A::t1,A::t0);break;
        case 5:w?as_.AmorDbW(A::t5,A::t1,A::t0):as_.AmorDbD(A::t5,A::t1,A::t0);break;
      }
      if(w)as_.BstrpickD(A::t5,A::t5,31,0);
    } else if(n.access_bytes<4) {
      as_.LiOptimized(A::t7,n.access_bytes==1?255:65535);
      as_.And(A::t1,A::t1,A::t7);as_.And(A::t2,A::t2,A::t7);
      as_.Andi(A::t8,A::t0,3);as_.SlliD(A::t8,A::t8,3);
      as_.LiOptimized(A::t3,~UINT64_C(3));as_.And(A::t0,A::t0,A::t3);
      as_.Bind(retry);as_.SetRecoveryPoint(recover);as_.LlW(A::t4,A::t0);
      as_.BstrpickD(A::t4,A::t4,31,0);as_.SrlW(A::t5,A::t4,A::t8);as_.And(A::t5,A::t5,A::t7);
      if(cas){as_.Bne(A::t5,A::t1,*done);as_.Move(A::t6,A::t2);}
      else if(n.immediate==1)as_.Move(A::t6,A::t1);
      else if(n.immediate==2)as_.AddD(A::t6,A::t5,A::t1);
      else if(n.immediate==3)as_.Andn(A::t6,A::t5,A::t1);
      else if(n.immediate==4)as_.Xor(A::t6,A::t5,A::t1);
      else as_.Or(A::t6,A::t5,A::t1);
      as_.And(A::t6,A::t6,A::t7);as_.SllW(A::t6,A::t6,A::t8);
      as_.SllW(A::t3,A::t7,A::t8);as_.Andn(A::t3,A::t4,A::t3);as_.Or(A::t3,A::t3,A::t6);
      as_.SetRecoveryPoint(recover);as_.ScW(A::t3,A::t0);as_.Beqz(A::t3,*retry);
    } else {
      if(n.access_bytes==4){as_.BstrpickD(A::t1,A::t1,31,0);as_.BstrpickD(A::t2,A::t2,31,0);}
      as_.Bind(retry);as_.SetRecoveryPoint(recover);
      if(n.access_bytes==4){as_.LlW(A::t5,A::t0);as_.BstrpickD(A::t5,A::t5,31,0);}
      else as_.LlD(A::t5,A::t0);
      as_.Bne(A::t5,A::t1,*done);as_.Move(A::t3,A::t2);
      as_.SetRecoveryPoint(recover);
      if(n.access_bytes==4)as_.ScW(A::t3,A::t0);else as_.ScD(A::t3,A::t0);
      as_.Beqz(A::t3,*retry);
    }
    as_.Bind(done);as_.Dbar(0);as_.Move(A::t1,A::t5);
    for(unsigned i=0;i<7;++i)as_.LdD(kRegisters[8+i],A::sp,base+8*i);
    if(output)Write(*output,A::t1);
  }
''' +mark,1)
mark='    if (n.op == Op::kVectorAlu) {'
s=s.replace(mark,'''    if(n.op==Op::kAtomic){Atomic(n,output);return;}
'''+mark,1);p.write_text(s)
