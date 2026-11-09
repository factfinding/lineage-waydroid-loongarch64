#include "berberis/optimizing_translator/region_ir.h"
#include "berberis/optimizing_translator/native_allocation.h"
#include <iostream>
#include <array>
using namespace berberis::opt;
int main(){uint64_t pc;unsigned n;while(std::cin>>std::hex>>pc>>std::dec>>n){std::vector<uint32_t>w(n);for(auto&x:w)std::cin>>std::hex>>x;auto b=BuildArm64Region(w,pc);if(!b.region){std::cout<<"reject\n";continue;}auto&r=*b.region;std::array<unsigned,15>regs{4,5,6,7,8,9,10,11,14,15,16,17,18,19,20},vr{9,10,11,12,13,14,15,16,17,18,19,20,21,22,23};auto a=AllocateNative(r,regs,vr);std::cout<<std::hex<<pc<<std::dec<<" blocks "<<r.blocks.size()<<" spills "<<a->spilled_values<<"\n";for(unsigned i=0;i<r.blocks.size();++i){auto&bl=r.blocks[i];std::cout<<"block "<<i<<" +"<<bl.pc-pc<<"\n";for(auto&e:bl.successors){std::cout<<" edge "<<e.target<<": ";if(e.target==kInvalid)continue;for(unsigned s=0;s<kStateSlots;++s){auto x=*a->locations[e.arguments[s]],y=*a->locations[r.blocks[e.target].parameters[s]];if(x.kind!=y.kind||x.index!=y.index)std::cout<<"s"<<s<<"="<<unsigned(x.kind)<<":"<<x.index<<">"<<unsigned(y.kind)<<":"<<y.index<<" ";}std::cout<<"\n";}}}}
