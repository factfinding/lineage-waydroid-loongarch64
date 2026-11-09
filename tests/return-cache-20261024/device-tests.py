#!/usr/bin/env python3
# Run as host root on the authorized LoongArch Waydroid test device.
import array,fcntl,json,os,pathlib,re,shlex,shutil,signal,socket,struct,subprocess,time,traceback
BASE=pathlib.Path('/home/noctis/.local/share/waydroid/data/local/tmp/return-cache-20261024')
DATA=BASE.parents[2]
GUEST='/data/local/tmp/return-cache-20261024'
CAND=GUEST+'/candidate'
FIX=DATA/'app/.return-cache-fixture-20261024'
SOURCE='/data/app/.return-cache-fixture-20261024/lib/arm64/libfixture.so'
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
  self.proc=subprocess.Popen(['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env','LD_LIBRARY_PATH='+CAND,'BERBERIS_INTEGER_IR=1','BERBERIS_RETURN_CACHE=1','BERBERIS_AOT_FS_VERITY='+self.policy,CAND+'/berberis_aot','serve-system',s,sock,CAND+'/berberis_aot_worker'],stdout=log,stderr=subprocess.STDOUT,start_new_session=True);log.close()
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
  r=android(['env','LD_LIBRARY_PATH='+CAND,'BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_JIT_THRESHOLD=0','BERBERIS_INTEGER_IR=1','BERBERIS_RETURN_CACHE=1','BERBERIS_CODE_CACHE=0','BERBERIS_AOT_DIAGNOSTICS=1','BERBERIS_AOT_SYSTEM_SOCKET='+GUEST+'/'+str(self.socket.relative_to(BASE)),CAND+'/runner',SOURCE],uid)
  count=len(re.findall('berberis-aot: hit=',r.stderr));assert r.returncode==0 and 'AOTOK' in r.stdout,(r.returncode,r.stdout,r.stderr)
  assert bool(count)==hit,(hit,count,r.stderr)
  record(self.name+' execution',uid=uid,hits=count,stdout=r.stdout.strip())
  (BASE/(self.name+'-uid'+str(uid)+'-hits'+str(count)+'.log')).write_text(r.stdout+'\n'+r.stderr)
  return r

def private_artifacts(uid):return sorted((BASE/'store').glob('private-'+str(uid)+'-*/*.aot'))
def lookup(b,path,uid):
 fd=os.open(path,os.O_RDONLY)
 try:return req(b.socket,3,fd,uid,struct.pack('<7Q',MAGIC,3,7516192639,122879,0,0,0))
 finally:os.close(fd)
def execute(b,path,uid,expected,hit):
 guest=GUEST+'/'+str(path.relative_to(BASE))
 r=android(['env','LD_LIBRARY_PATH='+CAND,'BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_JIT_THRESHOLD=0','BERBERIS_INTEGER_IR=1','BERBERIS_RETURN_CACHE=1','BERBERIS_CODE_CACHE=0','BERBERIS_AOT_DIAGNOSTICS=1','BERBERIS_AOT_SYSTEM_SOCKET='+GUEST+'/'+str(b.socket.relative_to(BASE)),CAND+'/runner',guest],uid,60)
 hits=len(re.findall('berberis-aot: hit=',r.stderr))
 (BASE/('execution-'+str(len(REPORT))+'.log')).write_text(r.stdout+'\n'+r.stderr)
 assert r.returncode==0 and expected in r.stdout,(r.returncode,r.stdout,r.stderr)
 assert bool(hits)==hit,(hit,hits,r.stderr)
 record('private execution',uid=uid,path=guest,output=r.stdout.strip(),aot_hits=hits)
def private_file(name,uid,data):
 d=BASE/name;d.mkdir();os.chown(d,uid,uid);d.chmod(0o700)
 p=d/'libfixture.so';p.write_bytes(data);os.chown(p,uid,uid);p.chmod(0o700);return p

BASE.mkdir(parents=True,exist_ok=True);BASE.chmod(0o755)
b=None;private_dirs=[]
try:
 assert not FIX.exists()
 (FIX/'lib/arm64').mkdir(parents=True)
 smoke=(BASE/'candidate/smoke').read_bytes();assert b'AOTOK' in smoke
 (FIX/'lib/arm64/libfixture.so').write_bytes(smoke)
 b=Broker('daemon',BASE/'store','auto');b.start();b.sync([10107,10109])
 a=private_file('app-a',10107,smoke);private_dirs.append(a.parent)
 execute(b,a,10107,'AOTOK',False)
 wait(lambda:private_artifacts(10107),60)
 execute(b,a,10107,'AOTOK',True)
 first=private_artifacts(10107)[0];original_inode=first.stat().st_ino
 denied=lookup(b,a,10109);assert denied['reply'][1]==2 and denied['fds']==0,denied
 record('foreign UID descriptor denied',result=denied)
 unregistered=private_file('unregistered',10108,smoke);private_dirs.append(unregistered.parent)
 r=lookup(b,unregistered,10108);assert r['reply'][1]!=0 and r['fds']==0,r
 record('unregistered UID refused',result=r)
 # Same bytes, another app: a distinct private namespace and publication.
 other=private_file('app-b',10109,smoke);private_dirs.append(other.parent)
 execute(b,other,10109,'AOTOK',False);wait(lambda:private_artifacts(10109),60)
 execute(b,other,10109,'AOTOK',True)
 second=private_artifacts(10109)[0]
 assert first.parent!=second.parent and first.name==second.name
 record('identical bytes isolated by UID',first=str(first),second=str(second))
 # New inode and pathname, same content: snapshot resolves the same artifact.
 moved=BASE/'app-a/renamed-library.so';moved.write_bytes(smoke);os.chown(moved,10107,10107);moved.chmod(0o700)
 execute(b,moved,10107,'AOTOK',False)
 wait(lambda:lookup(b,moved,10107).get('reply',[None,None])[1]==0,60)
 execute(b,moved,10107,'AOTOK',True)
 assert first.stat().st_ino==original_inode and len(private_artifacts(10107))==1
 record('new path and inode reused content artifact',inode=original_inode)
 # Same path/inode and size, new bytes: stale alias cannot hit.
 moved.write_bytes(smoke.replace(b'AOTOK',b'NEWOK'));os.chown(moved,10107,10107);moved.chmod(0o700)
 miss=lookup(b,moved,10107);assert miss['reply'][1]==1 and miss['fds']==0,miss
 wait(lambda:len(private_artifacts(10107))==2,60)
 execute(b,moved,10107,'NEWOK',True)
 record('content change invalidated old artifact',miss=miss,artifacts=2)
 b.stop();b.start();execute(b,moved,10107,'NEWOK',True)
 record('broker restart reused persistent private alias',passed=True)
 b.sync([10107]);wait(lambda:not private_artifacts(10109))
 denied=lookup(b,other,10109);assert denied['reply'][1]!=0 and denied['fds']==0
 execute(b,moved,10107,'NEWOK',True)
 record('removed UID collected and access revoked',result=denied)
 # A new installed source identity changes the package generation, even with
 # the same numeric UID. Private artifacts from the old installation disappear.
 old_dir=private_artifacts(10107)[0].parent
 source=FIX/'lib/arm64/libfixture.so';source.write_bytes(smoke.replace(b'AOTOK',b'PKGOK'))
 b.sync([10107]);wait(lambda:not old_dir.exists())
 execute(b,moved,10107,'NEWOK',False);wait(lambda:private_artifacts(10107),60)
 execute(b,moved,10107,'NEWOK',True)
 assert private_artifacts(10107)[0].parent!=old_dir
 record('package generation and UID reuse invalidation',passed=True)
 assert 'private published uid=10107' in b.log.read_text()
 assert 'verity=unsupported' in b.log.read_text()
 record('complete',passed=True,security='UID isolation, installed generation, readonly FD, stable snapshots',fs_verity='auto unsupported fallback')
finally:
 if b:b.stop()
 if FIX.exists():shutil.rmtree(FIX)
 for p in private_dirs:
  if p.exists():shutil.rmtree(p)
 for n in ['store','daemon']:
  if (BASE/n).exists():shutil.rmtree(BASE/n)
