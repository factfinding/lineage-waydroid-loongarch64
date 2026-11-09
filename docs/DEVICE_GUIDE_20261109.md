> 2026-11-09 handoff pointer: `lineage-waydroid-loongarch64/docs/PROJECT_STATE_20261109.zh-CN.md`. Last verified library is native88d on 2026-11-03; no new device check in this handoff. Preserve existing GPU workaround and backups. The procedures and dated history below remain available.

# Local LoongArch64 Device Guide

## 2026-11-03 native84：三处热点优化（当前状态）

COMPLETE: 三处热点优化 native84d 已实现、验证并全局安装。共享库 SHA22d1e58186fd49d6629091fb0e31060190b184a9f5fbc141af42d69c5c59d54c，IR62/recovery3/global native1，profiling关闭。全套4344通过/19条件跳过/零失败；跨exec、>64MiB AOT与性能门槛通过。正常min/max和溢出向量FMA基准宿主指令-72.41%/-80.49%；叶调用包装CPU时间-76.15%；区域合并基准-3.50%。对应两组FP区域静态体积+78.20%/+20.49%，原五组热点指令不变。Chrome/dav1dprobe/B站启动映射验证通过。游戏PID3227正常运行，14:22最新30秒388实际呈现帧=12.93 FPS，5秒12.4–13.2；之前一段9.60 FPS，缓存/AOT负载变化，机位与旧截图不同，不声称严格新旧FPS增幅。14:24 crash buffer为空，角色头发正常。GPU同步补偿/身份、其他覆盖文件、缓存配置和应用数据保留。native83b回滚备份 /var/lib/waydroid/deploy-backups/20261103-hotpaths；11文件补丁与85文件源码检查点见 tests/backend-optimize-20261103。无提交推送，无后续测试待运行。


## 2026-11-03 native83b：缓存读取优化（当前状态）

COMPLETE — THIS CACHE INDEX OPTIMIZATION ROUND IMPLEMENTED, VALIDATED, DEPLOYED AND GAME-CHECKED. Further emitter/scheduler optimizations remain future work, not part of this completed patch.
Latest user “干吧” authorizes evidence-driven performance work after global native82 completion. native83b changes only persistent_code_cache.cc, its tests, and header. Exact installed runtime SHA6091811c63780f8d21c666826a4803b7b9b9032aa77562cbe88e2a36ce72afdb; native82 backup SHAba349e1c127f7fa50492886fc33ad732857a06cf3844557e1c20486ec6281deb at /var/lib/waydroid/deploy-backups/20261103-cache-index. Shared runtime only; global unified_native=1, profiling empty, GPU identity/copy-buffer compensation, other overlays/config/packages unchanged. No manual app-data/cache clearing, no commit/push.
Baseline world sampling: cache worker20.13–26.10 CPU seconds per30s, GPU mean12–17%, frame-ready6.8–7.63Hz. actualPresent timestamps are invalid(-1), so use frameReady; do not call these exact display presentation FPS. baseline2 overlaps live JIT tree capture, excluded. CPU instructions include all game/background threads. JIT tree changes while read; only independently stable selected entries are usable, not proof of dynamic native coverage.
Implemented compact worker-only shard read-index LRU capped8MiB vector capacity, fresh descriptor safety/fstat device/inode/size/ns mtime+ctime proof, reparse on changes and no retention across concurrent changes; existing per-record checksum/source/relocation checks retained. Added counters without emitted-code instrumentation.
Validation: m-j8 native83b build; cache75pass/5skip; full4339pass/17conditional skip/0fail; explicit cross-exec and >64MiB AOT pass. New tests: reuse/budget-disable/tiny-budget/LRU, rename/torn append/truncate/restored-mtime corruption and restore. 512-record alternating reuse-off/on benchmark medians2.633858->1.527746s(-41.996%), parses512->1/reuses511,22528bytes. This is cache fixture benefit, NOT FPS. Five native hotpaths have identical retired instructions to native82, elapsed difference0–0.152%. Three-file patch replay and hashes verified; 79-file combined source checkpoint archived.
Deployment boot/hash/config verified. Chrome/dav1d smoke alive with runtime mapped. Bili initial30s launch timeout; second17.12s launch completed, homepage screenshot and no crash. New build-id rejects old translation records, system AOT rebuilding also consumes CPU; do not attribute an uncontrolled frame-rate delta solely to index reuse.
Game cold and warm restarts reached original snow-city scene; character/hair render normally. Latest Android PID7780, host22692. No character/camera/graphics change; warm launch freeform then maximize has different window insets from earlier samples. Light actual-present FPS: light1=10.0 (300 frames/30s); warm1=9.9 (297/30s,5s segments10.4/10.4/10.4/10.0/10.2/8.0). Warm parses8462->8860,reuses68878->69240,index2064128bytes. Cache worker7.59CPU seconds/30s, NativeThread29.30,UnityMain25.66,Gfx19.20; system AOT worker29.81. No strict FPS improvement claim: cache/background/window/profiler differences prevent controlled before/after comparison.
IMPORTANT MEASUREMENT LIMIT: heavy perf itself consumed48.09CPU seconds/30s in candidate1; baseline heavy samples did not measure sampler CPU. Use heavy samples for hotspot localization, not normal FPS or calibrated frame budgets. Current light samples have no perf/PMU. Cumulative reuse proves real game use, not its isolated FPS contribution. Active writes still invalidate indices (warm window398parses/362reuse).
Final runtime/config/GPU overlay/package/SELinux checks passed; crash buffer empty. Does not certify absence of historical GPU write faults, which were not addressed. No builds/tests/profilers running; user game remains running. Local and maintenance tests/backend-performance-20261103 contain README, implementation.patch,79-file checkpoint, full results, screenshots, rollback scripts. No commit/push, caches/data preserved. All tasks for this cache patch are complete. Next optimization candidates are main-thread translated-code work and separately measured background AOT contention.

2026-11-03 13:16 focused read-only profile complete:49Hz user IPs,5078samples,315frames/30s=10.5FPS; recorder/measurement children~1.03CPU seconds/32.43s. Thread user samples: UnityMain96% generated, Gfx59%generated/17.3%libc/13.3%radeon/8.8%bridge; NativeThread95.8%maps libMmoron; workers mainly libyuanshen. Post-sample live mapping4343IPs->2568stable selected entries; whole tree changed,7shape changes,not atomic.60hot regions dumped and disassembled,confirmed FP exact helper samples main77/1299,workers240/1673,native158/804; partial coverage only. Native hot scalar FMAXNM/FMINNM leaves observed. Source fast-vector rejects home/spill operands;15 vector allocation regs; propose guarded scalarFP/minmax and spill-vector fast paths,not yet implemented.10.07s syscall count:mask main846672,gfx4241170,multirender2155329,perfCPU0.021s.5s trace attribution unexpectedly ignored sparse-period intent:486MiB data,1.31GiB partial decode,script timeout30s; only bounded1200prefix records used to confirm gfx query and wrapped-call stack. Do NOT use this heavy trace for FPS or CPU proportions; large files remain on device,collector now skips>20MiB. All observers exited; no runtime changes. See HOTSPOTS.zh-CN.md for evidence/limits/priorities. Current AOT worker again active(~29.96CPU s/30s); prior quiet observation was transient.


## 2026-11-02 native82complete：当前执行状态（以本节为准）

COMPLETE — NATIVE82 PARITY IMPLEMENTED, VALIDATED, AND GLOBALLY ENABLED
Final verification 2026-11-02: native82, IR v61/recovery v3, 76 scoped files. Existing backend inventory: all 156 overlapping method entries plus inline TLS/HINT implemented. This is existing-support parity, not exhaustive ARM ISA support. Native code emission, precise/async signal recovery, system JIT/AOT policy, cache identity, relocation/invalidation, reentry/threads/fork integrated.
Installed runtime SHA ba349e1c127f7fa50492886fc33ad732857a06cf3844557e1c20486ec6281deb. berberis.unified_native=1 is persistent in /var/lib/waydroid/waydroid.cfg and waydroid_base.prop and was verified after Android session restart. No per-package overrides. Profiling restored to empty. All ARM64 apps use the global new-backend policy; cold tier1 and existing unsupported-instruction fallback still exist by design. No claim that every instruction runs in the optimizing tier or every app is faster.
Correctness: full suite 4336 passed/16 conditional skips/0 failures; suite includes existing-backend tests. ASan/UBSan 20k mutated IR/recovery and 100k ARM encodings (29641 accepted), independent read/write interference checker, exact native81/native82 allocation comparison passed. 600 mixed CFG regions x3 banks=1800 allocation matches. Cross-exec persistent cache and >64MiB AOT passed. product19 passed; source/product/candidate identities and 76-file patch replay verified. Installed only shared runtime, not whole images.
Performance: 8 generic workloads and 5 captured hotpaths passed established <=3% time-regression gate. Continuous FMA time -7.93%, scalar conversion -32.85%; game mixed vector snippet instructions -15.79% but time +1.93%. CPU snippets are not FPS. Native82 real-target Antutu3D same149 regions total compile166.09->54.60ms, allocation129.13->29.20ms; Facebook same149 total170.39->66.85ms. Repeated startup pairs still show +40ms dav1d, +75.5ms Antutu3D, +351ms Chrome, -774ms Bili, +328ms Genshin (two measured pairs; system AOT off in canary). Modest startup cost accepted, not universal launch-speed gain.
Applications: 27 launchable ARM64 apps tested under controlled native82;26 alive matching original baseline;25 positive native-region counters. Geekbench launch UI did not reach native hot threshold. Clash Royale has identical preexisting Java nrjdxzrqs.X/02 startup failure. No new crash/ANR. Genshin entered Liyue world, rendered character/hair/scenery, responded to camera rotation, same live process/no fatal log; short representative session, not endurance/FPS proof. After persistent global switch, Chrome/dav1d/Bili/Genshin all alive with positive native counters and new runtime mapped, no package overrides or new crash/ANR.
GPU identity/layer settings/copy-buffer synchronization compensation, all other17-overlay inventory entries except runtime, installed package identities and user data/cache preserved. Original runtime/config backups and reviewed rollback script: /var/lib/waydroid/deploy-backups/20261102-unified-native. Host not rebooted. No commit/push. Final evidence: application-acceptance.json, global-final-verification.json, deployment-global-config/postdeploy.json, applications-global.*, game82*.png/log/json in evidence.
Required work under the agreed existing-backend parity scope is complete; no mandatory switch gate remains. Existing unsupported rt_sigreturn/SVE/MTE signal extensions and broader ISA additions remain out of baseline scope. Future performance opportunities are startup latency, mixed vector latency and longer real-app/FPS sampling, not unimplemented baseline feature blockers.

最新用户要求“继续完成剩余所有工作”。此记录取代较早暂停状态；全局启用须通过应用验收；当前是否已安装候选库见上述状态。源码、基线、补丁、manifest、阶段快照和原始成功/失败日志见 tests/native-backend-20261101。以下均为历史记录。

## 2026-11-02 native82：当前执行状态（以本节为准）

ACTIVE — NATIVE82 COMPILATION-COST FIX UNDER FINAL VALIDATION — GLOBAL BACKEND OFF
Current source native82, IR v61/recovery v3, 76 scoped files; build and product19 passed. Candidate library ba349e1c127f7fa50492886fc33ad732857a06cf3844557e1c20486ec6281deb remains private. Full/performance/cross-exec/large-AOT rerun in progress. Source/patch/product identities verified.
Native81 controlled app acceptance finished:27 launchable ARM64 apps tested,26 alive as baseline,24 positive native-region counters; Google Maps and Geekbench launch UI only tier1 activity observed. Clash Royale same preexisting Java startup failure; no new crash/ANR. Repeated same-runtime startup pairs showed native overhead: dav1d+117ms, Antutu 3D+327.5ms, Chrome+263.5ms, Bili+224ms, Genshin+308.5ms (two measured pairs after warm pair; not frame throughput). Detailed native81 application artifacts archived on device as applications-native81-candidate/pairs.*; local copies retained. Thus global switch deferred for compile-cost work.
Native82 retains exactly the same allocation choices: sorted contiguous adjacency replaces per-neighbor tree allocation/copy/free in conservative coalescing; reusable union buffer, prefix clobber counts and active-candidate selection scans. Local 600 mixed CFG/pressure regions x3 banks=1800 exact old/new allocation matches; allocation time -59.5% on Mac, not a LoongArch speed claim. ASan/UBSan 20k mutated IR +100k raw encodings (29641 accepted) with independent recovery interference plus exact old-algorithm allocation comparison passed. Final target runtime and startup gains pending.
Installed native81 SHA11e6f75356fd7536bb0baf42abf75ef8d33d36292251486d681298a198fa956e; global native remains OFF, all temporary app overrides/profile restored. Original SHA83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098 and configs saved /var/lib/waydroid/deploy-backups/20261102-unified-native. Upgrade scripts support native81->next candidate while preserving original backups. Do not reinstall native81 or overwrite original snapshot.
Next: finish native82 gates; prepare-app-candidate.py native82 product19; controlled-deploy/postdeploy; repeat per-app acceptance/startup pairs; representative game workload; only then application-acceptance.json + global-switch/global-postdeploy and global smoke (4 apps). Global policy scripts prepared but NOT EXECUTED. Preserve GPU identity/copy-sync compensation, data/cache. No commit/push. User says complete all remaining work; continue, not a stopping milestone.

Previous native81 detail (historical):
ACTIVE — BASELINE FEATURES AND PRIVATE GATES PASSED — CONTROLLED APPLICATION ACCEPTANCE RUNNING
Native81, IR v61/recovery v3, 76 scoped files. All 156 overlapping legacy method entries plus inline TLS/HINT implemented; not an exhaustive ARM ISA count. Native81 full: 4336 passed/16 conditional skips; ASan/UBSan IR/allocation/recovery validated with native80 (unchanged relevant source), cross-exec and >64MiB AOT passed. Product18 passed. Patch replay and source/product identities verified. Native80 stale Q recovery-count test fixed in80b; actual page faults preserved. Native81 wires the global backend selector into system AOT service and tests cache/profile identity.
Eight workloads: decimal -22.75%, hash -11.08%, rle -32.83%, pointer -14.33%, integer vector -85.71%, scalar float -41.87%, indirect -5.67%, atomic -6.35%. Hotpaths: game vector mixed +1.98% time/ -15.79% host instructions; continuous FMA -7.86% time/-27.68% instructions; scalar conversion -33.12% time/-48.62% instructions. All under the 3% regression gate. CPU microbenchmarks, not FPS.
Installed candidate SHA11e6f75356fd7536bb0baf42abf75ef8d33d36292251486d681298a198fa956e. Global berberis.unified_native remains OFF. Controlled deployment boot verified, GPU properties/layers, other overlays/configs/packages unchanged. Backups and rollback /var/lib/waydroid/deploy-backups/20261102-unified-native; original runtime SHA83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098.
27-app old-backend baseline:26 alive, Clash Royale preexisting Java startup failure; NetEase/Xiaohongshu startup timing missing but alive. Candidate per-package launch and native-region profiling now running. Do not claim process survival alone proves native execution. Review crashes, native counts and startup regressions; then representative real workload/game acceptance; only then persistent global switch/reboot verification. User requested all remaining work, keep progressing. No app data/cache cleared; no GPU compensation changes; no commit/push.

最新用户要求“继续完成剩余所有工作”。此记录取代较早暂停状态；全局启用须通过应用验收；当前是否已安装候选库见上述状态。源码、基线、补丁、manifest、阶段快照和原始成功/失败日志见 tests/native-backend-20261101。以下均为历史记录。

## 2026-11-02 native81：当前执行状态（以本节为准）

ACTIVE — BASELINE FEATURES AND PRIVATE GATES PASSED — CONTROLLED APPLICATION ACCEPTANCE RUNNING
Native81, IR v61/recovery v3, 76 scoped files. All 156 overlapping legacy method entries plus inline TLS/HINT implemented; not an exhaustive ARM ISA count. Native81 full: 4336 passed/16 conditional skips; ASan/UBSan IR/allocation/recovery validated with native80 (unchanged relevant source), cross-exec and >64MiB AOT passed. Product18 passed. Patch replay and source/product identities verified. Native80 stale Q recovery-count test fixed in80b; actual page faults preserved. Native81 wires the global backend selector into system AOT service and tests cache/profile identity.
Eight workloads: decimal -22.75%, hash -11.08%, rle -32.83%, pointer -14.33%, integer vector -85.71%, scalar float -41.87%, indirect -5.67%, atomic -6.35%. Hotpaths: game vector mixed +1.98% time/ -15.79% host instructions; continuous FMA -7.86% time/-27.68% instructions; scalar conversion -33.12% time/-48.62% instructions. All under the 3% regression gate. CPU microbenchmarks, not FPS.
Installed candidate SHA11e6f75356fd7536bb0baf42abf75ef8d33d36292251486d681298a198fa956e. Global berberis.unified_native remains OFF. Controlled deployment boot verified, GPU properties/layers, other overlays/configs/packages unchanged. Backups and rollback /var/lib/waydroid/deploy-backups/20261102-unified-native; original runtime SHA83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098.
27-app old-backend baseline:26 alive, Clash Royale preexisting Java startup failure; NetEase/Xiaohongshu startup timing missing but alive. Candidate per-package launch and native-region profiling now running. Do not claim process survival alone proves native execution. Review crashes, native counts and startup regressions; then representative real workload/game acceptance; only then persistent global switch/reboot verification. User requested all remaining work, keep progressing. No app data/cache cleared; no GPU compensation changes; no commit/push.

最新用户要求“继续完成剩余所有工作”。此记录取代较早暂停状态；全局启用须通过应用验收；当前是否已安装候选库见上述状态。源码、基线、补丁、manifest、阶段快照和原始成功/失败日志见 tests/native-backend-20261101。以下均为历史记录。

## 2026-11-02 native80b：继续完成剩余工作，未部署

ACTIVE — BASELINE FEATURES IMPLEMENTED, FINAL ACCEPTANCE IN PROGRESS — NOT DEPLOYED
Current source native80b, IR v61, recovery v3, 75 scoped files. Native80b changes only the mapped-AOT test expectation for one whole-vector Q load versus two scalar accesses. Native80 full: one stale recovery-count assertion failed; all other tests passed. Its real whole-vector and scalar fallback page-boundary recovery test passed. Native80b build passed; final full/performance/special rerun running.
All 156 overlapping legacy method inventory entries and inline TLS/HINT implemented; this is parity with the existing backend, not all ARM ISA extensions. Signal lifecycle, global allocation/coalescing, return-cache and short leaves implemented. Original rt_sigreturn/SVE/MTE signal limitations remain.
Native75-79: conditional host FCSR save/restore, immutable FP input classification reuse, common exact vector FP path avoids cause spill/reload, cold FP call sites moved out of hot instruction stream. Eight generic workloads pass performance gates. Continuous FMA improved ~8%; scalar conversion ~33%; native79 game vector-memory+FP remained ~11% slower.
Native80 whole-vector Q load on HWCAP_UAL with direct allocated destination and exact fault recovery eliminates most game regression: diagnostic 47.763ns vs46.917ns (+1.80%), 304 vs361 executed host instructions (-15.79%). Diagnostic only; await final performance run. Stores preserve sequential scalar partial-write semantics; no-UAL loads keep scalar fallback. Native80 ASan/UBSan passed 20,000 mutated IR/allocation/recovery +100,000 ARM encodings. Product17 systemimage/vendorimage passed, not installed. Patch replay/source-product hashes matched 75 files.
Old backend application baseline: 27 launchable ARM64 packages tested; 26 alive, Clash Royale already fails on old backend. Two apps timed out startup measurement but processes remain alive. No app data/cache cleared. Controlled deployment/rollback scripts prepared; final app comparison and all-app switch still pending. Do not count process survival alone as native-backend execution coverage.
Defaults OFF; installed runtime SHA 83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098. GPU identity/copy-sync compensation unchanged; no commit/push. User requested all remaining work: continue through acceptance and global switch after gates pass, do not stop at this checkpoint.

最新用户要求“继续完成剩余所有工作”。此记录取代较早暂停状态；整体验收完成前不切换应用。源码、基线、补丁、manifest、阶段快照和原始成功/失败日志见 tests/native-backend-20261101。以下均为历史记录。

## 2026-11-02 native74b：继续完成剩余工作，未部署

ACTIVE — BASELINE IMPLEMENTED, ACCEPTANCE INCOMPLETE — NOT DEPLOYED
Current source native74b, IR v56, recovery v3, 75 scoped files. Build running. Native74 first build failed (return-cache fill inserted in direct dispatch); fixed in native74b. No deployment.
Latest complete regression native73: 4325 passed, 14 conditional skips; independent hotpath correctness passed. Native73 ASan/UBSan: 20,000 mutated IR/allocation/recovery cases and 100,000 raw ARM encodings (29641 accepted), including independent read/write-phase allocation interference checks.
Native71/72 classification guards and pure integer scalar conversion; native72 removes only proven redundant pre-exclusive full barrier. Native73 folds integer identities and repeated W normalization, reuses one vector FCSR cause snapshot, and avoids host FP environment for integer-only conversions. All passed full regressions.
Native74b pending: explicit IR return hint, live return-directory cache, short-region native support, frameless pure leaves, direct store operands and compact PC+immediate lowering. Existing return-cache tests parameterized for both backends, with native-region assertions and separate fresh directory keys.
Native73 eight-workload times versus old: decimal -22.6%, hash -11.2%, rle -30.7%, pointer -14.5%, integer vector -79.0%, scalar float -41.9%, indirect +10.6%, atomic -6.3%. Captured game vector loop 89.1ns vs46.9ns; 32 FMA 280.2ns vs192.9ns despite fewer instructions; FCVT 31.4ns vs46.9ns. These are CPU microbenchmarks, not FPS. Performance gate remains open.
Remaining: validate return-cache/short leaf changes; fix vector-FMA latency (conditional environment writes and immutable-input classification reuse under consideration); final persistent cross-exec/large AOT/product/cross-app validation, then application switch. Defaults OFF; installed runtime SHA 83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098. No GPU/app-data/cache changes, no commit/push. Latest user requested all remaining work; do not stop at a milestone.

最新用户要求“继续完成剩余所有工作”。此记录取代较早暂停状态；整体验收完成前不切换应用。源码、基线、补丁、manifest、阶段快照和原始成功/失败日志见 tests/native-backend-20261101。以下均为历史记录。

## 2026-11-02 native70：继续完成剩余工作，未部署

ACTIVE — FUNCTIONAL BASELINE IMPLEMENTED, ACCEPTANCE INCOMPLETE — NOT DEPLOYED
Current source/candidate native70, IR v52, recovery v3, 74 scoped files; build passed, full regression/performance running. Latest complete regression native69: 4325 passed, 13 conditional skips (new opt-in native hotpath comparison skipped normally); that hotpath comparison separately passed correctness.
Original 156 overlapping legacy method entries implemented; inline TLS/HINT audited. Not exhaustive ISA/dynamic app coverage. Unsupported legacy OS/ISA extensions are not claimed.
Native65 read-before-write and delayed memory commit coalescing; native66 correct ordering-versus-completion barriers; native67 conservative CFG graph coalescing; native68 dirty snapshot values and direct dispatch PC; native69 S/D vector normal/zero FP fast path, borrowed vr4 activation preservation. All passed complete regressions. Native67/68 ASan/UBSan also independently checked allocation interference before reads and after writes.
Native70 implements low-bit-mask lowering/address copy removal, narrower atomic scratch clobbers, and scalar truncating S-to-W fast conversion; validation in progress.
Latest accepted eight-workload measurements native69: decimal -12.2%, hash +13.2%, rle -6.1%, pointer -4.9%, vector integer -80.5%, scalar float -33.1%, indirect +11.2%, atomic +13.0%. These are CPU workload times, not game FPS. Captured game/continuous vector-FMA comparison exposes remaining FP regressions despite correct results. Performance gate remains OPEN.
Next: remove FP guard overhead and remaining integer/call/atomic regressions, final persistent/AOT/product/cross-app validation, then application switch. Defaults OFF; installed runtime unchanged (83d22a0a...). No commit/push, no GPU or app-data changes. User requested all remaining work; do not stop at a milestone.

最新用户要求“继续完成剩余所有工作”。此记录取代较早暂停状态；整体验收完成前不切换应用。源码、基线、补丁、manifest、阶段快照和原始成功/失败日志见 tests/native-backend-20261101。以下均为历史记录。

## 2026-11-02 native64：继续完成剩余工作，未部署

ACTIVE — FUNCTIONAL BASELINE IMPLEMENTED, ACCEPTANCE INCOMPLETE — NOT DEPLOYED
Latest full candidate native64: 4325 passed, 12 conditional skips; 228 foundation + 12 lifecycle/ABI cases. IR v46, recovery v3, 74 scoped files.
Original 156 overlapping legacy method entries implemented; inline TLS/HINT audited. Not exhaustive ISA/dynamic app coverage. Unsupported legacy OS/ISA extensions are not claimed.
Native61c fixed signal PSTATE and FPSIMD size validation; genuine native guest signal/altstack/fault/reentry/thread/fork passed. Native63b added real asynchronous host interruption.
Native62 region-wide interference allocator and live-only call/atomic saves; pressure fixture 143 -> 67 spills. ASan/UBSan 20000 mutations + 100000 raw encodings passed. Native63 scalar FP fast path; native64 activation-owned FP environment, zero handling and full host FCSR restoration all validated.
Performance remains blocking: native63b eight checksums correct, float +257.8%, atomic +46.8%, decimal +37.6%, indirect +15%, pointer +11.9%, hash +11.4%; vector -75.3%, rle -9.9%. native64 isolated performance queued/running after full success. native62 interrupted overlapping timing explicitly INVALID, not accepted.
Next: safe dying-operand/result and load commit coalescing, measured performance fixes, final persistent/AOT/product/cross-app validation, then application switch. Default OFF; installed runtime unchanged. No commit/push, no GPU or app-data changes.

最新用户要求“继续完成剩余所有工作”。此记录取代较早暂停状态；整体验收完成前不切换应用。源码、基线、补丁、manifest、阶段快照和原始成功/失败日志见 tests/native-backend-20261101。以下均为历史记录。

## 2026-11-02 native61c：继续完成剩余工作，未部署

ACTIVE — WHOLE BACKEND INCOMPLETE — NOT DEPLOYED
Latest passing full candidate native60: 4313 passed, 12 conditional skips; ASan/UBSan 20000 mutations + 100000 raw encodings passed. IR v43, recovery v3.
Original 156 overlapping legacy method entries now implemented; inline TLS/HINT also implemented. This is not exhaustive ISA/dynamic app coverage.
Current source native61c: corrected signal PSTATE encoding and FPSIMD size validation; real guest signal/altstack/fault/reentry/thread/fork 11 targeted lifecycle/ABI tests passed. native61 initial build rejected a cross-package test source path; corrected to a shared filegroup. native61b nested test had duplicate LDP destinations; corrected to LR/ZR in native61c.
Remaining: lifecycle validation/fixes, global allocation and performance acceptance, final cross-exec/AOT/product checks and cross-app validation, then application switch. Default OFF; installed runtime untouched.
native60 performance: vector mix -76.3% elapsed; float dot +348.5%, atomic +53.3%, hash +27.3%, indirect +14.7%, decimal +4.6%; performance gate FAILED, optimization continuing.

最新用户要求“继续完成剩余所有工作”。此记录取代较早暂停状态；整体验收完成前不切换应用。源码、基线、补丁、manifest、阶段快照和原始成功/失败日志见 tests/native-backend-20261101。以下均为历史记录。

## 2026-11-02 用户要求继续完成全部剩余工作：已恢复开发

本次明确恢复取代此前暂停。继续补齐全部功能与验收后再切换应用；验证前仍默认关闭、只使用私有测试候选。最后验证版本native54c/IR v37，4274通过/12跳过。不得把旧入口计数当作全后端验收。以下为历史记录。

## 2026-11-01 native54c：AES/SHA 组完成，按用户要求暂停；整体未完成、禁止切换

最新用户要求“完成这一组后先暂停”。已完成当前 AES/SHA 实现和最终验证，停在 native54c / IR v37，67 个范围内源码文件；下一组未启动。恢复工作必须等待用户要求。不能将下面较早“继续实现”的记录视为最新指令。

最终完整回归 4,274 通过、12 条件跳过，其中统一 IR/原生/恢复/AOT 基础190项通过；AES 32,768、SHA 81,920次独立ARM/QEMU参考对照，循环、spill、真实页故障和AOT通过。AES表符号跨新进程重定位、独立跨exec持久缓存与>64MiB AOT通过；ASan/UBSan 20,000变异IR+100,000原始编码通过。product15 systemimage/vendorimage构建成功，未安装。

38–54已补大部分整数SIMD、饱和/移位/排列/扩宽窄化、立即数/索引乘法、table/dot/polynomial/AES/SHA。修复spill槽位不复用导致栈帧超限：同一143溢出值案例2288→224字节，原先两项table压力故障测试通过。失败构建和测试证据保留。

156个重叠旧入口清单144 implemented/7 pending/5 partial，不是ISA覆盖率。CRC、固定宽度SHLL/SHLL2别名、其余系统/访存、原子独占及内存模型、helper/syscall重入、完整guest信号/sigreturn/嵌套/多线程/fork、全局分配和跨应用生命周期/性能仍未完成。此前native37b性能退化门槛未解除；当前没有新的真实app FPS/PMU/动态覆盖率结论。

enable_unified_native默认false。安装库仍为83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098；私有库f8fe4d58e32bb9e1f9b8da424a7d10a3f5af3b39053d694b010856d8a51d7ff3。未切换应用/安装镜像、未改GPU身份和copy同步补偿、未清应用数据缓存、未提交推送。

当前源码/基线/补丁/manifest、各批checkpoint及完整原始日志位于tests/native-backend-20261101；阅读STATUS.txt、REPORT.integer-crypto.zh-CN.txt、COVERAGE.json和ACTIVATION_GATES.json。实现/生成脚本多为一次性，勿盲目重跑。以下记录为历史。

## 2026-11-01 native48 整数 SIMD 进展；继续实现，整体未完成、禁止切换

用户“全部补齐、全部验证通过后再切换”继续有效。本轮仍在持续实现，不以单批测试通过结束。验证到 native48/IR v31，49 个范围内源文件；开发源码 native49/IR v32 正在补饱和高位乘法，尚未验证。仅私有进程测试，enable_unified_native 默认 false；安装库仍要求 83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，不改 GPU 身份和 copy 同步补偿、应用数据缓存，不提交推送。

native38–48 已补整数 SIMD 算术/逻辑/移位/排列、饱和与有序 FPSR.QC、成对与归约、扩宽/窄化/饱和窄化、立即数/可变饱和移位、长成对归约、高位窄化、全部整数修改立即数及索引乘法/累加/扩宽。新增 typed VectorBroadcast 直接 LSX 发码，同时用于 DUP；不经过通用寄存器中转，不把解释器或旧后端回退计为 native 覆盖。

native48 基础套件 157 项通过（含溢出寄存器、循环、真实页故障与重定位 AOT）。native47 的 30,720 立即数编码 ×4、native48 的 1,728 索引乘法编码 ×256，均逐条比对独立 GNU/LLVM 编码和 QEMU ARM 执行参考、纯 IR、龙芯 native。native48 ASan/UBSan：20,000 变异 IR/分配/恢复 +100,000 原始 ARM 编码（28,906 接受）通过。较新的完整套件是 native46：4,233 通过/12 条件跳过，完整套件包含旧后端，不能当全新后端覆盖。最新产品镜像构建仍是 native37b/product14，不代表当前源码。

失败未隐藏：native39 旧解释器标量饱和遗漏 QC/部分指令不支持，改用独立 ARM/QEMU 数值与状态参考；native40 汇编接口缺少有符号平均，改为直接 LSX 组合；native43 sanitizer 抓到生成器函数名前缀误匹配，改为精确函数匹配后 43b 通过。失败源码及日志、各批次成功证据保留。

COVERAGE.native48：156 个重叠旧分发入口中 138 implemented/12 pending/6 partial，不是 ISA 覆盖率。仍需饱和乘法、dot/table/polynomial/crypto/CRC、原子独占/内存模型、其余访存与系统边界、helper/syscall 重入和完整 guest 信号/sigreturn/嵌套/多线程/fork、全局分配与跨应用正确性/性能/生命周期/回滚验收。native37b 跨负载性能门槛曾失败，未被本轮正确性通过解除。工作目录 tests/native-backend-20261101，最新进度 STATUS.txt/COVERAGE.native48.json；以下历史记录保持原样。

## 2026-11-01T21:30:19+08:00 native37b定点转换、浮点搬运/归约与结构访存通过；整体未完成，禁止切换

用户要求“全部补齐剩余功能，全部实现并验证通过后再切换应用”继续有效。实际安装库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，boot_completed=1；enable_unified_native默认OFF，仅私有测试启用。GPU身份/copy同步补偿/应用数据缓存未改，未安装候选或镜像，未提交推送。

私有native37b库5c015178175ed7361a3d54e17d5ac6dc399a596c1d05acebe9c5c817291bd667，IR v20。新增S/D→W/X及SIMD所有合法定点FCVTZS/FCVTZU：整数指数/尾数缩放、截断和饱和，不用宿主FP乘法产生额外异常。纯H/S/D位搬运/全部FP立即数、高D lane读写；四种S四lane min/max树形归约和S/D标量pair。新增LD/ST1..4整体/交错/lane和LD1R..4R复制，支持SP、V31回绕及立即数/寄存器后索引；全部访问成功后才提交目的与base，之前成功存储不回滚，沿用统一IR/分配/恢复，没有调用旧后端假冒新增覆盖。

114专项、4198完整回归通过/12条件跳过。832定点形式5,111,808次QEMU；12归约形式73,728次；总浮点参考矩阵64,822,236次QEMU native执行。另68,308次独立解释器对照含5184搬运、3072立即数、6804结构访存；结构编码GNU/LLVM一致。46代表形式512次真实页故障，脏/溢出向量与已提交存储验证通过。ASan/UBSan20k变异IR+100k原始编码(28249接受)通过。跨exec、>64MiB AOT、新两映射AOT恢复、product14 systemimage/vendorimage通过；26文件补丁回放/源码产品/设备5私有文件摘要一致。完整套件包含旧后端，不能当新后端全覆盖。

失败记录保留：native35误把FNMSUB编码当非法；native36新增高D搬运使旧参考形式计数需改295/297，纯操作测试初始1指令未达到既有4指令候选门槛，添加NOP后保持必须native接受；native37误把byte lane5编码当非法half lane，独立反汇编确认修正。native37b全量通过，未跳过数值用例。37b相对37只有测试和README变化，运行/清理器源码相同。

8合成负载×5交替轮次80记录正确。开启相对关闭中位时间：解析+4.676%、哈希+26.518%、RLE−5.273%、指针−2.396%、向量−0.067%、浮点−0.022%、间接调用+14.779%、原子−0.008%。包含启动/预热/回退，不是动态native覆盖或游戏FPS；性能门槛未通过。

工作清单75实现/5部分/76待做，含重复别名不是ISA百分比。仍需整数SIMD/饱和重排/加密、CRC/其余系统语义、原子独占/内存模型、syscall/helper重入边界、完整guest信号交付/sigreturn/嵌套/多线程/fork、全局分配与跨应用性能及生命周期验收。保持默认OFF，不提前切换。最新报告tests/native-backend-20261101/REPORT.structure-memory.zh-CN.txt，源码/检查点/生成器/所有失败与成功证据、COVERAGE和ACTIVATION_GATES同目录。以下为历史记录。

## 2026-11-01T20:57:55+08:00 native34b精度转换与浮点条件语义通过；整体未完成，保持默认关闭

“先补齐剩余功能，全部实现并验证通过后再切换应用”继续有效。安装库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，boot_completed=1；新后端默认OFF，仅私有测试进程启用。未安装候选/镜像，未改GPU身份/copy同步补偿/应用数据缓存，未提交推送。

私有候选native34b库7586168471746d41668f7c15b7180acb8208fad87d5947a8c1ee3c6b62f4904d，IR v17。新增标量H/S/D两两转换、向量H/S和S/D窄化/扩大及高半形式；D→H直接处理以避免双重舍入，窄化高半保留旧低半。共用PreciseFpLane数学发码，新后端无运行时旧解释器/翻译器调用。新增S/D FCMP/FCMPE/FCCMP/FCCMPE：I64 NZCV与有序FPSR独立结果，条件假时跳过输入分类并保持FPSR。FCSEL为纯位选择。新增精度/条件标志真实页故障恢复及两映射AOT测试。

100专项通过；完整4184通过/12条件跳过，完整套件含旧后端测试，不等于全新后端覆盖。14宽度形式/64控制共344,064次QEMU参考；全65,536个H位模式/64控制/3别名/4扩大形式共50,331,648次；136比较形式351,936次QEMU；另53,248次FCSEL对照独立ARM解释器。含旧用例总计59,612,124次QEMU参考，非物理ARM采样。普通数学参考新增两种半精度窄化，形式数293→295，原失败计数检查已更新并保留失败日志，未删除/跳过数值用例。native33有该唯一计数失败；native34的99专项通过后，native34b增加半精度穷举并完成最终验证。

ASan/UBSan 20,000变异IR和100,000原始ARM编码通过（其中27,830个编码被解码器接受）；跨exec缓存、>64MiB AOT、product13构建通过。23文件补丁回放及源码/产品/私有5产物摘要吻合。8合成负载5轮共80记录正确；耗时退化保留，未测动态覆盖/PMU/真实应用FPS，性能门槛未通过。

156旧入口清单55已实现/6部分/95待完成，含重叠别名，不是ISA百分比。下一步仍需FP→整数定点、剩余浮点归约/别名、整数SIMD/重排/结构-lane访存/加密、原子独占和内存模型、系统/helper边界；完整guest信号交付/sigreturn/嵌套重入、多线程/fork、全缓存生命周期、全局分配及跨应用性能。不得提前切换。

维护仓库最新报告：tests/native-backend-20261101/REPORT.floating-point.zh-CN.txt；证据、生成器、检查点、覆盖清单同目录。以下为历史记录。

## 2026-11-01T18:22:21+08:00 native32浮点补齐阶段通过；整体功能与性能门槛未完成，仍禁止切换应用

用户要求“先补齐全部功能，实现并验证通过后再切换”继续有效。新后端默认OFF，仅私有测试进程启用。实际安装运行库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，boot_completed=1；未改GPU身份/copy同步补偿、应用数据缓存，未提交/推送或部署。

当前私有候选native32库be0c8fd7a6c2d7f2565977a398af01c481d4ec1975b31ec04d1e22831afdab09，IR v15。新增标量S/D四种融合乘加（独立Ra、运算前符号处理）、标量/向量FDIV，以及所有W/X→S/D有符号/无符号整数转换和合法定点缩放。整数源显式转为V128位值，整数宽度与FP精度独立，XZR不等于SP/V31。继续使用新IR/分配/恢复原生发码，未把旧后端回退算作覆盖。

90专项通过；完整4174通过/12条件跳过。独立GNU/LLVM汇编一致后由QEMU生成参考：13种融合/除法形式特殊值立方体2,555,904次，392种整数转换形式2,408,448次；另1,863个融合编码各4输入。加上原有两组293数学形式，本版共8,572,188次参考执行核对，非物理ARM采样。新增真实页故障结果/状态恢复及AOT两次映射检查；ASan/UBSan 20,000变异IR与100,000原始ARM编码通过。跨exec缓存、>64MiB AOT、product12镜像构建通过；21文件补丁回放、源码/产品/设备私有5产物摘要匹配。README仅在构建后更新范围说明，不影响产物。镜像与候选均未安装。

8类ARM合成负载5轮交替开关80条记录正确；耗时退化保留，不代表应用帧率或动态新后端覆盖，性能门槛未通过。156旧入口清单50已实现/7部分/99待完成，含重叠别名，不是ISA百分比。后续仍需FP宽度/FP16转换、FP到整数定点、NZCV比较/条件FP、剩余SIMD/访存/加密、原子独占及内存模型、系统/helper；完整信号交付/sigreturn/嵌套重入、多线程/fork、生命周期、全局分配和跨应用性能验证。

过程：native31缺少尚未生成的oracle include导致一次构建失败，补齐私有工具后native31b完成86专项/4170全量及product11；随后native32完成上述结果。保留失败日志与两版检查点。最新报告为维护仓库内tests/native-backend-20261101/REPORT.floating-point.zh-CN.txt；证据与清单位于同一目录。以下为历史记录。

## 2026-11-01T17:41:56+08:00 native30c浮点与显式FP状态阶段通过验证；全功能仍未完成，禁止切换应用

用户要求先补齐新后端全部功能，实现并验证通过后再切换，继续有效。enable_unified_native默认OFF，只允许私有测试进程BERBERIS_UNIFIED_NATIVE=1；实际应用运行库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，boot_completed=1。未改GPU身份/copy同步补偿或应用数据缓存，未提交/推送。不能把旧后端回退算作新后端覆盖。

最终私有候选native30c库01b559b194abf5a0ea1105e859964ede420eed001be1c1d7788c7e5e15fc0688，IR v13。浮点节点有独立数值与FPSR输出，并显式消费FPCR/前一FPSR；数值死而异常标志存活时保留运算。MRS/MSR FPCR/FPSR、32位截断、跨块传递和精确内存快照已接入；验证器拒绝旧FP状态。数学发码抽为PreciseFpLane，旧/新后端共享精确数学语义，新后端自行使用统一IR、分配与恢复发码，不在运行时调用旧解释器/旧翻译器。S/D符号、比较、加减乘、SIMD FMA/FMS/索引、min/max/number/pair、sqrt、倒数/平方根估算和步进、FRINT、FCVT-to-integer及SIMD整数转FP/固定缩放接入。共有293种数学形式通过两组ARM/QEMU参考数据、3别名/16控制/128输入，共3,600,384次原生执行；不是本轮物理ARM设备采样。

原生局部数学子程序按运算形状去重，保守保存t2..t8/vr9..vr16；宿主FCSR保存在激活私有栈帧，并在后续guest访存/退出前恢复。估算表地址参与AOT符号重定位，两次映射与新进程exec实际查表均验证通过。当前优先功能，不宣称此保守保存路径已有性能优势。便携Execute对浮点算术区域在任何副作用前明确返回UnsupportedFloatingPoint，不能把宿主C++浮点当精确参考。

81专项通过；完整4165通过/12条件跳过。新增真实页故障恢复、FPCR/FPSR跨分支写入/清除/截断、死数值保留异常、共享调用保存活跃值、溢出FP状态以及AOT/fresh-exec验证。20,000 mutated IR/allocation/recovery cases and 100,000 raw ARM encodings (27534 accepted) checked under ASan/UBSan。跨exec持久缓存与>64MiB AOT独立压力通过；8类ARM负载5轮交替开关80条记录全部校验正确；计时含退化完整保存，不能当作真实应用FPS或动态新后端覆盖。product10 systemimage/vendorimage通过，19文件补丁回放、源码/产品及5个目标私有产物摘要相符，未安装。

156旧方法清单为{'implemented': 45, 'pending': 102, 'partial': 9}，含重叠别名，不是ISA完成百分比。仍需补标量融合家族、除法、S/D/FP16宽度转换、通用整数转FP/剩余固定点、NZCV浮点比较/条件FP；其余整数SIMD/重排/结构lane访存/加密，原子/独占/内存模型，syscall/helper/缓存维护；完整guest信号交付/sigreturn/嵌套/重入、FP异步/多线程/fork矩阵、全局分配与跨应用性能等。总体仍远未全功能完成；继续补齐后才能切换。

本阶段过程已保留：native28测试头文件缺失的构建失败、native28b三个旧拒绝用例仍使用已支持FMA的失败（改用真正不支持的SVC/无效编码保留检查）、native28c/29b/30/30c验证快照。最新报告tests/native-backend-20261101/REPORT.floating-point.zh-CN.txt，状态与覆盖见STATUS.txt、COVERAGE.json、ACTIVATION_GATES.json。以下为历史记录。

## 2026-11-01T17:01:17+08:00 native27整数/向量基础功能阶段通过验证；整体未完成，禁止切换应用

用户最新要求是先补齐新后端全部剩余功能，全部实现并验证后再切换任何应用。enable_unified_native继续默认OFF，仅私有测试进程通过BERBERIS_UNIFIED_NATIVE=1启用；实际应用运行库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098。GPU身份/copy同步补偿、应用数据缓存未修改，未提交/推送。不能把legacy fallback计入新后端覆盖。

native24已补整数除法/长高乘/位操作/PC地址、标量回写/pair/literal、直接间接调用返回、屏障与NZCV。59专项、4143完整回归通过；开发机自动更新重启中断的构建已重新完成，日志保留。native23缓存失效测试SIGILL定位为依赖旧解释器全局模式并越过fixture，native24改用正常stop入口验证实时槽，完整套件已通过；没有删掉或跳过测试。

最终私有native27库d4391095b61e882daf0d85484aa48789dee865a19a5deaa361460117006f2f5f，IR v10。真正V128结果进入vr9..vr23及16字节对齐的独立spill区域；标量/vector spill跨区域隔离。跨块/循环/退出/故障/待处理信号复制完整向量。SIMD B/H/S/D/Q普通偏移/索引/回写、S/D/Q pair/literal；标量/vector DUP、INS、UMOV、SMOV和局部写入/高位清零已接入。Q仍用两次有序64位访问，每次可恢复；第二次失败不发布目的/base，不撤销早先存储。目标LSX能力不足时先拒绝，未调用旧解释器代替这些新增发码。native27还拒绝DUP general保留索引编码。不是完整浮点算术实现，也尚未把Q合并为单条LSX访存。

专项71通过；完整4155通过/12条件跳过。独立解释器/IR/native三方对照、逐半访存页故障、dirty/spilled vector恢复、pending loop、AOT向量字面量/局部写入重定位和第二半故障均通过。20,000 mutated IR/allocation/recovery cases and 100,000 raw ARM encodings (27420 accepted) checked under ASan/UBSan。独立跨exec缓存及>64MiB AOT压力通过；product9 systemimage/vendorimage通过，18文件补丁回放/源码产品/设备私有文件摘要验证通过，未安装。8类ARM负载5轮开关全部校验正确，原始时间含退化记录在报告；没有本轮PMU、真实app/FPS或动态native覆盖率，性能门槛未通过。

156个旧方法清单为{'implemented': 39, 'pending': 112, 'partial': 5}，包含重叠别名，不是ISA或动态覆盖率。下一阶段：FP/向量算术、精确FPCR/FPSR/NaN/舍入/非规格化数、明确helper clobber与恢复；其余SIMD/结构和lane访存/重排/加密；原子/独占预约/内存模型；syscall/缓存维护；guest信号交付/sigreturn/嵌套/重入、多线程/fork及多应用生命周期和性能。完整全局分配/合并也仍待做。禁止子集部署。

最新报告tests/native-backend-20261101/REPORT.vector-memory.zh-CN.txt，上一阶段REPORT.integer-memory.zh-CN.txt；COVERAGE.json和ACTIVATION_GATES.json明确未完成项。源码、checkpoint-native24/25/26/27和所有历史失败/验证证据保留。以下为历史记录。

## 2026-11-01T15:57:13+08:00 native17条件/轮询/布局阶段通过验证；性能与全覆盖门槛仍未通过，未部署

用户要求完整实现、验证后才切换任何应用继续有效。enable_unified_native默认OFF，仅私有测试进程启用；实际运行库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098。GPU身份/copy同步补偿、应用数据缓存未改，未提交/推送。

私有native17库6761b96bb1961a0a6c1ec8881af5bfa810d80a6627e4229bef30d3c740420ba8。native15将内部信号轮询限于非前向边，64条guest指令上限使异步延迟有界；同步故障快照不变。native16将条件保留为kCondition语义节点（IR v5），精确SSA所有者/加减进位约定匹配才复用LBT；块入口重置，其他情况从canonical NZCV计算，直接使用已分配输入。native17安排相邻后继顺序执行，其他边复制和待处理信号状态发布移到外部控制代码；复制前捕获恢复源，遵守现有条件/跨度复用开关。

专项42通过，完整4126通过/12条件跳过；独立跨exec和>64MiB AOT通过；product6 systemimage/vendorimage构建通过但未安装。8类ARM负载5轮全部正确。native16的IR/分配ASan+UBSan 2万变异+10万编码（14030接受）通过，最终对应文件相同；native17发码由目标机测试验证。18文件补丁回放、源码/产品和设备5个私有文件摘要一致，boot=1。

成本拆解保留失败结果：同批阶段对照中，native14解析指令+15.859%、耗时+33.140%；只减少轮询的native15指令+1.487%而耗时+35.593%，没有提速；native16语义条件/直接输入后指令-8.628%、耗时+5.639%。最终native17独立五负载PMU对照：解析指令-8.747%、耗时+5.840%；RLE指令+14.165%、耗时+2.025%。第二批8负载时间分别+5.605%/+1.654%。布局降低branches事件，但剩余耗时不能仅用分支预测失败解释；流水线依赖仍待对应生成代码核实。未测游戏FPS、每帧指令成本或动态新后端覆盖率，不能把回退旧后端的稳定结果当成新后端覆盖。

性能门槛仍NOT PASSED。最新报告tests/native-backend-20261101/REPORT.control.zh-CN.txt，所有原始perf、branch、correctness日志和阶段源码快照保留。本轮没有增加guest指令类别，COVERAGE仍15实现/2部分/139待做，只是156个分派方法工作清单。下一阶段继续量化NZCV物化/条件消费依赖、寄存器/地址复制和区域出口成本，补齐整数/访存/调用边界，再FP/SIMD/原子、完整guest信号及JIT/AOT生命周期、多应用验收；全局分配/合并仍未实现。禁止子集部署或以legacy fallback冒充实现。以下为历史记录。

## 2026-11-01T15:24:08+08:00 native14标志/条件与内部边传值完成本阶段验证；整体未完成，禁止子集部署

用户要求完整实现、验证后才切换任何应用继续有效。新后端默认OFF；现有运行库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，GPU身份/copy同步补偿、应用数据缓存不变，未提交/推送。连接正常，本轮没有SSH阻塞或容器冻结。

私有native14库71c1caa0a5b1bf170efdc03b248e9b4d0a2cf44c867f432bbc773000c7e5580c。新增NZCV、带进位/扩展算术、条件选择/比较/分支、纯计算消除；算术标志保留语义到目标降级（IR v4，HWCAP控制LBT，软件路径独立验证）。内部边直接并行传值，区域内选最多半数可分配寄存器保留参数，穿过转传块；外部入口导入homes，外部出口/故障/待处理信号发布。未改写的脏块参数也参与恢复活跃期，不能读旧home。仍不是完整全局分配/合并。

专项38/38、完整4122通过/12条件跳过，独立跨exec/>64MiB AOT通过，product5镜像构建通过但未装。8个ARM合成负载5轮全部正确；ASan/UBSan2万变异IR+10万原始编码通过；18文件补丁回放和源码/产品/设备五个私有文件hash核对一致。全套多数是旧后端测试，不能宣称新后端全覆盖。

性能必须保留完整过程：native11过早展开标志位导致解析指令+99.225%、RLE+62.655%；native12恢复硬件短序列后仍+38.000%/+26.245%。native14改内部边与参数保留后，解析指令+15.8582%、elapsed+34.793%；RLE指令+26.2610%、elapsed+8.063%。PMU为5负载×3轮×100000次，固定CPU2、相邻开关交替；包含启动/预热/包装，不是纯热点或每帧数据，也没有动态新后端覆盖率。性能门槛仍未通过（解析约慢35%、RLE约慢8%），应继续分解条件融合/区域边界/内部轮询/参数转移成本；不要把正确性通过误写成性能回归已修复。原始数据在evidence/perf-native11/12/14.json，不能把首个退化数据覆盖掉。

最新报告tests/native-backend-20261101/REPORT.flags.zh-CN.txt，COVERAGE与ACTIVATION_GATES保留所有未完成门槛。剩余间接调用/返回、辅助函数边界、其余整数/访存、FP/SIMD/原子、完整guest信号/sigreturn/重入、生命周期/真实多应用性能；继续优化条件融合、区域形状、压力驱动分配。COVERAGE的156个分派方法中15已实现、2部分、139待做，仅工作清单不是ISA比例。不得以回退旧后端来冒充新后端覆盖。以下为历史记录。

## 2026-11-01T14:41:29+08:00 native9续测完成，连接阻塞解除；整体新后端仍未完成、禁止部署子集

验证机恢复，首次uptime约1分钟（非助手重启）。Android原本STOPPED，正常启动noctis原运行库会话；最终boot=1、实际库仍83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098。候选native9仍只在私有目录，SHA8ffff818444b81ba85ca6850f590083e20837e43b3304bc3a7a21373f9e34073；未换库/镜像，用户要求完整实现后再切换继续有效。

冻结归档逐文件验hash后，专项29/29通过，包含新索引符号加载故障恢复和扩展整数mapped-AOT恢复；完整4113通过/12条件跳过，独立跨exec和>64MiB AOT通过。完整回归曾停于LsxNormalFpOracleTest/296，确认整个LXC FROZEN/cgroup frozen=1，解除冻结后同一进程继续通过；没有修改休眠配置，回归总时长包含暂停，不能用于性能。上轮缺失原始日志已补下载。之前product2镜像构建/源码哈希/补丁回放仍有效；本轮未改可执行源码。

8个ARM合成负载5轮开关交替全部校验正确。首轮elapsed中位解析+28.7%、哈希+12.9%、间接调用+23.4%，同时各轮波动很大、后台应用忙，不能直接归因新后端。增加5负载×3轮×100000次PMU：解析/哈希/间接调用/指针追逐退休指令差均<0.001%，RLE+0.0203%，没有相称指令膨胀。解析再7轮×500000次：指令+0.000046%、task-clock -0.214%、elapsed -0.156%，大幅退化未重现。计数包含启动/预热/包装，不是纯热函数或每帧开销；PMU均100%运行。原始首轮和复测均保留。没有停止用户后台应用或改全局调度/频率。不能承诺应用提速，也未统计动态新后端覆盖。

tests/native-backend-20261101/REPORT.validation.zh-CN.txt、ACTIVATION_GATES.json和evidence/validation-summary.json为最新结果。COVERAGE仍有大量未完成语义；全套回归多数仍测默认旧后端，不能作为全覆盖证明。继续补齐标志/进位/条件及间接控制流、剩余整数/内存、跨块分配、FP/SIMD/原子，以及完整guest信号/生命周期和真实多应用验证；全部完成前保持默认关闭。不要继续把SSH称为当前阻塞。

保留GPU伪装/copy同步补偿、应用数据缓存，未恢复已停止的GPU调查，未提交推送。以下为历史记录。

## 2026-11-01 续作：整数扩展已构建，最终设备回归受SSH中断阻塞，仍禁止部署

用户要求完整后端实现并验证后才切换。没有安装库/镜像；上次设备核验为83d22a0a。当前产品/冻结native9库为8ffff818444b81ba85ca6850f590083e20837e43b3304bc3a7a21373f9e34073，测试364fcc7ce7387c22e661ff89f57458637e243a6779c040913170e88f7e1ef551。不是已验证可部署版本。保持默认false，仅独立进程环境开关测试。

新增统一IR/参考执行/原生发码：非标志移位ADD/SUB、逻辑运算/立即数、变量/立即移位旋转、SBFM/BFM/UBFM/EXTR、W/X MADD/MSUB、索引访存扩展/缩放与符号加载。仍无标志/带进位/完整条件分支/调用、FP/SIMD、原子等全覆盖。COVERAGE.json为156个命名Lite分派入口的工作清单，不是ISA或动态覆盖率；内联和解释器独有行为仍待审计。

RLE旧候选在0x204e58把4条前缀拆走、在CMP前返回，新增区域边界。现在遇未支持尾部拒绝整个候选。7轮100000次RLE中位：native4关878390949ns、开1051479732ns(+19.705%)、仅门槛修正native5开829111279ns(-5.610%)；大幅退化在此对照消失，但不宣称通用提速，最终native9同库开关复测仍待做。

native5专项20通过；native7 pure/IR专项21通过（含全部位域立即数组合、随机混合/别名、索引加载存储）；本机20000变异+100000原始编码(9744接受) ASan/UBSan通过。native6调用缺失汇编器接口导致编译失败已修复，日志保留。native8修正新故障测试bit11编码，native9再加扩展整数的mapped AOT恢复测试，两者构建通过但尚未执行。product2 systemimage/vendorimage通过未安装；17文件补丁回放和源码/产品身份通过。历史4104完整通过只属于native4，勿算到native9。

当前192.168.5.57 root/noctis SSH均在kex_exchange_identification之前关闭，192.168.5.22开发机正常；已向用户询问是否重启/休眠/改IP。未重启设备或修改SSH。native8传送失败，后续测试未开始。断开前通过/性能结果已观察并存resume-observed-results.json，完整设备日志待下载。恢复后先验安装身份，再传已冻结native9.tar.gz与hash（勿误用后来out），跑foundation/full、special-native9.py、workloads-native9.py，补齐原始证据后继续缺失语义。所有测试仍私有，不部署。

本轮源码/证据/续测步骤位于tests/native-backend-20261101/REPORT.continuation.zh-CN.txt；开发日志logs/native-backend-20261101/。未提交推送，GPU身份/copy补偿、应用数据缓存未改，停止的GPU调查不恢复。以下记录为历史。

## 2026-11-01 原生整数发码/恢复已私有验证，用户要求完整后端完成后才切换

未部署。设备实际运行库仍为 83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，最终 boot=1；私有 native4 候选与当前产品输出为 8a64c9e54501ae5968206b2b125062add872ecd0898dcc9cafaff34858b5870d。不要安装当前产品库/镜像：用户明确要求先达到现有后端全部支持范围，再让应用切换，不能先部署整数子集。保持默认 false，仅私有进程 BERBERIS_UNIFIED_NATIVE=1 测试。

已接块内分配/activation spill、初始整数原生发码、状态并行复制、循环 pending signal、从 IR 快照生成恢复 stub，经既有 MachineCode/FindRecoveryCode 接入 JIT 与 mapped AOT。仅支持初始 MOV/非标志 ADD-SUB/普通整数访存/B-CBZ-CBNZ，块间仍发布状态，不支持操作仍回退旧实现。未完成全整数/标志、FP/SIMD、原子/exclusive/屏障、helper/syscall/间接调用边界、完整 guest signal/sigreturn/嵌套/重入、多线程/fork及全量缓存失效验证；不能把回退当覆盖。

最终完整套件4104通过/12条件跳过，统一基础与原生专项20通过（新增8项原生/AOT）；真实PROT_NONE故障、生产恢复查询、溢出、已提交存储/失败加载、异步pending退出和mapped AOT重定位已测，但专用信号处理器不等于完整guest信号链路。跨exec、>64MiB AOT、20,000组ASan/UBSan、systemimage/vendorimage构建通过，镜像未安装。8个ARM合成负载开关交替三轮结果正确，但RLE中位耗时+22.66%，根因待定位；其他变化-1.05%至+0.25%，无帧率/全应用收益结论，也未统计逐负载新后端动态覆盖率。

初始静态依赖链接/测试命名错误已修复；native3前向分支截断失败已修复，native4通过，失败日志保留。测试开始时LXC原本停止，用原运行库正常启动了noctis会话；未替换库/镜像、未改GPU身份/copy同步补偿、数据或缓存。用户停止的GPU错误调查不恢复。源码叠加于脏树，未提交推送；17文件增量补丁回放和源码/产品哈希核验通过。

续作资料 tests/native-backend-20261101/：REPORT.zh-CN.txt、ACTIVATION_GATES.json、实现/起点、增量补丁和evidence。后续先做全指令/行为覆盖矩阵、补齐新后端语义与恢复、消除性能问题，完成真实多应用验证后才允许全局切换。开发日志 logs/native-backend-20261101/，设备私有测试目录同名。以下历史部署记录仍有效。

## 2026-10-31T22:56:41+08:00 后端成本诊断与统一 IR/恢复基础已验证，未部署

当前设备仍安装 83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098；本轮没有替换库或重启 Waydroid/游戏，Mali-G710 与 copy_sync 保留。不要把开发输出目录的 cdcd56a9 诊断候选当成已部署库。

38 个 2026-10-30 历史热点源字节重新编译：1023 ARM、100976 bytes，未加权静态膨胀24.6764倍；FP冷尾部38.90%、恢复8.09%，不是CPU时间占比。统计开关逐块机器码完全相同。Value/ExtendedValue共371次尝试含重试：短窗口308（其中空44）、收益拒绝32、控制形状14、外部入口9、寄存器压力1、接受7。压力实例11条截成5+6成功；不要把次数当运行失败率。最终固定CPU2退休指令微基准 e8ecc 19 ARM仍361.00655 host/call，与部署版一致，含调用壳，不是全游戏每帧/FPS。

新增 optimizing_translator 测试专用静态模块：有类型块参数SSA、入口/回边/合流、访存效果token、执行前快照、Verify与参考Execute；初始只支持MOVN/Z/K、非标志ADD/SUB、普通标量load/store和B/CBZ/CBNZ。不支持指令整区拒绝。恢复映射有home/GPR/vector/activation spill/constant、代码版本/host范围/guest PC，先收集再提交、错误映射不部分恢复。尚无spill分配器、原生发码、ucontext/信号接线或代码寿命协议，未进入游戏调度/JIT/AOT。模块README详细限定边界，勿直接启用生产。

最终完整回归4096通过/12条件跳过；跨exec缓存、>64MiB AOT单独通过；20,000组变异输入ASan+UBSan通过；systemimage/vendorimage构建通过但未安装。新增16测试已由现有TEST_MAPPING整体覆盖。增量补丁回放15文件hash一致。首次诊断编译的局部变量作用域错误已修复；本机sanitizer首次SDK链接不配已用命令级配套SDK解决，保留记录。

源码叠加于已有脏工作树，未提交或推送。报告、增量补丁、manifest、源/起点的所改文件和证据保存在 tests/backend-foundation-20261031/；构建logs/backend-foundation-20261031/，设备私有测试目录同名。下一步是活跃性/参数裁剪、显式寄存器约束和spill分配器，再接原生恢复、最后扩展混合FP/SIMD与统一JIT/AOT。用户已停止GPU错误调查，勿恢复该工作。以下部署记录仍有效。

## 2026-10-31T21:14:39+0800 向量加载、FP检查与标量转换去重已部署（83d22a0a）

当前 libberberis_arm64.so SHA256 83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098，替换 1206d54d。只换库并正常重启 noctis Waydroid；宿主未重启。Mali-G710、copy_sync、之前调用包装/FP/AOT优化、应用数据/缓存、186包UID、其他覆盖文件、配置与运行属性核验保留。用户此前已停止GPU fault调查，勿恢复该工作。

完整 Q 加载通过 LSX 临时寄存器接入缓存，保留累加器；配对加载全部成功才提交，恢复快照包含此前脏状态。Q存储从缓存取数。S 浮点批量检查只对未改写且此前已验证的完整向量尝试有效位复用，共享常量；慢路径返回清有效位并通过共享恢复函数重建常量。Q加载使旧D检查失效。FCVTZS/FCVTZU W,S 冷路径按signed/unsigned共享，未泛化到所有标量转换。

固定CPU2交替测量：真实 e8ecc 19条ARM热点指令/调用 407.007->361.007，CPU时间 -52.44%；连续32个FMA指令 -27.80%，CPU时间 -10.90%。标量样本字节 11936->4380，静态膨胀 93.25->34.22倍；热路径退休指令不变。向量样本字节 6232->6200。以上是特定区域微基准，不是游戏平均膨胀或同场景FPS。

最终完整回归4080通过/12条件跳过；独立跨exec缓存、超过64MiB AOT、8个ARM工作负载与安装后8工作负载通过。常规systemimage/vendorimage构建通过，镜像未安装。新测试覆盖所有16种对齐、跨页加载/存储失败、脏状态、S/D检查失效、混合转换。初次完整回归三项仅因旧测试硬编码两次64位Q加载而失败；更新故障点数量并保留全部半区故障注入后通过，失败日志保留。既有ARM参考来自GNU/LLVM+QEMU，不宣称本轮重新采集原生ARM真机oracle。

备份 /var/lib/waydroid/deploy-backups/20261031-vector-fp-optimization/；原库和停机覆盖归档已下载Mac并SHA核验。回滚必须正常停noctis会话、确认LXC STOPPED，再运行该目录rollback.py，恢复1206d54d，正常启动并恢复properties-at-deploy.txt临时属性。不要使用10月30日脚本回滚本轮。

详情、增量补丁、manifest、回归/部署助手在维护仓库 tests/vector-fp-optimization-20261031/；开发机 logs/vector-fp-optimization-20261031/，设备私有测试目录同名。源码叠加于之前脏工作树，未提交或推送。以下为历史记录。

## 2026-10-30 22:30 三处热点优化已部署（1206d54d）

当前libberberis_arm64.so SHA256 1206d54df435b85a64c709a1f136f495b27ca7ed1a29c002da715e4c7ac6ec27，替换32100781。仅换库并正常重启Waydroid一次；保留Mali-G710、copy_sync、调用包装、FP精确零/兼容体去重、紧凑AOT，以及现有应用数据/缓存/属性/其他覆盖文件。宿主未重启。未提交或推送源码。

无移位CMP/CMN接入值分配，硬件LBT比较省去丢弃的算术结果；无回写完整Q向量load/store通过脏状态发布与恢复快照桥接FP环境，保留单条FP片段，同源操作数分类去重；统一解码的FCVTZS/FCVTZU W,S接入专门路径，普通范围用整数尾数/指数移位与IXC判断，特殊值保留原兼容处理。不改变GPU同步补偿或访存语义。

固定CPU2、PMU实际退休指令、相同输入、新旧交替：libMmoron e8ecc去末尾BL的19条ARM为452.007->407.007宿主指令/调用（-9.96%，CPU时间-17.60%）；搜索256次不匹配12150.007->8815.007（-27.45%，CPU时间-33.05%）；32次观测到的FCVTZU为1487.007->687.007（-53.80%，CPU时间-79.09%）。含相同入口/循环开销，不是整游戏每帧收益；向量块静态体积略增6188->6232。8个ARM工作负载校验通过；hash首次+4.52%，回HOME延长12轮复测+1.74%，保留小幅回退，不宣称全项变快。没有同场景FPS对照。

最终candidate5完整回归4078通过/12条件跳过、独立跨exec缓存/>64MiB AOT、systemimage/vendorimage构建通过（镜像未安装）。完整回归首次缓存并发用例written=0失败，缓存代码未改；独立新旧各30次与随后完整重跑通过。失败记录保留，非阻塞入队时序是可能解释，非已证明根因。硬件FCVT+FCSR保存恢复版本CPU时间退化，未部署，最终改纯整数。ARM参考包括既有GNU/LLVM+QEMU oracle，不能称本轮重新采集原生ARM真机参考。

安装后8个ARM工作负载通过；186包/UID、GPU层、配置、临时/持久属性和其他overlay核验保留。原神启动映射与画面快照见报告。用户此前已停止GPU fault调查，勿恢复该工作。

备份 /var/lib/waydroid/deploy-backups/20261030-hotpath-optimization/；旧库及停机overlay归档已下载校验。回滚先正常停止noctis会话并确认LXC STOPPED，再运行该目录rollback.py，恢复32100781，正常启动并恢复properties-at-deploy.txt中的临时属性；不要用旧脚本回滚到cb56a70f。

详细报告/增量补丁/manifest在维护仓库tests/hotpath-optimization-20261030/；开发机构建logs/hotpath-optimization-20261030/，设备私有测试目录同名。以下为历史记录。

## 2026-10-30 20:53 浮点兼容体去重和紧凑AOT引用已部署

当前运行库SHA256 321007815a8b2ceb000eade5c68376f85e3f5f27bb47a1ead05ca64944e6be8b，替换cb56a70f…。仅更新libberberis_arm64.so；保留上一轮调用包装/精确零优化、Mali-G710身份和copy_sync。

indexed FP慢入口把所选分量按位移至lane0，兼容体复用键规范化element；其余语义键和快速路径保留。AOT symbolic模式直接发射两条PC-relative加载占位，PatchBinding/loader同步使用8字节；正常JIT仍保留原四指令引用协议。未事后删除指令，标签/恢复点从生成时正确；负向页偏移改显式有符号计算。旧缓存按runtime Build ID失配重建，未清缓存。

64条ARM的真实FP块：48880 -> 30720字节（AOT，-37.15%，JIT30784）。四个实际依赖库75827个单元，代码合计22465768 -> 18639848（-17.03%，各库-15.71%～-19.59%）；不是原神主库全量统计。新增原生ARM486720次oracle新旧均通过，完整套件4074通过/11条件跳过，跨exec和>64MiB AOT通过，最终product2系统镜像构建成功但未安装镜像。五轮FP输入集整体CPU时间-10.78%（含翻译/校验）；八ARM工作负载-0.294%～+0.536%。没有同场景游戏FPS对照。

正常重启Waydroid一次，宿主未重启，186包/UID、其他覆盖文件、配置和属性保留。安装后8个ARM工作负载通过。20:58原神PID3203映射新库、Radeon与双Vulkan层，POST_COPY确认；显示登录场景，crash buffer为空，仅为启动快照。用户已停止GPU fault调查，勿自行恢复该工作。

备份 /var/lib/waydroid/deploy-backups/20261030-code-density/；原库及停机overlay已下载校验。回滚先正常停止noctis会话并确认LXC STOPPED，再root运行该目录rollback.py，恢复cb56a70f，随后正常启动并核对properties-at-deploy.txt。不要用上一轮脚本回退至7f683fc4。

详细报告/增量补丁/oracle/验证助手在维护仓库 tests/code-density-20261030/；开发机 logs/code-density-20261030/ 保留冻结产物和构建；设备私有测试目录同名。candidate初次编译拦截memcpy旧16字节长度，candidate2负向位移测试失败，已修复；最终接受candidate3与product2。源码未提交或推送。以下为历史记录。

## 2026-10-30 本机调用包装与浮点精确零慢路径优化已部署

19:42 CST 仅替换 libberberis_arm64.so，当前 SHA256 cb56a70f26764453d2bf2a4564828c0314a380e5b52156433a0fd127dce8ddd8，旧版7f683fc4…。入口仍逐次查询实际信号掩码，只绕过只读查询的sigchain额外转发；故障时保留原sigprocmask恢复。浮点结果为精确零时避免保守tiny慢路径，保留真实下溢、非零tiny和最小正规数边界及舍入/FPSR语义。

独立交替微基准：包装耗时降低15.45%～16.28%；FZ开启且含精确零的indexed FMUL区域耗时降低84.41%，其余三个浮点对照变化在1%内。八个ARM工作负载五轮长测变化−1.02%～+0.76%。这些不是游戏FPS增幅；尚无同场景帧率对照。完整套件4071通过、11条件跳过；真实ARM oracle 75712次执行、真实sigchain、跨exec、大AOT、安装后8工作负载均通过；systemimage/vendorimage构建通过，未安装镜像。

186包/UID、其余覆盖文件、配置/属性、GPU身份和copy_sync保留，宿主未重启。19:44原神PID1718映射新库、Radeon驱动及双Vulkan层；POST_COPY确认同步补偿仍执行。启动时crash为空，不能推断长期稳定性。当前游戏检查停在“点击进入”画面。旧AOT/JIT按既有版本机制重建，没有清缓存。

回滚：正常停止noctis Waydroid会话并确认LXC STOPPED后，以root执行 /var/lib/waydroid/deploy-backups/20261030-cpu-optimization/rollback.py，仅恢复旧运行库，随后正常启动并核对备份属性。旧库及停机overlay备份已下载并校验。用户已停止GPU fault调查，本轮未恢复该工作。

详细报告、增量补丁、ARM oracle与基准助手保存在维护仓库 tests/cpu-optimization-20261030/。测试原始记录在 /home/noctis/aosp-la64/logs/cpu-optimization-20261030/ 与设备私有测试目录；源码叠加于既有未提交改动，未提交或推送。以下为历史记录。

## 2026-10-26 ASTC 非4x4 mip 修复已部署；原神画面待用户确认

当前 Radeon Vulkan 驱动 SHA-256 `89d9d8863fc08e31bb85ae5acb9cbdf874de6ee5238ac752d910b4b52fd3a01a`，替换 `84b759d9…`。Mesa 版本仍为26.1.6；只替换驱动文件，未部署镜像。gfx6_compute_surface 的 compressed 判断遗漏非4x4 ASTC，导致非零mip的basePitch未从块数换回像素，再被addrlib除以块宽；候选将其纳入压缩格式路径，同时遵循对应bpp/DCC参数。

相同构建配置的新旧库独立保存，64项双架构交替矩阵中候选32项全通过，原版24项通过/8项大6x6与8x8 mip链按预期失败。level0字节正确，错误在level1。44项补充几何/深度/计算/间接绘制与mip0控制全部通过；无新增GPU fault/reset/OOM。安装后8项双架构关键用例通过，boot=1；186包/UID、其他overlay、配置文件摘要、运行属性、安全设置和宿主boot ID核验一致。原神进程已映射新驱动，继续Vulkan；用户自行观察画面，不能宣称黑块/材质错误/历史GPU写零地址已解决，未测FPS。保留ARM/Mali-G710标识和全部应用数据。

旧库、停机overlay/配置备份已下载Mac并逐项SHA校验。回滚：正常停止noctis Waydroid会话并确认STOPPED后，以root执行 `/var/lib/waydroid/deploy-backups/20261026-astc-isolated/rollback.py`，仅恢复旧驱动，之后正常启动noctis会话。不要用10月25日的“移除新增驱动”脚本回滚本轮。

证据：`logs/vulkan-render-20261025/resume-20261026/REPORT.txt`、matrix.json、extra.json、installed-state.json。设备同名备份根 `20261026-astc-isolated/`；维护仓库 `tests/astc-mip-20261026/` 保存源码、回归与部署助手。BoardConfig的mesa-clc/precomp选择改auto（当前驱动组合无需外部工具）；私有Python依赖通过用户Python3.12 .pth引用。常规vulkan.radeon、systemimage和vendorimage构建通过（product-build.exit=0，product-build-bounded.log）；未裁剪驱动SHA d16c0191…与隔离候选逐字节一致，按同一strip参数归一后仍为89d9d886…。Soong额外裁剪的产品驱动SHA为8da976b4…，未部署镜像/该裁剪产物；设备保留已测候选。初始依赖失败/中断日志不是最终结果。Mesa内层Ninja不继承外层-j8，已在android/mesa3d_cross.mk增加默认8任务上限（MESA3D_NINJA_JOBS），当前常规验收日志为product-build-bounded.log。源码未提交/推送。


## 2026-10-25T19:15:56+0800 Radeon Vulkan 驱动链路已部署

修复 device.mk 未给 LoongArch 产品安装 vulkan.radeon 的分支遗漏；Mesa 本身已构建 AMD 驱动。19:09:02 仅新增 vendor/lib64/hw/vulkan.radeon.so，SHA 84b759d96031412f9da6e583ff4859185c7ea9a3f1f472f60cf6a98f08110192。Berberis 7f683fc4…、HWC 37ae5e3b… 和其他 overlays 均未变。

安装后 cmd gpu vkjson 从空设备变为一个 RADV POLARIS10（报告 Vulkan 1.4.354 / Mesa 26.1.6）。LA64 和 ARM64→LA64 同源独立程序各三次通过，每次 8×4096 GPU 计算结果逐项校验；两个 ABI 的 APK 均通过计算和 60 帧 Android swapchain clear/present。不是全量 Vulkan 一致性或游戏性能测试。部署前双 ABI 私有计算和 LA64 APK 窗口已通过；ARM64 APK 初始安装停滞，取消本轮会话，重启后安装及窗口测试通过，没有关闭验证器。

186 个原包/UID、数据、配置文件摘要、GPU 标识、多窗口和 AOT/JIT 属性保留。SELinux Disabled、fs-verity 默认 auto，宿主未重启。仅正常重启一次 Waydroid，最终 boot=1、broker running；crash buffer 为空，未见 GPU reset/OOM。两个测试 APK 和私有 staging 已清理。

原神并未自动切换 Vulkan：19:14:46/19:15:04 明确记录 set vulkan allow: False，报告 OpenGL ES 3.2。只读检查四个 Java 启动类未找到标准 unity 命令行参数转发，存在动态热补丁；原生引擎/服务端选择规则未还原。没有改 APK、游戏配置或 GPU 标识。19:13:08 旧游戏 PID 3231 收到 SIGKILL，来源未确定；后续 PID 4984 运行，不能宣称历史退出问题已修复。

停机 overlay/配置备份已下载校验。回滚：停止 noctis 会话，确认 STOPPED，再以 root 运行 /var/lib/waydroid/deploy-backups/20261025-vulkan/rollback.py，仅移除摘要匹配的新增驱动，随后正常启动。不是全量应用数据备份。构建和 systemimage/vendorimage 验证通过，未部署镜像，源码未提交/推送。

详见 [Vulkan 修复与验证](lineage-waydroid-loongarch64/docs/WAYDROID_VULKAN_20261025.zh-CN.md)；证据 logs/vulkan-20261025/，可复现助手 tests/vulkan-20261025/。以下为历史记录。


## 2026-10-25T15:36:05+0800 Waydroid 窗口关闭回调修复已部署

当前 HWC `37ae5e3b927e4dbfb79e185d46a696a9ea31c44de7940b0e1bf17451a8a641a3`，替换 067f7942b0b1…。翻译运行库仍为 `7f683fc487ca3a3579c43c4d5d4166568bca6c9e1a1c4c658bf2bc9e0ab6ac00`，没有回退 AOT/JIT。15:09 窗口关闭回调崩溃后图形服务与 Android 核心进程曾重启；先前 15:01 的崩溃为空仅是当时验收快照，不代表之后持续稳定。

已修复 XDG 关闭回调跨任务移除调用后继续使用已销毁 window 的缺陷：display 稳定 userdata、协议对象登记表、锁内撤销窗口、锁外 Android 通知；迟到回调安全退出，同名新窗口不被旧回调删除。保留独立 configure 队列与既有多窗口几何功能。

18 项相关测试通过，新增 4 项再经 ASan/UBSan 通过；组件及镜像构建通过，仅部署 HWC。按开始菜单 Exec=waydroid 与 KWin 关闭请求完成 8 轮主界面/设置交替重开，核心 PID 不变、无新增崩溃。另一次主动 FROZEN→菜单唤醒→RUNNING 验证通过；35 秒正常关闭等待没有自动进入冻结，不能写成自动冻结已复现。

186 个包/UID、应用数据、其他 overlay、配置、多窗口和翻译器属性保留，SELinux Disabled、fs-verity auto、宿主 boot ID 未变。备份原 HWC、停机 overlay/配置、原崩溃证据并下载校验。回滚：停止 noctis 会话确认 STOPPED 后运行 `/var/lib/waydroid/deploy-backups/20261025-window-close/rollback.py`，只恢复旧 HWC；旧版仍有本次关闭缺陷。

见 [窗口关闭修复与验证](lineage-waydroid-loongarch64/docs/WAYDROID_WINDOW_CLOSE_20261025.zh-CN.md)。证据 logs/window-close-20261025/；补丁/复现助手 tests/window-close-20261025/。旧 seamless validated-artifacts.json 是 10 月 10 日历史集合，当前 HWC 以本节为准。未全面重写其他窗口或 DMA-BUF 生命周期，未把每次图形故障都归为同一根因；源码未提交/推送。以下为历史记录。

## 2026-10-25T15:01:12+0800 预安装排序已移到后台并部署

当前运行库 SHA-256 `7f683fc487ca3a3579c43c4d5d4166568bca6c9e1a1c4c658bf2bc9e0ab6ac00`，替换 e7f9bbfecce630…。前台仅持有不可变目录并去重入队，后台遍历和排序，提交前复核来源/内容/映射代际。逐记录和发布校验保留；旧任务只撤销仍匹配的旧证明，不删除新代际任务。开启 install_ahead 时需求未命中继续 JIT，不主动等目录/磁盘/排序；有效驻留命中仍复用。

真实 131072 条记录、七轮单请求/八线程对照：前台请求中位 24.269→0.259 ms；八线程最慢请求 24.982→0.736 ms。排序仍在后台执行，每轮一次；此为旧持久化缓存预安装路径的调度夹具，不代表全部启动时间或游戏 FPS。正常运行不启用测量。

五项屏障并发/失效测试、4068 项完整原生测试、跨 exec、大 AOT、私有 UID/内容/包代际失效均通过；八 ARM64 程序三轮对照通过 3% 门槛，安装后再次验证。构建策略及镜像通过，仅部署运行库。保留原 native bridge 优化，异常恢复/fork 保留，返回缓存默认关闭。

已停机备份组件、overlay/配置、系统元数据及旧 JIT 缓存并下载校验；不是全量应用数据镜像。186 包/UID、应用数据及原配置保留，SELinux Disabled、fs-verity 默认 auto、monitor=0、memory=64 MiB/disk=128 MiB/install_ahead=1 未变；宿主未重启。新构建身份按原机制使旧产物重建，未清空数据。

回滚：停止 noctis 会话确认 STOPPED 后，运行 `/var/lib/waydroid/deploy-backups/20261025-async-preinstall/rollback.py` 仅恢复 e7f9 运行库。详见 [后台排序验证](lineage-waydroid-loongarch64/docs/BERBERIS_ASYNC_PREINSTALL_20261025.zh-CN.md)。证据 logs/async-preinstall-20261025/；助手 tests/async-preinstall-20261025/。保留原未提交修改，未提交/推送。以下为历史记录。

## 2026-10-25T14:08:17+0800 Native bridge 多目标缓存已部署

当前运行库 SHA-256 `e7f9bbfecce630f29d2f3e6c04813ed9adf4ddc3ab4d987d41d12b78bb95ea9e`，替换 975c3bb356d68…。每线程 64 槽、完整 PC/注册代际校验，冲突回退原注册锁及查表；重注册使跨线程缓存失效。异常恢复、信号掩码、fork 锁顺序保留，返回缓存仍默认关闭。

三次交替对照、每次七轮：16 目标轮换约 299.38→209.45 ns/次（-30.04%），单目标约 223.36→209.42 ns（-6.24%）；仅宿主 C++ 调用边界，不代表游戏 FPS。八个 ARM64 程序三轮对照稳态约 -0.27%～+0.25%，通过 3% 门槛。

实际持久化缓存 131072 条记录测量：单线程 LoadForExecution 中位 24.20 ms，其中排序 22.19 ms；八线程最慢调用 24.86 ms。每实例只排序一次。此为旧持久化缓存预安装路径，不是系统文件映射 AOT 加载器；测量选项默认关闭，无新增逐调用日志。后台排序仍待设计与验证。

完整原生套件 4063 通过；跨 exec、大 AOT、私有 UID/内容/包代际失效、新增重注册/线程/冲突/fork 测试通过。运行库/测试/AOT 工具、策略和镜像构建通过；只部署运行库，其他组件与安全策略未替换。安装后八程序、smoke 和系统 broker 授权/拒绝通过。

停机备份组件、overlay/配置、系统元数据及旧 JIT 缓存，已下载校验；不是完整应用数据镜像。186 包/UID、应用数据、配置保留，SELinux Disabled、fs-verity 默认 auto、monitor=0、memory=64 MiB、disk=128 MiB 等设置未变，宿主未重启。新构建身份使旧产物按原机制重新生成，未清空数据/缓存。

回滚：先停止 noctis 会话并确认 STOPPED，再运行 `/var/lib/waydroid/deploy-backups/20261025-native-bridge/rollback.py`，仅恢复旧 975 运行库。详见 [多目标缓存与等待测量](lineage-waydroid-loongarch64/docs/BERBERIS_NATIVE_BRIDGE_20261025.zh-CN.md)。证据 logs/native-bridge-20261025/；辅助脚本 tests/native-bridge-20261025/。原有修改保留，未提交/推送。以下为历史版本记录。

## 2026-10-25 10:55 持久化缓存预安装排序优化已部署

当前运行库 SHA-256 `975c3bb356d68c92f2da428caf05e39627b36c1ee52c0037127335590079c9d1`，替换 c867874936a37…。以旧版匹配符号还原启动采样调用者，确认 QueueModule 排序比较器重复查询 startup_rank。改为每个候选只查一次，整数排名排序；无启动历史直接保留原序。保持稳定顺序、原有 K=16384 和所有内容/身份/UID/代际校验。

独立七轮测试：有历史 16384 候选排序 CPU 中位数 37.88→2.68 ms（-92.93%）；十组场景均改善。仅代表排序阶段，未测得游戏 FPS 改善。native bridge 已拆分成本并验证真实故障、嵌套调用、信号掩码恢复；生产异常路径未改。返回缓存实验仍默认关闭。

全套 4060 通过、9 条件跳过；跨 exec、>64 MiB AOT、私有库 UID/内容/包代际、两类基准通过。八个 ARM64 程序新旧对照通过 3% 回退门槛，安装后系统默认运行库再跑八程序及 smoke 全通过。运行库、AOT 工具、策略、镜像构建通过；只安装运行库，没有安装镜像/SystemUI/策略。broker/worker 二进制未变。

离线备份原组件、overlay、系统元数据、24 个应用旧 JIT 缓存，已下载 Mac 并逐一验证摘要；不是完整应用数据镜像，可再生 AOT 仓库未整体归档。停止会话后替换库并重启，186 个包/UID、应用数据及原配置保留；SELinux Disabled、fs-verity 默认 auto，monitor=0、memory=64 MiB、disk=128 MiB 等原属性未变。最终 boot=1、broker running、管理组件常驻、crash 缓冲为空，宿主未重启。

新构建/配置身份使旧翻译产物失配后按原机制重新生成，未手动清空仓库。备份及回滚脚本：`/var/lib/waydroid/deploy-backups/20261025-bridge-cache/rollback.py`。先正常停止 noctis 会话，确认 STOPPED 后运行，仅恢复 c867 旧库，不覆盖应用数据或缓存。

详见 [排序优化与 native bridge 成本报告](lineage-waydroid-loongarch64/docs/BERBERIS_BRIDGE_CACHE_20261025.zh-CN.md)。原始证据：logs/bridge-cache-20261025/；可复现辅助脚本与增量补丁：tests/bridge-cache-20261025/。保留原未提交修改，未提交/推送。以下记录为历史状态，本节为当前运行库版本；既有窗口兼容问题未在本轮处理。

## 2026-10-24 19:30 Waydroid 视频窗口尺寸处理；原系统组件保留

现场哔哩哔哩窗口 1354×761 包含 54 像素标题栏，固定 16:9 播放器高762，
内容容器只有707，导致底部裁切。新增 `scripts/fit-waydroid-content.py` 根据当前
caption Insets 与内容比例调整为1354×816，并用 KWin 工作区校正宿主位置及活跃
窗口焦点。54→72→54 像素标题栏、边缘像素、底部点击、重复执行不累加均通过。
这是按需窗口调整，不锁定后续自由缩放；手动压低窗口后可重新执行。

SystemUI/appBounds 实验已回滚，七个 framework 文件精确恢复到本轮开始前状态；
当前 SystemUI 仍 `f0b22de6c65cf…`，Berberis 仍 `c867874936a37…`。不要部署本轮
中间 SystemUI build output。186 个原包/UID、数据、全局 DPI、多窗口设置及原翻译
属性保留，两个测试包已移除。宿主未重启，Waydroid 曾为实验重启，现 session/LXC
运行、boot=1。启动期间记录过 Bili ANR/焦点问题，不宣称已修复这些稳定性问题。

详见 [动态标题栏与窗口尺寸记录](lineage-waydroid-loongarch64/docs/SEAMLESS_CAPTION_METRICS_20261024.md)。备份保留在设备
`/var/lib/waydroid/deploy-backups/20261024-caption-insets/`，证据在工作区
`logs/seamless-caption-20261024/`。改动未提交/推送。此前正式运行库记录继续有效。

## 2026-10-24 18:11 返回缓存实验完成；性能不达标，未部署

已实现每线程 16 B 的 RET 调度目录缓存，实时验证目标并读取当前入口；
默认关闭（BERBERIS_RETURN_CACHE=1 才启用），AOT/JIT 选项与配置失效统一。
这不是配对返回栈，也未利用硬件返回预测器。七轮延长基准：单一热点返回耗时
+2.28%，另外三种场景约持平，因此否决默认部署，不以功能测试通过代替性能收益。

完整回归两版各 4057 通过；最终 7 条件跳过，大 AOT、跨 exec、私有 UID/内容/
包代际及新增八项异常测试另行通过。最终源码/构建为实验库 b8c3dff4d358…，
**设备仍是 c867874936a37eec3eee5d7693bd0ee1d8b091cc1afc76c4d88e282001e3734f**。
源码布局/选项改变意味着未来安装实验版本会使旧配置产物失配；本轮未安装。

没有重启 Waydroid或替换系统组件；186 个包/UID、数据、配置及所有原属性保留，
SELinux Disabled、fs-verity auto，boot=1、broker running、crash 缓冲为空。
已采集新版原神启动流程 CPU 样本，但没有同场景 FPS 对比；不能把实验当游戏提速。
初始组件备份已下载校验；因否决部署未做停机归档。本轮没有设备回滚动作。

详见 [返回缓存实验报告](lineage-waydroid-loongarch64/docs/BERBERIS_RETURN_CACHE_20261024.zh-CN.md)。源码增量与证据：
logs/return-cache-20261024/；可复现测试：tests/return-cache-20261024/。
保留原有未提交改动，未提交/推送。不要运行旧实验部署草稿（已设拒绝执行保护）。
以下正式部署记录继续有效。

## 2026-10-24 16:33 AOT 映射查询与 JIT 增量持久化已部署

当前运行库 SHA-256 `c867874936a37eec3eee5d7693bd0ee1d8b091cc1afc76c4d88e282001e3734f`。
模块加载/映射变化接入来源提示，AOT 前台用 PROCMAP_QUERY 核验当前 VMA，
保留内容、FD 和代际校验；不支持 ioctl 时安全回退到原文本扫描。
旧 JIT 小批更新追加完整校验段，最多 64 段后合并，磁盘配额继续生效。
旧单段可读；旧运行库遇到新多段可安全退回 JIT。

按用户要求使用合成程序替代原神场景比较。三轮中位数：12,000 条额外映射、
512 次来源识别 CPU 时间 5,198.322 ms → 4.717 ms；256 条持续 JIT 更新的
分片写入 17,291,551 B → 1,326,258 B（-92.33%），内核 write_bytes -88.07%。
缓存维护 CPU -10.83%，但读系统调用增加，详见报告；不代表游戏帧率提升。
全套 4049 通过、6 条件跳过；跨 exec、>64 MiB AOT、两类基准另行通过，
私有库冷 JIT/暖 AOT、UID/内容/包代际失效集成通过。运行库、策略、镜像构建通过。

本次只部署运行库，broker/worker 二进制与旧版相同。boot=1、broker running、
管理组件常驻、安装后 ARM64 smoke 通过，实际系统服务 UID 授权/拒绝验证通过。
186 个包/UID、应用数据和原设置保留；SELinux 仍 Disabled，fs-verity auto 默认，
monitor=0、memory=64 MiB、disk=128 MiB、install_ahead=1、多窗口配置未变。
宿主机未重启，部署后崩溃日志为空。Enforcing 设备运行仍未实测。

备份与回滚：`/var/lib/waydroid/deploy-backups/20261024-aot-fastpath/rollback.py`。
停止 noctis 会话后执行，仅恢复上版 `70717ce5d177…`；不会覆盖应用数据/缓存。
组件、overlay、系统元数据及 23 个应用翻译缓存已离线归档并在 Mac 下载核对摘要；
不等同完整应用数据镜像。详见 [实现与部署报告](lineage-waydroid-loongarch64/docs/BERBERIS_AOT_FASTPATH_20261024.zh-CN.md)。
源码增量/原始证据在 `logs/aot-fastpath-20261024/`；设备专用测试助手及增量补丁
保存在集成仓库 `tests/aot-fastpath-20261024/`。原有未提交修改保留，未提交/推送。
以下旧部署摘要、原神状态和性能数字保留为历史记录。

## 2026-10-24 14:31 私有缓存库自动 AOT 已部署并验证

当前运行库 SHA-256 `70717ce5d1773e955ecd3730ae3cd88e4e2e883ea60e06e6b939f9df7aabf769`。
本次仅替换运行库，已有 broker/worker 自动使用新实现。应用私有目录的稳定 ARM64 ELF
在首次翻译查找时自动发现：冷执行 JIT，后台稳定快照并编译，之后复用 AOT。
按完整 UID 和已安装来源代际隔离，内容变化失效，路径/inode 改变后可按内容复用。

YouTube 私有 cache 中的 libcronet 和 libavif_android 已有实际 AOT RX 映射，源摘要匹配；
共观察到十个真实进程映射私有 AOT。14:31 仓库有 29 个私有产物、约 1.11 GiB，
旧缓存 64 MiB 配置不限制新 AOT 仓库总容量。尚无磁盘压力 LRU；持续自修改仍走 JIT。
完整原生套件 4043 通过、5 条件跳过，旧跨 exec 单独通过；私有冷暖执行、UID 隔离、
内容更新、路径复用、重启持久化、安装代际/UID 重用失效均通过端到端测试。

Waydroid RUNNING、boot=1、broker running、管理组件常驻；186 个原包/UID、应用数据、
原配置和多窗口保留。SELinux 保持 Disabled，fs-verity 默认 auto，崩溃缓冲区为空。
静态 SELinux 和镜像构建通过，未部署新策略/镜像，Enforcing 端到端仍未验证。
工作进程使用 2 GiB RLIMIT_DATA，避免 RLIMIT_AS 阻止 Android CFI 地址预留。

本次备份/回滚：`/var/lib/waydroid/deploy-backups/20261024-private-aot/rollback.py`。
停止 noctis 会话后运行，只恢复上版 `fb886824abb5…`，保留服务、应用数据和缓存。
离线组件/overlay/系统元数据归档已下载校验；不等同完整应用数据镜像。
详见 [私有库部署报告](lineage-waydroid-loongarch64/docs/BERBERIS_PRIVATE_AOT_20261024.zh-CN.md)，源码增量和证据在
`logs/private-aot-20261024/`。原有未提交修改保留，未提交/推送。
以下旧库与“私有缓存仍可能 JIT”的描述属于历史状态，以本节及报告边界为准。

## 2026-10-24 13:38 系统 AOT/JIT 已部署并真机验证

当前运行库 SHA-256 `fb886824abb5ca6bd0edb98907e4c7686d56c9273f0817968202a75ff23c8cfb`。
通过 overlay 部署运行库、broker/worker、管理 APK、权限清单和 init 服务，未替换镜像或安全策略。
SELinux 保持 Disabled，fs-verity 保持默认 auto，根文件系统不支持时正常降级。
Waydroid RUNNING、boot=1、broker running，185 个原包及 UID 和现有数据/配置保留。
QQ 主/服务进程和金铲铲主/服务进程均观察到 AOT RX 文件映射；当前崩溃缓冲区为空。
包管理组件 PERSISTENT，周期核对刷新 1,457 条来源（162 UID）。

部署验收发现并修复首次 Zygote fork 早于缓存初始化导致 AOT 永久回退的问题：
共享 fork 回调提前至运行库加载时注册，保留原锁顺序、PID 保护和 raw clone 钩子。
新回归修复前失败/修复后通过；完整套件 4039 通过、5 条件跳过，旧跨 exec 另行通过；
安装库私有 broker 下冷 JIT/暖 AOT 各输出 AOTOK，暖进程 6 次 AOT 命中。
原生组件、策略静态检查与 systemimage/vendorimage 构建通过。源码原有未提交修改保留，未提交/推送。

备份与可执行回滚：`/var/lib/waydroid/deploy-backups/20261024-system-aot/rollback.py`；
先停止 noctis 会话，脚本恢复原库 `5f5be52ae9d6…` 并移除新增组件，保留应用数据与缓存。
部署前备份 overlay/配置/系统元数据并下载校验；不等同完整应用数据镜像。
保留多窗口、旧缓存 64 MiB/ahead=1/monitor=0；64 MiB 不限制新的文件映射 AOT 总容量。

详见 [部署报告](lineage-waydroid-loongarch64/docs/BERBERIS_AOT_DEPLOY_20261024.zh-CN.md)，完整证据和冻结组件在
`logs/aot-deploy-20261024/`。部分 APK 库先解压到应用 cache 的路径仍可能走 JIT；
本轮未做性能对照，未切换安全模式，Enforcing 端到端未验证。
本轮测试 APK 安装受 Play Protect 阻塞，已撤销本轮 session，未关闭验证器；
安装/升级/卸载全流程证据沿用上一轮。本次实测来源核对及生产服务读取。

以下“未正式部署”和旧库记录均为历史状态，以本节为准。

Last deployment verification: 2026-10-25T15:36:05+0800

Read this file before operating the project's LoongArch64 test device. It describes this local development environment, not a generic end-user installation.

For current work and remaining tasks, read
[`lineage-waydroid-loongarch64/docs/WORKSPACE_HANDOFF.md`](lineage-waydroid-loongarch64/docs/WORKSPACE_HANDOFF.md).

## Current Berberis deployment (2026-10-11 16:21 CST)

Cache-maintenance optimization is **deployed and verified**:
`5f5be52ae9d623f35d048dcbe7043b67b600808505aa0ddd25628cc0d7cc097b`,
build ID `9b4241d28d098c819fbcc70f2e4f6be3`. Installed at 16:17:42, verified at 16:21:03 CST.
Source/product outputs match the frozen `logs/jit-cache-maintenance-20261011/candidate-final/`.
See the [implementation and deployment report](lineage-waydroid-loongarch64/docs/BERBERIS_CACHE_MAINTENANCE_20261011.md).
After deployment, 4,010 ordinary cases pass (3 opt-in skips), separate cross-exec passes,
and eight installed-library ARM workloads have correct results with zero monitored JIT rejections,
cached interpreter entries or evidence drops. An installed-library cold/warm cache check also observes
persistent hits and preinstallation. Synthetic maintenance CPU fell 71.7% before deployment;
no whole-game performance gain has yet been measured.

Boot=1 and session/container RUNNING; framework PIDs 206/251/463 stable during verification,
new library maps have no deleted mappings; final crash buffer empty. 69 runtime files, eleven overlays,
31 properties and 30 package/UID pairs checked. Ten seamless overlays and multi-window=true remain;
64 MiB/ahead=1/monitor=0, disk=128 MiB, cache/prewarm/IR/bundles=1 preserved automatically.
Host boot ID `e49a5f58-73a1-43fb-85f5-e27944722431` unchanged; only Waydroid restarted.
Persistent cfg/base properties and the generated waydroid.prop remain unchanged.

Current rollback: `/var/lib/waydroid/deploy-backups/20261011-161736-cache-maintenance/rollback-library.py`.
Stop the noctis session, run this script with python3 as root to restore **9a8e6a2f**, then start session/UI
as noctis and verify `saved-runtime-properties.json`. It preserves seamless. Previous library and 25 historical
profiles were backed up, downloaded and verified; originals, app data/caches, images and older backups remain.
Only three Android private test uploads and one host candidate upload were cleaned up. Source is uncommitted.
Current evidence: `logs/jit-cache-maintenance-20261011/deployment-verified/result.json`.
That task's root `result.json` and `device-final.json` are historical pre-deployment checks.

## Previous Berberis deployment (2026-10-11 13:19 CST)

The expanded value-IR library is deployed and verified:
`9a8e6a2f3e9df7b746a93ef664e0fb95929971382faef4af766241ee82e69530`,
build ID `00cd7e1ab1c45a07d19c3f6ec9c3db1a`.
Authoritative installed artifacts: `logs/jit-expanded-20261011/candidate-verified/`; source/product outputs
matched at deployment and have since advanced to the cache-maintenance release noted above.
See [implementation, performance limits and deployment](lineage-waydroid-loongarch64/docs/BERBERIS_EXPANDED_VALUES_20261011.md).
After deployment, 4,003 ordinary cases pass (2 opt-in skips), separate cross-exec passes,
and eight installed-library ARM workloads have correct results and zero monitored JIT rejections,
cached interpreter entries or dropped evidence. All eight profiles identify this build.
Boot=1, session/container RUNNING; framework PIDs 207/258/462 stable during verification,
zygote64/system_server map the new library without deleted mappings; final crash buffer empty.
69 runtime files, eleven overlays, 31 runtime properties and 30 package/UID pairs were checked.
Ten seamless feature overlays and 64 MiB/ahead=1/monitor=0 remain; multi-window stays true.
Host boot ID `e49a5f58-73a1-43fb-85f5-e27944722431` is unchanged; only Waydroid restarted.
Persistent cfg/base properties are unchanged. The regenerated `waydroid.background_start`
marker changed false→true with CLI session start; all other generated property values match.
An early startup getprop exec returned 127; checks passed after boot without another restart.

Rollback for that deployment: `/var/lib/waydroid/deploy-backups/20261011-131435-expanded-values/rollback-library.py`.
Stop the noctis session, run this script with python3 as root to restore **8332b6aa**, then start
session/UI as noctis and verify `saved-runtime-properties.json`. It preserves seamless overlays.
The old library, configuration and 25 historical profiles are backed up; the library and archive
were downloaded and verified. Application data, caches, original profiles, images and old backups remain.
Only this deployment's private test uploads were removed. Source is uncommitted/unpushed.
Three old standalone tiny-microbench timing comparisons still exceed 3%; see the report for
identical generated-code evidence and limits. No new whole-game or Geekbench score is claimed.
Current verification: `logs/jit-expanded-20261011/deployment-verified/result.json`.

## Retained seamless deployment (2026-10-10 23:30 CST)

The October 10 seamless deployment adds native host resize, maximize, fullscreen and restore to Android 16 seamless.
See [implementation, verification and exact rollback](lineage-waydroid-loongarch64/docs/SEAMLESS_HOST_RESIZE_20261010.md).
Authoritative files: `logs/seamless-resize-20261010/candidate-final/` (ten feature overlays).
Services is `a2c89c7a…`, HWC `067f7942…`, SystemUI `f0b22de6…`; window@1.4 and its vendor/product
XML are paired with them. The window@1.3 library remains. Together with Berberis there are eleven overlays.
Real mouse edge/corner resize, maximize/restore, menu/compositor fullscreen, left tiling/untile,
SurfaceView resize and keyboard input, and continued composition of two windows all pass.
Fullscreen occupies 1920×1080 and keeps the Android caption for restoration; maximized size is 1920×1030.
Independent DPI, mixed-scale outputs, touch dragging and application-specific compatibility remain unvalidated.
The old forced logical size 1340×800 was cleared with `wm size reset`; the shared canvas is now 1920×1080.
Persist width/height remain 1340/800, used after disabling multi-window and restarting (verified).
Full UI returns to one window but retains the fixed shared canvas size; whole-desktop viewport scaling was not added.
Final multi-window=true; TapTap is an independent 543×761 window. Boot=1, session/container RUNNING,
framework PIDs 206/256/450, crash buffer empty. Thirty original package/UID pairs and host boot ID are unchanged.
At that October 10 snapshot, Berberis was `8332b6aa…`; the newer library is listed above.
64 MiB/ahead=1/monitor=0 and all other cache settings remain preserved.
The probe was uninstalled, private APK uploads removed, and screen_off_timeout restored to 60000.
Product build and six host state tests pass. Android WM tests have existing compilation blockers;
Shell unit tests compile but installation did not finish, so they were not executed.
Full images were built but not installed. All backups, app data/caches, and unrelated source edits remain.
To roll back this follow-up, stop the session/container and use
`20261010-220026-seamless-resize/overlay.py rollback`, then restore `wm size 1340x800` after startup.
To roll back all seamless changes, follow that with the October 8 geometry, 210729 and 204039 backups.
Iteration 4/6/7/8/9 backups retain intermediate candidates; they do not replace the original rollback point.
Source remains uncommitted/unpushed.

At 2026-10-10T20:56:57+08:00, the general value-IR library is **deployed and verified**:
`8332b6aa70e931ad5d6af022bdcf8310d44471c5639016b19e2abbc7ccfd959f`,
build ID `56e7434c1f588bc2e84e3e38d06042cc`; source/product outputs matched this library at that snapshot.
Frozen files: `logs/jit-general-20261010/candidate-verified/`.
Pre-deployment validation includes 16 feature comparisons, eight ARM and seven open-source workloads.
After deployment, 3,992 ordinary tests, separate cross-exec and eight installed-library ARM workloads pass.
Their private profiles record zero JIT rejections, cached interpreter entries and evidence drops.
All nine seamless overlays and 64 MiB/ahead=1/monitor=0 remain; multi-window is true.
68 runtime files, ten overlays, 31 runtime properties and 30 package/UID pairs verified.
Final boot=1 and session/container RUNNING, framework PIDs 206/251/479 stable during verification;
zygote64/system_server map the installed library without deleted mappings. Final crash buffer is empty
after restarting Waydroid; the earlier private-test assertion remains archived in pre-deployment logs.
Host boot ID is `f63e03e1-ec72-491b-aa48-deae6115c125`, unchanged by deployment.
See [implementation, validation and limits](lineage-waydroid-loongarch64/docs/BERBERIS_GENERAL_VALUES_20261010.md).
Current rollback: `/var/lib/waydroid/deploy-backups/20261010-205344-general-values/rollback-library.py`.
Stop the noctis session first, run the script as root to restore **0d0fbcca**, then start the session/UI
as noctis and check `saved-runtime-properties.json`. The script leaves all seamless overlays intact.
The previous library and profile archive were downloaded and verified; application data, caches,
monitor records and all older backups are retained. Only this task's private test uploads were removed.
Current evidence: `logs/jit-general-20261010/deployment-verified/result.json`.
The task's root `verification.json` remains the historical pre-deployment snapshot.

The previous September 29 **Berberis** deployment extended allocation across memory, audited FP and bounded control flow; see
[`BERBERIS_EXTENDED_VALUES_20260929.md`](lineage-waydroid-loongarch64/docs/BERBERIS_EXTENDED_VALUES_20260929.md).
Historical installed SHA `0d0fbccac2a479e67a6839592047474abc717f0826e640c63f125c98494d514f`, build ID `4465499366001b8df922749c289e562d`.
Authoritative frozen artifacts: `logs/jit-extended-values-20260929/candidate-verified/`.
The September 29 source snapshot matches that library; current source/product outputs match the October 11 deployment above. Historical candidates must not be deployed.
After deployment: 3,982 ordinary tests, separate cross-exec and eight installed ARM workloads pass.
Framework identities 207/249/476 (zygote64/surfaceflinger/system_server) stable; final crash buffer empty.
58 fixed runtime files plus regenerated startup properties and 30 package/UID pairs verified.
At that September 29 snapshot the only override was `system/system/lib64/libberberis_arm64.so`; the nine October 8 feature overlays are now present as described above.

**Latest device boot defaults (2026-09-28): memory=64 MiB, ahead=1, monitor=0.**
Disk=128 MiB and cache/prewarm/IR/bundles=1 remain. Both `/var/lib/waydroid/waydroid.cfg`
and `/var/lib/waydroid/waydroid_base.prop` were updated and verified against live properties.
See [reboot investigation and configuration backup](lineage-waydroid-loongarch64/docs/GENSHIN_REBOOT_CACHE_SETTINGS_20260928.md).
The base file is needed because ordinary sessions generate waydroid.prop from it; cfg alone
is read when regenerating base properties during init/upgrade. Current backup:
`/var/lib/waydroid/deploy-backups/20260928-111646-cache-settings/`. This supersedes historical temporary-trial restoration advice.
Cache memory/ahead options are read at process startup; the fallback-monitor switch is live.
Generic library defaults are unchanged. Existing records and caches remain.
At 2026-09-29T19:50:34+08:00, host boot ID is `62cfecfb-4711-4349-afc1-7f0d0a6d0cae`;
Android boot_completed=1, container/session RUNNING. Whole-game performance was not remeasured.

Historical September 29 rollback script: `/var/lib/waydroid/deploy-backups/20260929-194633-extended-values/rollback-library.py`.
After stopping the noctis session, it restores the previous **61369f49** overlay; restart as noctis,
open the UI promptly to avoid automatic container freezing, and restore
`saved-runtime-properties.json` in the same directory (64 MiB/ahead=1/monitor=0).
The backup retains the previous library and profile archive, downloaded and verified.
The historical Genshin warm-start crash and Instagram child FD ownership warning remain unresolved.

The latest complete system/vendor image pair remains the September 26 deployment; see
[`FULL_IMAGES_DEPLOY_20260926.md`](lineage-waydroid-loongarch64/docs/FULL_IMAGES_DEPLOY_20260926.md).
Both partition incremental versions are `1790420521`. The previous 13 overlays
are incorporated in the base images; the October 10 Berberis and October 8 seamless overrides are newer.
Rollback of the complete image pair is `/var/lib/waydroid/deploy-backups/20260926-191039-full-images/`.
The user's 64 MiB / ahead=1 choice and monitor=0 are now saved in the device startup configuration.
Verify these properties after future initialization or upgrades that regenerate host configuration.
The earlier Instagram startup and host-call-registry fork lock fixes are retained; see
[`INSTAGRAM_STARTUP_FIX_20260926.md`](lineage-waydroid-loongarch64/docs/INSTAGRAM_STARTUP_FIX_20260926.md).
The prior Mesa, GPU identity and private Helper deployment remains installed;
see [`PER_APP_GPU_IDENTITY_DEPLOY_20260926.md`](lineage-waydroid-loongarch64/docs/PER_APP_GPU_IDENTITY_DEPLOY_20260926.md).
The earlier ART/runtime APEX unwinder update remains installed. Re-check live
state before operations; dated observations are not ongoing monitoring.

## Access and hardware

Both configured SSH aliases use the dedicated `~/.ssh/id_ed25519_la64` key:

| Alias | Account | Address | Purpose |
| --- | --- | --- | --- |
| `la64-device` | `noctis` (UID 1000) | `192.168.5.57:22` | Desktop/Wayland session and unprivileged files |
| `la64-root` | `root` | `192.168.5.57:22` | LXC, deployment, overlays, logs, and services |

Root SSH is already authorized. Use `ssh la64-root` for in-scope privileged work instead of asking the user to type `sudo`. Never print, copy, or modify the private key.

- Hostname: `aosc-41267d8c`.
- CPU: Loongson 3A6000, 4 cores / 8 threads.
- Memory: 15 GiB.
- GPU: AMD Ellesmere (Radeon RX 470/480/570/580 family), `/dev/dri/renderD128`.
- OS: AOSC OS 13.3.1.
- Kernel at the September 24 deployment: `7.1.13-aosc-main-4k`, 4 KiB pages. Keep a 4 KiB kernel for ARM64 application compatibility.
- Waydroid 1.6.3; LXC 7.0.0 rebuilt with seccomp enabled.
- Desktop: user `noctis`, `XDG_RUNTIME_DIR=/run/user/1000`, `WAYLAND_DISPLAY=wayland-0`.

Connectivity check:

```bash
ssh la64-device 'id; hostname'
ssh la64-root 'id; uname -a; getconf PAGESIZE'
```

## Debian loong64 installer-test VM (2026-10-17)

The AOSC device hosts `debian-loong64-test` on **`qemu:///system`**. Open that
connection in virt-manager to use its graphical console. This is a separate
Debian testing/forky guest, installed from the signed official 2026-10-12
`loong64` netinst image, with KDE Plasma 6.7.4 and a verified Wayland session.

**Current default kernel, updated during installer development 2026-10-18:**
`7.1.13-aosc-main-4k`, copied with its modules from the host's installed
`linux-kernel-7.1.13` package; Debian generated the initramfs. This is a manual
VM test kernel, not a Debian-managed kernel package or an installer feature.
Cold boot, 4 KiB pages, four-level page tables, BinderFS, Plasma Wayland,
DHCP, SSH and QGA pass. One warm reboot stopped in UEFI CpuDxe before Linux
loaded; a full VM stop/start recovered. This firmware issue is not fixed.

The independent local `waydroid-desktop/` repository now supplies the initial
GTK installer/frontend. It installed Debian LXC with seccomp, the pinned
LoongArch Waydroid fork, and verified v0.2.3 system/vendor images in the VM.
The AOSC kernel also requires `la_ow_syscall` for this Android image's legacy
rlimit calls; the installer detects, loads and persists this provided module
in `/etc/modules-load.d/waydroid-desktop.conf`. Runtime validation and limits
are recorded in `waydroid-desktop/docs/VALIDATION.md`.
The frontend has now reached Android `sys.boot_completed=1`, listed 14 apps,
changed/restored multi-window mode and stopped the session. A second start
and Android DNS/HTTPS networking also pass. Software rendering is in use;
the Android first-run welcome wizard is left for the user to complete.
ActivityManager reports the welcome activity, but the software-rendered
window still showed the startup graphic even with bootanim stopped; Android
visual interaction is not validated. Android was stopped normally after
testing and the desktop frontend was left open. See the validation record.

The earlier GXDE `6.10.4-loong64-4k-pagesize-gxde-desktop+` kernel remains
installed. Its OS boot, static Binder protocol/mmap, namespaces and seccomp
tests passed, but subsequent Android installation exposed missing
`newfstatat`/`fstat` syscalls (ENOSYS). Do not treat that kernel as compatible
with the current Android image. The frontend now rejects it. Original
evidence is in `logs/debian-kernel-test-20261018/REPORT.txt`; later evidence
is in `logs/waydroid-desktop-kernel-20261018/`.

The previous GRUB default is saved in the guest at
`/root/waydroid-desktop-kernel-test/91-installer-test-kernel.cfg.before`.
To revert the default, restore it to `/etc/default/grub.d/91-installer-test-kernel.cfg`
and run `update-grub`; retain the other kernels and disk backing chain.

- KVM, host CPU passthrough, 4 vCPUs, 6 GiB RAM, 80 GiB sparse qcow2 disk.
- Disk images: `/data/libvirt/images/`; firmware variables: `/data/libvirt/nvram/`.
  Use `virsh -c qemu:///system domblklist debian-loong64-test` for the current
  writable image: restoring an external snapshot can change its filename.
- NAT address: `192.168.122.14`, reserved for MAC `52:54:00:64:00:14`.
- Guest account: `noctis`, with password-based sudo. Its random initial password
  is recorded **on the AOSC host** in
  `/data/libvirt/install/debian-loong64-test/credentials.txt` (owner noctis, mode 0600).
- The existing dedicated LA64 SSH public key authorizes guest `noctis` and
  guest `root`; root password login is disabled. The private key was not copied.
- SSH and QEMU Guest Agent are enabled. Automatic graphical login and VM
  autostart are disabled. The desktop session to select is **Plasma (Wayland)**.
- Clean external disk snapshot: `clean-debian-20261017`. Its base is
  `/data/libvirt/images/debian-loong64-test.qcow2`; retain it along with the
  active overlay. A separate offline firmware-variable copy is retained at
  `/data/libvirt/nvram/debian-loong64-test-clean.fd`.
- Working 4 KiB external disk snapshot: `debian-4k-binder-20261018`.
  This snapshot predates the installer and retains the GXDE 6.10.4 kernel;
  it does not include the current application, images or AOSC test kernel.
  Current writable overlay:
  `/data/libvirt/images/debian-loong64-test-4k-work-20261018.qcow2`.
  Retain the original base and intermediate overlay as its backing chain.
  Offline NVRAM backup:
  `/data/libvirt/nvram/debian-loong64-test-4k-20261018.fd`.
  The new snapshot was created offline and its subsequent cold boot tested;
  reverting to this new snapshot has not been tested.

From this WSL workspace, the task-local SSH helper connects as guest root:

```bash
logs/debian-loong64-vm-20261017/guest-ssh
```

To reset installation experiments, shut down **this VM**, wait until `domstate`
says `shut off`, then restore the baseline. This discards changes made inside
the guest since the snapshot. Run on the AOSC host as root:

```bash
virsh -c qemu:///system shutdown debian-loong64-test --mode agent
virsh -c qemu:///system domstate debian-loong64-test
# Continue only once the VM is shut off.
virsh -c qemu:///system snapshot-revert debian-loong64-test clean-debian-20261017 --reset-nvram
virsh -c qemu:///system start debian-loong64-test
```

Snapshot restore and subsequent UEFI disk boot were tested. `/data` now has a
UUID-based fstab entry; the previous host fstab is saved in the VM's install
directory. The `installer-test-images` storage pool and existing `default` NAT
network use libvirt. Host Waydroid was stopped before this task and was not changed.

On 2026-10-18, an unrelated pre-existing DHCP failure was traced to `virbr0`
having no firewalld zone assignment. It is now assigned to the `libvirt` zone
in both runtime and permanent configuration; DHCP and connectivity passed
again after the guest cold boot. The original zone state is saved under
`/data/libvirt/install/debian-loong64-test/kernel-test-20261018/firewall-before.json`.
Host reboot persistence was not tested. The host kernel and Waydroid were
not changed, and the host was not rebooted during this kernel test.

The original `clean-debian-20261017` baseline retains Debian's stock `7.2.9+deb14-loong64` kernel:
**16 KiB pages, Binder disabled, seccomp enabled**. Neither Waydroid nor LXC is
installed. It is ready for installer and dependency-detection development;
running our Android/ARM64 workload still requires resolving the Binder and
4 KiB kernel requirements. Virtio GPU 3D acceleration is not enabled;
GPU acceleration and Android runtime behavior inside the VM are unvalidated.
Evidence and access details: `logs/debian-loong64-vm-20261017/REPORT.txt`.

A later kernel installation attempt on 2026-10-17 installed GXDE
`6.18.53-loong64-4k-pagesize-gxde-desktop` image and headers (`25.0.8`), but
**that kernel fails to boot this VM**. Early serial logs show an ADEM exception
in `memmap_init_range()` and an idle-task panic. Its `4KB_3LEVEL` +
`SPARSEMEM_VMEMMAP` address layout is the leading cause; a corrected build has
not yet been tested. The packages remain installed for investigation, but
their default-boot override and temporary desktop autologin were removed.
A subsequent normal reboot verified that the VM again uses Debian's stock
`7.2.9+deb14-loong64` kernel (16 KiB, Binder disabled), with SSH, guest agent
and SDDM working. The clean snapshot is unchanged. Do not select the GXDE
kernel for normal use or claim Binder runtime validation passed. The 6.6.157
GXDE binary also has the same page-table configuration; it was inspected,
not installed. Evidence: `logs/debian-kernel-install-20261017/REPORT.txt` and
`console-diagnostic-clean.txt` in that directory.

## Build outputs

Build from `/home/noctis/aosp-la64/lineage-waydroid-23.2` and use at most `-j8` in WSL2. Important outputs are:

```text
out/target/product/waydroid_loongarch64/system.img
out/target/product/waydroid_loongarch64/vendor.img
out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so
out/target/product/waydroid_loongarch64/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
```

The active Berberis project is `lineage-waydroid-23.2/frameworks/libs/binary_translation/`, branch `loongarch64/lineage-23.2`.

## Device layout

```text
/etc/waydroid-extra/images/system.img                  deployed system image
/etc/waydroid-extra/images/vendor.img                  deployed vendor image
/var/lib/waydroid/data/                                persistent Android data
/var/lib/waydroid/lxc/waydroid/                        LXC configuration
/var/lib/waydroid/overlay_rw/system/                   writable system overlay
/var/lib/waydroid/overlay_rw/system/system/lib64/
  libberberis_arm64.so                                 Berberis override
/var/lib/waydroid/deploy-backups/                      deployment backups
/var/lib/waydroid/waydroid.log                         host-side log
```

`system.img` and `vendor.img` must come from the same build. Never clear `/var/lib/waydroid/data`, replace an image pair, or delete backups without explicit user authorization.

## Understand Waydroid state

These are separate: the host `waydroid-container.service`, the LXC Android container, and the `noctis` graphical session. An active systemd service can coexist with a stopped container.

```bash
ssh la64-root 'systemctl --no-pager --full status waydroid-container'
ssh la64-root 'lxc-info -P /var/lib/waydroid/lxc -n waydroid'
ssh la64-device 'waydroid status'
```

Start the graphical session as `noctis`, never as root:

```bash
ssh la64-device \
  'nohup env XDG_RUNTIME_DIR=/run/user/1000 \
    WAYLAND_DISPLAY=wayland-0 \
    DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus \
    waydroid session start \
    > /home/noctis/waydroid-session.log 2>&1 < /dev/null &'
```

Verify Android boot directly through LXC:

```bash
ssh la64-root \
  'lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- \
    /system/bin/getprop sys.boot_completed'
```

Boot can take several minutes. A blank property is not itself a crash while `zygote64`, `surfaceflinger`, and `system_server` are alive.

## Deploy a Berberis candidate

Prefer library-only deployment for translator changes. Transfer the candidate:

```bash
scp \
  lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so \
  la64-device:/home/noctis/libberberis_arm64-candidate.so
```

Back up the current library, install the candidate, and print both hashes:

```bash
ssh la64-root '
set -eu
src=/home/noctis/libberberis_arm64-candidate.so
dst=/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so
backup=/var/lib/waydroid/deploy-backups/$(date +%Y%m%d-%H%M%S)
test -s "$src"
mkdir -p "$backup"
if [ -e "$dst" ]; then cp -a "$dst" "$backup/libberberis_arm64.so"; fi
systemctl stop waydroid-container
install -o root -g root -m 0644 "$src" "$dst"
restorecon "$dst" 2>/dev/null || true
systemctl start waydroid-container
echo "DEPLOY_BACKUP=$backup"
sha256sum "$src" "$dst"
'
```

Restart the user session, wait for `sys.boot_completed=1`, and inspect the crash buffer. To roll back, use the exact printed backup path; resolve and display it before copying, and never use an unverified wildcard.

For full-image deployment, back up and replace a coherent `system.img`/`vendor.img` pair. Image replacement may expose Android data or Keystore incompatibilities. Diagnose first; data deletion is not an automatic recovery step.

## Run Berberis tests

```bash
scp \
  lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests \
  la64-device:/home/noctis/berberis_runtime_arm64_loongarch64_tests

ssh la64-root '
lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- \
  /system/bin/sh -c "cat > /data/local/tmp/berberis-la64-tests && chmod 0755 /data/local/tmp/berberis-la64-tests" \
  < /home/noctis/berberis_runtime_arm64_loongarch64_tests
lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- \
  /data/local/tmp/berberis-la64-tests
'
```

Use a GoogleTest filter for narrow iteration. The 2026-08-18 cache-aware LSX vector build passed `129/129` tests.

## Logs and diagnosis

Prefer `lxc-attach` for non-interactive collection:

```bash
ssh la64-root \
  'lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- \
    /system/bin/logcat -b crash -d -v threadtime'

ssh la64-root \
  'lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- \
    /system/bin/logcat -b all -d -v threadtime' \
  > waydroid-logcat.txt
```

Useful process check:

```bash
ssh la64-root '
lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/ps -A \
  | grep -E "zygote|surfaceflinger|system_server"
'
```

Do not label an application failure as emulator detection until crash logs, guest and host PCs, signals, interpreter fallbacks, and Native Bridge transitions have been checked.

## Backup cleanup (2026-09-25)

User-authorized removal of obsolete image copies reclaimed about 49.7 GiB on
LA64 and 35.8 GiB locally. Exact deletions: `logs/backup-cleanup-20260925/`.
Retained complete rollback directories: `20260919-112402-full-images`,
`20260925-152545-unwindstack`, and `20260925-170720-geekbench-coverage`.
Earlier backup image paths may no longer exist. The old August 9 Android data
snapshot remains; active data, images, overlays and monitoring were untouched.

## Per-app GPU identity deployment (2026-09-26 16:19)

Mesa Gallium `34ae0b1352e7…` and EGL Mesa `89df7b39d378…` are installed through
vendor overlay, paired with `ro.waydroid.gpu_identity_per_app=1` in system
build.prop. Only GL vendor/renderer identity is configurable; Vulkan is unchanged.
Helper's private prefix is updated; Settings → Application GPU Identity lists
41 apps. Fourteen installed-driver GL controls and installed UI/save checks pass.
Root backup: `/var/lib/waydroid/deploy-backups/20260926-161802-per-app-gpu-identity/`.
Helper backup: `~/.local/state/waydroid-helper-la64/gpu-identity-backup-20260926-161900/`.
Rollback must restore Mesa and build.prop together; exact instructions are in
[the deployment report](lineage-waydroid-loongarch64/docs/PER_APP_GPU_IDENTITY_DEPLOY_20260926.md).
Waydroid restarted, host did not. Berberis and drirc are unchanged; app data,
layouts, shader/JIT caches and profiles are retained. IR/cache/prewarm/bundles/
monitor=1, memory=64, disk=128, ahead=1 restored per the user's earlier trial.
Properties remain nonpersistent. Instagram's old setjmp/SIGILL still occurs.

## Current cache trial (2026-09-26 13:21)

The user explicitly requested 64 MiB resident records and early installation:
`berberis.code_cache_memory_mb=64`, `berberis.code_cache_install_ahead=1`.
Cache/prewarm/monitor remain 1, disk budget 128 MiB. Genshin was restarted:
Android 13475 / host 87932; the same ac2ef library is mapped. At 13:21:37,
resident records used 62.33 MiB; 1,120 records / 3,415 entries were preinstalled,
with zero JIT fallbacks in the short startup sample. User will test gameplay.
This explicit choice supersedes the earlier ahead=0 restoration advice below;
preserve the trial settings. Properties are not persistent across Waydroid
restarts. Source defaults and the unresolved historical crash are unchanged.
Evidence: `logs/jit-cache-64m-ahead-20260926/REPORT.md`.

## Latest Berberis deployment (2026-09-26 18:45)

- Instagram trap `0xf4ccffcc` now raises the guest exception instead of being
  misdecoded as CBZ; fork-style guest clone also protects the host-call map lock.
- SHA `ff75cbca2b503eea9a09cc974d7a80994a31fb654de8a5c70ac10a61852d4dec`;
  build ID `e050522a27d0ca0b0b3829e148678da0`.
- Decoder 19/19, 3,623 device cases, separate cross-exec and eight installed
  ARM workload checks pass. Four cold starts and background/resume pass;
  force-stop leaves no orphan. At 18:50:28 Instagram 5587 is foreground,
  fbns 5842 is normal, and the crash buffer is empty.
- Final backup `20260926-184503-instagram-final` stores the ad3f intermediate.
  For full rollback use the verified original ac2ef library in
  `/var/lib/waydroid/deploy-backups/20260926-183153-instagram-decoder/`.
  Do not confuse these two rollback targets.
- Library-only overlay; no app data/cache/profile removal, image replacement,
  graphics/Helper/APEX changes or host reboot. memory=64, disk=128 and
  ahead/cache/prewarm/monitor/IR/bundles=1 restored; these properties remain
  nonpersistent. Old cache counters/baselines belong to the old build.
- Evidence `logs/instagram-fix-20260926-182036/`; final launch verification
  uses zygote-parent PID tracking and process cleanup, not raw pidof alone.
  No long-term stability/performance claim or independent fix of every
  historical native setjmp failure.

## Previous Berberis deployment (2026-09-26 12:31)

- v3 all-entry cache index, bounded demand I/O wait and independent startup order.
  Background executable installation is implemented but **defaults OFF** and
  requires an explicit `=1`. It was deployed with `berberis.code_cache_install_ahead=0`;
  the later user-authorized trial above sets it to 1.
- Initial enabled candidate had one Genshin warm-start guest SIGSEGV after a
  Unity PlayableGraph recursion error. The user had not seen it before. Later
  off/on comparisons did not reproduce it, including a world-entry run, but
  the cause is unresolved. The final deployment quarantines this feature;
  this is not a claimed root-cause fix or complete game-stability validation.
- SHA `ac2ef342ab62e16d1f08c43c80613ebcc1f428893a9bb053b4a474d95dfac7dc`;
  build ID `f06cd37bd2b2454bbfda91de65b95825`. BLA64JC3 records in v3 shards.
- Backup `/var/lib/waydroid/deploy-backups/20260926-123147-cache-reuse-safe/`
  contains the initial f659 candidate and 82 verified profiles. To restore
  the pre-task e28 library, use `20260926-120434-cache-reuse/` instead.
- Before/after: 3,622 ordinary cases and separate cross-exec pass. Demand root,
  secondary entry and explicit preinstallation fixtures all pass across ASLR.
  Eight installed-library ARM workloads pass with no missing-JIT profile rows.
- Boot=1; IR/cache/prewarm/monitor/bundles=1; install_ahead=0; host boot unchanged.
  No image/data/cache/profile cleanup. Restore the nonpersistent monitor flag
  after Waydroid restarts; use the latest user-selected trial settings above.
- Final Genshin warm process 5537 / host 77194 reached the game world;
  hits=16,078, alias hits=2,501, preinstalled=0 and JIT fallbacks=0. No repeat
  crash in this final run. Baseline: 31 current-build processes / 16 packages,
  zero dropped/actual-interpreted gap events. Details and limits are in the
  current handoff. Evidence: `logs/jit-cache-reuse-20260926/deploy-safe/`.

## Previous Berberis deployment (2026-09-26 11:04)

- Bounded multi-entry hot regions group call continuations and in-window branch
  targets into one allocation/cache record. Default window 64 instructions,
  at most 16 entries; write-through state and dispatch/signal ABI preserved.
- SHA `e28a61f01d5c0ee003ba8fa5d0e82c6df88067ecffa0154c84e0dbaa2ae7c0a7`;
  build ID `6d5d2958adbd710cb1ceda70781aba3e`. BLA64JC3 records in v2 shards.
- Backup `/var/lib/waydroid/deploy-backups/20260926-110358-region-bundles/`;
  previous library and 78 profiles downloaded/verified, originals retained.
- Before/after: 3,612 ordinary tests plus separate cross-exec pass. Installed
  library passes eight independent ARM workloads with zero missing-JIT records.
- Boot=1; IR/cache/prewarm/monitor/region_bundles=1; zygote 205/system_server 451.
  Host boot ID unchanged. Instagram's old setjmp checksum/SIGILL still occurs.
- Genshin Android 2705 / host 39920 uses bundles: 10,614 persisted records /
  53,583 entries at 11:08, JIT fallback counter 0. No game FPS claim.
- New baseline `logs/jit-region-bundles-20260926/deploy/snapshot-postchecks/`:
  30 current-build processes/16 packages, zero dropped/actual-interpretation
  records; DC ZVA/BRK/GCS rejections only. Ordinary cold interpretation remains.
- Library-only deployment, no image/data/cache/profile cleanup. Restore the
  nonpersistent monitor property after restarts. `berberis.region_bundles=0`
  with an application restart disables grouping for diagnostic comparisons.

## Previous Berberis deployment (2026-09-26 08:33)

- Fix the SQSHL/UQSHL immediate decode collision and matching SIMD cache analysis:
  all 71 observed Genshin FMADD encodings now translate. Also correct the older
  FMSUB exact-cancellation signed-zero error found by independent ARM comparison.
- SHA `6cf920ae5ae235f67264cd379bc044a9a0bd38b782ecfadd6b8be00943e08eb1`;
  build ID `a31d93ad28b134ef3a1210392c13c2ae`.
- Backup `/var/lib/waydroid/deploy-backups/20260926-083326-fma-decode/`: previous
  library and 78 fallback profiles downloaded and verified. Originals retained.
- Before/after: 3,584 device cases pass including separate cross-exec; private
  and installed library probes match 1,863 encodings/7,452 independent ARM executions
  with no missing-JIT profiles. Broader scalar FP-control semantics remain limited.
- Boot=1, IR/cache/prewarm/monitor=1; zygote 207/system_server 472. New baseline:
  `logs/jit-fma-decode-20260926/deploy/snapshot-postchecks/`, 27 processes/15 packages,
  dropped=0, recorded actual interpretation=0, DC ZVA/BRK rejections only.
- Genshin scene replay remains pending. Instagram reproduced its existing setjmp
  checksum/SIGILL failure; the crash buffer is not empty. Framework PIDs stable.
- Host boot ID `c5164938-ab04-40b3-8368-8cea70f86e84`. Library-only update, no data,
  cache, profile or image cleanup. Restore nonpersistent monitoring after restarts.

The following deployments and their observations are historical.

## Previous Berberis deployment (2026-09-25 21:44)

- System boundaries (ISB, SVC, FPCR/FPSR, counters, IC/DC) and five SIMD families:
  all 19 currently recorded opcodes with actual interpretation now translate.
- SHA `5b0bc856a0f544a7cfbd181761b6bac08b7aa27383a2a79744c8a09a8eca9f58`; build ID `16721ce2940696c03368cc66ee6599f9`.
- Backup `/var/lib/waydroid/deploy-backups/20260925-214421-boundary-simd/`: old library and 71 profiles downloaded/verified;
  original data, profiles, caches and images retained.
- Before/after: 3,566 device cases including separate cross-exec pass; installed
  ARM SIMD/runtime probes match their reference, with no missing-JIT profiles.
- Boot=1, monitor/IR/cache/prewarm=1, zygote 208/system_server 459. At 21:47 crash
  buffer empty. New baseline: `logs/jit-boundary-simd-20260925/deploy/snapshot-final/`,
  27 processes/15 packages, zero interpreted records/drops, DC ZVA/BRK rejections only.
- Full application reruns remain pending. Existing scalar FADD FP-control/flags
  limitations found during checking are documented in the linked report.
- Library-only update. Restore the nonpersistent monitor after any restart.

The earlier snapshots below are historical.

## Latest Berberis deployment (2026-09-25 17:07)

- Geekbench seven-family / 23-encoding integer SIMD coverage is deployed.
- SHA-256 `a81234d19e3049a40dcc58d28a720f1b658dbccf926783abcfc5bb16f0649c9a`; build ID `e08aef58933ef4dd015e23fd60dd5e05`.
- Backup `/var/lib/waydroid/deploy-backups/20260925-170720-geekbench-coverage/`: previous library plus 64 fallback profiles,
  downloaded and verified. Original records, caches, data, images and older backups retained.
- Boot completed; session/container RUNNING. Mounted hash and framework library maps verified.
- IR/cache/prewarm/monitor all 1; disk/memory cache 128/16 MiB. Restore monitor after restarts.
- 2,692 ordinary tests plus separate cross-exec pass before/after deployment.
  Installed-library ARM oracle matches 359,040 reference executions with no tested SIMD fallback.
- New baseline: `logs/jit-geekbench-coverage-20260925/deploy/snapshot/`.
  Full Geekbench rerun is pending; do not confuse old-build records with new missing instructions.
- Source is uncommitted; frozen artifacts and task delta are in `logs/jit-geekbench-coverage-20260925/`.

## Latest unwinder deployment (2026-09-25 15:25)

ART/runtime packaged APEX and six system files were updated through the overlay.
Backup: `/var/lib/waydroid/deploy-backups/20260925-152545-unwindstack/`.
Installed hashes/maps verified; boot=1, session/container RUNNING, framework PIDs
207/455 stable, fallback monitor restored. Device unwindstack 1092 passed/6 skipped,
Perfetto 11 passed, installed ART survived three complete SIGQUIT stack dumps.
Images, Berberis, app data, fallback records, caches and older backups retained.
Instagram still logged its pre-existing setjmp checksum error; Antutu UX has not
been rerun. See the linked deployment report for exact files and rollback.

## Earlier Berberis deployment snapshot

As of 2026-09-25T13:59:03,564573730+08:00:

- Antutu branch-range fix and 79-encoding coverage library deployed at 13:55:16 CST; see
  [deployment report](lineage-waydroid-loongarch64/docs/BERBERIS_ANTUTU_DEPLOY_20260925.md).
- SHA-256 `b54600f6da72eb100413d6aced7d56eff47c17af1322adab1a1ae2356fae3bcd`; build ID `10f5ced967cfe2984b2cc207b1149029`.
- Previous SIMD-tail library and 53 fallback profiles backed up under
  `/var/lib/waydroid/deploy-backups/20260925-135515-antutu-coverage/`, downloaded archive verified per file.
  Original records, app data, persistent code caches, images and historical backups retained.
- Boot completed, session/container RUNNING, mounted hash and zygote 207/system_server 462 mappings checked.
  Instagram PID 3549/4105 logged the pre-existing setjmp mismatch at 13:57:39/13:57:56;
  framework PIDs unchanged. Host boot ID `5ba34642-d7af-43a4-b858-99e1ad2e5862` unchanged.
- 2,650 ordinary tests plus separate cross-exec passed after deployment (2,651 distinct).
  Three installed-library/live-monitor ARM probes match QEMU, covered ordinary words absent, zero drops.
- mode lite-translate-or-interpret; IR/cache/prewarm/monitor 1, disk/memory cache 128/16 MiB.
  Monitor remains nonpersistent and must be restored after restart.
- Baseline `logs/jit-antutu-coverage-20260925/deploy/initial-records-compressed/`:
  54 mixed profiles, 9 current-build processes/6 packages, dropped=0;
  only SVC/DC/BRK boundaries. No current-build Antutu or Genshin baseline yet.
- Full Antutu benchmark not rerun; Instagram's pre-existing setjmp issue remains unresolved.

Artifacts: `logs/jit-antutu-coverage-20260925/{final-candidate,deploy}/`.
Uncommitted source state is retained; HEAD alone cannot reproduce the installed library.
Actual host data root `/home/noctis/.local/share/waydroid/data`; stopped profiles under
`data/<package>/code_cache/berberis-fallback/`, not the unmounted `user/0` bind.

## Historical snapshot (2026-08-18)

As of 2026-08-18:

- Active Berberis commit: `6c0eafa7` (write-through GPR/SIMD source caches, cache-aware LSX vector logical, broadcast, FABS, 4S permute, EXT, and FADDP lowering, plus CFI-safe static closure trampolines).
- Unsuccessful jump-buffer experiment reverted by `76a0886`.
- Failed Instagram experiments exist only on local backup branch `backup/instagram-failed-experiments-20260815`.
- Deployed library SHA-256: `c77248a50a5ff5f25275ed4148243b000dec750aaf8a0041eb0ad7cbdd3b5240`.
- Latest relevant backup: `/var/lib/waydroid/deploy-backups/20260818-131325-lsx-faddp`.
- Waydroid reaches `sys.boot_completed=1`; `129/129` tests pass and the post-deployment Android crash buffer is empty. Earlier AAudio callback stress and a 60-second Mingchao cold-launch check did not reproduce the CFI `SIGILL` or framework restart.

This is dated state. Re-check source HEAD, deployed hashes, and device status before acting.
