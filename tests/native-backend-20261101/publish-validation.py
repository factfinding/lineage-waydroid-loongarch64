from remote import *
import json,base64,hashlib
section='## 2026-11-01T14:41:29+08:00 native9续测完成，连接阻塞解除；整体新后端仍未完成、禁止部署子集\n\n验证机恢复，首次uptime约1分钟（非助手重启）。Android原本STOPPED，正常启动noctis原运行库会话；最终boot=1、实际库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098。候选native9仍只在私有目录，SHA8ffff818444b81ba85ca6850f590083e20837e43b3304bc3a7a21373f9e34073；未换库/镜像，用户要求完整实现后再切换继续有效。\n\n冻结归档逐文件验hash后，专项29/29通过，包含新索引符号加载故障恢复和扩展整数mapped-AOT恢复；完整4113通过/12条件跳过，独立跨exec和>64MiB AOT通过。完整回归曾停于LsxNormalFpOracleTest/296，确认整个LXC FROZEN/cgroup frozen=1，解除冻结后同一进程继续通过；没有修改休眠配置，回归总时长包含暂停，不能用于性能。上轮缺失原始日志已补下载。之前product2镜像构建/源码哈希/补丁回放仍有效；本轮未改可执行源码。\n\n8个ARM合成负载5轮开关交替全部校验正确。首轮elapsed中位解析+28.7%、哈希+12.9%、间接调用+23.4%，同时各轮波动很大、后台应用忙，不能直接归因新后端。增加5负载×3轮×100000次PMU：解析/哈希/间接调用/指针追逐退休指令差均<0.001%，RLE+0.0203%，没有相称指令膨胀。解析再7轮×500000次：指令+0.000046%、task-clock -0.214%、elapsed -0.156%，大幅退化未重现。计数包含启动/预热/包装，不是纯热函数或每帧开销；PMU均100%运行。原始首轮和复测均保留。没有停止用户后台应用或改全局调度/频率。不能承诺应用提速，也未统计动态新后端覆盖。\n\ntests/native-backend-20261101/REPORT.validation.zh-CN.txt、ACTIVATION_GATES.json和evidence/validation-summary.json为最新结果。COVERAGE仍有大量未完成语义；全套回归多数仍测默认旧后端，不能作为全覆盖证明。继续补齐标志/进位/条件及间接控制流、剩余整数/内存、跨块分配、FP/SIMD/原子，以及完整guest信号/生命周期和真实多应用验证；全部完成前保持默认关闭。不要继续把SSH称为当前阻塞。\n\n保留GPU伪装/copy同步补偿、应用数据缓存，未恢复已停止的GPU调查，未提交推送。以下为历史记录。\n\n'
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
(BASE/'evidence/published-validation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
