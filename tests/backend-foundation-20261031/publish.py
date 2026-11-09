from remote import *
import json,base64,hashlib
summary=json.loads((BASE/'evidence/summary.json').read_text())
section=f'''## {summary['time']} 后端成本诊断与统一 IR/恢复基础已验证，未部署

当前设备仍安装 83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098；本轮没有替换库或重启 Waydroid/游戏，Mali-G710 与 copy_sync 保留。不要把开发输出目录的 cdcd56a9 诊断候选当成已部署库。

38 个 2026-10-30 历史热点源字节重新编译：1023 ARM、100976 bytes，未加权静态膨胀24.6764倍；FP冷尾部38.90%、恢复8.09%，不是CPU时间占比。统计开关逐块机器码完全相同。Value/ExtendedValue共371次尝试含重试：短窗口308（其中空44）、收益拒绝32、控制形状14、外部入口9、寄存器压力1、接受7。压力实例11条截成5+6成功；不要把次数当运行失败率。最终固定CPU2退休指令微基准 e8ecc 19 ARM仍361.00655 host/call，与部署版一致，含调用壳，不是全游戏每帧/FPS。

新增 optimizing_translator 测试专用静态模块：有类型块参数SSA、入口/回边/合流、访存效果token、执行前快照、Verify与参考Execute；初始只支持MOVN/Z/K、非标志ADD/SUB、普通标量load/store和B/CBZ/CBNZ。不支持指令整区拒绝。恢复映射有home/GPR/vector/activation spill/constant、代码版本/host范围/guest PC，先收集再提交、错误映射不部分恢复。尚无spill分配器、原生发码、ucontext/信号接线或代码寿命协议，未进入游戏调度/JIT/AOT。模块README详细限定边界，勿直接启用生产。

最终完整回归4096通过/12条件跳过；跨exec缓存、>64MiB AOT单独通过；20,000组变异输入ASan+UBSan通过；systemimage/vendorimage构建通过但未安装。新增16测试已由现有TEST_MAPPING整体覆盖。增量补丁回放15文件hash一致。首次诊断编译的局部变量作用域错误已修复；本机sanitizer首次SDK链接不配已用命令级配套SDK解决，保留记录。

源码叠加于已有脏工作树，未提交或推送。报告、增量补丁、manifest、源/起点的所改文件和证据保存在 tests/backend-foundation-20261031/；构建logs/backend-foundation-20261031/，设备私有测试目录同名。下一步是活跃性/参数裁剪、显式寄存器约束和spill分配器，再接原生恢复、最后扩展混合FP/SIMD与统一JIT/AOT。用户已停止GPU错误调查，勿恢复该工作。以下部署记录仍有效。

'''
names=['REPORT.zh-CN.txt','STATUS.txt','implementation.patch','manifest.json','files.json','synced.json','corpus.json','control.py','remote.py','collect-costs.py','collect-results.py','fetch-final.py','format-current.py','package-changes.py','write-report.py','special.py','portable_sanitize.cc','publish.py']
paths=[BASE/n for n in names]+[p for p in (BASE/'evidence').iterdir() if p.is_file()]
for n in json.loads((BASE/'files.json').read_text()):
 paths.append(BASE/'source'/n)
 if (BASE/'baseline-source'/n).exists():paths.append(BASE/'baseline-source'/n)
payload={str(p.relative_to(BASE)):base64.b64encode(p.read_bytes()).decode() for p in paths}
script='''from pathlib import Path
import base64,hashlib,json
root=Path('/home/noctis/aosp-la64/lineage-waydroid-loongarch64')
b=root/'tests/backend-foundation-20261031';b.mkdir(parents=True,exist_ok=True)
for n,data in PAYLOAD.items():
 p=b/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(base64.b64decode(data))
for p in [Path('/home/noctis/aosp-la64/DEVICE.md'),root/'docs/WORKSPACE_HANDOFF.md',root/'docs/RUNTIME_STATUS.md']:
 s=p.read_text()
 if SECTION.splitlines()[0] not in s:
  title,sep,rest=s.partition('\\n');p.write_text(title+'\\n\\n'+SECTION+rest.lstrip('\\n'))
print(json.dumps({'saved_files':len(PAYLOAD),'report_sha256':hashlib.sha256((b/'REPORT.zh-CN.txt').read_bytes()).hexdigest(),'maintenance_path':str(b)}))
'''.replace('PAYLOAD',repr(payload)).replace('SECTION',repr(section))
z=subprocess.check_output(SSH+['python3 -'],input=script.encode());result=json.loads(z)
assert result['report_sha256']==hashlib.sha256((BASE/'REPORT.zh-CN.txt').read_bytes()).hexdigest()
(BASE/'evidence/published.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
