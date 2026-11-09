from remote import *
import json,base64,hashlib
section='''## 2026-11-01 原生整数发码/恢复已私有验证，用户要求完整后端完成后才切换

未部署。设备实际运行库仍为 83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，最终 boot=1；私有 native4 候选与当前产品输出为 8a64c9e54501ae5968206b2b125062add872ecd0898dcc9cafaff34858b5870d。不要安装当前产品库/镜像：用户明确要求先达到现有后端全部支持范围，再让应用切换，不能先部署整数子集。保持默认 false，仅私有进程 BERBERIS_UNIFIED_NATIVE=1 测试。

已接块内分配/activation spill、初始整数原生发码、状态并行复制、循环 pending signal、从 IR 快照生成恢复 stub，经既有 MachineCode/FindRecoveryCode 接入 JIT 与 mapped AOT。仅支持初始 MOV/非标志 ADD-SUB/普通整数访存/B-CBZ-CBNZ，块间仍发布状态，不支持操作仍回退旧实现。未完成全整数/标志、FP/SIMD、原子/exclusive/屏障、helper/syscall/间接调用边界、完整 guest signal/sigreturn/嵌套/重入、多线程/fork及全量缓存失效验证；不能把回退当覆盖。

最终完整套件4104通过/12条件跳过，统一基础与原生专项20通过（新增8项原生/AOT）；真实PROT_NONE故障、生产恢复查询、溢出、已提交存储/失败加载、异步pending退出和mapped AOT重定位已测，但专用信号处理器不等于完整guest信号链路。跨exec、>64MiB AOT、20,000组ASan/UBSan、systemimage/vendorimage构建通过，镜像未安装。8个ARM合成负载开关交替三轮结果正确，但RLE中位耗时+22.66%，根因待定位；其他变化-1.05%至+0.25%，无帧率/全应用收益结论，也未统计逐负载新后端动态覆盖率。

初始静态依赖链接/测试命名错误已修复；native3前向分支截断失败已修复，native4通过，失败日志保留。测试开始时LXC原本停止，用原运行库正常启动了noctis会话；未替换库/镜像、未改GPU身份/copy同步补偿、数据或缓存。用户停止的GPU错误调查不恢复。源码叠加于脏树，未提交推送；17文件增量补丁回放和源码/产品哈希核验通过。

续作资料 tests/native-backend-20261101/：REPORT.zh-CN.txt、ACTIVATION_GATES.json、实现/起点、增量补丁和evidence。后续先做全指令/行为覆盖矩阵、补齐新后端语义与恢复、消除性能问题，完成真实多应用验证后才允许全局切换。开发日志 logs/native-backend-20261101/，设备私有测试目录同名。以下历史部署记录仍有效。

'''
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
(BASE/'evidence/published.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
