from pathlib import Path
import json
b=Path(__file__).parent/'source'
p=b/'optimizing_translator/include/berberis/optimizing_translator/vector_crypto.h';p.write_text('''// Copyright (C) 2026 The Android Open Source Project
// SPDX-License-Identifier: Apache-2.0
#ifndef BERBERIS_OPTIMIZING_TRANSLATOR_VECTOR_CRYPTO_H_
#define BERBERIS_OPTIMIZING_TRANSLATOR_VECTOR_CRYPTO_H_
#include <array>
#include <cstdint>
namespace berberis::opt {
constexpr uint8_t AesMultiply(uint8_t a,uint8_t b) {
  uint8_t result=0;
  for(unsigned i=0;i<8;++i){if(b&1)result^=a;a=uint8_t((a<<1)^((a&128)?0x1b:0));b>>=1;}
  return result;
}
constexpr auto MakeAesTables() {
  std::array<std::array<uint8_t,256>,2> tables{};
  for(unsigned i=0;i<256;++i) {
    uint8_t inverse=1,power=i;
    for(unsigned e=254;e;e>>=1){if(e&1)inverse=AesMultiply(inverse,power);power=AesMultiply(power,power);}
    uint8_t s=inverse^0x63;
    for(unsigned shift=1;shift<=4;++shift)s^=uint8_t((inverse<<shift)|(inverse>>(8-shift)));
    tables[0][i]=s;tables[1][s]=i;
  }
  return tables;
}
// Fixed-address row scans in native code; guest data never chooses a load address.
alignas(16) inline constexpr auto kAesTables=MakeAesTables();
alignas(16) inline constexpr uint8_t kAesRows[2][16]={
  {0,5,10,15,4,9,14,3,8,13,2,7,12,1,6,11},
  {0,13,10,7,4,1,14,11,8,5,2,15,12,9,6,3}};
}  // namespace berberis::opt
#endif
''')
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 35','kSemanticVersion = 36').replace('  kAddp,','  kAddp,\n  kAesSubShift,\n  kAesInvSubShift,\n  kAesMix,\n  kAesInvMix,')
mark='constexpr bool VectorBinary(VectorOperation op) {';assert mark in s;s=s.replace(mark,'''constexpr bool VectorAes(VectorOperation op) {
  return op==VectorOperation::kAesSubShift || op==VectorOperation::kAesInvSubShift ||
         op==VectorOperation::kAesMix || op==VectorOperation::kAesInvMix;
}
'''+mark,1);p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('#include "berberis/optimizing_translator/region_ir.h"','#include "berberis/optimizing_translator/region_ir.h"\n#include "berberis/optimizing_translator/vector_crypto.h"').replace('#include "vector_poly_decode.inc"','#include "vector_poly_decode.inc"\n#include "vector_aes_decode.inc"');mark='''  if (auto d = find(kVectorUnaryPatterns, 0xfffffc00u)) return d;''';assert mark in s;s=s.replace(mark,mark+'\n  if(auto d=find(kVectorAesPatterns,0xfffffc00u))return d;',1)
mark='''      } else if (d.kind == Kind::kVectorAlu) {
        const auto first = state[32 + d.rn];''';assert mark in s;s=s.replace(mark,'''      } else if (d.kind == Kind::kVectorAlu) {
        auto first = state[32 + d.rn];
        if(d.vector_op==VectorOperation::kAesSubShift || d.vector_op==VectorOperation::kAesInvSubShift)
          first=emit(Node{.op=Op::kVectorAlu,.inputs={first,state[32+d.rd],first},.pc=at,.immediate=8,.width=128,.vector_op=VectorOperation::kXor});''',1)
mark='''        if (VectorHighNarrow(op) && n.shift != n.immediate)''';assert mark in s;s=s.replace(mark,'''        if(VectorAes(op) && (n.immediate!=8 || n.width!=128))return "invalid AES shape";
'''+mark,1)
mark='''          if (op == V::kPmul || op == V::kPmull || op == V::kPmull2) {''';assert mark in s;s=s.replace(mark,'''          if(VectorAes(op)) {
            const auto source=values[n.inputs[0]];uint8_t bytes[16]{};
            auto read=[&](unsigned i){return uint8_t((i<8?source.low:source.high)>>((i%8)*8));};
            if(op==V::kAesSubShift || op==V::kAesInvSubShift) {
              const unsigned inverse=op==V::kAesInvSubShift;
              for(unsigned i=0;i<16;++i)bytes[i]=kAesTables[inverse][read(kAesRows[inverse][i])];
            } else {
              constexpr uint8_t coefficients[2][4]={{2,3,1,1},{14,11,13,9}};
              const unsigned inverse=op==V::kAesInvMix;
              for(unsigned column=0;column<4;++column)for(unsigned row=0;row<4;++row)
                for(unsigned j=0;j<4;++j)bytes[column*4+row]^=AesMultiply(read(column*4+j),coefficients[inverse][(j+4-row)%4]);
            }
            for(unsigned i=0;i<16;++i)(i<8?vector_result.low:vector_result.high)|=uint64_t(bytes[i])<<((i%8)*8);
            break;
          }
'''+mark,1)
mark='''              case V::kNone:''';assert mark in s;s=s.replace(mark,'''              case V::kAesSubShift:
              case V::kAesInvSubShift:
              case V::kAesMix:
              case V::kAesInvMix:
'''+mark,1);p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text().replace('#include "berberis/optimizing_translator/region_ir.h"','#include "berberis/optimizing_translator/region_ir.h"\n#include "berberis/optimizing_translator/vector_crypto.h"');mark='''    if (op == O::kPmul || op == O::kPmull || op == O::kPmull2) {''';assert mark in s
s=s.replace(mark,'''    if(VectorAes(op)) {
      V result=dst;
      if(op==O::kAesSubShift || op==O::kAesInvSubShift) {
        const unsigned inverse=op==O::kAesInvSubShift;
        as_.VandiB(A::vr0,lhs,15);as_.VxorV(dst,dst,dst);
        const auto table=reinterpret_cast<uint64_t>(kAesTables[inverse].data());
        Reference(A::t0,table,CodeReferenceKind::kHostAddress,table);
        for(unsigned row=0;row<16;++row) {
          const V input=VectorInput(n.inputs[0],A::vr1);
          as_.VsrliB(A::vr1,input,4);as_.VseqiB(A::vr1,A::vr1,row);
          as_.Vld(A::vr2,A::t0,row*16);as_.VshufB(A::vr2,A::vr2,A::vr2,A::vr0);
          as_.VandV(A::vr2,A::vr2,A::vr1);as_.VorV(dst,dst,A::vr2);
        }
        const auto rows=reinterpret_cast<uint64_t>(kAesRows[inverse]);
        Reference(A::t0,rows,CodeReferenceKind::kHostAddress,rows);as_.Vld(A::vr0,A::t0,0);
        as_.VshufB(dst,dst,dst,A::vr0);
      } else {
        result=A::vr0;as_.VorV(A::vr0,lhs,lhs);
        auto xtime=[&](V value) {as_.VsraiB(A::vr3,value,7);as_.VandiB(A::vr3,A::vr3,0x1b);as_.VaddB(value,value,value);as_.VxorV(value,value,A::vr3);};
        if(op==O::kAesInvMix) {
          as_.Vshuf4iB(A::vr1,A::vr0,0x4e);as_.VxorV(A::vr1,A::vr1,A::vr0);
          xtime(A::vr1);xtime(A::vr1);as_.VxorV(A::vr0,A::vr0,A::vr1);
        }
        as_.Vshuf4iB(A::vr1,A::vr0,0x39);as_.Vshuf4iB(A::vr2,A::vr0,0x4e);as_.Vshuf4iB(A::vr3,A::vr0,0x93);
        as_.VxorV(A::vr2,A::vr2,A::vr3);as_.VxorV(A::vr1,A::vr1,A::vr0);as_.VxorV(A::vr2,A::vr2,A::vr1);
        xtime(A::vr1);as_.VxorV(A::vr0,A::vr0,A::vr2);as_.VxorV(A::vr0,A::vr0,A::vr1);
        if(output && output->kind==LocationKind::kVector)as_.VorV(dst,result,result);
      }
      if(output && output->kind==LocationKind::kSpill)WriteVector(*output,result);
      return;
    }
'''+mark,1)
mark='''      case O::kNone:''';assert mark in s;s=s.replace(mark,'''      case O::kAesSubShift:
      case O::kAesInvSubShift:
      case O::kAesMix:
      case O::kAesInvMix:
'''+mark,1);p.write_text(s)
p=b.parent/'files.json';files=json.loads(p.read_text());files+=['optimizing_translator/vector_aes_decode.inc','optimizing_translator/include/berberis/optimizing_translator/vector_crypto.h','runtime/arm64/unified_aes53.inc','runtime/arm64/unified_aes53_oracle.inc'];p.write_text(json.dumps(files,indent=2)+'\n')
