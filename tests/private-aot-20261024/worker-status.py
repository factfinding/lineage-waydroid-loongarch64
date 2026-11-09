import pathlib,json,subprocess,re
B=pathlib.Path('/var/lib/waydroid/deploy-backups/20261024-private-aot');workers=[];youtube=[]
for p in pathlib.Path('/proc').iterdir():
 if not p.name.isdigit():continue
 try:
  args=(p/'cmdline').read_bytes().rstrip(b'\0').split(b'\0');st=(p/'status').read_text()
  if args and args[0]==b'/system/bin/berberis_aot_worker':
   workers.append({'pid':p.name,'args':[a.decode(errors='replace') for a in args],'input':str((p/'fd'/args[2].decode()).readlink()),'status':'\n'.join(l for l in st.splitlines() if l.startswith(('Uid:','VmSize:','VmRSS:','CapEff:','NoNewPrivs:'))),'data_limit':next((l for l in (p/'limits').read_text().splitlines() if l.startswith('Max data size')),'')})
  if args and args[0]==b'com.google.android.youtube':
   maps=(p/'maps').read_text();youtube.append({'pid':p.name,'uid':re.search(r'^Uid:\s+(\d+)',st,re.M).group(1),'private_sources':list({l.split(None,5)[5] for l in maps.splitlines() if '/data/user/' in l and '.so' in l})})
 except (OSError,IndexError):pass
r={'workers':workers,'youtube':youtube};(B/'worker-status.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
