from remote import *
import json,base64,hashlib
summary=json.loads((BASE/'evidence/validation-native17.json').read_text())
section=f'''## {summary['time']} native17条件/轮询/布局阶段通过验证；性能与全覆盖门槛仍未通过，未部署

用户要求完整实现、验证后才切换任何应用继续有效。enable_unified_native默认OFF，仅私有测试进程启用；实际运行库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098。GPU身份/copy同步补偿、应用数据缓存未改，未提交/推送。

私有native17库{summary['candidate_sha256']}。native15将内部信号轮询限于非前向边，64条guest指令上限使异步延迟有界；同步故障快照不变。native16将条件保留为kCondition语义节点（IR v5），精确SSA所有者/加减进位约定匹配才复用LBT；块入口重置，其他情况从canonical NZCV计算，直接使用已分配输入。native17安排相邻后继顺序执行，其他边复制和待处理信号状态发布移到外部控制代码；复制前捕获恢复源，遵守现有条件/跨度复用开关。

专项{summary['focused']}通过，完整{summary['full']['passed']}通过/{summary['full']['skipped']}条件跳过；独立跨exec和>64MiB AOT通过；product6 systemimage/vendorimage构建通过但未安装。8类ARM负载5轮全部正确。native16的IR/分配ASan+UBSan 2万变异+10万编码（14030接受）通过，最终对应文件相同；native17发码由目标机测试验证。18文件补丁回放、源码/产品和设备5个私有文件摘要一致，boot=1。

成本拆解保留失败结果：同批阶段对照中，native14解析指令+15.859%、耗时+33.140%；只减少轮询的native15指令+1.487%而耗时+35.593%，没有提速；native16语义条件/直接输入后指令-8.628%、耗时+5.639%。最终native17独立五负载PMU对照：解析指令-8.747%、耗时+5.840%；RLE指令+14.165%、耗时+2.025%。第二批8负载时间分别+5.605%/+1.654%。布局降低branches事件，但剩余耗时不能仅用分支预测失败解释；流水线依赖仍待对应生成代码核实。未测游戏FPS、每帧指令成本或动态新后端覆盖率，不能把回退旧后端的稳定结果当成新后端覆盖。

性能门槛仍NOT PASSED。最新报告tests/native-backend-20261101/REPORT.control.zh-CN.txt，所有原始perf、branch、correctness日志和阶段源码快照保留。本轮没有增加guest指令类别，COVERAGE仍15实现/2部分/139待做，只是156个分派方法工作清单。下一阶段继续量化NZCV物化/条件消费依赖、寄存器/地址复制和区域出口成本，补齐整数/访存/调用边界，再FP/SIMD/原子、完整guest信号及JIT/AOT生命周期、多应用验收；全局分配/合并仍未实现。禁止子集部署或以legacy fallback冒充实现。以下为历史记录。

'''
paths=[p for p in BASE.iterdir() if p.is_file() and p.suffix in ['.py','.json','.txt','.patch','.cc']]
paths += [p for p in (BASE/'evidence').iterdir() if p.is_file()]
for n in json.loads((BASE/'files.json').read_text()):
 for folder in ['source','baseline-source','checkpoint-native14','checkpoint-native15','checkpoint-native16']:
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
print(json.dumps({'saved_files':len(PAYLOAD),'report_sha256':hashlib.sha256((b/'REPORT.control.zh-CN.txt').read_bytes()).hexdigest(),'maintenance_path':str(b)}))
'''.replace('PAYLOAD',repr(payload)).replace('SECTION',repr(section))
result=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
assert result['report_sha256']==hashlib.sha256((BASE/'REPORT.control.zh-CN.txt').read_bytes()).hexdigest()
(BASE/'evidence/published-native17.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
