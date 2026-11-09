#!/usr/bin/env python3
# Run as host root on the authorized LoongArch Waydroid test device.
import array,fcntl,json,os,pathlib,re,shutil,signal,socket,struct,subprocess,time,traceback
BASE=pathlib.Path('/home/noctis/.local/share/waydroid/data/local/tmp/aot-system-20261024')
DATA=BASE.parents[2]
GUEST='/data/local/tmp/aot-system-20261024'
CAND=GUEST+'/candidate'
FIX=DATA/'app/.berberis-aot-fixture-20261024'
SOURCE='/data/app/.berberis-aot-fixture-20261024/lib/arm64/libfixture.so'
MAGIC=0x325359534f544142
REPORT=[]
def record(name,**kw):
 item=dict(test=name,**kw);REPORT.append(item);print(json.dumps(item),flush=True)
 (BASE/'system-test-results.json').write_text(json.dumps(REPORT,indent=2))
def android(args,uid=0,timeout=30):
 subprocess.run(['lxc-unfreeze','-P','/var/lib/waydroid/lxc','-n','waydroid'],capture_output=True)
 cmd=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','-u',str(uid),'-g',str(uid),'--',*args]
 return subprocess.run(cmd,capture_output=True,text=True,timeout=timeout)
def wait(test,seconds=30):
 deadline=time.monotonic()+seconds
 while time.monotonic()<deadline:
  v=test()
  if v:return v
  time.sleep(.15)
 raise AssertionError('Timeout: '+str(test))
def req(sockpath,operation,fd,uid=0,payload=None):
 # Child credential is established BEFORE connect; opens source before dropping UID.
 read,write=os.pipe();pid=os.fork()
 if pid==0:
  try:
   os.close(read);os.chdir(sockpath.parent)
   if uid:os.setgroups([]);os.setgid(uid);os.setuid(uid)
   s=socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET);s.settimeout(8);s.connect(sockpath.name)
   s.sendmsg([payload or struct.pack('<7Q',MAGIC,operation,0,0,0,0,0)],[(socket.SOL_SOCKET,socket.SCM_RIGHTS,array.array('i',[fd]))])
   data,anc,flags,address=s.recvmsg(32,socket.CMSG_SPACE(16))
   fds=[]
   for level,kind,buf in anc:
    if level==socket.SOL_SOCKET and kind==socket.SCM_RIGHTS:
     ds=array.array('i');ds.frombytes(buf[:len(buf)//4*4]);fds.extend(ds)
   out={'reply':list(struct.unpack('<4Q',data)),'fds':len(fds)}
   for d in fds:os.close(d)
  except Exception as e:out={'error':repr(e)}
  os.write(write,json.dumps(out).encode());os._exit(0)
 os.close(write);out=os.read(read,10000);os.close(read);os.waitpid(pid,0)
 return json.loads(out)
class Broker:
 def __init__(self,name,store,policy):
  self.name=name;self.store=store;self.parent=BASE/name;self.parent.mkdir(exist_ok=True);os.chown(self.parent,1000,1000);self.parent.chmod(0o755)
  store.mkdir(exist_ok=True);os.chown(store,1000,1000);store.chmod(0o700)
  self.socket=self.parent/'socket';self.log=BASE/(name+'.log');self.proc=None;self.pid=None;self.policy=policy
 def start(self):
  log=self.log.open('ab');s=GUEST+'/'+str(self.store.relative_to(BASE));sock=GUEST+'/'+str(self.socket.relative_to(BASE))
  subprocess.run(['lxc-unfreeze','-P','/var/lib/waydroid/lxc','-n','waydroid'],capture_output=True)
  self.proc=subprocess.Popen(['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env','LD_LIBRARY_PATH='+CAND,'BERBERIS_INTEGER_IR=1','BERBERIS_AOT_FS_VERITY='+self.policy,CAND+'/berberis_aot','serve-system',s,sock,CAND+'/berberis_aot_worker'],stdout=log,stderr=subprocess.STDOUT,start_new_session=True);log.close()
  def connected():
   if self.proc.poll() is not None:raise AssertionError(self.log.read_text())
   try:
    s=socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET);s.connect(str(self.socket));identity=struct.unpack('3i',s.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12));s.close();return identity
   except (FileNotFoundError,ConnectionRefusedError):return None
  self.pid,uid,gid=wait(connected)
  status=pathlib.Path('/proc/'+str(self.pid)+'/status').read_text()
  assert uid==1000 and re.search(r'CapEff:\s+00000000000000c0',status),(uid,status)
  record(self.name+' broker identity',uid=uid,capabilities='SETUID|SETGID only',pid=self.pid)
 def stop(self):
  if self.pid:
   try:os.kill(self.pid,signal.SIGTERM)
   except ProcessLookupError:pass
  if self.proc:
   try:self.proc.wait(timeout=10)
   except subprocess.TimeoutExpired:self.proc.kill()
  self.proc=None;self.pid=None
 def sync(self,uids):
  manifest=self.parent/'request';manifest.write_text('BERBERIS-PACKAGES-1\n'+''.join(f'{u}\t{SOURCE}\n' for u in uids))
  fd=os.open(manifest,os.O_RDONLY)
  try:r=req(self.socket,2,fd)
  finally:os.close(fd)
  assert r['reply'][1]==4,r
 def artifact(self):return next(iter(self.store.glob('*.aot')),None)
 def run(self,uid,hit):
  r=android(['env','LD_LIBRARY_PATH='+CAND,'BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_JIT_THRESHOLD=0','BERBERIS_INTEGER_IR=1','BERBERIS_CODE_CACHE=0','BERBERIS_AOT_DIAGNOSTICS=1','BERBERIS_AOT_SYSTEM_SOCKET='+GUEST+'/'+str(self.socket.relative_to(BASE)),CAND+'/runner',SOURCE],uid)
  count=len(re.findall('berberis-aot: hit=',r.stderr));assert r.returncode==0 and 'AOTOK' in r.stdout,(r.returncode,r.stdout,r.stderr)
  assert bool(count)==hit,(hit,count,r.stderr)
  record(self.name+' execution',uid=uid,hits=count,stdout=r.stdout.strip())
  return count
brokers=[]
try:
 assert not FIX.exists(),'Test fixture already exists; inspect before reusing'
 (FIX/'lib/arm64').mkdir(parents=True)
 shutil.copyfile(BASE/'candidate/smoke',FIX/'lib/arm64/libfixture.so');(FIX/'lib/arm64/libfixture.so').chmod(0o755)
 for name,store,policy,expected in [('auto-unsupported',BASE/'store-auto','auto',0),('auto-enabled',BASE/'verity/store-auto','auto',1),('off-supported',BASE/'verity/store-off','off',0)]:
  b=Broker(name,store,policy);brokers.append(b);b.start();b.sync([]);b.run(2000,False);b.sync([2000]);artifact=wait(b.artifact,40)
  metadata=artifact.with_suffix('.meta').read_text();assert int(metadata.splitlines()[1])==expected,metadata
  fd=os.open(artifact,os.O_RDONLY);buf=bytearray(struct.pack('<HH',0,32)+bytes(64));errno=None
  try:fcntl.ioctl(fd,0xc0046686,buf,True);measured=True
  except OSError as e:errno=e.errno;measured=False
  finally:os.close(fd)
  assert measured==bool(expected),(measured,expected,errno)
  assert artifact.stat().st_mode&0o777==0o400
  if expected:
   try:fd=os.open(artifact,os.O_WRONLY);os.close(fd);raise AssertionError('verity write unexpectedly permitted')
   except OSError as e:assert e.errno==1,e
  record(name+' publication',verity=measured,measure_errno=errno,bytes=artifact.stat().st_size)
  b.run(2000,True);b.run(2001,False)
  # No client may turn a source fd into a control-plane request.
  manifest=b.parent/'request';fd=os.open(manifest,os.O_RDONLY)
  try:r=req(b.socket,2,fd,2000)
  finally:os.close(fd)
  assert r['reply'][1]==2,r
  record(name+' control authentication',denied_uid=2000)
  fd=os.open(FIX/'lib/arm64/libfixture.so',os.O_RDONLY)
  try:r=req(b.socket,1,fd,2000)
  finally:os.close(fd)
  assert r['reply'][1]==1 and r['fds']==0,r
  record(name+' non-system compile profile',status='JIT fallback; no shared artifact variant')
  b.stop();b.start();b.run(2000,True)
  if name=='auto-unsupported':
   old=artifact.name;b.sync([2000,2001]);b.run(2001,True);b.sync([2001]);b.run(2000,False);b.run(2001,True)
   with (FIX/'lib/arm64/libfixture.so').open('ab') as out:out.write(b'updated')
   b.run(2001,False);b.sync([2001]);new=wait(b.artifact,40);assert new.name!=old
   b.run(2001,True);record('update invalidation',old_removed=not (store/old).exists(),new_key=new.stem)
   b.sync([]);assert not list(store.glob('*.aot'));b.run(2001,False);record('uninstall cleanup',remaining_artifacts=0)
   queue_sources=[]
   for i in range(1100):
    p=FIX/('queue-'+str(i)+'.so');shutil.copyfile(BASE/'candidate/smoke',p);p.chmod(0o644)
    queue_sources.append('/data/app/'+str(p.relative_to(DATA/'app')))
   q=b.parent/'queue-request';q.write_text('BERBERIS-PACKAGES-1\n'+''.join('2000\t'+p+'\n' for p in queue_sources))
   fd=os.open(q,os.O_RDONLY)
   try:r=req(b.socket,2,fd)
   finally:os.close(fd)
   assert r['reply'][1]==4,r
   assert 'reconciled sources=1100 queued=1024' in b.log.read_text()
   record('bounded pending queue',sources=1100,pending=1024,artifact_size_limit=False)
   b.sync([])
   for p in FIX.glob('queue-*.so'):p.unlink()

  if expected:
   # Simulate loss of protected state behind a broker-owned marker. Replacing
   # files requires host root; apps cannot do this. An ordinary copy must be rejected.
   copy=artifact.read_bytes();artifact.unlink();artifact.write_bytes(copy);os.chown(artifact,1000,1000);artifact.chmod(0o400)
   b.run(2000,False);record('protected marker cannot downgrade',rejected=True)
  b.stop()
 record('complete',passed=True)
except Exception:
 record('failure',traceback=traceback.format_exc());raise
finally:
 for b in brokers:b.stop()
 if FIX.exists():shutil.rmtree(FIX)
