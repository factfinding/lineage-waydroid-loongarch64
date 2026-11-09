import pathlib,subprocess,json,traceback,time,shutil,hashlib,platform
B=pathlib.Path('/home/noctis/.local/share/waydroid/data/local/tmp/aot-fastpath-20261024');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];G='/data/local/tmp/aot-fastpath-20261024';OLD='/data/local/tmp/private-aot-20261024/candidate/tests'
if (B/'tests-complete.exit').exists():
 old=B/('attempt-'+str(time.time_ns()));old.mkdir()
 for p in list(B.glob('*.log'))+list(B.glob('*.exit')):shutil.move(p,old/p.name)
metadata={'kernel':platform.release(),'machine':platform.machine(),'old_test_sha256':hashlib.sha256(pathlib.Path('/home/noctis/.local/share/waydroid/data/local/tmp/private-aot-20261024/candidate/tests').read_bytes()).hexdigest(),'new_test_sha256':hashlib.sha256((B/'candidate/tests').read_bytes()).hexdigest(),'time':time.strftime('%Y-%m-%dT%H:%M:%S%z'),'game_closed_for_repeatability':True}
(B/'benchmark-environment.json').write_text(json.dumps(metadata,indent=2))
try:
 for tag,program,env,flags in [
  ('targeted',G+'/candidate/tests',[],['--gtest_filter=HotProfileTest.*:PersistentCodeCacheTest.*:MappedAotTest.*']),
  ('full-native',G+'/candidate/tests',[],[]),
  ('large-aot',G+'/candidate/tests',['BERBERIS_AOT_STRESS=1'],['--gtest_filter=MappedAotTest.MoreThan64MiBOfCodeLoadsTheLastWindowOnDemand']),
  ('source-benchmark',G+'/candidate/tests',['BERBERIS_SOURCE_BENCH=1'],['--gtest_filter=HotProfileTest.SourceDiscoveryBenchmark']),
 ] + [
  (f'cache-{mode}-{round}',program,['BERBERIS_CACHE_MAINTENANCE_BENCH=batch'],['--gtest_filter=PersistentCodeCacheTest.MaintenanceBatchBenchmark'])
  for round in range(3) for mode,program in ([('old',OLD),('new',G+'/candidate/tests')] if round%2==0 else [('new',G+'/candidate/tests'),('old',OLD)])
 ]:
  subprocess.run(['lxc-unfreeze','-P','/var/lib/waydroid/lxc','-n','waydroid'],capture_output=True)
  with (B/(tag+'.log')).open('w') as f:r=subprocess.run(A+['env']+env+[program]+flags,stdout=f,stderr=subprocess.STDOUT,timeout=300)
  (B/(tag+'.exit')).write_text(str(r.returncode));print(tag,r.returncode,(B/(tag+'.log')).read_text()[-1800:],flush=True);assert r.returncode==0
 (B/'tests-complete.exit').write_text('0')
except BaseException:
 traceback.print_exc();(B/'tests-complete.exit').write_text('1');raise
