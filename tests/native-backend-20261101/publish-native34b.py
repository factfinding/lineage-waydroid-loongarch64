from remote import *
import json,base64,hashlib
summary=json.loads((BASE/'evidence/validation-native34b.json').read_text())
assert not summary['deployed'] and not summary['full_new_backend_coverage']
section=f'''## {summary['time']} native34b精度转换与浮点条件语义通过；整体未完成，保持默认关闭

“先补齐剩余功能，全部实现并验证通过后再切换应用”继续有效。安装库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，boot_completed=1；新后端默认OFF，仅私有测试进程启用。未安装候选/镜像，未改GPU身份/copy同步补偿/应用数据缓存，未提交推送。

私有候选native34b库{summary['candidate_sha256']}，IR v17。新增标量H/S/D两两转换、向量H/S和S/D窄化/扩大及高半形式；D→H直接处理以避免双重舍入，窄化高半保留旧低半。共用PreciseFpLane数学发码，新后端无运行时旧解释器/翻译器调用。新增S/D FCMP/FCMPE/FCCMP/FCCMPE：I64 NZCV与有序FPSR独立结果，条件假时跳过输入分类并保持FPSR。FCSEL为纯位选择。新增精度/条件标志真实页故障恢复及两映射AOT测试。

100专项通过；完整4184通过/12条件跳过，完整套件含旧后端测试，不等于全新后端覆盖。14宽度形式/64控制共344,064次QEMU参考；全65,536个H位模式/64控制/3别名/4扩大形式共50,331,648次；136比较形式351,936次QEMU；另53,248次FCSEL对照独立ARM解释器。含旧用例总计59,612,124次QEMU参考，非物理ARM采样。普通数学参考新增两种半精度窄化，形式数293→295，原失败计数检查已更新并保留失败日志，未删除/跳过数值用例。native33有该唯一计数失败；native34的99专项通过后，native34b增加半精度穷举并完成最终验证。

ASan/UBSan 20,000变异IR和100,000原始ARM编码通过（其中27,830个编码被解码器接受）；跨exec缓存、>64MiB AOT、product13构建通过。23文件补丁回放及源码/产品/私有5产物摘要吻合。8合成负载5轮共80记录正确；耗时退化保留，未测动态覆盖/PMU/真实应用FPS，性能门槛未通过。

156旧入口清单55已实现/6部分/95待完成，含重叠别名，不是ISA百分比。下一步仍需FP→整数定点、剩余浮点归约/别名、整数SIMD/重排/结构-lane访存/加密、原子独占和内存模型、系统/helper边界；完整guest信号交付/sigreturn/嵌套重入、多线程/fork、全缓存生命周期、全局分配及跨应用性能。不得提前切换。

维护仓库最新报告：tests/native-backend-20261101/REPORT.floating-point.zh-CN.txt；证据、生成器、检查点、覆盖清单同目录。以下为历史记录。

'''
paths=[]
for p in BASE.iterdir():
 if p.is_file() and (any(x in p.name for x in ['fp33','fp34','half34','native34','oracles34']) or p.name in ['files.json','synced.json','manifest.json','implementation.patch','portable_sanitize_fp.cc','REPORT.floating-point.zh-CN.txt','REPORT.floating-point.zh-CN.native32.txt','REPORT.validation.zh-CN.txt','REPORT.validation.zh-CN.native32.txt','REPORT.zh-CN.txt','STATUS.txt','COVERAGE.json','ACTIVATION_GATES.json']):paths.append(p)
for p in (BASE/'evidence').iterdir():
 if p.is_file() and (any(x in p.name for x in ['native33','native34','oracle33','half34','oracle-tools','product13']) or p.name in ['installed-state.json','validation-summary.json']):paths.append(p)
for n in json.loads((BASE/'files.json').read_text()):
 for folder in ['source','baseline-source','checkpoint-native33','checkpoint-native34','checkpoint-native34b']:
  p=BASE/folder/n
  if p.exists():paths.append(p)
payload={str(p.relative_to(BASE)):base64.b64encode(p.read_bytes()).decode() for p in paths}
script='''from pathlib import Path
import json,hashlib,base64
root=Path('/home/noctis/aosp-la64/lineage-waydroid-loongarch64');b=root/'tests/native-backend-20261101'
for n,data in PAYLOAD.items():
 p=b/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(base64.b64decode(data))
for p in [Path('/home/noctis/aosp-la64/DEVICE.md'),root/'docs/WORKSPACE_HANDOFF.md',root/'docs/RUNTIME_STATUS.md']:
 s=p.read_text()
 if SECTION.splitlines()[0] not in s:
  title,sep,rest=s.partition('\\n');p.write_text(title+'\\n\\n'+SECTION+rest.lstrip('\\n'))
assert all((b/n).read_bytes()==base64.b64decode(data) for n,data in PAYLOAD.items())
print(json.dumps({'saved_files':len(PAYLOAD),'report_sha256':hashlib.sha256((b/'REPORT.floating-point.zh-CN.txt').read_bytes()).hexdigest(),'maintenance_path':str(b)}))
'''.replace('PAYLOAD',repr(payload)).replace('SECTION',repr(section))
result=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
assert result['report_sha256']==hashlib.sha256((BASE/'REPORT.floating-point.zh-CN.txt').read_bytes()).hexdigest()
(BASE/'evidence/published-native34b.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
