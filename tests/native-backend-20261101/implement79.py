from pathlib import Path
b=Path(__file__).resolve().parent/'source';p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text()
for name,next_name in [('ScalarFloatFast','ScalarToIntFast'),('ScalarToIntFast','VectorFloatFast'),('VectorFloatFast','Float')]:
 a=s.index('  bool '+name);z=s.index(('  void ' if next_name=='Float' else '  bool ')+next_name,a);t=s[a:z]
 assert t.count('    auto* slow = as_.MakeLabel();')==1
 t=t.replace('    auto* slow = as_.MakeLabel();\n','').replace('    as_.Bind(slow);\n','')
 if name=='ScalarToIntFast':
  t=t.replace('const Node& n, A::Label& done)', 'const Node& n, A::Label& done, A::Label* slow)')
  i=t.rindex('      as_.B(done);\n');t=t[:i]+t[i:].replace('      as_.B(done);\n','',1)
 else:
  t=t.replace('const Node& n, A::Label& done)', 'const Node& n, A::Label* slow)')
  assert t.count('    as_.B(done);\n')==1;t=t.replace('    as_.B(done);\n','')
 s=s[:a]+t+s[z:]
a=s.index('  void Float(const Node& n, const Block& block) {');z=s.index('  void Atomic(',a);t=s[a:z]
start=t.index('    const int base = FpBase();');end=t.index('    as_.Bind(done);')
cold=t[start:end]
new='''  struct FpCallSite {
    const Node* node;
    const Block* block;
    A::Label* slow;
    A::Label* resume;
  };
  std::vector<FpCallSite> fp_call_sites_;
  void Float(const Node& n, const Block& block) {
    auto* done = as_.MakeLabel();
    auto* slow = as_.MakeLabel();
    const bool fast = ScalarToIntFast(n, *done, slow) || VectorFloatFast(n, slow) ||
                      ScalarFloatFast(n, slow);
    if (!fast) as_.B(*slow);
    // Successful arithmetic falls through into the next guest operation.
    // Staging/caller saves and precise helper dispatch live in the cold area.
    as_.Bind(done);
    fp_call_sites_.push_back({&n, &block, slow, done});
    known_fpcr_ = n.fpcr_in;
    hardware_flags_ = kInvalid;
  }
  void FloatSlow(const Node& n, const Block& block) {
'''+cold+'  }\n\n'
s=s[:a]+new+s[z:]
needle='''    // Local semantic routines are deduplicated by operation/shape. They never
    // decode or dispatch guest instructions and contain no guest memory access.
    for (const auto& body : fp_bodies_) EmitFpBody(body);'''
replacement='''    costs_.Area(CodeArea::kFpCold);
    for (const auto& site : fp_call_sites_) {
      as_.Bind(site.slow);
      FloatSlow(*site.node, *site.block);
      as_.B(*site.resume);
    }
    // Local semantic routines are deduplicated by operation/shape. They never
    // decode or dispatch guest instructions and contain no guest memory access.
    for (const auto& body : fp_bodies_) EmitFpBody(body);'''
assert needle in s;s=s.replace(needle,replacement);p.write_text(s)
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text();assert 'kSemanticVersion = 59' in s;p.write_text(s.replace('kSemanticVersion = 59','kSemanticVersion = 60'))
print('Outlined native FP call sites; common arithmetic falls through')
