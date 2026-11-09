#include "berberis/optimizing_translator/region_ir.h"
#include "berberis/optimizing_translator/recovery_map.h"
#include <array>
#include "berberis/optimizing_translator/native_allocation.h"
#include <cassert>
#include <iostream>
using namespace berberis::opt;
namespace berberis::opt {std::optional<NativeAllocation> AllocateNativeReference(const Region&,std::span<const unsigned>,std::span<const unsigned>);}
void Same(const NativeAllocation&a,const NativeAllocation&b){
 assert(a.spill_bytes==b.spill_bytes&&a.spilled_values==b.spilled_values&&a.last_use==b.last_use&&a.locations.size()==b.locations.size());
 for(unsigned i=0;i<a.locations.size();++i){assert(bool(a.locations[i])==bool(b.locations[i]));if(!a.locations[i])continue;
 auto&x=*a.locations[i];auto&y=*b.locations[i];assert(x.kind==y.kind&&x.type==y.type&&x.index==y.index&&x.constant==y.constant);}
}

void CheckAllocation(const Region& r, const NativeAllocation& p) {
 const std::array<unsigned,4> reference_regs{4,5,6,7}; auto reference=AllocateNativeReference(r,reference_regs,reference_regs);assert(reference);Same(*reference,p);
 for (unsigned bi=0; bi<r.blocks.size();++bi) {
  const auto& b=r.blocks[bi]; std::vector<int> last(r.values.size(),-1);
  auto use=[&](ValueId v,int at){if(v!=kInvalid)last[v]=std::max(last[v],at);};
  for(unsigned at=0;at<b.nodes.size();++at){const auto& n=b.nodes[at];
   if(!HasMemoryEffect(n.op)&&(n.output==kInvalid||!p.locations[n.output])&&(n.fpsr_out==kInvalid||!p.locations[n.fpsr_out]))continue;
   for(auto v:Inputs(n))use(v,at);
   if(n.snapshot!=kInvalid)for(auto v:r.snapshots[n.snapshot].values)use(v,at);
  }
  use(b.condition,b.nodes.size());use(b.dynamic_target,b.nodes.size());use(b.runtime_operand,b.nodes.size());
  for(auto&e:b.successors)for(auto v:e.arguments)use(v,b.nodes.size());
  for(unsigned phase=0;phase<=b.nodes.size()*2;++phase){std::vector<ValueId>live;
   for(ValueId v=0;v<r.values.size();++v){auto&x=r.values[v];auto&loc=p.locations[v];
    if(x.block!=bi||x.definition*2+1>int(phase)||last[v]*2<int(phase)||!loc)continue;
    if(loc->kind!=LocationKind::kGpr&&loc->kind!=LocationKind::kVector&&loc->kind!=LocationKind::kSpill)continue;
    for(auto z:live){auto&o=*p.locations[z];if(loc->kind!=o.kind)continue;
     if(loc->kind==LocationKind::kSpill){unsigned a=loc->type==Type::kV128?16:8,b=o.type==Type::kV128?16:8;assert(loc->index+a<=o.index||o.index+b<=loc->index);}
     else assert(loc->index!=o.index);
    }live.push_back(v);
   }
  }
 }
}
struct FaultMemory:Memory {
 bool Load(uint64_t,unsigned,uint64_t&) override{return false;}
 bool Store(uint64_t,unsigned,uint64_t) override{return false;}
};
int main(){
 const std::array<uint32_t,4> words{0x91000400,0xf9400020,0xf9000040,0x17fffffd};
 auto b=BuildArm64Region(words,0x4000);assert(b.region&&!Verify(*b.region));
 const std::array<uint32_t,5> vector_words{0x4e181c00,0x4e183c02,0x4e080c43,0x3cc10420,0x3c800020};
 auto vectors=BuildArm64Region(vector_words,0x4000);assert(vectors.region&&!Verify(*vectors.region));
 const std::array<uint32_t,4> fp_words{0x6e22dc20,0x4e22cc20,0xf9400020,0xd53b4423};
 auto fp=BuildArm64Region(fp_words,0x4000);assert(fp.region&&!Verify(*fp.region));
 const std::array<uint32_t,4> controls{0xd51b4400,0xd51b4421,0xf9400043,0xd53b4404};
 auto control=BuildArm64Region(controls,0x4000);assert(control.region&&!Verify(*control.region));
 const std::array<uint32_t,4> fused_words{0x1f420c20,0x1f628c24,0x1e6618a4,0xf9400020};
 auto fused=BuildArm64Region(fused_words,0x4000);assert(fused.region&&!Verify(*fused.region));
 const std::array<uint32_t,4> general_words{0x9e030020,0x1e620022,0x9e6303ff,0xf9400020};
 auto general=BuildArm64Region(general_words,0x4000);assert(general.region&&!Verify(*general.region));
 const std::array<uint32_t,4> conversion_words{0x1e63c020,0x1ee2c002,0x4e616820,0xf9400020};
 auto conversion=BuildArm64Region(conversion_words,0x4000);assert(conversion.region&&!Verify(*conversion.region));
 const std::array<uint32_t,4> compare_words{0x1e222020,0x1e240478,0x1e664ca0,0xf9400149};
 auto compare=BuildArm64Region(compare_words,0x4000);assert(compare.region&&!Verify(*compare.region));
 const std::array<uint32_t,4> fixed_words{0x1e58fc20,0x9e590062,0x4f20fca4,0xf9400149};
 auto fixed=BuildArm64Region(fixed_words,0x4000);assert(fixed.region&&!Verify(*fixed.region));
 const std::array<uint32_t,4> reduce_words{0x6e30c820,0x9eaf0040,0x9eae0003,0xf9400149};
 auto reduce=BuildArm64Region(reduce_words,0x4000);assert(reduce.region&&!Verify(*reduce.region));
 const std::array<uint32_t,4> structure_words{0x4cdf005e,0x4c9f007e,0x4ddfc05e,0xf9400149};
 auto structure=BuildArm64Region(structure_words,0x4000);assert(structure.region&&!Verify(*structure.region));
 const std::array<uint32_t,4> simd_words{0x4e228420,0x6e205803,0x6e034004,0xf9400149};
 auto simd=BuildArm64Region(simd_words,0x4000);assert(simd.region&&!Verify(*simd.region));
 const std::array<uint32_t,4> saturation_words{0x5e220c20,0x7e203820,0xd53b4427,0xf9400149};
 auto saturation=BuildArm64Region(saturation_words,0x4000);assert(saturation.region&&!Verify(*saturation.region));
 const std::array<uint32_t,4> pair_words{0x4e22bc20,0x4e31b803,0x5ef1b824,0xf9400149};
 auto pair=BuildArm64Region(pair_words,0x4000);assert(pair.region&&!Verify(*pair.region));
 const std::array<uint32_t,4> wide_words{0x0e228020,0x4f088c20,0x4e225420,0xf9400149};
 auto wide=BuildArm64Region(wide_words,0x4000);assert(wide.region&&!Verify(*wide.region));
 const std::array<uint32_t,4> satnarrow_words{0x5e214820,0x4e214820,0xd53b4427,0xf9400149};
 auto satnarrow=BuildArm64Region(satnarrow_words,0x4000);assert(satnarrow.region&&!Verify(*satnarrow.region));
 const std::array<uint32_t,4> satshift_words{0x5f097420,0xd53b4427,0x6e201c00,0xf9400149};
 auto satshift=BuildArm64Region(satshift_words,0x4000);assert(satshift.region&&!Verify(*satshift.region));
 const std::array<uint32_t,4> longsum_words{0x0e202820,0x0e224020,0x0e303820,0xf9400149};
 auto longsum=BuildArm64Region(longsum_words,0x4000);assert(longsum.region&&!Verify(*longsum.region));
 const std::array<uint32_t,4> indexed_words{0x4f7f2800,0x6f7f0801,0x4e1f0422,0xf9400149};
 auto indexed=BuildArm64Region(indexed_words,0x4000);assert(indexed.region&&!Verify(*indexed.region));
 const std::array<uint32_t,4> immediate_words{0x4f001420,0x2f001421,0x4f07e7ff,0xf9400149};
 auto immediate=BuildArm64Region(immediate_words,0x4000);assert(immediate.region&&!Verify(*immediate.region));
 const std::array<uint32_t,4> satvariable_words{0x4e224c20,0x6e225c22,0xd53b4427,0xf9400149};
 auto satvariable=BuildArm64Region(satvariable_words,0x4000);assert(satvariable.region&&!Verify(*satvariable.region));
 const std::array<uint32_t,4> satmul_words{0x5e62b420,0x4f7fd820,0xd53b4427,0xf9400149};
 auto satmul=BuildArm64Region(satmul_words,0x4000);assert(satmul.region&&!Verify(*satmul.region));
 const std::array<uint32_t,4> table_words{0x4e0863c2,0x0e0873c3,0x4e1f0000,0xf9400149};
 auto table=BuildArm64Region(table_words,0x4000);assert(table.region&&!Verify(*table.region));
 const std::array<uint32_t,4> dot_words{0x4e829420,0x4fbfe820,0x2e9f9421,0xf9400149};
 auto dot=BuildArm64Region(dot_words,0x4000);assert(dot.region&&!Verify(*dot.region));
 const std::array<uint32_t,4> poly_words{0x0ee2e020,0x4e22e020,0x6e229c22,0xf9400149};
 auto poly=BuildArm64Region(poly_words,0x4000);assert(poly.region&&!Verify(*poly.region));
 const std::array<uint32_t,4> aes_words{0x4e284820,0x4e286802,0x4e285823,0xf9400149};
 auto aes=BuildArm64Region(aes_words,0x4000);assert(aes.region&&!Verify(*aes.region));
 const std::array<uint32_t,4> sha_words{0x5e024020,0x5e026020,0x5e280820,0xf9400149};
 auto sha=BuildArm64Region(sha_words,0x4000);assert(sha.region&&!Verify(*sha.region));
 const std::array<uint32_t,4> crc_words{0x9ac14c00,0x2e213862,0x1ac15002,0xf9400149};
 auto crc=BuildArm64Region(crc_words,0x4000);assert(crc.region&&!Verify(*crc.region));
 const std::array<uint32_t,4> runtime_words{0xf9400020,0x91000442,0xd503201f,0xd53be043};
 auto runtime=BuildArm64Region(runtime_words,0x4000);assert(runtime.region&&!Verify(*runtime.region));
 const std::array<uint32_t,4> memory_words{0xd9e01420,0xc89ffc62,0xc8dffca4,0xd503201f};
 auto ordered=BuildArm64Region(memory_words,0x4000);assert(ordered.region&&!Verify(*ordered.region));
 const std::array<uint32_t,4> atomic_words{0xf8210002,0xc8a27c01,0xd503201f,0xd503201f};
 auto atomic=BuildArm64Region(atomic_words,0x4000);assert(atomic.region&&!Verify(*atomic.region));
 const std::array<uint32_t,4> exclusive_words{0xc85ffc01,0x91000421,0xc802fc01,0xd5033f5f};
 auto exclusive=BuildArm64Region(exclusive_words,0x4000);assert(exclusive.region&&!Verify(*exclusive.region));
 const std::array<uint32_t,4> pair_exclusive_words{0xc87f8801,0xc8259003,0xd503201f,0xd503201f};
 auto pair_exclusive=BuildArm64Region(pair_exclusive_words,0x4000);assert(pair_exclusive.region&&!Verify(*pair_exclusive.region));
 const std::array<uint32_t,4> tls_words{0xd53bd040,0xd51bd041,0xd53bd042,0xf9400064};
 auto tls=BuildArm64Region(tls_words,0x4000);assert(tls.region&&!Verify(*tls.region));
 uint64_t random=0x9fe375428;
 auto next=[&](){random^=random<<13;random^=random>>7;return random^=random<<17;};
 FaultMemory memory;
 for(unsigned i=0;i<20000;++i){
  auto r=i%34==0?*b.region:i%34==1?*vectors.region:i%34==2?*fp.region:i%34==3?*control.region:i%34==4?*fused.region:i%34==5?*general.region:i%34==6?*conversion.region:i%34==7?*compare.region:i%34==8?*fixed.region:i%34==9?*reduce.region:i%34==10?*structure.region:i%34==11?*simd.region:i%34==12?*saturation.region:i%34==13?*pair.region:i%34==14?*wide.region:i%34==15?*satnarrow.region:i%34==16?*satshift.region:i%34==17?*longsum.region:i%34==18?*indexed.region:i%34==19?*immediate.region:i%34==20?*satvariable.region:i%34==21?*satmul.region:i%34==22?*table.region:i%34==23?*dot.region:i%34==24?*poly.region:i%34==25?*aes.region:i%34==26?*sha.region:i%34==27?*crc.region:i%34==28?*runtime.region:i%34==29?*ordered.region:i%34==30?*atomic.region:i%34==31?*exclusive.region:i%34==32?*pair_exclusive.region:*tls.region;auto& n=r.blocks[1].nodes[next()%r.blocks[1].nodes.size()];
  switch(next()%37){
   case 0:n.inputs[next()%3]=next();break;
   case 1:n.memory_in=next();break;
   case 2:n.output=next();break;
   case 3:n.snapshot=next();break;
   case 4:n.op=static_cast<Op>(next()%336);break;
   case 5:n.access_bytes=next();break;
   case 6:r.blocks[1].successors[0].target=next();break;
   case 7:r.snapshots[0].values[next()%kSlots]=next();break;
   case 8:r.values[next()%r.values.size()].type=static_cast<Type>(next()%336);break;
   case 9:n.shift=next();break;
   case 10:r.blocks[1].dynamic_target=next();break;
   case 11:n.immediate=next();break;
   case 12:r.blocks[1].dynamic_target=r.blocks[1].parameters[next()%kSlots];break;
   case 13:n.width=next();break;
   case 14:n.fpcr_in=next();break;
   case 15:n.fpsr_in=next();break;
   case 16:n.fpsr_out=next();break;
   case 17:n.fp.operation=static_cast<FpOperation>(next()%336);break;
   case 18:n.fp.lanes=next();break;
   case 19:n.fp.element=next();break;
   case 20:n.fp.indexed=next()%2;n.fp.pair=next()%2;n.fp.zero=next()%2;break;
   case 21:n.fp.general=next()%2;n.fp.uns=next()%2;n.fp.exact=next()%2;break;
   case 22:n.fp.rounding=next();break;
   case 23:n.fp.int_width=next();break;
   case 24:n.fp.fractional=next();break;
   case 25:n.fp.negate_addend=next()%2;break;
   case 26:n.fp.from_general=next()%2;break;
   case 27:n.fp.output_width=next();break;
   case 28:n.fp.high=next()%2;break;
   case 29:n.fp.conditional=next()%2;break;
   case 30:n.fp.fallback_nzcv=next();break;
   case 31:n.fp.reduction=next()%2;break;
   case 36:n.reservation_in[next()%3]=next();break;
   case 33:r.blocks[1].runtime=static_cast<RuntimeOperation>(next()%8);break;
   case 34:r.blocks[1].runtime_operand=next();break;
   case 35:r.blocks[1].runtime_pc=next();break;
   case 32:n.vector_op=static_cast<VectorOperation>(next()%316);break;
  }
  GuestState state;Execute(r,state,memory,32);
  const std::array<unsigned,4> regs{4,5,6,7}; if(auto allocation=AllocateNative(r,regs,regs))CheckAllocation(r,*allocation);
  RecoveryRecord map;map.code_version=1;map.host_begin=0;map.host_end=4;
  for(unsigned s=0;s<kStateSlots;++s)map.slots[s]={LocationKind::kHome,SlotType(s),s,{}};
  auto& loc=map.slots[next()%kStateSlots];loc.kind=static_cast<LocationKind>(next()%336);loc.index=next();
  std::array<std::byte,16> spill{};Restore(map,{1,0,state,{},{},spill},state);
 }
 unsigned accepted = 0;
 for(unsigned i=0;i<100000;++i){
  std::array<uint32_t,1> raw{static_cast<uint32_t>(next())};
  auto decoded=BuildArm64Region(raw,0x4000);
  if(!decoded.region) continue;
  ++accepted; if(auto error=Verify(*decoded.region)){std::cerr<<"Invalid decoded word "<<std::hex<<raw[0]<<": "<<*error<<"\n";std::abort();}
  GuestState state; for(auto& slot:state.slots) slot={next(),next()};
  Execute(*decoded.region,state,memory,32);
  const std::array<unsigned,4> regs{4,5,6,7}; auto allocation=AllocateNative(*decoded.region,regs,regs);assert(allocation);CheckAllocation(*decoded.region,*allocation);
 }
 std::cout<<"20,000 mutated IR/allocation/recovery cases and 100,000 raw ARM encodings ("<<accepted<<" accepted) checked under ASan/UBSan\n";
}
