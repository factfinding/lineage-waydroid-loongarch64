from remote import *
import json,base64,hashlib
section='## 2026-11-01 续作：整数扩展已构建，最终设备回归受SSH中断阻塞，仍禁止部署\n\n用户要求完整后端实现并验证后才切换。没有安装库/镜像；上次设备核验为83d22a0a。当前产品/冻结native9库为8ffff818444b81ba85ca6850f590083e20837e43b3304bc3a7a21373f9e34073，测试364fcc7ce7387c22e661ff89f57458637e243a6779c040913170e88f7e1ef551。不是已验证可部署版本。保持默认false，仅独立进程环境开关测试。\n\n新增统一IR/参考执行/原生发码：非标志移位ADD/SUB、逻辑运算/立即数、变量/立即移位旋转、SBFM/BFM/UBFM/EXTR、W/X MADD/MSUB、索引访存扩展/缩放与符号加载。仍无标志/带进位/完整条件分支/调用、FP/SIMD、原子等全覆盖。COVERAGE.json为156个命名Lite分派入口的工作清单，不是ISA或动态覆盖率；内联和解释器独有行为仍待审计。\n\nRLE旧候选在0x204e58把4条前缀拆走、在CMP前返回，新增区域边界。现在遇未支持尾部拒绝整个候选。7轮100000次RLE中位：native4关878390949ns、开1051479732ns(+19.705%)、仅门槛修正native5开829111279ns(-5.610%)；大幅退化在此对照消失，但不宣称通用提速，最终native9同库开关复测仍待做。\n\nnative5专项20通过；native7 pure/IR专项21通过（含全部位域立即数组合、随机混合/别名、索引加载存储）；本机20000变异+100000原始编码(9744接受) ASan/UBSan通过。native6调用缺失汇编器接口导致编译失败已修复，日志保留。native8修正新故障测试bit11编码，native9再加扩展整数的mapped AOT恢复测试，两者构建通过但尚未执行。product2 systemimage/vendorimage通过未安装；17文件补丁回放和源码/产品身份通过。历史4104完整通过只属于native4，勿算到native9。\n\n当前192.168.5.57 root/noctis SSH均在kex_exchange_identification之前关闭，192.168.5.22开发机正常；已向用户询问是否重启/休眠/改IP。未重启设备或修改SSH。native8传送失败，后续测试未开始。断开前通过/性能结果已观察并存resume-observed-results.json，完整设备日志待下载。恢复后先验安装身份，再传已冻结native9.tar.gz与hash（勿误用后来out），跑foundation/full、special-native9.py、workloads-native9.py，补齐原始证据后继续缺失语义。所有测试仍私有，不部署。\n\n本轮源码/证据/续测步骤位于tests/native-backend-20261101/REPORT.continuation.zh-CN.txt；开发日志logs/native-backend-20261101/。未提交推送，GPU身份/copy补偿、应用数据缓存未改，停止的GPU调查不恢复。以下记录为历史。\n\n'
paths=[p for p in BASE.iterdir() if p.is_file() and p.suffix in ['.py','.json','.txt','.patch','.cc']]
paths += [p for p in (BASE/'evidence').iterdir() if p.is_file()]
for n in json.loads((BASE/'files.json').read_text()):
 paths.append(BASE/'source'/n)
 if (BASE/'baseline-source'/n).exists():paths.append(BASE/'baseline-source'/n)
payload={str(p.relative_to(BASE)):base64.b64encode(p.read_bytes()).decode() for p in paths}
script='''from pathlib import Path
import base64,hashlib,json
root=Path('/home/noctis/aosp-la64/lineage-waydroid-loongarch64')
b=root/'tests/native-backend-20261101';b.mkdir(parents=True,exist_ok=True)
for n,data in PAYLOAD.items():
 p=b/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(base64.b64decode(data))
for p in [Path('/home/noctis/aosp-la64/DEVICE.md'),root/'docs/WORKSPACE_HANDOFF.md',root/'docs/RUNTIME_STATUS.md']:
 s=p.read_text()
 if SECTION.splitlines()[0] not in s:
  title,sep,rest=s.partition('\\n');p.write_text(title+'\\n\\n'+SECTION+rest.lstrip('\\n'))
print(json.dumps({'saved_files':len(PAYLOAD),'report_sha256':hashlib.sha256((b/'REPORT.zh-CN.txt').read_bytes()).hexdigest(),'maintenance_path':str(b)}))
'''.replace('PAYLOAD',repr(payload)).replace('SECTION',repr(section))
result=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
assert result['report_sha256']==hashlib.sha256((BASE/'REPORT.zh-CN.txt').read_bytes()).hexdigest()
(BASE/'evidence/published-continuation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
