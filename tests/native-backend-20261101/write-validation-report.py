from pathlib import Path
import json
b=Path(__file__).parent;s=json.loads((b/'evidence/validation-summary.json').read_text())
w=s['workloads'];rows='\n'.join(f"  {name}: {v['percent']:+.3f}%（off {v['off']} ns → on {v['on']} ns）" for name,v in w.items())
perf_rows='\n'.join(f"  {name}: 指令数 {v['instructions_percent']:+.6f}%，task-clock {v['task_percent']:+.3f}%，elapsed {v['elapsed_percent']:+.3f}%" for name,v in s['perf'].items())
dec=s['decimal_recheck']['decimal_parse']
report=f'''{s['time']} 连接恢复后的最终候选验证：未部署，新后端整体仍未完成

连接与现场
开发机SSH会话已恢复，龙芯验证机192.168.5.57也恢复可达。首次成功查询显示主机启动约1分钟；助手没有执行主机重启。Android容器原本STOPPED，按已有配置以noctis正常启动原运行库会话。最终boot_completed=1，实际系统libberberis_arm64.so仍是83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，没有部署候选/镜像。

候选与结果
传送的是上次冻结的native9归档，逐文件SHA核验，没有取用不明版本的后来构建产物。
候选运行库：{s['candidate_sha256']}。
专项29项全部通过：包含索引符号加载真实故障时的旧目的寄存器保留、之前纯运算结果恢复，以及新增整数指令在映射AOT中的重定位与恢复。
完整回归：{s['full']['passed']}项通过、{s['full']['skipped']}项条件跳过。跨exec缓存和超过64MiB AOT压力测试独立通过。
这些是当前候选的回归结果；既有测试很多仍测试默认旧后端，不能当作新后端已覆盖全部指令。原生专项明确要求新后端接受。完整guest信号交付、sigreturn、嵌套重入等门槛仍待做。

完整回归暂停说明
回归一度停在既有LsxNormalFpOracleTest/296。调查发现整个LXC为FROZEN、cgroup frozen=1，测试进程与其他容器进程一起暂停；解除冻结后，同一测试进程完成全部回归。未修改休眠配置。总测试墙钟时间包含暂停，不用于性能比较；暂停原因没有进一步归因到具体桌面/会话事件。随后独立测试开始前LXC为RUNNING。

性能和正确性对照
同一个native9库，仅改变进程内新后端开关，固定CPU2、开关顺序交替5轮，每个负载20000次；8个ARM负载全部校验正确。首轮时间有明显波动，以下保留中位elapsed_ns原始变化，正值为更慢；不能直接归因于翻译性能：
{rows}

首轮出现解析+28.7%、哈希+12.9%、间接调用+23.4%，同一配置不同轮次也有明显差异，因此进一步用perf测退休指令和task-clock。现场只读观察到system_server约103% CPU，其他后台应用也在运行，部分落在CPU2；没有为了基准停止用户应用或修改全局频率/调度设置。
第二轮：固定CPU2，5个相关负载，逐负载开关相邻交替3轮，每次100000次，PMU均为100%运行、无复用折算；计数包括进程启动、1100次预热和测量、lxc包装开销，不是纯热函数或每帧开销：
{perf_rows}
解析负载另做7轮、每次500000次的复核：指令数{dec['instructions_percent']:+.6f}%，task-clock {dec['task_percent']:+.3f}%，elapsed {dec['elapsed_percent']:+.3f}%。

硬件计数没有显示与首轮13%～29%时间差相对应的指令膨胀，较长复测的时间差也明显收敛，因此首轮时间不能作为新后端回退/提速的可靠结论。RLE此前约20%的大幅退化未重现，但仍需更全面的真实应用与覆盖率验收。这些负载仍混用旧后端，没有逐负载新后端动态覆盖率，也不是游戏FPS或每帧CPU开销。

完整性与后续
原始native5/native7专项、7轮RLE，以及此次native9全部日志已下载保存，之前的SSH阻塞已解除。product2系统/vendor镜像构建通过但未安装；本轮没有修改可执行源码，之前17文件补丁/哈希验证继续适用。持久工作清单COVERAGE.json与ACTIVATION_GATES.json保留全部未完成门槛。
下一步仍是补齐标志/进位/条件与间接控制流、其余整数和内存形式，完善跨块寄存器分配，再接FP/SIMD/原子等完整语义及信号/缓存生命周期验证。必须完整实现、验证后才全局切换，不能因为本次回归通过就启用整数子集。

未提交或推送，未修改GPU伪装、copy同步补偿、应用数据或缓存，未继续已停止的GPU故障调查。
'''
(b/'REPORT.validation.zh-CN.txt').write_text(report)
(b/'REPORT.zh-CN.txt').write_text(report+'\n\n以下为先前阶段记录：\n\n'+(b/'REPORT.continuation.zh-CN.txt').read_text()+'\n\n'+(b/'REPORT.stage1.zh-CN.txt').read_text())
(b/'STATUS.txt').write_text(f"INCOMPLETE — NOT DEPLOYED\nConnection blocker resolved.\nNative9: {s['full']['passed']} passed / {s['full']['skipped']} skipped; 29 focused tests passed.\nIndependent cross-exec and >64MiB AOT passed; 8 ARM workloads correct (5 alternating rounds).\nInstalled runtime remains 83d22a0a; private candidate 8ffff818.\nFull backend parity remains pending. Keep default OFF.\n")
print('Validation report saved')
