from pathlib import Path
import subprocess,shutil,json
B=Path('/var/lib/waydroid/deploy-backups/20261025-bridge-cache');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];G='/data/local/tmp/bridge-cache-20261025/candidate'
command=A+['env','BERBERIS_BRIDGE_BENCH=wrapped',G+'/tests','--gtest_filter=HostBridgeBoundaryTest.IndependentCostBenchmark']
if shutil.which('strace'):
 args=['strace','-f','-c','-e','trace=rt_sigprocmask','-o',str(B/'bridge-syscalls.txt'),*command];backend='strace'
elif Path('/sys/kernel/tracing/events/syscalls/sys_enter_rt_sigprocmask/id').exists():
 args=['perf','stat','-x,','-e','syscalls:sys_enter_rt_sigprocmask','-o',str(B/'bridge-syscalls.txt'),'--',*command];backend='perf-tracepoint'
else:
 (B/'bridge-trace.json').write_text(json.dumps({'available':False,'reason':'No strace or exposed syscall tracepoint; no tools installed or kernel settings changed'}));print('Syscall tracing unavailable; source and elapsed-time evidence retained');raise SystemExit(0)
with (B/'bridge-trace.log').open('w') as f:r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT,timeout=60)
(B/'bridge-trace.json').write_text(json.dumps({'available':True,'backend':backend,'exit':r.returncode}));print(backend,r.returncode,(B/'bridge-syscalls.txt').read_text())
