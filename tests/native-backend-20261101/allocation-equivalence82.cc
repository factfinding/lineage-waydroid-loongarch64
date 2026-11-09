#include "berberis/optimizing_translator/native_allocation.h"
#include <array>
#include <cassert>
#include <chrono>
#include <iostream>
using namespace berberis::opt;
namespace berberis::opt {std::optional<NativeAllocation> AllocateNativeReference(const Region&,std::span<const unsigned>,std::span<const unsigned>);}
void Same(const NativeAllocation&a,const NativeAllocation&b){
 assert(a.spill_bytes==b.spill_bytes&&a.spilled_values==b.spilled_values&&a.last_use==b.last_use&&a.locations.size()==b.locations.size());
 for(unsigned i=0;i<a.locations.size();++i){assert(bool(a.locations[i])==bool(b.locations[i]));if(!a.locations[i])continue;
 auto&x=*a.locations[i];auto&y=*b.locations[i];assert(x.kind==y.kind&&x.type==y.type&&x.index==y.index&&x.constant==y.constant);}
}
int main(){
 uint64_t seed=0x46acd9128;auto next=[&]{seed=seed*6364136223846793005ULL+1;return seed>>32;};
 const std::array<uint32_t,10> base{0x8b020020,0xcb020020,0x9b027c20,0x8a020020,0xf9400020,0xf9000020,0x3dc00020,0x3d800020,0x4e22cc20,0x6e22dc20};
 const std::array<unsigned,16> regs{4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19};
 std::vector<Region> cases;unsigned comparisons=0;
 for(unsigned trial=0;trial<600;++trial){std::vector<uint32_t> words;
  unsigned len=1+next()%64;
  for(unsigned i=0;i<len;++i){unsigned kind=next()%base.size();uint32_t w=(base[kind]&~uint32_t(31|(31<<5)))|((next()%28)<<5)|(next()%28);
   if(kind<4||kind>=8)w=(w&~uint32_t(31<<16))|((next()%28)<<16);
   if(i&&i%8==0){int target=(next()%2)?0:std::min(i+4,len);int delta=int(target)-int(i);w=0xb5000000|((uint32_t(delta)&0x7ffff)<<5)|(next()%28);}
   words.push_back(w);
  }
  auto built=BuildArm64Region(words,0x4000,64);if(!built.region)continue;cases.push_back(std::move(*built.region));
 }
 std::chrono::nanoseconds reference{},current{};
 for(auto&r:cases)for(unsigned bank:{4u,8u,16u}){
  auto begin=std::chrono::steady_clock::now();auto old=AllocateNativeReference(r,std::span(regs).first(bank),std::span(regs).first(bank));auto middle=std::chrono::steady_clock::now();auto now=AllocateNative(r,std::span(regs).first(bank),std::span(regs).first(bank));auto end=std::chrono::steady_clock::now();
  assert(old&&now);Same(*old,*now);++comparisons;reference+=middle-begin;current+=end-middle;
 }
 std::cout<<"regions="<<cases.size()<<" exact_allocation_matches="<<comparisons<<" reference_ns="<<reference.count()<<" current_ns="<<current.count()<<" change_percent="<<(double(current.count())/reference.count()-1)*100<<"\n";
}
