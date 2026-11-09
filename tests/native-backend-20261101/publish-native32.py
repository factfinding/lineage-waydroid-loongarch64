from remote import *
import json,base64,hashlib
summary=json.loads((BASE/'evidence/validation-native32.json').read_text())
assert not summary['deployed'] and not summary['full_new_backend_coverage']
section=f'''## {summary['time']} native32浮点补齐阶段通过；整体功能与性能门槛未完成，仍禁止切换应用

用户要求“先补齐全部功能，实现并验证通过后再切换”继续有效。新后端默认OFF，仅私有测试进程启用。实际安装运行库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，boot_completed=1；未改GPU身份/copy同步补偿、应用数据缓存，未提交/推送或部署。

当前私有候选native32库{summary['candidate_sha256']}，IR v15。新增标量S/D四种融合乘加（独立Ra、运算前符号处理）、标量/向量FDIV，以及所有W/X→S/D有符号/无符号整数转换和合法定点缩放。整数源显式转为V128位值，整数宽度与FP精度独立，XZR不等于SP/V31。继续使用新IR/分配/恢复原生发码，未把旧后端回退算作覆盖。

90专项通过；完整4174通过/12条件跳过。独立GNU/LLVM汇编一致后由QEMU生成参考：13种融合/除法形式特殊值立方体2,555,904次，392种整数转换形式2,408,448次；另1,863个融合编码各4输入。加上原有两组293数学形式，本版共8,572,188次参考执行核对，非物理ARM采样。新增真实页故障结果/状态恢复及AOT两次映射检查；ASan/UBSan 20,000变异IR与100,000原始ARM编码通过。跨exec缓存、>64MiB AOT、product12镜像构建通过；21文件补丁回放、源码/产品/设备私有5产物摘要匹配。README仅在构建后更新范围说明，不影响产物。镜像与候选均未安装。

8类ARM合成负载5轮交替开关80条记录正确；耗时退化保留，不代表应用帧率或动态新后端覆盖，性能门槛未通过。156旧入口清单50已实现/7部分/99待完成，含重叠别名，不是ISA百分比。后续仍需FP宽度/FP16转换、FP到整数定点、NZCV比较/条件FP、剩余SIMD/访存/加密、原子独占及内存模型、系统/helper；完整信号交付/sigreturn/嵌套重入、多线程/fork、生命周期、全局分配和跨应用性能验证。

过程：native31缺少尚未生成的oracle include导致一次构建失败，补齐私有工具后native31b完成86专项/4170全量及product11；随后native32完成上述结果。保留失败日志与两版检查点。最新报告为维护仓库内tests/native-backend-20261101/REPORT.floating-point.zh-CN.txt；证据与清单位于同一目录。以下为历史记录。

'''
paths=[]
for p in BASE.iterdir():
 if p.is_file() and (any(x in p.name for x in ['fp31','fp32','native31','native32','oracles32']) or p.name in ['files.json','synced.json','manifest.json','implementation.patch','portable_sanitize_fp.cc','REPORT.floating-point.zh-CN.txt','REPORT.floating-point.zh-CN.native30c.txt','REPORT.validation.zh-CN.txt','REPORT.validation.zh-CN.native30c.txt','REPORT.zh-CN.txt','STATUS.txt','COVERAGE.json','ACTIVATION_GATES.json']): paths.append(p)
for p in (BASE/'evidence').iterdir():
 if p.is_file() and (any(x in p.name for x in ['native31','native32','oracle31','oracle32','oracle-tools','product11','product12']) or p.name in ['installed-state.json','validation-summary.json']):paths.append(p)
for n in json.loads((BASE/'files.json').read_text()):
 for folder in ['source','baseline-source','checkpoint-native31b','checkpoint-native32']:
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
(BASE/'evidence/published-native32.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
