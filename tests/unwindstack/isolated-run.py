#!/usr/bin/env python3
# Run a candidate in a private copy of the Android mount namespace.
# Mount replacements exist only for this child tree; the live Android system is unchanged.
import ctypes, os, sys, resource
pid=int(sys.argv[1]); command=sys.argv[2:]
assert pid > 1 and command
android_env={}
for entry in os.scandir(f'/proc/{pid}/root/proc'):
 if not entry.name.isdigit():continue
 try:
  name=open(entry.path+'/cmdline','rb').read().split(b'\0')[0]
  if name != b'zygote64':continue
  for item in open(entry.path+'/environ','rb').read().split(b'\0'):
   key,sep,value=item.partition(b'=')
   if key in [b'BOOTCLASSPATH',b'DEX2OATBOOTCLASSPATH',b'SYSTEMSERVERCLASSPATH']:
    android_env[key.decode()]=value.decode()
  break
 except OSError:pass
root=os.open(f'/proc/{pid}/root',os.O_RDONLY|os.O_DIRECTORY)
mnt=os.open(f'/proc/{pid}/ns/mnt',os.O_RDONLY)
pidns=os.open(f'/proc/{pid}/ns/pid',os.O_RDONLY)
libc=ctypes.CDLL(None,use_errno=True)
libc.mount.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_char_p,ctypes.c_ulong,ctypes.c_void_p]
def mount(src,dst,flags):
 if libc.mount(src.encode() if src else None,dst.encode(),None,flags,None):
  raise OSError(ctypes.get_errno(),os.strerror(ctypes.get_errno()),dst)
os.setns(mnt,os.CLONE_NEWNS)
os.fchdir(root);os.chroot('.');os.chdir('/')
os.unshare(os.CLONE_NEWNS)
mount(None,'/',(1<<18)|(1<<14)) # MS_PRIVATE | MS_REC
stage='/data/local/tmp/unwindstack-la64-20260925'
for src,dst in [
 ('linker64','/apex/com.android.runtime/bin/linker64'),
 ('libunwindstack.so','/system/lib64/libunwindstack.so'),
 ('libunwindstack-art.so','/apex/com.android.art/lib64/libunwindstack.so'),
 ('libart.so','/apex/com.android.art/lib64/libart.so')]:
 assert os.path.isfile(stage+'/'+src) and os.path.isfile(dst)
 mount(stage+'/'+src,dst,4096) # MS_BIND
os.setns(pidns,os.CLONE_NEWPID)
child=os.fork()
if child==0:
 for fd in [root,mnt,pidns]:os.close(fd)
 os.environ.update(android_env)
 resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 if libc.prctl(38,1,0,0,0):raise OSError(ctypes.get_errno(),"PR_SET_NO_NEW_PRIVS")
 os.environ.update(ANDROID_ROOT='/system',ANDROID_DATA='/data',
                   ANDROID_ART_ROOT='/apex/com.android.art',
                   ANDROID_I18N_ROOT='/apex/com.android.i18n',
                   ANDROID_RUNTIME_ROOT='/apex/com.android.runtime',
                   ANDROID_TZDATA_ROOT='/apex/com.android.tzdata',
                   CLASSPATH=stage+'/sigquit-probe.jar',PATH='/system/bin:/system/xbin')
 os.execv(command[0],command)
_,status=os.waitpid(child,0)
print('ISOLATED_EXIT',os.waitstatus_to_exitcode(status),flush=True)
sys.exit(os.waitstatus_to_exitcode(status))
