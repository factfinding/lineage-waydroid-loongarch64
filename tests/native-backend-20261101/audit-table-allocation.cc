#include "berberis/optimizing_translator/native_allocation.h"
#include <iostream>
using namespace berberis::opt;
int main(){std::vector<uint32_t> w;for(unsigned r=0;r<24;++r)w.push_back(0x4e1f6000u|(r<<5)|r);for(unsigned r=0;r<24;++r)w.push_back(0x0e1f7000u|(r<<5)|r);w.push_back(0xf9400380);auto r=BuildArm64Region(w,0x4000,64);if(!r.region){std::cout<<"build failed\n";return 1;}std::array<unsigned,15> regs{4,5,6,7,8,9,10,11,12,13,14,15,16,17,18};auto plan=AllocateNative(*r.region,regs,regs);std::cout<<"nodes="<<r.region->blocks[1].nodes.size()<<" values="<<r.region->values.size()<<" spills="<<plan->spilled_values<<" bytes="<<plan->spill_bytes<<"\n";}
