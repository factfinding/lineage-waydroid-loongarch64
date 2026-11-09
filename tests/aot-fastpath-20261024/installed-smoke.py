import pathlib,subprocess,json,hashlib
B=pathlib.Path('/var/lib/waydroid/deploy-backups/20261024-aot-fastpath');G='/data/local/tmp/aot-fastpath-20261024/candidate';A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
subprocess.run(['lxc-unfreeze','-P','/var/lib/waydroid/lxc','-n','waydroid'],capture_output=True)
r=subprocess.run(A+['env','BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_JIT_THRESHOLD=0','BERBERIS_INTEGER_IR=1','BERBERIS_CODE_CACHE=0',G+'/runner',G+'/smoke'],capture_output=True,text=True,timeout=60)
(B/'installed-smoke.log').write_text(r.stdout+'\n'+r.stderr);assert r.returncode==0 and 'AOTOK' in r.stdout,(r.returncode,r.stdout,r.stderr)
h=hashlib.sha256(pathlib.Path('/var/lib/waydroid/rootfs/system/lib64/libberberis_arm64.so').read_bytes()).hexdigest();assert h==json.loads((B/'deployed.json').read_text())['sha256']
(B/'installed-smoke.json').write_text(json.dumps({'runtime_sha256':h,'exit':r.returncode,'stdout':r.stdout,'library_override':False},indent=2));print('Installed runtime ARM64 smoke passed:',r.stdout.strip())
