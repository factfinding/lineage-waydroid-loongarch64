from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-vector43-oracle.py').read_text().replace('4140','3552').replace('Vector43','Vector44')
a=s.index('   if(trial<128){');z=s.index('   run_one(src,out,fn[i]',a)
new='''   if(trial<128){
    unsigned word=words[i],bits=8,immh=(word>>19)&15;while(immh>>=1)bits*=2;
    unsigned shift=((word>>16)&127)-bits;
    U mask=bits==64?~0ULL:(1ULL<<bits)-1,sign=1ULL<<(bits-1),signedmax=sign-1;
    U centers[]={0,1,mask,sign,signedmax,mask>>shift,signedmax>>shift,
      -(1ULL<<(bits-1-shift)),2,mask-1,sign+1,signedmax-1};
    for(unsigned r=0;r<32;++r){src[r*2]=src[r*2+1]=0;
      for(unsigned lane=0;lane<128/bits;++lane){unsigned bit=lane*bits;
        U v=(centers[(trial+r*7+lane*3)%12]+(U)((int)(trial/12)%3-1))&mask;
        src[r*2+bit/64]|=v<<(bit%64);
      }
    }
   }
'''
s=s[:a]+new+s[z:];(b/'generate-vector44-oracle.py').write_text(s);(b/'vector44-input-generator.txt').write_text(new)
(b/'start-vector44-oracle.py').write_text((b/'start-vector43-oracle.py').read_text().replace('43','44'))
