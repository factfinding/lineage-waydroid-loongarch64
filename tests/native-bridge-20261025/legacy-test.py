import pathlib,subprocess,tempfile,shutil
B=pathlib.Path('/var/lib/waydroid/deploy-backups/20261025-native-bridge');D=pathlib.Path('/home/noctis/.local/share/waydroid/data');T=D/'local/tmp/native-bridge-20261025';P=pathlib.Path(tempfile.mkdtemp(prefix='legacy-final-',dir=T));G='/data/local/tmp/native-bridge-20261025/'+P.name
try:
 with (B/'legacy-final-cross-exec.log').open('w') as f:
  r=subprocess.run(['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env','BERBERIS_CODE_CACHE=1','BERBERIS_CODE_CACHE_DIR='+G,'BERBERIS_CODE_CACHE_EXEC_TEST='+G,'BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_INTEGER_IR=1','/data/local/tmp/native-bridge-20261025/candidate/tests','--gtest_filter=PersistentCodeRuntime.ReusesOptimizedCodeAcrossExec'],stdout=f,stderr=subprocess.STDOUT,timeout=60)
 (B/'legacy-final-cross-exec.exit').write_text(str(r.returncode));print((B/'legacy-final-cross-exec.log').read_text()[-2000:]);assert r.returncode==0
finally:shutil.rmtree(P)
