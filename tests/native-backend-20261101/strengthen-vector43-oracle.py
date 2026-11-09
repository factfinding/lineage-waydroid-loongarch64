from pathlib import Path
b=Path(__file__).parent;p=b/'generate-vector43-oracle.py';s=p.read_text();needle="s+='static U edges[]={'";a=s.index(needle);s=s[:a]+"s+='static unsigned words[]={'+','.join(hex(w) for w in words)+'};\\n'\n"+s[a:]
old='''   if(trial<16)for(unsigned r=0;r<32;++r){src[r*2]=edges[(trial+r*7)%16];src[r*2+1]=edges[(trial+r*3+7)%16];}'''
new='''   if(trial<128){
    unsigned word=words[i],bits,shift=0;
    if((word&0x0f000000)==0x0f000000){unsigned immh=(word>>19)&15;bits=8;while(immh>>=1)bits*=2;shift=2*bits-((word>>16)&127);}
    else bits=8u<<((word>>22)&3);
    U mask=bits==32?~0ULL:(1ULL<<(bits*2))-1,half=shift?1ULL<<(shift-1):1;
    U signedmax=(1ULL<<(bits-1))-1,unsignedmax=(1ULL<<bits)-1;
    U centers[]={0,1,mask,signedmax<<shift,(-(1ULL<<(bits-1)))<<shift,unsignedmax<<shift,
      (unsignedmax+1)<<shift,(1ULL<<(bits*2-1))-1,1ULL<<(bits*2-1),half,(signedmax<<shift)+half,(unsignedmax<<shift)+half};
    for(unsigned r=0;r<32;++r){src[r*2]=src[r*2+1]=0;
      for(unsigned lane=0;lane<128/(bits*2);++lane){unsigned bit=lane*bits*2;
        U v=(centers[(trial+r*7+lane*3)%12]+(U)((int)(trial/12)%3-1))&mask;
        src[r*2+bit/64]|=v<<(bit%64);
      }
    }
   }'''
assert old in s;s=s.replace(old,new);p.write_text(s)
# Save the same input generator for native test generation (no expected result logic).
(b/'vector43-input-generator.txt').write_text(new)
