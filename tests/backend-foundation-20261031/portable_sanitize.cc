#include "berberis/optimizing_translator/region_ir.h"
#include "berberis/optimizing_translator/recovery_map.h"
#include <array>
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
 uint64_t random=0x9fe375428;
 auto next=[&](){random^=random<<13;random^=random>>7;return random^=random<<17;};
 FaultMemory memory;
 for(unsigned i=0;i<20000;++i){
  auto r=*b.region;auto& n=r.blocks[1].nodes[next()%r.blocks[1].nodes.size()];
  switch(next()%10){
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
  }
  GuestState state;Execute(r,state,memory,32);
  RecoveryRecord map;map.code_version=1;map.host_begin=0;map.host_end=4;
  for(unsigned s=0;s<kStateSlots;++s)map.slots[s]={LocationKind::kHome,SlotType(s),s,{}};
  auto& loc=map.slots[next()%kStateSlots];loc.kind=static_cast<LocationKind>(next()%256);loc.index=next();
  std::array<std::byte,16> spill{};Restore(map,{1,0,state,{},{},spill},state);
 }
 std::cout<<"20,000 malformed IR/recovery pairs checked under ASan/UBSan\n";
}
