from pathlib import Path
import json,collections
b=Path(__file__).parent;c=json.loads((b/'COVERAGE.json').read_text())
implemented={'TranslateLoadLiteral','TranslateSimdLoadStorePair','TranslateFullDup','TranslateMovSFromElement','TranslateDup16B','TranslateDup2D','TranslateDup2S4S','TranslateDup4S','TranslateDup4SFromElement','TranslateDupElement2S4S','TranslateInsElement','TranslateInsGeneral','TranslateInsSFromGeneral','TranslateUmov'}
assert implemented <= {x['legacy_entry'] for x in c['entries']}
for x in c['entries']:
 n=x['legacy_entry']
 if n in implemented:x.update(new_backend='implemented',scope='Typed V128 SSA and native allocation/recovery; scalar/vector lane copy or S/D/Q literal/pair lowering, including aliases; tested against interpreter. Method inventory counts overlapping legacy aliases separately.')
 if n in ['TranslateLoadStoreUnsignedImmediate','TranslateLoadStoreIndexed','TranslateLoadStoreRegisterOffset']:
  x['scope']='Ordinary integer and SIMD B/H/S/D/Q forms implemented, including writeback/register extension; scalar prefetch and remaining unsupported legacy-dispatch forms not claimed'
 if n=='TranslateGeekbenchInteger':x['scope'] += '; SMOV lane signed extraction now covered; other mixed-dispatch forms still pending'
c['other_coverage']=[x for x in c['other_coverage'] if not isinstance(x,dict) or x.get('feature')!='native V128 allocation and copy effects']
c['other_coverage'].append({'feature':'native V128 allocation and copy effects','status':'implemented; validation-native27 records target verification','scope':'Disjoint vector register and aligned spill bank; typed insert/extract/splat; scalar and narrow zeroing; vector edge/recovery copies; target LSX gate. Q uses two scalar accesses; this is not FP arithmetic support.'})
c['last_validation']={'candidate':'native27','semantic_version':10,'scope_change':'Native V128 allocation, SIMD scalar/pair/literal memory, scalar/vector lane copies, vector exact recovery and AOT relocation. Full backend remains incomplete.','full_new_backend_coverage':False}
(b/'COVERAGE.native27.json').write_text(json.dumps(c,indent=2,ensure_ascii=False)+'\n')
print(dict(collections.Counter(x['new_backend'] for x in c['entries'])))
