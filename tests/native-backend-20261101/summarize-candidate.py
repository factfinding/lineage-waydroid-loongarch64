from pathlib import Path
import sys,json,statistics,xml.etree.ElementTree as ET
b=Path(__file__).resolve().parent/'evidence';tag=sys.argv[1];result={'candidate':tag}
p=b/('workloads-'+tag+'.json')
if p.exists():result['workloads']=json.loads(p.read_text())['summary']
p=b/('native-hotbench-'+tag+'.log')
if p.exists():
 rows=[json.loads(x.split(' ',1)[1]) for x in p.read_text().splitlines() if x.startswith('NATIVE_HOTPATH_COST ')]
 result['hotpaths']={}
 for f in range(5):
  v={str(n):{k:statistics.median(x[k]/x['calls'] for x in rows if x['fixture']==f and x['native']==n) for k in ['instructions','cpu_ns']} for n in [0,1]}
  v['percent']={k:(v['1'][k]/v['0'][k]-1)*100 for k in ['instructions','cpu_ns']};result['hotpaths'][str(f)]=v
p=b/(tag+'-full.xml')
if p.exists():result['regression']=ET.parse(p).getroot().attrib
(b/('summary-'+tag+'.json')).write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
