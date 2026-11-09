#include "berberis/optimizing_translator/region_ir.h"
#include "berberis/optimizing_translator/recovery_map.h"
#include <array>
#include "berberis/optimizing_translator/native_allocation.h"
#include <cassert>
#include <iostream>
using namespace berberis::opt;
struct FaultMemory:Memory {
 bool Load(uint64_t,unsigned,uint64_t&) override{return false;}
 bool Store(uint64_t,unsigned,uint64_t) override{return false;}
};
int main(){
 const std::array<uint32_t,4> words{0x91000400,0xf9400020,0xf9000040,0x17fffffd};
 auto b=BuildArm64Region(words,0x4000);assert(b.region&&!Verify(*b.region));
 const std::array<uint32_t,5> vector_words{0x4e181c00,0x4e183c02,0x4e080c43,0x3cc10420,0x3c800020};
 auto vectors=BuildArm64Region(vector_words,0x4000);assert(vectors.region&&!Verify(*vectors.region));
 uint64_t random=0x9fe375428;
 auto next=[&](){random^=random<<13;random^=random>>7;return random^=random<<17;};
 FaultMemory memory;
 for(unsigned i=0;i<20000;++i){
  auto r=i%2?*b.region:*vectors.region;auto& n=r.blocks[1].nodes[next()%r.blocks[1].nodes.size()];
  switch(next()%14){
   case 0:n.inputs[next()%3]=next();break;
   case 1:n.memory_in=next();break;
   case 2:n.output=next();break;
   case 3:n.snapshot=next();break;
   case 4:n.op=static_cast<Op>(next()%256);break;
   case 5:n.access_bytes=next();break;
   case 6:r.blocks[1].successors[0].target=next();break;
   case 7:r.snapshots[0].values[next()%kSlots]=next();break;
   case 8:r.values[next()%r.values.size()].type=static_cast<Type>(next()%256);break;
   case 9:n.shift=next();break;
   case 10:r.blocks[1].dynamic_target=next();break;
   case 11:n.immediate=next();break;
   case 12:r.blocks[1].dynamic_target=r.blocks[1].parameters[next()%kSlots];break;
   case 13:n.width=next();break;
  }
  GuestState state;Execute(r,state,memory,32);
  const std::array<unsigned,4> regs{4,5,6,7}; AllocateNative(r,regs,regs);
  RecoveryRecord map;map.code_version=1;map.host_begin=0;map.host_end=4;
  for(unsigned s=0;s<kStateSlots;++s)map.slots[s]={LocationKind::kHome,SlotType(s),s,{}};
  auto& loc=map.slots[next()%kStateSlots];loc.kind=static_cast<LocationKind>(next()%256);loc.index=next();
  std::array<std::byte,16> spill{};Restore(map,{1,0,state,{},{},spill},state);
 }
 unsigned accepted = 0;
 for(unsigned i=0;i<100000;++i){
  std::array<uint32_t,1> raw{static_cast<uint32_t>(next())};
  auto decoded=BuildArm64Region(raw,0x4000);
  if(!decoded.region) continue;
  ++accepted; assert(!Verify(*decoded.region));
  GuestState state; for(auto& slot:state.slots) slot={next(),next()};
  Execute(*decoded.region,state,memory,32);
  const std::array<unsigned,4> regs{4,5,6,7}; assert(AllocateNative(*decoded.region,regs,regs));
 }
 std::cout<<"20,000 mutated IR/allocation/recovery cases and 100,000 raw ARM encodings ("<<accepted<<" accepted) checked under ASan/UBSan\n";
}
