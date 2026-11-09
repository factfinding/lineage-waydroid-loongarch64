from remote import *
import json,base64,hashlib
summary=json.loads((BASE/'evidence/validation-native14.json').read_text());perf=summary['perf']
section=f'''## {summary['time']} native14标志/条件与内部边传值完成本阶段验证；整体未完成，禁止子集部署

用户要求完整实现、验证后才切换任何应用继续有效。新后端默认OFF；现有运行库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，GPU身份/copy同步补偿、应用数据缓存不变，未提交/推送。连接正常，本轮没有SSH阻塞或容器冻结。

私有native14库{summary['candidate_sha256']}。新增NZCV、带进位/扩展算术、条件选择/比较/分支、纯计算消除；算术标志保留语义到目标降级（IR v4，HWCAP控制LBT，软件路径独立验证）。内部边直接并行传值，区域内选最多半数可分配寄存器保留参数，穿过转传块；外部入口导入homes，外部出口/故障/待处理信号发布。未改写的脏块参数也参与恢复活跃期，不能读旧home。仍不是完整全局分配/合并。

专项{summary['focused']}/{summary['focused']}、完整{summary['full']['passed']}通过/{summary['full']['skipped']}条件跳过，独立跨exec/>64MiB AOT通过，product5镜像构建通过但未装。8个ARM合成负载5轮全部正确；ASan/UBSan2万变异IR+10万原始编码通过；18文件补丁回放和源码/产品/设备五个私有文件hash核对一致。全套多数是旧后端测试，不能宣称新后端全覆盖。

性能必须保留完整过程：native11过早展开标志位导致解析指令+99.225%、RLE+62.655%；native12恢复硬件短序列后仍+38.000%/+26.245%。native14改内部边与参数保留后，解析指令{perf['decimal_parse']['instructions_percent']:+.4f}%、elapsed{perf['decimal_parse']['elapsed_percent']:+.3f}%；RLE指令{perf['rle_expand']['instructions_percent']:+.4f}%、elapsed{perf['rle_expand']['elapsed_percent']:+.3f}%。PMU为5负载×3轮×100000次，固定CPU2、相邻开关交替；包含启动/预热/包装，不是纯热点或每帧数据，也没有动态新后端覆盖率。性能门槛仍未通过（解析约慢35%、RLE约慢8%），应继续分解条件融合/区域边界/内部轮询/参数转移成本；不要把正确性通过误写成性能回归已修复。原始数据在evidence/perf-native11/12/14.json，不能把首个退化数据覆盖掉。

最新报告tests/native-backend-20261101/REPORT.flags.zh-CN.txt，COVERAGE与ACTIVATION_GATES保留所有未完成门槛。剩余间接调用/返回、辅助函数边界、其余整数/访存、FP/SIMD/原子、完整guest信号/sigreturn/重入、生命周期/真实多应用性能；继续优化条件融合、区域形状、压力驱动分配。COVERAGE的156个分派方法中15已实现、2部分、139待做，仅工作清单不是ISA比例。不得以回退旧后端来冒充新后端覆盖。以下为历史记录。

'''
paths=[p for p in BASE.iterdir() if p.is_file() and p.suffix in ['.py','.json','.txt','.patch','.cc']]
paths += [p for p in (BASE/'evidence').iterdir() if p.is_file()]
for n in json.loads((BASE/'files.json').read_text()):
 paths.append(BASE/'source'/n)
 if (BASE/'baseline-source'/n).exists(): paths.append(BASE/'baseline-source'/n)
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
print(json.dumps({'saved_files':len(PAYLOAD),'report_sha256':hashlib.sha256((b/'REPORT.flags.zh-CN.txt').read_bytes()).hexdigest(),'maintenance_path':str(b)}))
'''.replace('PAYLOAD',repr(payload)).replace('SECTION',repr(section))
result=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
assert result['report_sha256']==hashlib.sha256((BASE/'REPORT.flags.zh-CN.txt').read_bytes()).hexdigest()
(BASE/'evidence/published-native14.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
