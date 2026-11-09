import pathlib,re,json,hashlib
B=pathlib.Path('/var/lib/waydroid/deploy-backups/20261024-private-aot');result=[]
for p in pathlib.Path('/proc').iterdir():
 if not p.name.isdigit():continue
 try:
  maps=(p/'maps').read_text();aot=[l for l in maps.splitlines() if 'r-x' in l and '/data/misc/berberis-aot/private-' in l]
  if not aot:continue
  cmd=(p/'cmdline').read_bytes().split(b'\0')[0].decode(errors='replace');st=(p/'status').read_text();uid=re.search(r'^Uid:\s+(\d+)',st,re.M).group(1)
  assert all('/private-'+uid+'-' in l for l in aot)
  row={'pid':int(p.name),'command':cmd,'uid':uid,'aot_rx_mappings':len(aot),'examples':aot[:3]}
  if cmd in ('com.google.android.youtube','com.google.android.gms','com.google.android.gms.unstable'):
   hashes={}
   for l in aot:
    path=l.split(None,5)[5]
    try:
     with (p/'root'/path.lstrip('/')).open('rb') as f:hashes[f.read(160)[64:96].hex()]=path
    except OSError:pass
   paths={l.split(None,5)[5] for l in maps.splitlines() if len(l.split(None,5))==6 and ('/data/user' in l or '/data/data/' in l) and '.so' in l and ' (deleted)' not in l}
   matches=[]
   for path in paths:
    try:
     q=p/'root'/path.lstrip('/');h=hashlib.sha256()
     with q.open('rb') as f:
      while chunk:=f.read(1024*1024):h.update(chunk)
     if h.hexdigest() in hashes:matches.append({'private_source':path,'source_sha256':h.hexdigest(),'artifact':hashes[h.hexdigest()]})
    except OSError:pass
   row['content_matches']=matches
  result.append(row)
 except (OSError,ProcessLookupError):pass
(B/'live-private-maps.json').write_text(json.dumps(result,indent=2));print(json.dumps(result[:10],indent=2));print('Private AOT consumer processes:',len(result))
