import pathlib,subprocess
B=pathlib.Path('/home/noctis/.local/share/waydroid/data/local/tmp/private-aot-20261024');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];G='/data/local/tmp/private-aot-20261024'
for tag,flags in [('private-unit',['--gtest_filter=MappedAotTest.Private*']),('full-native',[])]:
 with (B/(tag+'.log')).open('w') as f:r=subprocess.run(A+[G+'/candidate/tests']+flags,stdout=f,stderr=subprocess.STDOUT,timeout=240)
 (B/(tag+'.exit')).write_text(str(r.returncode));print((B/(tag+'.log')).read_text()[-1600:],flush=True);assert r.returncode==0
