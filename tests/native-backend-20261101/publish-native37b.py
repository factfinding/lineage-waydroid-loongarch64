from remote import *
import json,base64,hashlib
summary=json.loads((BASE/'evidence/validation-native37b.json').read_text())
assert not summary['deployed'] and not summary['full_new_backend_coverage']
section=f'''## {summary['time']} native37b定点转换、浮点搬运/归约与结构访存通过；整体未完成，禁止切换

用户要求“全部补齐剩余功能，全部实现并验证通过后再切换应用”继续有效。实际安装库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，boot_completed=1；enable_unified_native默认OFF，仅私有测试启用。GPU身份/copy同步补偿/应用数据缓存未改，未安装候选或镜像，未提交推送。

私有native37b库{summary['candidate_sha256']}，IR v20。新增S/D→W/X及SIMD所有合法定点FCVTZS/FCVTZU：整数指数/尾数缩放、截断和饱和，不用宿主FP乘法产生额外异常。纯H/S/D位搬运/全部FP立即数、高D lane读写；四种S四lane min/max树形归约和S/D标量pair。新增LD/ST1..4整体/交错/lane和LD1R..4R复制，支持SP、V31回绕及立即数/寄存器后索引；全部访问成功后才提交目的与base，之前成功存储不回滚，沿用统一IR/分配/恢复，没有调用旧后端假冒新增覆盖。

114专项、4198完整回归通过/12条件跳过。832定点形式5,111,808次QEMU；12归约形式73,728次；总浮点参考矩阵64,822,236次QEMU native执行。另68,308次独立解释器对照含5184搬运、3072立即数、6804结构访存；结构编码GNU/LLVM一致。46代表形式512次真实页故障，脏/溢出向量与已提交存储验证通过。ASan/UBSan20k变异IR+100k原始编码(28249接受)通过。跨exec、>64MiB AOT、新两映射AOT恢复、product14 systemimage/vendorimage通过；26文件补丁回放/源码产品/设备5私有文件摘要一致。完整套件包含旧后端，不能当新后端全覆盖。

失败记录保留：native35误把FNMSUB编码当非法；native36新增高D搬运使旧参考形式计数需改295/297，纯操作测试初始1指令未达到既有4指令候选门槛，添加NOP后保持必须native接受；native37误把byte lane5编码当非法half lane，独立反汇编确认修正。native37b全量通过，未跳过数值用例。37b相对37只有测试和README变化，运行/清理器源码相同。

8合成负载×5交替轮次80记录正确。开启相对关闭中位时间：解析+4.676%、哈希+26.518%、RLE−5.273%、指针−2.396%、向量−0.067%、浮点−0.022%、间接调用+14.779%、原子−0.008%。包含启动/预热/回退，不是动态native覆盖或游戏FPS；性能门槛未通过。

工作清单75实现/5部分/76待做，含重复别名不是ISA百分比。仍需整数SIMD/饱和重排/加密、CRC/其余系统语义、原子独占/内存模型、syscall/helper重入边界、完整guest信号交付/sigreturn/嵌套/多线程/fork、全局分配与跨应用性能及生命周期验收。保持默认OFF，不提前切换。最新报告tests/native-backend-20261101/REPORT.structure-memory.zh-CN.txt，源码/检查点/生成器/所有失败与成功证据、COVERAGE和ACTIVATION_GATES同目录。以下为历史记录。

'''
paths=[]
for p in BASE.iterdir():
 if p.is_file() and (any(x in p.name for x in ['fp35','fp36','memory37','native35','native36','native37','oracles37','oracle35','oracle36']) or p.name in ['files.json','synced.json','manifest.json','implementation.patch','portable_sanitize_fp.cc','REPORT.structure-memory.zh-CN.txt','REPORT.validation.zh-CN.txt','REPORT.validation.zh-CN.native34b.txt','REPORT.zh-CN.txt','REPORT.zh-CN.native34b.txt','STATUS.txt','COVERAGE.json','ACTIVATION_GATES.json']):paths.append(p)
for p in (BASE/'evidence').iterdir():
 if p.is_file() and (any(x in p.name for x in ['native35','native36','native37','oracle35','oracle36','memory37','oracle-tools','product14']) or p.name in ['installed-state.json','validation-summary.json']):paths.append(p)
for n in json.loads((BASE/'files.json').read_text()):
 for folder in ['source','baseline-source','checkpoint-native35','checkpoint-native36','checkpoint-native37','checkpoint-native37b']:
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
print(json.dumps({'saved_files':len(PAYLOAD),'report_sha256':hashlib.sha256((b/'REPORT.structure-memory.zh-CN.txt').read_bytes()).hexdigest(),'maintenance_path':str(b)}))
'''.replace('PAYLOAD',repr(payload)).replace('SECTION',repr(section))
result=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
assert result['report_sha256']==hashlib.sha256((BASE/'REPORT.structure-memory.zh-CN.txt').read_bytes()).hexdigest()
(BASE/'evidence/published-native37b.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
