from remote import *
import json,base64,hashlib,tarfile,re
checkpoint=BASE/'checkpoint-native48'
names=[str(p.relative_to(checkpoint)) for p in checkpoint.rglob('*') if p.is_file()]
assert len(names)==49
section='''## 2026-11-01 native48 整数 SIMD 进展；继续实现，整体未完成、禁止切换

用户“全部补齐、全部验证通过后再切换”继续有效。本轮仍在持续实现，不以单批测试通过结束。验证到 native48/IR v31，49 个范围内源文件；开发源码 native49/IR v32 正在补饱和高位乘法，尚未验证。仅私有进程测试，enable_unified_native 默认 false；安装库仍要求 83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，不改 GPU 身份和 copy 同步补偿、应用数据缓存，不提交推送。

native38–48 已补整数 SIMD 算术/逻辑/移位/排列、饱和与有序 FPSR.QC、成对与归约、扩宽/窄化/饱和窄化、立即数/可变饱和移位、长成对归约、高位窄化、全部整数修改立即数及索引乘法/累加/扩宽。新增 typed VectorBroadcast 直接 LSX 发码，同时用于 DUP；不经过通用寄存器中转，不把解释器或旧后端回退计为 native 覆盖。

native48 基础套件 157 项通过（含溢出寄存器、循环、真实页故障与重定位 AOT）。native47 的 30,720 立即数编码 ×4、native48 的 1,728 索引乘法编码 ×256，均逐条比对独立 GNU/LLVM 编码和 QEMU ARM 执行参考、纯 IR、龙芯 native。native48 ASan/UBSan：20,000 变异 IR/分配/恢复 +100,000 原始 ARM 编码（28,906 接受）通过。较新的完整套件是 native46：4,233 通过/12 条件跳过，完整套件包含旧后端，不能当全新后端覆盖。最新产品镜像构建仍是 native37b/product14，不代表当前源码。

失败未隐藏：native39 旧解释器标量饱和遗漏 QC/部分指令不支持，改用独立 ARM/QEMU 数值与状态参考；native40 汇编接口缺少有符号平均，改为直接 LSX 组合；native43 sanitizer 抓到生成器函数名前缀误匹配，改为精确函数匹配后 43b 通过。失败源码及日志、各批次成功证据保留。

COVERAGE.native48：156 个重叠旧分发入口中 138 implemented/12 pending/6 partial，不是 ISA 覆盖率。仍需饱和乘法、dot/table/polynomial/crypto/CRC、原子独占/内存模型、其余访存与系统边界、helper/syscall 重入和完整 guest 信号/sigreturn/嵌套/多线程/fork、全局分配与跨应用正确性/性能/生命周期/回滚验收。native37b 跨负载性能门槛曾失败，未被本轮正确性通过解除。工作目录 tests/native-backend-20261101，最新进度 STATUS.txt/COVERAGE.native48.json；以下历史记录保持原样。

'''
(BASE/'REPORT.integer-progress.zh-CN.txt').write_text(section)
archive=BASE/'integer-checkpoints38-48.tar.gz'
with tarfile.open(archive,'w:gz') as t:
 for p in sorted(BASE.glob('checkpoint-native*')):
  if p.is_dir() and re.fullmatch(r'checkpoint-native(?:3[89]|4[0-8])b?',p.name):t.add(p,arcname=p.name)
paths=[archive,BASE/'REPORT.integer-progress.zh-CN.txt',BASE/'STATUS.txt',BASE/'COVERAGE.json',BASE/'COVERAGE.native48.json',BASE/'portable_sanitize_fp.cc']
for p in BASE.iterdir():
 if p.is_file() and p.suffix=='.py' and (re.search(r'(?:vector|immediate|indexed|satmul)(?:3[89]|4[0-9])',p.name) or p.name in ['remote.py','control.py','format-current.py','freeze-remote.py','collect-results.py','collect-retry.py','collect-integer-evidence.py','persist-integer-progress.py','verify-installed.py']):paths.append(p)
for p in (BASE/'evidence').iterdir():
 if p.is_file() and (re.search(r'(?:native|vector|immediate|indexed)(?:3[89]|4[0-8])',p.name) or p.name=='installed-state.json'):paths.append(p)
payload={str(p.relative_to(BASE)):base64.b64encode(p.read_bytes()).decode() for p in paths}
for n in names:
 payload['source/'+n]=base64.b64encode((checkpoint/n).read_bytes()).decode()
 p=BASE/'baseline-source'/n
 if p.is_file():payload['baseline-source/'+n]=base64.b64encode(p.read_bytes()).decode()
payload['files.native48.json']=base64.b64encode(json.dumps(names,indent=2).encode()).decode()
script=r'''from pathlib import Path
import json,hashlib,base64
root=Path('/home/noctis/aosp-la64/lineage-waydroid-loongarch64');b=root/'tests/native-backend-20261101'
for n,data in PAYLOAD.items():
 p=b/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(base64.b64decode(data))
for p in [Path('/home/noctis/aosp-la64/DEVICE.md'),root/'docs/WORKSPACE_HANDOFF.md',root/'docs/RUNTIME_STATUS.md']:
 s=p.read_text()
 if SECTION.splitlines()[0] not in s:
  title,sep,rest=s.partition('\n');p.write_text(title+'\n\n'+SECTION+rest.lstrip('\n'))
assert all((b/n).read_bytes()==base64.b64decode(data) for n,data in PAYLOAD.items())
print(json.dumps({'saved_files':len(PAYLOAD),'checkpoint':'native48','maintenance_path':str(b),'archive_sha256':hashlib.sha256((b/'integer-checkpoints38-48.tar.gz').read_bytes()).hexdigest()}))
'''.replace('PAYLOAD',repr(payload)).replace('SECTION',repr(section))
result=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
(BASE/'evidence/persisted-native48.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
