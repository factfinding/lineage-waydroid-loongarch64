from pathlib import Path
b=Path(__file__).parent/'source';p=b/'optimizing_translator/native_allocation.cc';s=p.read_text().replace('    uint32_t scalar_spills = 0, vector_spills = 0;','''    std::vector<ValueId> scalar_spill_owners, vector_spill_owners;''')
a=s.index('''      const unsigned bytes = vector ? 16 : 8;''');z=s.index('''      ++out.spilled_values;''',a)
s=s[:a]+'''      const unsigned bytes = vector ? 16 : 8;
      auto& spill_owners=vector?vector_spill_owners:scalar_spill_owners;
      unsigned slot=0;
      // A dead temporary relinquishes its activation slot. Keep last == point
      // occupied: inputs and pre-fault snapshots must survive until every
      // result of the current node has been computed and published.
      for(;slot<spill_owners.size();++slot)
        if(last[spill_owners[slot]]<point)break;
      if(slot==spill_owners.size())spill_owners.push_back(id);
      else spill_owners[slot]=id;
      out.locations[id]=ValueLocation{LocationKind::kSpill,type,slot*bytes,{}};
'''+s[z:]
s=s.replace('std::max(scalar_spill_bytes, scalar_spills)','std::max(scalar_spill_bytes, uint32_t(scalar_spill_owners.size()*8))').replace('std::max(vector_spill_bytes, vector_spills)','std::max(vector_spill_bytes, uint32_t(vector_spill_owners.size()*16))');p.write_text(s)
p=b/'optimizing_translator/include/berberis/optimizing_translator/native_allocation.h';s=p.read_text().replace('// of cached parameters. Internal edges copy assigned locations in parallel.','// of cached parameters. Dead spill slots are reused only after their last use,\n// including every pre-access snapshot. Internal edges copy assigned locations in parallel.');p.write_text(s)
p=b/'runtime/arm64/unified_ir_test.cc';s=p.read_text();marker='}  // namespace\n}  // namespace berberis::opt';s=s.replace(marker,'''TEST(UnifiedIRTest, IntegerVectorTableSpillSpaceTracksPeakLivenessInsteadOfTotalDefinitions) {
  std::vector<uint32_t> words;
  for(unsigned r=0;r<24;++r)words.push_back(0x4e1f6000u|(r<<5)|r);
  for(unsigned r=0;r<24;++r)words.push_back(0x0e1f7000u|(r<<5)|r);
  words.push_back(0xf9400380);
  auto built=BuildArm64Region(words,0x4000,64);ASSERT_TRUE(built.region);ASSERT_FALSE(Verify(*built.region));
  const std::array<unsigned,15> regs{4,5,6,7,8,9,10,11,12,13,14,15,16,17,18};
  const auto plan=AllocateNative(*built.region,regs,regs);ASSERT_TRUE(plan);
  EXPECT_GT(plan->spilled_values,128u);EXPECT_LT(plan->spill_bytes,1024u);
  // Independent per-point interference check: all assigned inputs, snapshot
  // values, and live outputs retain distinct slots through their final use.
  for(const auto& block:built.region->blocks) {
    std::vector<int> last(built.region->values.size(),-1);
    auto use=[&](ValueId id,int point){if(id!=kInvalid)last[id]=std::max(last[id],point);};
    for(unsigned i=0;i<block.nodes.size();++i) {
      const auto& n=block.nodes[i];
      if(!HasMemoryEffect(n.op) && (!plan->locations[n.output]) && (n.fpsr_out==kInvalid || !plan->locations[n.fpsr_out]))continue;
      for(auto id:Inputs(n))use(id,i);
      if(n.snapshot!=kInvalid)for(unsigned s=0;s<kStateSlots;++s)use(built.region->snapshots[n.snapshot].values[s],i);
    }
    for(const auto& edge:block.successors)for(unsigned s=0;s<kStateSlots;++s)use(edge.arguments[s],block.nodes.size());
    use(block.condition,block.nodes.size());use(block.dynamic_target,block.nodes.size());
    for(unsigned point=0;point<=block.nodes.size();++point) {
      std::vector<ValueId> live;
      for(ValueId id=0;id<built.region->values.size();++id) {
        const auto& value=built.region->values[id];const auto& loc=plan->locations[id];
        if(value.block!=(&block-built.region->blocks.data()) || value.definition>int(point) || last[id]<int(point) || !loc || loc->kind!=LocationKind::kSpill)continue;
        for(auto other:live) {
          const auto& previous=*plan->locations[other];const unsigned bytes=loc->type==Type::kV128?16:8,previous_bytes=previous.type==Type::kV128?16:8;
          EXPECT_TRUE(loc->index+bytes<=previous.index || previous.index+previous_bytes<=loc->index)<<point<<":"<<id<<","<<other;
        }
        live.push_back(id);
      }
    }
  }
}
'''+marker);p.write_text(s)
