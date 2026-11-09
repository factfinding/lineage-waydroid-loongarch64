from pathlib import Path
import json
b=Path(__file__).parent/'source';p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 36','kSemanticVersion = 37');p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text().replace('  kVectorTable,','  kVectorTable,\n  kCryptoSha,');mark='#include "vector_aes_decode.inc"';assert mark in s;s=s.replace(mark,'#include "sha_decode.inc"\n'+mark,1)
mark='FpOperation FloatOperation(arm64::MathFpOp op) {';assert mark in s;s=s.replace(mark,'''std::optional<Decoded> DecodeSha(uint32_t code) {
  auto find=[&](const auto& patterns,uint32_t mask)->std::optional<Decoded> {
    const uint32_t key=code&mask;
    const auto* p=std::lower_bound(std::begin(patterns),std::end(patterns),key,[](const auto& p,uint32_t k){return p.key<k;});
    if(p==std::end(patterns)||p->key!=key)return std::nullopt;
    return Decoded{.kind=Kind::kCryptoSha,.rd=code&31,.rn=(code>>5)&31,.rm=(code>>16)&31,.width=128,.opcode=p->operation,.vector=true};
  };
  if(auto d=find(kShaUnaryPatterns,0xfffffc00u))return d;
  return find(kShaBinaryPatterns,0xffe0fc00u);
}
'''+mark,1)
mark='  if (auto d = DecodeVector(code)) return d;';assert mark in s;s=s.replace(mark,mark+'\n  if(auto d=DecodeSha(code))return d;',1)
mark='''      } else if (d.kind == Kind::kVectorTable) {''';assert mark in s;s=s.replace(mark,'''      } else if(d.kind==Kind::kCryptoSha) {
        // Expand the architecturally specified rounds to normal word SSA.
        // Register allocation and recovery see every intermediate value;
        // no guest opcode, interpreter, or opaque helper survives lowering.
        auto extract=[&](unsigned reg) {
          std::array<ValueId,4> words{};
          for(unsigned i=0;i<4;++i)words[i]=emit(Node{.op=Op::kVectorExtract,.inputs={state[32+reg],kInvalid,kInvalid},.pc=at,.immediate=32,.shift=uint8_t(i)});
          return words;
        };
        auto bin=[&](Op op,ValueId x,ValueId y){return emit(Node{.op=op,.inputs={x,y,kInvalid},.pc=at,.width=32});};
        auto add=[&](ValueId x,ValueId y){return bin(Op::kAdd,x,y);};
        auto bitxor=[&](ValueId x,ValueId y){return bin(Op::kXor,x,y);};
        auto bit_and=[&](ValueId x,ValueId y){return bin(Op::kAnd,x,y);};
        auto rot=[&](ValueId x,unsigned count){return bin(Op::kRor,x,constant(count,at,32));};
        auto choose=[&](ValueId x,ValueId y,ValueId z){return bitxor(bit_and(x,bitxor(y,z)),z);};
        auto majority=[&](ValueId x,ValueId y,ValueId z){return bitxor(bit_and(x,bitxor(y,z)),bit_and(y,z));};
        auto sigma=[&](ValueId x,unsigned a,unsigned b,unsigned c,bool small) {
          return bitxor(bitxor(rot(x,a),rot(x,b)),small?bin(Op::kLsr,x,constant(c,at,32)):rot(x,c));
        };
        auto old=extract(d.rd),other=extract(d.rn),message=extract(d.rm),out=old;
        if(d.opcode<3) {
          auto a=old[0],b=old[1],c=old[2],v=old[3],e=other[0];
          for(unsigned i=0;i<4;++i) {
            const auto f=d.opcode==0?choose(b,c,v):d.opcode==1?bitxor(bitxor(b,c),v):majority(b,c,v);
            const auto next=add(add(rot(a,27),f),add(e,message[i]));
            e=v;v=c;c=rot(b,2);b=a;a=next;
          }
          out={a,b,c,v};
        } else if(d.opcode==3) {
          for(unsigned i=0;i<4;++i)out[i]=bitxor(bitxor(old[i],i<2?old[i+2]:other[i-2]),message[i]);
        } else if(d.opcode==4)out[0]=rot(other[0],2);
        else if(d.opcode==5) {
          for(unsigned i=0;i<3;++i)out[i]=rot(bitxor(old[i],other[i+1]),31);
          out[3]=bitxor(rot(old[3],31),rot(out[0],31));
        } else if(d.opcode==6 || d.opcode==7) {
          auto abcd=d.opcode==6?old:other,efgh=d.opcode==6?other:old;
          for(unsigned i=0;i<4;++i) {
            const auto t1=add(add(efgh[3],sigma(efgh[0],6,11,25,false)),add(choose(efgh[0],efgh[1],efgh[2]),message[i]));
            const auto t2=add(sigma(abcd[0],2,13,22,false),majority(abcd[0],abcd[1],abcd[2]));
            efgh={add(abcd[3],t1),efgh[0],efgh[1],efgh[2]};
            abcd={add(t1,t2),abcd[0],abcd[1],abcd[2]};
          }
          out=d.opcode==6?abcd:efgh;
        } else if(d.opcode==8) {
          for(unsigned i=0;i<4;++i)out[i]=add(old[i],sigma(i==3?other[0]:old[i+1],7,18,3,true));
        } else {
          for(unsigned i=0;i<4;++i)out[i]=add(add(old[i],i==3?message[0]:other[i+1]),sigma(i<2?message[i+2]:out[i-2],17,19,10,true));
        }
        if(d.opcode==4)result=emit(Node{.op=Op::kVectorSplat,.inputs={out[0],kInvalid,kInvalid},.pc=at,.immediate=64,.width=64});
        else {
          result=emit(Node{.op=Op::kVectorSplat,.inputs={constant(0,at),kInvalid,kInvalid},.pc=at,.immediate=64,.width=128});
          for(unsigned i=0;i<4;++i)result=emit(Node{.op=Op::kVectorInsert,.inputs={result,out[i],kInvalid},.pc=at,.immediate=32,.width=128,.shift=uint8_t(i)});
        }
'''+mark,1);p.write_text(s)
p=b.parent/'files.json';files=json.loads(p.read_text());files+=['optimizing_translator/sha_decode.inc','runtime/arm64/unified_sha54.inc','runtime/arm64/unified_sha54_oracle.inc'];p.write_text(json.dumps(files,indent=2)+'\n')
