from pathlib import Path
import json,shutil
b=Path(__file__).resolve().parent;e=b/'evidence'
v=json.loads((e/'global-final-verification.json').read_text());post=json.loads((e/'deployment-global-postdeploy.json').read_text());accept=json.loads((e/'application-acceptance.json').read_text())
assert v['global_enabled'] and len(v['native_positive_apps'])==4 and not v['new_crash_or_anr']
assert post['global_config_verified'] and post['sha256']==accept['candidate_sha256']
status='''COMPLETE — NATIVE82 PARITY IMPLEMENTED, VALIDATED, AND GLOBALLY ENABLED
Final verification 2026-11-02: native82, IR v61/recovery v3, 76 scoped files. Existing backend inventory: all 156 overlapping method entries plus inline TLS/HINT implemented. This is existing-support parity, not exhaustive ARM ISA support. Native code emission, precise/async signal recovery, system JIT/AOT policy, cache identity, relocation/invalidation, reentry/threads/fork integrated.
Installed runtime SHA ba349e1c127f7fa50492886fc33ad732857a06cf3844557e1c20486ec6281deb. berberis.unified_native=1 is persistent in /var/lib/waydroid/waydroid.cfg and waydroid_base.prop and was verified after Android session restart. No per-package overrides. Profiling restored to empty. All ARM64 apps use the global new-backend policy; cold tier1 and existing unsupported-instruction fallback still exist by design. No claim that every instruction runs in the optimizing tier or every app is faster.
Correctness: full suite 4336 passed/16 conditional skips/0 failures; suite includes existing-backend tests. ASan/UBSan 20k mutated IR/recovery and 100k ARM encodings (29641 accepted), independent read/write interference checker, exact native81/native82 allocation comparison passed. 600 mixed CFG regions x3 banks=1800 allocation matches. Cross-exec persistent cache and >64MiB AOT passed. product19 passed; source/product/candidate identities and 76-file patch replay verified. Installed only shared runtime, not whole images.
Performance: 8 generic workloads and 5 captured hotpaths passed established <=3% time-regression gate. Continuous FMA time -7.93%, scalar conversion -32.85%; game mixed vector snippet instructions -15.79% but time +1.93%. CPU snippets are not FPS. Native82 real-target Antutu3D same149 regions total compile166.09->54.60ms, allocation129.13->29.20ms; Facebook same149 total170.39->66.85ms. Repeated startup pairs still show +40ms dav1d, +75.5ms Antutu3D, +351ms Chrome, -774ms Bili, +328ms Genshin (two measured pairs; system AOT off in canary). Modest startup cost accepted, not universal launch-speed gain.
Applications: 27 launchable ARM64 apps tested under controlled native82;26 alive matching original baseline;25 positive native-region counters. Geekbench launch UI did not reach native hot threshold. Clash Royale has identical preexisting Java nrjdxzrqs.X/02 startup failure. No new crash/ANR. Genshin entered Liyue world, rendered character/hair/scenery, responded to camera rotation, same live process/no fatal log; short representative session, not endurance/FPS proof. After persistent global switch, Chrome/dav1d/Bili/Genshin all alive with positive native counters and new runtime mapped, no package overrides or new crash/ANR.
GPU identity/layer settings/copy-buffer synchronization compensation, all other17-overlay inventory entries except runtime, installed package identities and user data/cache preserved. Original runtime/config backups and reviewed rollback script: /var/lib/waydroid/deploy-backups/20261102-unified-native. Host not rebooted. No commit/push. Final evidence: application-acceptance.json, global-final-verification.json, deployment-global-config/postdeploy.json, applications-global.*, game82*.png/log/json in evidence.
Required work under the agreed existing-backend parity scope is complete; no mandatory switch gate remains. Existing unsupported rt_sigreturn/SVE/MTE signal extensions and broader ISA additions remain out of baseline scope. Future performance opportunities are startup latency, mixed vector latency and longer real-app/FPS sampling, not unimplemented baseline feature blockers.
'''
(b/'STATUS.txt').write_text(status)
p=b/'COVERAGE.json';d=json.loads(p.read_text());d['baseline']='Current Lite source method-dispatch inventory; overlapping methods, not ISA opcode count or dynamic coverage percentage. All 156 inventory entries and separately audited inline TLS/HINT implemented; integration and global-switch gates passed with native82.';d['current_source']['application_acceptance']='27 controlled launches/26 baseline-alive/25 native-positive; Genshin real-world visual interaction passed; persistent global switch and four native-positive app checks passed';d['current_source']['global_enabled']=True;p.write_text(json.dumps(d,indent=2)+'\n')
p=b/'ACTIVATION_GATES.json';d=json.loads(p.read_text());d['production_enabled']=True;d['work_status']='complete_existing_backend_parity_and_global_switch_2026-11-02';d['regression_tests']['candidate']='native82';d['last_installed_verification']['global_native_enabled']=True;d['last_installed_verification']['persistent_restart_verified']=True;d['last_installed_verification']['package_overrides']={};d['current_candidate_validation']['global_enabled']=True;d['current_candidate_validation']['cross_application']='27 controlled launches,26 matching baseline alive,25 native-positive; Genshin world/camera visual check; four post-switch native-positive apps, no new crash/ANR.';d['gates']['fp_scalar_vector_exact_semantics']='Native82 full passed. Whole-vector Q reads and scalar fallback both tested at all16 cross-page boundaries, successful unaligned loads and mapped-AOT relocation faults; shared cold FP semantics and independent oracle tests passed.';d['gates']['jit_aot_serialization_relocation_and_invalidation']='IR v61/recovery v3; native82 full, cross-exec and large AOT passed; product19 passed. System AOT global profile wired, identity test passed, global persistent policy verified after restart.';d['gates']['cross_application_correctness_and_performance']=d['current_candidate_validation']['cross_application']+' All microbenchmark gates passed. Startup tradeoff explicitly recorded in application-acceptance.json; no universal app speedup/FPS claim.';d['completion_evidence']=['evidence/application-acceptance.json','evidence/global-final-verification.json','evidence/deployment-global-postdeploy.json'];p.write_text(json.dumps(d,indent=2)+'\n')
p=b/'REPORT.zh-CN.txt';archive=b/'REPORT.zh-CN.native37b.txt'
if not archive.exists():shutil.copy2(p,archive)
p.write_text('''统一原生翻译后端最终交付（native82）
2026-11-02

结果
既定的“补齐旧后端支持能力，再验证并切换所有应用”工作已完成。新后端已在龙芯验证机192.168.5.57持久启用，并经Android环境重启与应用运行确认。该策略适用于所有走此ARM64翻译桥的应用，不再限于原神或某个应用白名单。Java代码、宿主原生库以及尚未达到热点门槛的冷代码并不因此全部变成新后端代码。

完成范围
原清单156个重叠的旧翻译入口及内联TLS/HINT全部实现。统一IR、全区域寄存器分配、LoongArch原生发码、精确访存故障恢复、异步信号和guest信号上下文、helper/syscall/间接分支与guest-host重入、嵌套/线程/fork、JIT与系统AOT配置、缓存身份、序列化/重定位/失效均接通。IR语义v61，恢复信息v3，76个范围内源码文件。
这里的“全部”指已有后端能力对齐；不是完整ARM ISA实现。原先不支持的显式rt_sigreturn、SVE/MTE信号扩展没有被宣称实现。

验证
- 完整目标机回归：4336通过、16条件跳过、0失败。套件也包括旧后端测试，不能把4336项都说成新后端专项。
- ASan/UBSan：2万变异IR/分配/恢复、10万ARM编码（29641被接受）；独立读写阶段干涉检查通过。600个混合CFG区域×3种寄存器银行，共1800组新旧分配结果完全一致。
- 跨进程缓存、超过64MiB的AOT压力、真实页故障与映射重定位恢复通过；product19整产品构建通过，源码/产品/候选身份及76文件补丁回放一致。
- 27个可启动ARM64应用逐一检查：26个保持存活，与旧版本一致；25个观察到新后端编译计数。Geekbench启动界面仅观察到冷层执行；Clash Royale沿用旧版本就有的Java异常nrjdxzrqs.X/02。未新增崩溃或ANR。
- 原神实际进入璃月，角色、头发、环境显示正常，转动视角后继续运行，日志无致命异常。这是代表场景短时验收，未做长时间游玩或新旧FPS对照。
- 持久切换并重启Android后，Chrome、解码测试、B站、原神均在没有单应用覆盖开关的条件下映射新库，并观察到新后端编译计数；无新的崩溃/ANR。

性能与代价
八类通用负载和五个捕获热点通过预定的3%耗时退化门槛。八类通用负载耗时下降约5.9%～85.7%；连续FMA片段下降7.93%，标量转换下降32.85%。原神19条ARM的混合向量片段，宿主执行指令从361.01降为304.01（下降15.79%），但本轮耗时增加1.93%。这些是CPU片段测量，不代表游戏FPS或所有应用收益。
最后一轮重点修复寄存器分配中的树节点分配/合并开销，改为连续排序邻接数组和复用合并缓冲，不放松干涉或恢复约束。目标机安兔兔3D相同149个区域，总编译166.09ms降至54.60ms；Facebook相同149个区域170.39ms降至66.85ms。
启动并非全面提速：同一候选库逐应用关闭/开启对照，一轮预热后两轮交替采样，中位额外耗时为解码测试40ms、安兔兔3D75.5ms、Chrome351ms、原神328ms，B站减少774ms。样本较少且当时系统共享AOT尚未切换，不能视为稳定统计结论。此次验收接受这部分启动代价，没有将它隐去或宣称已经消除。

部署与回退
安装的libberberis_arm64.so SHA256：ba349e1c127f7fa50492886fc33ad732857a06cf3844557e1c20486ec6281deb。
设备/var/lib/waydroid/waydroid.cfg与waydroid_base.prop已持久设置berberis.unified_native=1。验证无单应用覆盖，临时profiling已恢复。系统AOT工具沿用与候选一致的动态入口，实际实现来自已更新的共享库。
GPU身份、GPU层和vkCmdCopyBuffer同步补偿均保留；其他覆盖文件、应用包身份、应用数据和缓存未清除。只安装经过验证的共享运行库，未刷整套镜像，未重启宿主，未提交或推送代码。
原始库、原始配置及回退脚本保存在设备/var/lib/waydroid/deploy-backups/20261102-unified-native。回退需先停止Android环境，再由rollback.py校验当前文件并恢复原始库/配置，之后重新启动；不要在进程仍映射运行库时手工覆盖。

证据入口
STATUS.txt与ACTIVATION_GATES.json是当前状态；COVERAGE.json记录范围。evidence/summary-native82.json、application-acceptance.json、global-final-verification.json、deployment-global-config.json、deployment-global-postdeploy.json、applications-candidate/pairs/global.json、game82world3.png、game82interaction.png及原始日志保留了测试条件与结果。历史阶段报告已留档，不能据其“未切换”状态判断当前部署。
后续可以继续优化启动、混合向量延迟并扩大长时间应用/FPS采样；这些属于进一步性能工作，既定功能补齐和切换已经结束。
''')
# Save completion state in the maintained checkpoint metadata too.
p=b/'persist-progress.py';s=p.read_text().replace("'status':'active_acceptance_in_progress'","'status':'complete_existing_backend_parity_and_global_switch'");p.write_text(s)
print('Final current-state documents updated; historical native37b report archived.')
