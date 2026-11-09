import pathlib,subprocess,json,hashlib,struct,os,array,socket,fcntl,mmap,zipfile
B=pathlib.Path('/var/lib/waydroid/deploy-backups/20261024-aot-fastpath');D=pathlib.Path('/home/noctis/.local/share/waydroid/data');S=D/'misc/berberis-aot';R=pathlib.Path('/var/lib/waydroid/rootfs');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
R=pathlib.Path('/proc')/subprocess.run(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-pH'],capture_output=True,text=True,check=True).stdout.strip()/'root'
workers=[];broker=None
for p in pathlib.Path('/proc').iterdir():
 if not p.name.isdigit():continue
 try:
  args=(p/'cmdline').read_bytes().rstrip(b'\0').split(b'\0')
  if len(args)>=9 and args[0]==b'/system/bin/berberis_aot_worker' and args[1]==b'worker':workers.append((p,args))
  if args and args[0]==b'/system/bin/berberis_aot' and b'serve-system' in args:broker=p
 except OSError:pass
assert broker
identity={}
for label,p in [('broker',broker)]+([('worker',workers[0][0])] if workers else []):
 identity[label]={k:v.strip() for k,v in (line.split(':',1) for line in (p/'status').read_text().splitlines() if ':' in line) if k in ['Uid','Gid','CapInh','CapPrm','CapEff','CapAmb','NoNewPrivs']}
assert identity['broker']['Uid'].split()[0]=='1000'
if workers:
 args=workers[0][1];flags,hwcap=int(args[4]),int(args[5]);assert identity['worker']['Uid'].split()[0]=='65534';assert int(identity['worker']['CapEff'],16)==0
else:
 # Reconstruct the reviewed ordered option schema when the initial queue has
 # already drained; the broker independently rejects any mismatched profile.
 flags=(1<<32)-1-(1<<7)-(1<<8)-(1<<30)
 for bit,property_name,fallback in [(8,'integer_ir',False),(27,'memory_ir',True),(28,'address_folding',True),(29,'forward_links',True),(3,'lbt',True),(5,'lbt_flag_spans',True),(6,'branchless_select',True)]:
  value=subprocess.run(A+['getprop','berberis.'+property_name],capture_output=True,text=True,check=True).stdout.strip()
  enabled=(value=='1') if value else fallback
  flags=(flags|(1<<bit)) if enabled else (flags&~(1<<bit))
 aux=(broker/'auxv').read_bytes();hwcap=next(value for key,value in struct.iter_unpack('<QQ',aux) if key==16)

artifacts=sorted(S.glob('*.aot'),key=lambda p:p.stat().st_mtime_ns,reverse=True);assert artifacts
with artifacts[0].open('rb') as f:hdr=f.read(160)
config=hdr[96:128];entries=(S/'packages').read_text().splitlines()[1:];chosen=None
for row in entries:
 uid,path=row.split('\t',1);host=R/path.lstrip('/')
 try:
  st=host.stat();ranges=[]
  with host.open('rb') as f:first=f.read(64)
  if first[:4]==b'\x7fELF' and struct.unpack_from('<H',first,18)[0]==183:ranges=[(0,0)]
  elif first[:2]==b'PK':
   with zipfile.ZipFile(host) as z,host.open('rb') as f:
    for info in z.infolist():
     if info.filename.startswith('lib/arm64-v8a/') and info.filename.endswith('.so') and info.compress_type==0:
      f.seek(info.header_offset);local=f.read(30);n,e=struct.unpack_from('<HH',local,26);off=info.header_offset+30+n+e
      if off%4096==0:ranges.append((off,info.file_size))
  for off,size in ranges:
   v=[st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns//10**9,st.st_mtime_ns%10**9,st.st_ctime_ns//10**9,st.st_ctime_ns%10**9,off,size]
   key=hashlib.sha256(config+struct.pack('<9Q',*v)).hexdigest();artifact=S/(key+'.aot')
   if artifact.exists() and artifact.stat().st_size<2*1024*1024:
    chosen=(int(uid),path,host,off,size,artifact);break
  if chosen:break
 except (OSError,ValueError,zipfile.BadZipFile):continue
assert chosen,'No published small source found'
uid,path,host,off,size,artifact=chosen

def lookup(client_uid):
 read,write=os.pipe();pid=os.fork()
 if not pid:
  try:
   os.close(read);fd=os.open(host,os.O_RDONLY);os.chdir(R/'dev/socket');os.setgroups([]);os.setgid(client_uid);os.setuid(client_uid)
   s=socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET);s.settimeout(10);s.connect('berberis_aot')
   s.sendmsg([struct.pack('<7Q',0x325359534f544142,1,flags,hwcap,0,off,size)],[(socket.SOL_SOCKET,socket.SCM_RIGHTS,array.array('i',[fd]))])
   payload,control,_,_=s.recvmsg(32,socket.CMSG_SPACE(16));reply=struct.unpack('<4Q',payload);fds=[]
   for level,kind,data in control:
    if level==socket.SOL_SOCKET and kind==socket.SCM_RIGHTS:
     v=array.array('i');v.frombytes(data[:len(data)//4*4]);fds+=list(v)
   result={'uid':client_uid,'status':reply[1],'verity':reply[2],'fds':len(fds)}
   if fds:
    fd=fds[0];result['readonly']=(fcntl.fcntl(fd,fcntl.F_GETFL)&os.O_ACCMODE)==os.O_RDONLY
    head=os.pread(fd,160,0);h=struct.unpack_from('<8Q',head);chunk=struct.unpack('<4Q',os.pread(fd,32,h[4]));view=mmap.mmap(fd,chunk[1],flags=mmap.MAP_PRIVATE,prot=mmap.PROT_READ|mmap.PROT_EXEC,offset=chunk[0]);result['rx_mapping_bytes']=len(view);view.close()
    try:fcntl.ioctl(fd,0xc0046686,bytearray(struct.pack('<HH',0,32)+bytes(64)),True);result['verity_measured']=True
    except OSError as e:result['verity_measure_errno']=e.errno
   os.write(write,json.dumps(result).encode());os._exit(0)
  except Exception as e:os.write(write,json.dumps({'error':repr(e)}).encode());os._exit(1)
 os.close(write);data=os.read(read,20000);os.close(read);os.waitpid(pid,0);return json.loads(data)
allowed=lookup(uid);denied=lookup(2000 if uid!=2000 else 2001)
print('Chosen source',path,'uid',uid,'authorized',allowed,'unauthorized',denied)
assert allowed['status']==0 and allowed['readonly'] and allowed['rx_mapping_bytes']>0,allowed
assert allowed['verity']==0 and allowed.get('verity_measure_errno') in [95,25,38],allowed
assert denied['status']==2 and denied['fds']==0,denied
result={'identity':identity,'profile':{'flags':flags,'hwcap':hwcap},'source':path,'source_uid':uid,'source_range':[off,size],'authorized':allowed,'unauthorized':denied,'artifacts':len(artifacts),'published_bytes':sum(p.stat().st_size for p in artifacts)}
(B/'production-probe.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
