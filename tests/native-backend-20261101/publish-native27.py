from remote import *
import json,base64,hashlib
summary=json.loads((BASE/'evidence/validation-native27.json').read_text())
assert not summary['deployed'] and not summary['full_new_backend_coverage']
section=f'''## {summary['time']} native27整数/向量基础功能阶段通过验证；整体未完成，禁止切换应用

用户最新要求是先补齐新后端全部剩余功能，全部实现并验证后再切换任何应用。enable_unified_native继续默认OFF，仅私有测试进程通过BERBERIS_UNIFIED_NATIVE=1启用；实际应用运行库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098。GPU身份/copy同步补偿、应用数据缓存未修改，未提交/推送。不能把legacy fallback计入新后端覆盖。

native24已补整数除法/长高乘/位操作/PC地址、标量回写/pair/literal、直接间接调用返回、屏障与NZCV。59专项、4143完整回归通过；开发机自动更新重启中断的构建已重新完成，日志保留。native23缓存失效测试SIGILL定位为依赖旧解释器全局模式并越过fixture，native24改用正常stop入口验证实时槽，完整套件已通过；没有删掉或跳过测试。

最终私有native27库{summary['candidate_sha256']}，IR v10。真正V128结果进入vr9..vr23及16字节对齐的独立spill区域；标量/vector spill跨区域隔离。跨块/循环/退出/故障/待处理信号复制完整向量。SIMD B/H/S/D/Q普通偏移/索引/回写、S/D/Q pair/literal；标量/vector DUP、INS、UMOV、SMOV和局部写入/高位清零已接入。Q仍用两次有序64位访问，每次可恢复；第二次失败不发布目的/base，不撤销早先存储。目标LSX能力不足时先拒绝，未调用旧解释器代替这些新增发码。native27还拒绝DUP general保留索引编码。不是完整浮点算术实现，也尚未把Q合并为单条LSX访存。

专项{summary['focused']}通过；完整{summary['full']['passed']}通过/{summary['full']['skipped']}条件跳过。独立解释器/IR/native三方对照、逐半访存页故障、dirty/spilled vector恢复、pending loop、AOT向量字面量/局部写入重定位和第二半故障均通过。{summary['sanitizer']}。独立跨exec缓存及>64MiB AOT压力通过；product9 systemimage/vendorimage通过，18文件补丁回放/源码产品/设备私有文件摘要验证通过，未安装。8类ARM负载5轮开关全部校验正确，原始时间含退化记录在报告；没有本轮PMU、真实app/FPS或动态native覆盖率，性能门槛未通过。

156个旧方法清单为{summary['coverage_inventory']}，包含重叠别名，不是ISA或动态覆盖率。下一阶段：FP/向量算术、精确FPCR/FPSR/NaN/舍入/非规格化数、明确helper clobber与恢复；其余SIMD/结构和lane访存/重排/加密；原子/独占预约/内存模型；syscall/缓存维护；guest信号交付/sigreturn/嵌套/重入、多线程/fork及多应用生命周期和性能。完整全局分配/合并也仍待做。禁止子集部署。

最新报告tests/native-backend-20261101/REPORT.vector-memory.zh-CN.txt，上一阶段REPORT.integer-memory.zh-CN.txt；COVERAGE.json和ACTIVATION_GATES.json明确未完成项。源码、checkpoint-native24/25/26/27和所有历史失败/验证证据保留。以下为历史记录。

'''
paths=[p for p in BASE.iterdir() if p.is_file() and p.suffix in ['.py','.json','.txt','.patch','.cc']]
paths += [p for p in (BASE/'evidence').iterdir() if p.is_file()]
for n in json.loads((BASE/'files.json').read_text()):
 for folder in ['source','baseline-source','checkpoint-native17','checkpoint-native18','checkpoint-native19','checkpoint-native22','checkpoint-native24','checkpoint-native25','checkpoint-native26','checkpoint-native27']:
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
print(json.dumps({'saved_files':len(PAYLOAD),'report_sha256':hashlib.sha256((b/'REPORT.vector-memory.zh-CN.txt').read_bytes()).hexdigest(),'maintenance_path':str(b)}))
'''.replace('PAYLOAD',repr(payload)).replace('SECTION',repr(section))
result=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
assert result['report_sha256']==hashlib.sha256((BASE/'REPORT.vector-memory.zh-CN.txt').read_bytes()).hexdigest()
(BASE/'evidence/published-native27.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
