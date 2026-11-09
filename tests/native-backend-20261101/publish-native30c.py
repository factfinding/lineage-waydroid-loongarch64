from remote import *
import json,base64,hashlib
summary=json.loads((BASE/'evidence/validation-native30c.json').read_text())
assert not summary['deployed'] and not summary['full_new_backend_coverage']
section=f'''## {summary['time']} native30c浮点与显式FP状态阶段通过验证；全功能仍未完成，禁止切换应用

用户要求先补齐新后端全部功能，实现并验证通过后再切换，继续有效。enable_unified_native默认OFF，只允许私有测试进程BERBERIS_UNIFIED_NATIVE=1；实际应用运行库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，boot_completed=1。未改GPU身份/copy同步补偿或应用数据缓存，未提交/推送。不能把旧后端回退算作新后端覆盖。

最终私有候选native30c库{summary['candidate_sha256']}，IR v13。浮点节点有独立数值与FPSR输出，并显式消费FPCR/前一FPSR；数值死而异常标志存活时保留运算。MRS/MSR FPCR/FPSR、32位截断、跨块传递和精确内存快照已接入；验证器拒绝旧FP状态。数学发码抽为PreciseFpLane，旧/新后端共享精确数学语义，新后端自行使用统一IR、分配与恢复发码，不在运行时调用旧解释器/旧翻译器。S/D符号、比较、加减乘、SIMD FMA/FMS/索引、min/max/number/pair、sqrt、倒数/平方根估算和步进、FRINT、FCVT-to-integer及SIMD整数转FP/固定缩放接入。共有293种数学形式通过两组ARM/QEMU参考数据、3别名/16控制/128输入，共3,600,384次原生执行；不是本轮物理ARM设备采样。

原生局部数学子程序按运算形状去重，保守保存t2..t8/vr9..vr16；宿主FCSR保存在激活私有栈帧，并在后续guest访存/退出前恢复。估算表地址参与AOT符号重定位，两次映射与新进程exec实际查表均验证通过。当前优先功能，不宣称此保守保存路径已有性能优势。便携Execute对浮点算术区域在任何副作用前明确返回UnsupportedFloatingPoint，不能把宿主C++浮点当精确参考。

81专项通过；完整4165通过/12条件跳过。新增真实页故障恢复、FPCR/FPSR跨分支写入/清除/截断、死数值保留异常、共享调用保存活跃值、溢出FP状态以及AOT/fresh-exec验证。{summary['sanitizer']}。跨exec持久缓存与>64MiB AOT独立压力通过；8类ARM负载5轮交替开关80条记录全部校验正确；计时含退化完整保存，不能当作真实应用FPS或动态新后端覆盖。product10 systemimage/vendorimage通过，19文件补丁回放、源码/产品及5个目标私有产物摘要相符，未安装。

156旧方法清单为{summary['coverage_inventory']}，含重叠别名，不是ISA完成百分比。仍需补标量融合家族、除法、S/D/FP16宽度转换、通用整数转FP/剩余固定点、NZCV浮点比较/条件FP；其余整数SIMD/重排/结构lane访存/加密，原子/独占/内存模型，syscall/helper/缓存维护；完整guest信号交付/sigreturn/嵌套/重入、FP异步/多线程/fork矩阵、全局分配与跨应用性能等。总体仍远未全功能完成；继续补齐后才能切换。

本阶段过程已保留：native28测试头文件缺失的构建失败、native28b三个旧拒绝用例仍使用已支持FMA的失败（改用真正不支持的SVC/无效编码保留检查）、native28c/29b/30/30c验证快照。最新报告tests/native-backend-20261101/REPORT.floating-point.zh-CN.txt，状态与覆盖见STATUS.txt、COVERAGE.json、ACTIVATION_GATES.json。以下为历史记录。

'''
paths=[p for p in BASE.iterdir() if p.is_file() and p.suffix in ['.py','.json','.txt','.patch','.cc'] and p.name!='session-guidance.txt']
paths += [p for p in (BASE/'evidence').iterdir() if p.is_file()]
for n in json.loads((BASE/'files.json').read_text()):
 for folder in ['source','baseline-source','checkpoint-native17','checkpoint-native18','checkpoint-native19','checkpoint-native22','checkpoint-native24','checkpoint-native25','checkpoint-native26','checkpoint-native27','checkpoint-native28c','checkpoint-native29b','checkpoint-native30','checkpoint-native30c']:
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
print(json.dumps({'saved_files':len(PAYLOAD),'report_sha256':hashlib.sha256((b/'REPORT.floating-point.zh-CN.txt').read_bytes()).hexdigest(),'maintenance_path':str(b)}))
'''.replace('PAYLOAD',repr(payload)).replace('SECTION',repr(section))
result=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
assert result['report_sha256']==hashlib.sha256((BASE/'REPORT.floating-point.zh-CN.txt').read_bytes()).hexdigest()
(BASE/'evidence/published-native30c.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
