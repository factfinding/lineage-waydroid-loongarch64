from pathlib import Path
import os,struct,json,time,bisect,hashlib,subprocess,re,collections,sys
os.nice(19);subprocess.run(['ionice','-c','3','-p',str(os.getpid())],capture_output=True)
tag=sys.argv[1];assert tag.isalnum();b=Path('/home/noctis/backend-performance-20261103')/tag;meta=json.loads((b/'counts.json').read_text());p=Path('/proc')/meta['host_pid'];assert (p/'cmdline').read_bytes().split(b'\0')[0]==b'com.miHoYo.ys.bilibili'
sha=hashlib.sha256((p/'root/system/lib64/libberberis_arm64.so').read_bytes()).hexdigest();assert sha=='ba349e1c127f7fa50492886fc33ad732857a06cf3844557e1c20486ec6281deb'
lines=(p/'maps').read_text().splitlines();base=int(next(l for l in lines if l.endswith('/system/lib64/libberberis_arm64.so') and int(l.split()[2],16)==0).split('-')[0],16)
fd=os.open(p/'mem',os.O_RDONLY);pages={};reads=0
# Pages are an approximate live snapshot. Validate complete tree shape and all selected entries independently after the traversal.
def read(addr,n):
 out=b''
 while n:
  page=addr&~4095;offset=addr-page;k=min(n,4096-offset)
  if page not in pages:pages[page]=os.pread(fd,4096,page)
  out+=pages[page][offset:offset+k];addr+=k;n-=k
 return out
def q(addr):return struct.unpack('<Q',read(addr,8))[0]
cache=struct.unpack('<Q',os.pread(fd,8,base+0x2b6bd0))[0];head=cache+0x48;initial=os.pread(fd,24,head);begin,root,size=struct.unpack('<3Q',initial);epoch=os.pread(fd,8,cache);assert 1<size<3000000
raw=(b/'samples.txt').read_text();targets=sorted(set(int(m[1],16) for m in re.finditer(r':\s+([0-9a-f]+)\s+\S+ \(/memfd:exec',raw)))
assert targets
start=time.monotonic();stack=[(root,head+8,0,2**64-1)];seen=set();matches={};kindcounts=collections.Counter();shape_errors=[];minnode=None;records=0
while stack:
 node,parent,lo,hi=stack.pop()
 if not node:continue
 if node in seen:shape_errors.append(['duplicate',node]);continue
 seen.add(node);buf=read(node,64)
 left,right,par=struct.unpack_from('<3Q',buf);key,slot,hs,gs,kind,counter=struct.unpack_from('<QQ4I',buf,32)
 if par!=parent or not lo<key<hi:shape_errors.append(['parent_or_key',node])
 if minnode is None or key<minnode[0]:minnode=(key,node)
 stack.extend([(right,node,key,hi),(left,node,lo,key)])
 kindcounts[kind]+=1
 if hs<=0 or hs>64*1024*1024 or kind not in (1,2,3,4,7):continue
 host=q(slot);i=bisect.bisect_left(targets,host)
 if i>=len(targets) or targets[i]>=host+hs:continue
 record=dict(node=node,guest_pc=key,slot=slot,host_start=host,host_size=hs,guest_size=gs,kind=kind)
 # Counter may increment independently; don't require counter stability.
 record['entry_hex']=buf[32:60].hex()
 while i<len(targets) and targets[i]<host+hs:matches.setdefault(targets[i],[]).append(record);i+=1
 if len(seen)%16384==0:time.sleep(.001)
end_head=os.pread(fd,24,head);end_epoch=os.pread(fd,8,cache)
# Re-read selected nodes and code pointers without page cache; preserve ambiguous ranges.
unique={r['node']:r for rs in matches.values() for r in rs};stable=0
for r in unique.values():
 r['stable']=os.pread(fd,28,r['node']+32).hex()==r['entry_hex'] and struct.unpack('<Q',os.pread(fd,8,r['slot']))[0]==r['host_start']
 stable+=r['stable']
# Guest source mapping: ELF virtual coordinates by load mapping file offset, not guessed symbol names.
ms=[]
for l in lines:
 cols=l.split(None,5);a,z=map(lambda x:int(x,16),cols[0].split('-'));ms.append((a,z,int(cols[2],16),cols[5] if len(cols)==6 else '',cols[1]))
for r in unique.values():
 for a,z,off,name,perms in ms:
  if a<=r['guest_pc']<z:
   r['guest_mapping']=name;r['guest_file_offset']=r['guest_pc']-a+off;break
out={'time':time.time(),'runtime_sha256':sha,'cache':cache,'tree_size_before':size,'tree_nodes_seen':len(seen),'tree_header_unchanged':initial==end_head,'epoch_unchanged':epoch==end_epoch,'minimum_matches_begin':minnode[1]==begin,'shape_errors':shape_errors[:20],'shape_error_count':len(shape_errors),'kinds':dict(kindcounts),'target_ips':len(targets),'matched_ips':len(matches),'selected_entries':len(unique),'stable_selected_entries':stable,'read_pages':len(pages),'elapsed_s':time.monotonic()-start,'matches':{str(k):[r['node'] for r in v] for k,v in matches.items()},'entries':list(unique.values())}
(b/'jit-map.json').write_text(json.dumps(out));print(json.dumps({k:v for k,v in out.items() if k not in ('entries','matches')}));os.close(fd)
