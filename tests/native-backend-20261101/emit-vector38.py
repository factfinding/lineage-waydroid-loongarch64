from pathlib import Path
b=Path(__file__).parent/'source';p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();marker='  struct FpBody {'
body='''  void VectorAlu(const Node& n, const ValueLocation& output) {
    using O = VectorOperation;
    using Binary = void (A::*)(V,V,V);
    using Immediate = void (A::*)(V,V,uint32_t);
    using Unary = void (A::*)(V,V);
    const O op = n.vector_op;
    const unsigned size = n.immediate == 8 ? 0 : n.immediate == 16 ? 1 : n.immediate == 32 ? 2 : 3;
    const V lhs = VectorInput(n.inputs[0], A::vr0);
    const V rhs = VectorBinary(op) ? VectorInput(n.inputs[1], A::vr1) : lhs;
    const V old = VectorAccumulate(op) ? VectorInput(n.inputs[2], A::vr2) : lhs;
    const V dst = output.kind == LocationKind::kVector ? VectorPhysical(output.index) : A::vr3;
'''
arrays={'add':['VaddB','VaddH','VaddW','VaddD'],'sub':['VsubB','VsubH','VsubW','VsubD'],'mul':['VmulB','VmulH','VmulW','VmulW'],'eq':['VseqB','VseqH','VseqW','VseqD'],'lt':['VsltB','VsltH','VsltW','VsltD'],'le':['VsleB','VsleH','VsleW','VsleD'],'ltu':['VsltBu','VsltHu','VsltWu','VsltDu'],'leu':['VsleBu','VsleHu','VsleWu','VsleDu'],'smax':['VmaxB','VmaxH','VmaxW','VmaxD'],'smin':['VminB','VminH','VminW','VminD'],'umax':['VmaxBu','VmaxHu','VmaxWu','VmaxDu'],'umin':['VminBu','VminHu','VminWu','VminDu']}
for name,fs in arrays.items():body+='    constexpr Binary '+name+'[]{'+','.join('&A::'+v for v in fs)+'};\n'
for name,fs in {'shl':['VslliB','VslliH','VslliW','VslliD'],'lsr':['VsrliB','VsrliH','VsrliW','VsrliD'],'asr':['VsraiB','VsraiH','VsraiW','VsraiD'],'rlsr':['VsrlriB','VsrlriH','VsrlriW','VsrlriD'],'rasr':['VsrariB','VsrariH','VsrariW','VsrariD']}.items():body+='    constexpr Immediate '+name+'[]{'+','.join('&A::'+v for v in fs)+'};\n'
body+='''    constexpr Unary clz[]{&A::VclzB,&A::VclzH,&A::VclzW};
    auto constant = [&](V out, uint64_t value) {
      as_.LiOptimized(A::t0,value);
      switch(size) {
        case 0: as_.Vreplgr2vrB(out,A::t0); break;
        case 1: as_.Vreplgr2vrH(out,A::t0); break;
        case 2: as_.Vreplgr2vrW(out,A::t0); break;
        case 3: as_.Vreplgr2vrD(out,A::t0); break;
      }
    };
    switch(op) {
'''
for op,fn,swap in [('Add','add',False),('Sub','sub',False),('Mul','mul',False),('Eq','eq',False),('Gt','lt',True),('Ge','le',True),('Hi','ltu',True),('Hs','leu',True),('Smax','smax',False),('Smin','smin',False),('Umax','umax',False),('Umin','umin',False)]:
 body+='      case O::k'+op+': (as_.*'+fn+'[size])(dst,'+('rhs,lhs' if swap else 'lhs,rhs')+'); break;\n'
body+='''      case O::kMla: case O::kMls:
        (as_.*mul[size])(A::vr3,lhs,rhs);
        (as_.*(op == O::kMla ? add[size] : sub[size]))(dst,old,A::vr3); break;
      case O::kAnd: as_.VandV(dst,lhs,rhs); break;
      case O::kOr: as_.VorV(dst,lhs,rhs); break;
      case O::kXor: as_.VxorV(dst,lhs,rhs); break;
      case O::kBic: case O::kOrn:
        as_.VnorV(A::vr3,rhs,rhs);
        if(op == O::kBic) as_.VandV(dst,lhs,A::vr3); else as_.VorV(dst,lhs,A::vr3); break;
      case O::kBsl: as_.VbitselV(dst,rhs,lhs,old); break;
      case O::kBit: as_.VbitselV(dst,old,lhs,rhs); break;
      case O::kBif: as_.VbitselV(dst,lhs,old,rhs); break;
      case O::kNot: as_.VnorV(dst,lhs,lhs); break;
      case O::kNeg:
        as_.VxorV(A::vr2,A::vr2,A::vr2); (as_.*sub[size])(dst,A::vr2,lhs); break;
      case O::kAbs:
        (as_.*asr[size])(A::vr2,lhs,n.immediate-1);
        as_.VxorV(dst,lhs,A::vr2); (as_.*sub[size])(dst,dst,A::vr2); break;
      case O::kTest:
        as_.VxorV(A::vr2,A::vr2,A::vr2);as_.VandV(dst,lhs,rhs);
        (as_.*eq[size])(dst,dst,A::vr2);as_.VnorV(dst,dst,dst);break;
      case O::kEqz: case O::kGtz: case O::kGez: case O::kLtz: case O::kLez:
        as_.VxorV(A::vr2,A::vr2,A::vr2);
        if(op == O::kEqz) (as_.*eq[size])(dst,lhs,A::vr2);
        if(op == O::kGtz) (as_.*lt[size])(dst,A::vr2,lhs);
        if(op == O::kGez) (as_.*le[size])(dst,A::vr2,lhs);
        if(op == O::kLtz) (as_.*lt[size])(dst,lhs,A::vr2);
        if(op == O::kLez) (as_.*le[size])(dst,lhs,A::vr2);
        break;
      case O::kCnt: as_.VpcntB(dst,lhs);break;
      case O::kClz: (as_.*clz[size])(dst,lhs);break;
      case O::kCls:
        (as_.*asr[size])(A::vr2,lhs,n.immediate-1);as_.VxorV(dst,lhs,A::vr2);
        (as_.*clz[size])(dst,dst);constant(A::vr2,1);(as_.*sub[size])(dst,dst,A::vr2);break;
      case O::kRbit:
        as_.VbsrlV(A::vr3,lhs,8);as_.Movfr2grD(A::t1,A::vr3);as_.Movfr2grD(A::t0,lhs);
        as_.Bitrev8B(A::t0,A::t0);as_.Bitrev8B(A::t1,A::t1);
        as_.VxorV(dst,dst,dst);as_.Vinsgr2vrD(dst,A::t0,0);as_.Vinsgr2vrD(dst,A::t1,1);break;
      case O::kShl: (as_.*shl[size])(dst,lhs,n.shift);break;
      case O::kLsr: case O::kLsra: case O::kAsr: case O::kAsra:
      case O::kRlsr: case O::kRlsra: case O::kRasr: case O::kRasra: {
        const bool arithmetic = op == O::kAsr || op == O::kAsra || op == O::kRasr || op == O::kRasra;
        const bool rounding = op == O::kRlsr || op == O::kRlsra || op == O::kRasr || op == O::kRasra;
        if(n.shift == n.immediate) {
          if(arithmetic && !rounding) (as_.*asr[size])(dst,lhs,n.immediate-1);
          else if(!arithmetic && rounding) (as_.*lsr[size])(dst,lhs,n.immediate-1);
          else as_.VxorV(dst,dst,dst);
        } else (as_.*(arithmetic ? (rounding ? rasr[size] : asr[size]) : (rounding ? rlsr[size] : lsr[size])))(dst,lhs,n.shift);
        if(VectorAccumulate(op)) (as_.*add[size])(dst,old,dst);
        break;
      }
      case O::kSli: case O::kSri: {
        const uint64_t mask = n.immediate == 64 ? UINT64_MAX : (uint64_t{1} << n.immediate)-1;
        if(op == O::kSli) {
          constant(A::vr3,(uint64_t{1}<<n.shift)-1);as_.VandV(A::vr3,old,A::vr3);
          // old may occupy vr2; only after masking is it safe to reuse that scratch.
          (as_.*shl[size])(A::vr2,lhs,n.shift);as_.VorV(dst,A::vr3,A::vr2);
        } else if(n.shift == n.immediate) as_.VorV(dst,old,old);
        else {
          constant(A::vr3,mask << (n.immediate-n.shift));as_.VandV(A::vr3,old,A::vr3);
          (as_.*lsr[size])(A::vr2,lhs,n.shift);as_.VorV(dst,A::vr3,A::vr2);
        }
        break;
      }
      case O::kZip1: case O::kZip2: case O::kUzp1: case O::kUzp2:
      case O::kTrn1: case O::kTrn2: case O::kExt: case O::kReverse: {
        const unsigned bytes=n.immediate/8, lanes=n.width/n.immediate;
        uint64_t masks[2]{};
        for(unsigned i=0;i<n.width/8;++i) {
          const unsigned lane=i/bytes;unsigned source=0,index=0;
          if(op == O::kZip1 || op == O::kZip2) {source=lane&1;index=lane/2+(op == O::kZip2 ? lanes/2:0);}
          else if(op == O::kUzp1 || op == O::kUzp2) {source=lane/(lanes/2);index=(lane%(lanes/2))*2+(op == O::kUzp2);}
          else if(op == O::kTrn1 || op == O::kTrn2) {source=lane&1;index=(lane/2)*2+(op == O::kTrn2);}
          else if(op == O::kExt) {source=(i+n.shift)/(n.width/8);index=(i+n.shift)%(n.width/8);}
          else {const unsigned group=n.shift/bytes;index=(lane/group)*group+group-1-lane%group;}
          const unsigned selector=source*16+index*bytes+i%bytes;
          masks[i/8] |= uint64_t{selector} << ((i%8)*8);
        }
        as_.LiOptimized(A::t0,masks[0]);as_.LiOptimized(A::t1,masks[1]);
        as_.VxorV(A::vr3,A::vr3,A::vr3);as_.Vinsgr2vrD(A::vr3,A::t0,0);as_.Vinsgr2vrD(A::vr3,A::t1,1);
        as_.VshufB(dst,rhs,lhs,A::vr3);break;
      }
      case O::kNone: case O::kCount: UNREACHABLE();
    }
    if(n.width == 64) as_.Vinsgr2vrD(dst,A::zero,1);
    if(output.kind == LocationKind::kSpill) WriteVector(output,dst);
  }
'''
assert marker in s;s=s.replace(marker,body+marker)
s=s.replace('    if (n.op == Op::kVectorLoad || n.op == Op::kVectorStore) {','    if (n.op == Op::kVectorAlu) {\n      VectorAlu(n, *output);\n      return;\n    }\n    if (n.op == Op::kVectorLoad || n.op == Op::kVectorStore) {')
s=s.replace('// vr0/vr1 are scratch,','// vr0..vr3 are scratch,');p.write_text(s)
