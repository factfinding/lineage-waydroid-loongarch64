#!/usr/bin/env python3
# Run as host root on the authorized LoongArch Waydroid test device.
import array,fcntl,json,os,pathlib,re,shlex,shutil,signal,socket,struct,subprocess,time,traceback
BASE=pathlib.Path('/home/noctis/.local/share/waydroid/data/local/tmp/selinux-auto-20261024')
DATA=BASE.parents[2]
GUEST='/data/local/tmp/selinux-auto-20261024'
CAND=GUEST+'/candidate'
FIX=DATA/'app/.berberis-selinux-fixture-20261024'
SOURCE='/data/app/.berberis-selinux-fixture-20261024/lib/arm64/libfixture.so'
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
  (BASE/(self.name+'-uid'+str(uid)+'-hits'+str(count)+'.log')).write_text(r.stdout+'\n'+r.stderr)
  return r

brokers=[]
mounted=False
try:
 before=android(['getenforce']).stdout.strip()
 assert before=='Disabled', 'This device test expects the existing Disabled host; never change its mode'
 assert not FIX.exists(), 'Private fixture already exists; inspect before rerunning'
 (FIX/'lib/arm64').mkdir(parents=True)
 shutil.copyfile(BASE/'candidate/smoke',FIX/'lib/arm64/libfixture.so')
 (FIX/'lib/arm64/libfixture.so').chmod(0o755)
 for uid in [0,1000,2000,65534]:
  r=android(['env','LD_LIBRARY_PATH='+CAND,CAND+'/berberis_aot','selinux-status'],uid)
  assert r.returncode==0 and 'selinux=disabled' in r.stderr and 'mode_change=never' in r.stderr,(uid,r)
  record('read-only status command',uid=uid,stderr=r.stderr.strip())
 b=Broker('ordinary',BASE/'store-auto','auto');brokers.append(b);b.start()
 b.sync([]);b.run(2000,False)
 b.sync([2000]);artifact=wait(b.artifact,40)
 b.run(2000,True)
 startup=b.log.read_text()
 assert 'selinux=disabled' in startup and 'role=broker' in startup and 'role=worker' in startup,startup
 assert 'verity=unsupported' in startup,startup
 record('disabled system keeps AOT and JIT',artifact_bytes=artifact.stat().st_size,broker_and_worker_logs=True)
 # Real DAC rejection: the kernel rejects socket traversal, while the source is readable.
 b.parent.chmod(0o700)
 denied=b.run(2000,False)
 assert denied.stderr.count('operation=system-connect')==1,denied.stderr
 assert 'fallback=jit cause=access-denied' in denied.stderr,denied.stderr
 b.parent.chmod(0o755)
 b.run(2000,True)
 record('connection denied then recovered',fallback='JIT',log_count=1)
 def unknown_run(hit):
  env=['env','LD_LIBRARY_PATH='+CAND]
  runner=env+['BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_JIT_THRESHOLD=0','BERBERIS_INTEGER_IR=1','BERBERIS_CODE_CACHE=0','BERBERIS_AOT_DIAGNOSTICS=1','BERBERIS_AOT_SYSTEM_SOCKET='+GUEST+'/'+str(b.socket.relative_to(BASE)),CAND+'/runner',SOURCE]
  # Mount masking is confined to a child namespace; no SELinux or existing
  # mount state is changed in the host or Android container namespace.
  masked=BASE/'masked-filesystems';masked.write_text('')
  script='mount -o rslave none / && mount -o bind '+shlex.quote(GUEST+'/masked-filesystems')+' /proc/filesystems && '+shlex.join(env+[CAND+'/berberis_aot','selinux-status'])+' && exec '+shlex.join(runner)
  r=android(['unshare','-m','/system/bin/sh','-c',script])
  assert r.returncode==0 and 'AOTOK' in r.stdout and 'selinux=unknown' in r.stderr,(r.returncode,r.stdout,r.stderr)
  hits=r.stderr.count('berberis-aot: hit=');assert bool(hits)==hit,r.stderr
  (BASE/('unknown-hits'+str(hits)+'.log')).write_text(r.stdout+'\n'+r.stderr)
  record('unobservable status keeps translation working',aot_hits=hits,stdout=r.stdout.strip())
 b.sync([]);unknown_run(False)
 b.sync([0,2000]);wait(b.artifact,40);unknown_run(True)
 b.stop()
 # A task-private noexec tmpfs induces a real executable mmap refusal without
 # touching SELinux or changing a pre-existing mount. Compiler binaries/source
 # remain outside this mount; only the AOT output store is non-executable.
 n=Broker('noexec',BASE/'store-noexec','auto');brokers.append(n)
 mountpoint=GUEST+'/store-noexec'
 r=android(['mount','-t','tmpfs','-o','size=16m,mode=0700,uid=1000,gid=1000,noexec,nosuid,nodev','tmpfs',mountpoint])
 assert r.returncode==0,(r.stdout,r.stderr)
 mounted=True
 n.start();n.sync([2000])
 def published():
  r=android(['find',mountpoint,'-name','*.aot'])
  return r.stdout.strip() if r.returncode==0 else None
 name=wait(published,40)
 denied=n.run(2000,False)
 assert denied.stderr.count('operation=code-map')==1,denied.stderr
 assert 'fallback=jit cause=access-denied' in denied.stderr,denied.stderr
 assert 'selinux=disabled' in denied.stderr,denied.stderr
 record('noexec AOT mapping denied',artifact=name,execution='JIT succeeded',log_count=1)
 n.stop()
 r=android(['umount',mountpoint]);assert r.returncode==0,(r.stdout,r.stderr);mounted=False
 after=android(['getenforce']).stdout.strip();assert after==before,(before,after)
 record('complete',passed=True,security_mode_before=before,security_mode_after=after)
except Exception:
 record('failure',traceback=traceback.format_exc());raise
finally:
 for b in brokers:b.stop()
 if mounted:
  r=android(['umount',GUEST+'/store-noexec'])
  assert r.returncode==0,('Private noexec mount cleanup failed',r.stderr)
 if FIX.exists():shutil.rmtree(FIX)
