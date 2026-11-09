from pathlib import Path
b=Path(__file__).resolve().parent
p=b/'source/lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();a=s.index('  void Float(const Node& n, const Block& block)');s=s[:a]+(b/'fp-fast63.txt').read_text().replace('as_.Sltiu(', 'as_.Sltui(')+s[a:];s=s.replace('''  void Float(const Node& n, const Block& block) {
    const int base = FpBase();''','''  void Float(const Node& n, const Block& block) {
    auto* done = as_.MakeLabel();
    ScalarFloatFast(n, *done);
    const int base = FpBase();''');pos=s.index('  void Float(const Node& n, const Block& block)');end=s.index('  void Atomic(',pos);chunk=s[pos:end];chunk=chunk.replace('    hardware_flags_ = kInvalid;', '    as_.Bind(done);\n    hardware_flags_ = kInvalid;');s=s[:pos]+chunk+s[end:];p.write_text(s)
p=b/'source/optimizing_translator/include/berberis/optimizing_translator/region_ir.h';p.write_text(p.read_text().replace('kSemanticVersion = 44','kSemanticVersion = 45'))
