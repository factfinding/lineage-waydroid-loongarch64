from remote import *
import tarfile,json,hashlib,re
assert (BASE/'STATUS.txt').read_text().startswith('PAUSED AT USER REQUEST')
archive=BASE/'integer-checkpoints49-54c.tar.gz'
with tarfile.open(archive,'w:gz',compresslevel=6) as t:
 for p in sorted(BASE.glob('checkpoint-native*')):
  if p.is_dir() and re.fullmatch(r'checkpoint-native(?:49|5[0-4])[bc]?',p.name):t.add(p,arcname=p.name)
paths=[archive]
paths += [p for p in BASE.iterdir() if p.is_file() and p.suffix in ['.py','.txt','.json','.patch','.cc']]
paths += [p for p in (BASE/'evidence').iterdir() if p.is_file()]
for n in json.loads((BASE/'files.json').read_text()):
 paths.append(BASE/'source'/n)
 p=BASE/'baseline-source'/n
 if p.is_file():paths.append(p)
paths=sorted(set(paths))
expected={str(p.relative_to(BASE)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
package=BASE/'pause54c-handoff.tar.gz'
with tarfile.open(package,'w:gz',compresslevel=6) as t:
 for p in paths:t.add(p,arcname=str(p.relative_to(BASE)),recursive=False)
print('Prepared',len(paths),'files,',package.stat().st_size,'bytes',flush=True)
destination=LOG+'/pause54c-handoff.tar.gz'
subprocess.run(['scp','-q','-o','ControlPath=/tmp/codex-astc-check.sock',str(package),'noctis@192.168.5.22:'+destination],check=True)
section='''## 2026-11-01 native54c：AES/SHA 组完成，按用户要求暂停；整体未完成、禁止切换

最新用户要求“完成这一组后先暂停”。已完成当前 AES/SHA 实现和最终验证，停在 native54c / IR v37，67 个范围内源码文件；下一组未启动。恢复工作必须等待用户要求。不能将下面较早“继续实现”的记录视为最新指令。

最终完整回归 4,274 通过、12 条件跳过，其中统一 IR/原生/恢复/AOT 基础190项通过；AES 32,768、SHA 81,920次独立ARM/QEMU参考对照，循环、spill、真实页故障和AOT通过。AES表符号跨新进程重定位、独立跨exec持久缓存与>64MiB AOT通过；ASan/UBSan 20,000变异IR+100,000原始编码通过。product15 systemimage/vendorimage构建成功，未安装。

38–54已补大部分整数SIMD、饱和/移位/排列/扩宽窄化、立即数/索引乘法、table/dot/polynomial/AES/SHA。修复spill槽位不复用导致栈帧超限：同一143溢出值案例2288→224字节，原先两项table压力故障测试通过。失败构建和测试证据保留。

156个重叠旧入口清单144 implemented/7 pending/5 partial，不是ISA覆盖率。CRC、固定宽度SHLL/SHLL2别名、其余系统/访存、原子独占及内存模型、helper/syscall重入、完整guest信号/sigreturn/嵌套/多线程/fork、全局分配和跨应用生命周期/性能仍未完成。此前native37b性能退化门槛未解除；当前没有新的真实app FPS/PMU/动态覆盖率结论。

enable_unified_native默认false。安装库仍为83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098；私有库f8fe4d58e32bb9e1f9b8da424a7d10a3f5af3b39053d694b010856d8a51d7ff3。未切换应用/安装镜像、未改GPU身份和copy同步补偿、未清应用数据缓存、未提交推送。

当前源码/基线/补丁/manifest、各批checkpoint及完整原始日志位于tests/native-backend-20261101；阅读STATUS.txt、REPORT.integer-crypto.zh-CN.txt、COVERAGE.json和ACTIVATION_GATES.json。实现/生成脚本多为一次性，勿盲目重跑。以下记录为历史。

'''
script=r'''from pathlib import Path
import json,hashlib,tarfile
root=Path('/home/noctis/aosp-la64/lineage-waydroid-loongarch64');b=root/'tests/native-backend-20261101'
package=Path(DESTINATION)
assert hashlib.sha256(package.read_bytes()).hexdigest()==PACKAGE_HASH
with tarfile.open(package,'r:gz') as t:
 assert all(m.isfile() and m.name in EXPECTED for m in t.getmembers())
 t.extractall(b,filter='data')
for n,h in EXPECTED.items():assert hashlib.sha256((b/n).read_bytes()).hexdigest()==h,n
for p in [Path('/home/noctis/aosp-la64/DEVICE.md'),root/'docs/WORKSPACE_HANDOFF.md',root/'docs/RUNTIME_STATUS.md']:
 s=p.read_text()
 if SECTION.splitlines()[0] not in s:
  title,sep,rest=s.partition('\n');p.write_text(title+'\n\n'+SECTION+rest.lstrip('\n'))
print(json.dumps({'saved_files':len(EXPECTED),'checkpoint':'native54c','status':'paused_by_user','maintenance_path':str(b),'archive_sha256':hashlib.sha256((b/'integer-checkpoints49-54c.tar.gz').read_bytes()).hexdigest(),'package_sha256':PACKAGE_HASH}))
'''.replace('DESTINATION',repr(destination)).replace('PACKAGE_HASH',repr(hashlib.sha256(package.read_bytes()).hexdigest())).replace('EXPECTED',repr(expected)).replace('SECTION',repr(section))
result=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
(BASE/'evidence/persisted-native54c.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result),flush=True)
