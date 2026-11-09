from pathlib import Path
import json
b=Path(__file__).parent/'source';ops=json.loads((b.parent/'vector46-operations.json').read_text());old=json.loads((b.parent/'vector45-operations.json').read_text());new=sorted(set(ops)-set(old))
p=b/'optimizing_translator/include/berberis/optimizing_translator/region_ir.h';s=p.read_text().replace('kSemanticVersion = 28','kSemanticVersion = 29');a=s.index('enum class VectorOperation');z=s.index('constexpr bool VectorHighNarrow(',a)
s=s[:a]+'enum class VectorOperation : uint8_t {\n  kNone,\n'+''.join('  k'+n+',\n' for n in sorted(ops))+'  kCount\n};\nconstexpr bool VectorSaturatingVariableShift(VectorOperation op) {\n  return '+' ||\n         '.join('op == VectorOperation::k'+o for o in new)+';\n}\n'+s[z:]
a=s.index('constexpr bool VectorSaturates(');z=s.index('\n}',a)+2;c=s[a:z].replace('  return ','  return VectorSaturatingVariableShift(op) || ',1);s=s[:a]+c+s[z:]
a=s.index('constexpr bool VectorBinary(');z=s.index('\n}',a)+2;c=s[a:z].replace('  return ','  return VectorSaturatingVariableShift(op) || ',1);s=s[:a]+c+s[z:];p.write_text(s)
p=b/'optimizing_translator/region_ir.cc';s=p.read_text();a=s.index('              case V::kSshl:');z=s.index('              case V::kShadd:',a);c=s[a:z]
c=''.join('              case V::k'+o+':\n' for o in new)+c
c=c.replace('const bool arithmetic = op == V::kSshl || op == V::kSrshl;','const bool arithmetic = op == V::kSshl || op == V::kSrshl || op == V::kSqshl || op == V::kSqrshl;').replace('const bool rounding = op == V::kSrshl || op == V::kUrshl;','const bool rounding = op == V::kSrshl || op == V::kUrshl || op == V::kSqrshl || op == V::kUqrshl;')
c=c.replace('''                if (count >= 0)
                  v = unsigned(count) >= bits ? 0 : a << count;
                else {''','''                if(count>=0) {
                  if(VectorSaturatingVariableShift(op)) {
                    if(unsigned(count)>=bits) v=a?clamp(arithmetic && (a&sign)?-(__int128{1}<<bits):(__int128{1}<<bits),!arithmetic):0;
                    else v=clamp((arithmetic?signed_value(a):__int128(a))*(__int128{1}<<count),!arithmetic);
                  } else v=unsigned(count)>=bits?0:a<<count;
                } else {''',1)
assert 'v=a?clamp' in c;s=s[:a]+c+s[z:];p.write_text(s)
p=b/'lite_translator/arm64_to_loongarch64/unified_native.cc';s=p.read_text();a=s.index('      case O::kSshl:');z=s.index('      case O::kShadd:',a);c=s[a:z];c=''.join('      case O::k'+o+':\n' for o in new)+c
c=c.replace('const bool arithmetic = op == O::kSshl || op == O::kSrshl;','const bool arithmetic = op == O::kSshl || op == O::kSrshl || op == O::kSqshl || op == O::kSqrshl;').replace('const bool rounding = op == O::kSrshl || op == O::kUrshl;','const bool rounding = op == O::kSrshl || op == O::kUrshl || op == O::kSqrshl || op == O::kUqrshl;\n        V data=lhs;')
a2=c.index('''        (as_.*vl[size])(dst, lhs, A::vr2);''');z2=c.index('''        as_.VxorV(A::vr1, A::vr1, A::vr1);''',a2)
oldleft=c[a2:z2];newleft='''        if(VectorSaturatingVariableShift(op)) {
          // Compute the saturating left half before the nonsaturating right half.
          // Reload consumed inputs through their allocated locations; no live guest
          // register is borrowed as scratch, including when both inputs spill.
          constant(A::vr1,n.immediate-1);
          (as_.*umin[size])(A::vr1,A::vr2,A::vr1);
          (as_.*vl[size])(dst,data,A::vr1);
          (as_.*(arithmetic?va[size]:vr[size]))(A::vr1,dst,A::vr1);
          (as_.*eq[size])(A::vr1,A::vr1,data);as_.VnorV(A::vr1,A::vr1,A::vr1);
          constant(A::vr0,n.immediate);
          (as_.*ltu[size])(A::vr2,A::vr2,A::vr0);as_.VnorV(A::vr2,A::vr2,A::vr2);
          as_.VorV(A::vr1,A::vr1,A::vr2);
          data=VectorInput(n.inputs[0],A::vr0);
          as_.VxorV(A::vr2,A::vr2,A::vr2);
          (as_.*eq[size])(A::vr2,data,A::vr2);as_.VnorV(A::vr2,A::vr2,A::vr2);
          as_.VandV(A::vr1,A::vr1,A::vr2);
          V counts=VectorInput(n.inputs[1],A::vr2);
          (as_.*shl[size])(A::vr2,counts,n.immediate-8);
          (as_.*asr[size])(A::vr2,A::vr2,n.immediate-8);
          (as_.*asr[size])(A::vr2,A::vr2,n.immediate-1);as_.VnorV(A::vr2,A::vr2,A::vr2);
          as_.VandV(A::vr1,A::vr1,A::vr2);
          if(arithmetic) {
            (as_.*asr[size])(A::vr2,data,n.immediate-1);
            constant(A::vr0,(uint64_t{1}<<(n.immediate-1))-1);as_.VxorV(A::vr0,A::vr0,A::vr2);
          } else constant(A::vr0,UINT64_MAX);
          as_.VbitselV(dst,dst,A::vr0,A::vr1);
          VectorQc(n,A::vr1,n.width);
          counts=VectorInput(n.inputs[1],A::vr1);
          (as_.*shl[size])(A::vr2,counts,n.immediate-8);
          (as_.*asr[size])(A::vr2,A::vr2,n.immediate-8);
          (as_.*asr[size])(A::vr1,A::vr2,n.immediate-1);as_.VnorV(A::vr1,A::vr1,A::vr1);
          as_.VandV(dst,dst,A::vr1);
          data=VectorInput(n.inputs[0],A::vr0);
        } else {
'''+oldleft+'''        }
'''
c=c[:a2]+newleft+c[z2:]
# All nonsaturating right-hand computations consume the reloaded data value.
z2=c.index('''        as_.VxorV(A::vr1, A::vr1, A::vr1);''',c.index('        } else {',c.index('if(VectorSaturatingVariableShift')))
c=c[:z2]+c[z2:].replace(', lhs,',', data,')
s=s[:a]+c+s[z:];s=s.replace('if (VectorSaturates(op)) VectorQc(n, A::vr2, n.width);','if (VectorSaturates(op) && !VectorSaturatingVariableShift(op)) VectorQc(n, A::vr2, n.width);',1);p.write_text(s)
