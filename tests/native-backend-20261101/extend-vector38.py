from remote import *
import json
for src,dst in [('vector_decode.inc','source/optimizing_translator/vector_decode.inc'),('unified_vector38.inc','source/runtime/arm64/unified_vector38.inc'),('operations.json','vector38-operations.json')]:
 (BASE/dst).write_bytes(subprocess.check_output(SSH+['cat '+LOG+'/vector38/output/'+src]))
(BASE/'evidence/vector38-report.json').write_bytes(subprocess.check_output(SSH+['cat '+LOG+'/vector38/work/report.json']))
p=BASE/'files.json';files=json.loads(p.read_text());files += ['optimizing_translator/vector_decode.inc','runtime/arm64/unified_vector38.inc'];p.write_text(json.dumps(files,indent=2)+'\n')
ops=json.loads((BASE/'vector38-operations.json').read_text());names=sorted(ops)
def pred(index):return ' ||\n         '.join('op == VectorOperation::k'+n for n in names if ops[n][index])
p=BASE/'source/optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 20','kSemanticVersion = 21');marker='enum class Op : uint8_t {'
s=s.replace(marker,'enum class VectorOperation : uint8_t {\n  kNone,\n'+''.join('  k'+n+',\n' for n in names)+'  kCount\n};\nconstexpr bool VectorBinary(VectorOperation op) {\n  return '+pred(0)+';\n}\nconstexpr bool VectorAccumulate(VectorOperation op) {\n  return '+pred(1)+';\n}\n'+marker)
s=s.replace('  kVectorSplat,','  kVectorSplat,\n  kVectorAlu,').replace('                 op == Op::kFloat','                 op == Op::kVectorAlu || op == Op::kFloat').replace('  FpDescriptor fp{};','  VectorOperation vector_op = VectorOperation::kNone;\n  FpDescriptor fp{};');p.write_text(s)
p=BASE/'source/optimizing_translator/region_ir.cc';s=p.read_text().replace('  kVectorCopy,','  kVectorCopy,\n  kVectorAlu,').replace('  FpDescriptor fp{};','  VectorOperation vector_op = VectorOperation::kNone;\n  FpDescriptor fp{};')
marker='FpOperation FloatOperation(arm64::MathFpOp op) {'
s=s.replace(marker,'''#include "vector_decode.inc"
std::optional<Decoded> DecodeVector(uint32_t code) {
  auto find = [&](const auto& patterns, uint32_t mask) -> std::optional<Decoded> {
    const uint32_t key = code & mask;
    const auto* p = std::lower_bound(std::begin(patterns), std::end(patterns), key,
                                    [](const auto& p, uint32_t k) { return p.key < k; });
    if (p == std::end(patterns) || p->key != key) return std::nullopt;
    return Decoded{.kind = Kind::kVectorAlu, .immediate = p->bits, .rd = code & 31,
                   .rn = (code >> 5) & 31, .rm = (code >> 16) & 31,
                   .width = p->width, .shift = p->shift, .vector = true, .vector_op = p->operation};
  };
  if (auto d = find(kVectorUnaryPatterns, 0xfffffc00u)) return d;
  return find(kVectorBinaryPatterns, 0xffe0fc00u);
}
'''+marker)
s=s.replace('std::optional<Decoded> Decode(uint32_t code, uint64_t pc) {','std::optional<Decoded> Decode(uint32_t code, uint64_t pc) {\n  if (auto d = DecodeVector(code)) return d;')
s=s.replace('    case Op::kFloat:\n      return 3;', '    case Op::kFloat:\n    case Op::kVectorAlu:\n      return 3;')
# InputCount groups Float with other 3-input ops; insert explicitly if needed.
if 'case Op::kVectorAlu:' not in s[s.index('unsigned InputCount'):s.index('bool SupportsArm64')]:
 s=s.replace('    case Op::kFloat:', '    case Op::kVectorAlu:\n    case Op::kFloat:',1)
marker='      } else if (d.kind == Kind::kVectorImmediate) {'
s=s.replace(marker,'''      } else if (d.kind == Kind::kVectorAlu) {
        const auto first = state[32 + d.rn];
        result = emit(Node{.op = Op::kVectorAlu,
                           .inputs = {first, VectorBinary(d.vector_op) ? state[32 + d.rm] : first,
                                      VectorAccumulate(d.vector_op) ? state[32 + d.rd] : first},
                           .pc = at, .immediate = d.immediate, .width = uint8_t(d.width),
                           .shift = uint8_t(d.shift), .vector_op = d.vector_op});
'''+marker)
s=s.replace('} else if (n.op == Op::kVectorSplat) {','} else if (n.op == Op::kVectorSplat || n.op == Op::kVectorAlu) {')
s=s.replace('((n.op == Op::kFloat) || (n.op == Op::kVectorStore && j == 1)', '((n.op == Op::kFloat || n.op == Op::kVectorAlu) || (n.op == Op::kVectorStore && j == 1)')
marker='      if (n.op == Op::kFloat) {\n        const auto& f = n.fp;'
check='''      if (n.op == Op::kVectorAlu) {
        const auto op = n.vector_op;
        using V = VectorOperation;
        if (op <= V::kNone || op >= V::kCount ||
            (n.immediate != 8 && n.immediate != 16 && n.immediate != 32 && n.immediate != 64) ||
            n.access_bytes || n.signed_load) return "invalid vector semantics";
        const bool left = op == V::kShl || op == V::kSli;
        const bool right = op == V::kLsr || op == V::kAsr || op == V::kRlsr || op == V::kRasr ||
                           op == V::kLsra || op == V::kAsra || op == V::kRlsra || op == V::kRasra || op == V::kSri;
        const bool permute = op == V::kZip1 || op == V::kZip2 || op == V::kUzp1 || op == V::kUzp2 ||
                             op == V::kTrn1 || op == V::kTrn2;
        if ((left && n.shift >= n.immediate) || (right && (!n.shift || n.shift > n.immediate)) ||
            (op == V::kExt && (n.immediate != 8 || n.shift >= n.width / 8)) ||
            (op == V::kReverse && ((n.shift != 2 && n.shift != 4 && n.shift != 8) || n.immediate >= n.shift * 8)) ||
            (!left && !right && op != V::kExt && op != V::kReverse && n.shift) ||
            (permute && n.width <= n.immediate) ||
            ((op == V::kCnt || op == V::kRbit || op == V::kNot) && n.immediate != 8) ||
            ((op == V::kClz || op == V::kCls || op == V::kMul || op == V::kMla || op == V::kMls) && n.immediate == 64))
          return "invalid vector width/shift";
      } else if (n.vector_op != VectorOperation::kNone) return "vector operation on other node";
'''
assert marker in s;s=s.replace(marker,check+marker)
marker='        case Op::kVectorExtract: {'
s=s.replace(marker,'''        case Op::kVectorAlu: {
          using V = VectorOperation;
          const auto op = n.vector_op;
          const unsigned bits = n.immediate, lanes = n.width / bits;
          const uint64_t mask = bits == 64 ? UINT64_MAX : (uint64_t{1} << bits) - 1;
          const uint64_t sign = uint64_t{1} << (bits - 1);
          auto lane = [&](unsigned arg, unsigned i) {
            const auto& v = values[n.inputs[arg]];
            return ((i * bits < 64 ? v.low : v.high) >> ((i * bits) % 64)) & mask;
          };
          auto signed_value = [&](uint64_t v) -> __int128 { return v & sign ? __int128(v) - (__int128{1} << bits) : v; };
          for (unsigned i = 0; i < lanes; ++i) {
            const uint64_t a = lane(0,i), b = lane(1,i), c = lane(2,i);
            uint64_t v = 0;
            switch (op) {
              case V::kAdd: v = a + b; break;
              case V::kSub: v = a - b; break;
              case V::kMul: v = a * b; break;
              case V::kMla: v = c + a * b; break;
              case V::kMls: v = c - a * b; break;
              case V::kAnd: v = a & b; break;
              case V::kOr: v = a | b; break;
              case V::kXor: v = a ^ b; break;
              case V::kBic: v = a & ~b; break;
              case V::kOrn: v = a | ~b; break;
              case V::kBsl: v = (a & c) | (b & ~c); break;
              case V::kBit: v = (a & b) | (c & ~b); break;
              case V::kBif: v = (a & ~b) | (c & b); break;
              case V::kNot: v = ~a; break;
              case V::kNeg: v = -a; break;
              case V::kAbs: v = a & sign ? -a : a; break;
              case V::kEq: v = a == b ? mask : 0; break;
              case V::kGt: v = (a ^ sign) > (b ^ sign) ? mask : 0; break;
              case V::kGe: v = (a ^ sign) >= (b ^ sign) ? mask : 0; break;
              case V::kHi: v = a > b ? mask : 0; break;
              case V::kHs: v = a >= b ? mask : 0; break;
              case V::kTest: v = (a & b) ? mask : 0; break;
              case V::kEqz: v = a == 0 ? mask : 0; break;
              case V::kGtz: v = a && !(a & sign) ? mask : 0; break;
              case V::kGez: v = !(a & sign) ? mask : 0; break;
              case V::kLtz: v = a & sign ? mask : 0; break;
              case V::kLez: v = !a || (a & sign) ? mask : 0; break;
              case V::kSmax: v = (a ^ sign) > (b ^ sign) ? a : b; break;
              case V::kSmin: v = (a ^ sign) < (b ^ sign) ? a : b; break;
              case V::kUmax: v = std::max(a,b); break;
              case V::kUmin: v = std::min(a,b); break;
              case V::kCnt: v = std::popcount(a); break;
              case V::kClz: v = std::countl_zero(a) - (64 - bits); break;
              case V::kCls: v = std::countl_zero(a ^ (a & sign ? mask : 0)) - (64 - bits) - 1; break;
              case V::kRbit: for(unsigned j=0;j<8;++j) v |= ((a>>j)&1)<<(7-j); break;
              case V::kShl: v = a << n.shift; break;
              case V::kLsr: case V::kLsra: v = n.shift == bits ? 0 : a >> n.shift; break;
              case V::kAsr: case V::kAsra: v = signed_value(a) >> n.shift; break;
              case V::kRlsr: case V::kRlsra: v = (__uint128_t(a) + (__uint128_t{1} << (n.shift-1))) >> n.shift; break;
              case V::kRasr: case V::kRasra: v = (signed_value(a) + (__int128{1} << (n.shift-1))) >> n.shift; break;
              case V::kSli: v = (a << n.shift) | (c & ((uint64_t{1} << n.shift)-1)); break;
              case V::kSri: v = n.shift == bits ? c : (a >> n.shift) | (c & (mask << (bits-n.shift))); break;
              case V::kZip1: case V::kZip2: v = lane(i&1, (op == V::kZip2 ? lanes/2 : 0) + i/2); break;
              case V::kUzp1: case V::kUzp2: v = lane(i/(lanes/2), (i%(lanes/2))*2 + (op == V::kUzp2)); break;
              case V::kTrn1: case V::kTrn2: v = lane(i&1, (i/2)*2 + (op == V::kTrn2)); break;
              case V::kExt: v = lane((i+n.shift)/lanes, (i+n.shift)%lanes); break;
              case V::kReverse: { const unsigned group = n.shift * 8 / bits; v = lane(0,(i/group)*group + group-1-i%group); break; }
              case V::kNone: case V::kCount: break;
            }
            if (op == V::kLsra || op == V::kAsra || op == V::kRlsra || op == V::kRasra) v += c;
            (i * bits < 64 ? vector_result.low : vector_result.high) |= (v & mask) << ((i * bits)%64);
          }
          break;
        }
'''+marker);p.write_text(s)
