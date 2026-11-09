> **Current development handoff / 最新开发状态：2026-11-09** — [PROJECT_STATE_20261109.zh-CN.md](PROJECT_STATE_20261109.zh-CN.md).
> Last verified runtime: native88d, 2026-11-03. Earlier “current” entries below are historical.

# 本地工作区交接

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

详见 [Vulkan 修复与验证](WAYDROID_VULKAN_20261025.zh-CN.md)；证据 logs/vulkan-20261025/，可复现助手 tests/vulkan-20261025/。以下为历史记录。


## 2026-10-25T15:36:05+0800 Waydroid 窗口关闭回调修复已部署

当前 HWC `37ae5e3b927e4dbfb79e185d46a696a9ea31c44de7940b0e1bf17451a8a641a3`，替换 067f7942b0b1…。翻译运行库仍为 `7f683fc487ca3a3579c43c4d5d4166568bca6c9e1a1c4c658bf2bc9e0ab6ac00`，没有回退 AOT/JIT。15:09 窗口关闭回调崩溃后图形服务与 Android 核心进程曾重启；先前 15:01 的崩溃为空仅是当时验收快照，不代表之后持续稳定。

已修复 XDG 关闭回调跨任务移除调用后继续使用已销毁 window 的缺陷：display 稳定 userdata、协议对象登记表、锁内撤销窗口、锁外 Android 通知；迟到回调安全退出，同名新窗口不被旧回调删除。保留独立 configure 队列与既有多窗口几何功能。

18 项相关测试通过，新增 4 项再经 ASan/UBSan 通过；组件及镜像构建通过，仅部署 HWC。按开始菜单 Exec=waydroid 与 KWin 关闭请求完成 8 轮主界面/设置交替重开，核心 PID 不变、无新增崩溃。另一次主动 FROZEN→菜单唤醒→RUNNING 验证通过；35 秒正常关闭等待没有自动进入冻结，不能写成自动冻结已复现。

186 个包/UID、应用数据、其他 overlay、配置、多窗口和翻译器属性保留，SELinux Disabled、fs-verity auto、宿主 boot ID 未变。备份原 HWC、停机 overlay/配置、原崩溃证据并下载校验。回滚：停止 noctis 会话确认 STOPPED 后运行 `/var/lib/waydroid/deploy-backups/20261025-window-close/rollback.py`，只恢复旧 HWC；旧版仍有本次关闭缺陷。

见 [窗口关闭修复与验证](WAYDROID_WINDOW_CLOSE_20261025.zh-CN.md)。证据 logs/window-close-20261025/；补丁/复现助手 tests/window-close-20261025/。旧 seamless validated-artifacts.json 是 10 月 10 日历史集合，当前 HWC 以本节为准。未全面重写其他窗口或 DMA-BUF 生命周期，未把每次图形故障都归为同一根因；源码未提交/推送。以下为历史记录。

## 2026-10-25T15:01:12+0800 预安装排序已移到后台并部署

当前运行库 SHA-256 `7f683fc487ca3a3579c43c4d5d4166568bca6c9e1a1c4c658bf2bc9e0ab6ac00`，替换 e7f9bbfecce630…。前台仅持有不可变目录并去重入队，后台遍历和排序，提交前复核来源/内容/映射代际。逐记录和发布校验保留；旧任务只撤销仍匹配的旧证明，不删除新代际任务。开启 install_ahead 时需求未命中继续 JIT，不主动等目录/磁盘/排序；有效驻留命中仍复用。

真实 131072 条记录、七轮单请求/八线程对照：前台请求中位 24.269→0.259 ms；八线程最慢请求 24.982→0.736 ms。排序仍在后台执行，每轮一次；此为旧持久化缓存预安装路径的调度夹具，不代表全部启动时间或游戏 FPS。正常运行不启用测量。

五项屏障并发/失效测试、4068 项完整原生测试、跨 exec、大 AOT、私有 UID/内容/包代际失效均通过；八 ARM64 程序三轮对照通过 3% 门槛，安装后再次验证。构建策略及镜像通过，仅部署运行库。保留原 native bridge 优化，异常恢复/fork 保留，返回缓存默认关闭。

已停机备份组件、overlay/配置、系统元数据及旧 JIT 缓存并下载校验；不是全量应用数据镜像。186 包/UID、应用数据及原配置保留，SELinux Disabled、fs-verity 默认 auto、monitor=0、memory=64 MiB/disk=128 MiB/install_ahead=1 未变；宿主未重启。新构建身份按原机制使旧产物重建，未清空数据。

回滚：停止 noctis 会话确认 STOPPED 后，运行 `/var/lib/waydroid/deploy-backups/20261025-async-preinstall/rollback.py` 仅恢复 e7f9 运行库。详见 [后台排序验证](BERBERIS_ASYNC_PREINSTALL_20261025.zh-CN.md)。证据 logs/async-preinstall-20261025/；助手 tests/async-preinstall-20261025/。保留原未提交修改，未提交/推送。以下为历史记录。

## 2026-10-25T14:08:17+0800 Native bridge 多目标缓存已部署

当前运行库 SHA-256 `e7f9bbfecce630f29d2f3e6c04813ed9adf4ddc3ab4d987d41d12b78bb95ea9e`，替换 975c3bb356d68…。每线程 64 槽、完整 PC/注册代际校验，冲突回退原注册锁及查表；重注册使跨线程缓存失效。异常恢复、信号掩码、fork 锁顺序保留，返回缓存仍默认关闭。

三次交替对照、每次七轮：16 目标轮换约 299.38→209.45 ns/次（-30.04%），单目标约 223.36→209.42 ns（-6.24%）；仅宿主 C++ 调用边界，不代表游戏 FPS。八个 ARM64 程序三轮对照稳态约 -0.27%～+0.25%，通过 3% 门槛。

实际持久化缓存 131072 条记录测量：单线程 LoadForExecution 中位 24.20 ms，其中排序 22.19 ms；八线程最慢调用 24.86 ms。每实例只排序一次。此为旧持久化缓存预安装路径，不是系统文件映射 AOT 加载器；测量选项默认关闭，无新增逐调用日志。后台排序仍待设计与验证。

完整原生套件 4063 通过；跨 exec、大 AOT、私有 UID/内容/包代际失效、新增重注册/线程/冲突/fork 测试通过。运行库/测试/AOT 工具、策略和镜像构建通过；只部署运行库，其他组件与安全策略未替换。安装后八程序、smoke 和系统 broker 授权/拒绝通过。

停机备份组件、overlay/配置、系统元数据及旧 JIT 缓存，已下载校验；不是完整应用数据镜像。186 包/UID、应用数据、配置保留，SELinux Disabled、fs-verity 默认 auto、monitor=0、memory=64 MiB、disk=128 MiB 等设置未变，宿主未重启。新构建身份使旧产物按原机制重新生成，未清空数据/缓存。

回滚：先停止 noctis 会话并确认 STOPPED，再运行 `/var/lib/waydroid/deploy-backups/20261025-native-bridge/rollback.py`，仅恢复旧 975 运行库。详见 [多目标缓存与等待测量](BERBERIS_NATIVE_BRIDGE_20261025.zh-CN.md)。证据 logs/native-bridge-20261025/；辅助脚本 tests/native-bridge-20261025/。原有修改保留，未提交/推送。以下为历史版本记录。

## 2026-10-25 10:55 持久化缓存预安装排序优化已部署

当前运行库 SHA-256 `975c3bb356d68c92f2da428caf05e39627b36c1ee52c0037127335590079c9d1`，替换 c867874936a37…。以旧版匹配符号还原启动采样调用者，确认 QueueModule 排序比较器重复查询 startup_rank。改为每个候选只查一次，整数排名排序；无启动历史直接保留原序。保持稳定顺序、原有 K=16384 和所有内容/身份/UID/代际校验。

独立七轮测试：有历史 16384 候选排序 CPU 中位数 37.88→2.68 ms（-92.93%）；十组场景均改善。仅代表排序阶段，未测得游戏 FPS 改善。native bridge 已拆分成本并验证真实故障、嵌套调用、信号掩码恢复；生产异常路径未改。返回缓存实验仍默认关闭。

全套 4060 通过、9 条件跳过；跨 exec、>64 MiB AOT、私有库 UID/内容/包代际、两类基准通过。八个 ARM64 程序新旧对照通过 3% 回退门槛，安装后系统默认运行库再跑八程序及 smoke 全通过。运行库、AOT 工具、策略、镜像构建通过；只安装运行库，没有安装镜像/SystemUI/策略。broker/worker 二进制未变。

离线备份原组件、overlay、系统元数据、24 个应用旧 JIT 缓存，已下载 Mac 并逐一验证摘要；不是完整应用数据镜像，可再生 AOT 仓库未整体归档。停止会话后替换库并重启，186 个包/UID、应用数据及原配置保留；SELinux Disabled、fs-verity 默认 auto，monitor=0、memory=64 MiB、disk=128 MiB 等原属性未变。最终 boot=1、broker running、管理组件常驻、crash 缓冲为空，宿主未重启。

新构建/配置身份使旧翻译产物失配后按原机制重新生成，未手动清空仓库。备份及回滚脚本：`/var/lib/waydroid/deploy-backups/20261025-bridge-cache/rollback.py`。先正常停止 noctis 会话，确认 STOPPED 后运行，仅恢复 c867 旧库，不覆盖应用数据或缓存。

详见 [排序优化与 native bridge 成本报告](BERBERIS_BRIDGE_CACHE_20261025.zh-CN.md)。原始证据：logs/bridge-cache-20261025/；可复现辅助脚本与增量补丁：tests/bridge-cache-20261025/。保留原未提交修改，未提交/推送。以下记录为历史状态，本节为当前运行库版本；既有窗口兼容问题未在本轮处理。

## 2026-10-24 后续：哔哩哔哩全屏按钮限制已定位，未实施兼容修改

安装 APK 的全屏按钮先检查 `Activity.isInMultiWindowMode()`；freeform 返回 true
时提示“分屏模式下暂不支持全屏播放”并直接返回。实际点击和 APK 摘要/DEX/资源交叉
确认。此前标题栏尺寸修正未解决该应用兼容限制；不要当成输入坐标或方向请求问题。
本轮没有修改 APK、系统或窗口模式。详见 [诊断记录](BILI_FULLSCREEN_20261024.md)。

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

详见 [动态标题栏与窗口尺寸记录](SEAMLESS_CAPTION_METRICS_20261024.md)。备份保留在设备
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

详见 [返回缓存实验报告](BERBERIS_RETURN_CACHE_20261024.zh-CN.md)。源码增量与证据：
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
不等同完整应用数据镜像。详见 [实现与部署报告](BERBERIS_AOT_FASTPATH_20261024.zh-CN.md)。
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
详见 [私有库部署报告](BERBERIS_PRIVATE_AOT_20261024.zh-CN.md)，源码增量和证据在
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

详见 [部署报告](BERBERIS_AOT_DEPLOY_20261024.zh-CN.md)，完整证据和冻结组件在
`logs/aot-deploy-20261024/`。部分 APK 库先解压到应用 cache 的路径仍可能走 JIT；
本轮未做性能对照，未切换安全模式，Enforcing 端到端未验证。
本轮测试 APK 安装受 Play Protect 阻塞，已撤销本轮 session，未关闭验证器；
安装/升级/卸载全流程证据沿用上一轮。本次实测来源核对及生产服务读取。

以下“未正式部署”和旧库记录均为历史状态，以本节为准。

## 2026-10-24 SELinux 自动适配与诊断（已实现、未正式部署）

在系统 AOT/JIT 基础上补充只读状态检测与日志，默认跟随系统现有模式，不修改 SELinux。
明确区分 Disabled/Permissive/Enforcing/Unknown；接口被隐藏或无法读取时不误报 Disabled。
访问/映射拒绝记录 errno 和 JIT 回退，每进程每种操作限一次；保留 UID、文件和来源检查。
新增 `berberis_aot selinux-status`。见 [实现与验证](BERBERIS_SELINUX_AUTO_20261024.zh-CN.md)。

13 项新测试两轮随机顺序通过；完整原生回归 4038 通过、5 条件跳过，持久缓存跨 exec 另行通过。
Disabled 和私有命名空间 Unknown 下冷 JIT/暖 AOT、连接 DAC 拒绝/noexec 映射拒绝回退均实测通过。
原生组件、SELinux 静态策略检查、system/vendor 镜像和最终构建文件检查通过。
未切换宿主 SELinux 模式，Enforcing 端到端运行仍未验证。

当前最新候选库 SHA `ac9e2e03f544d1dc1865c133c7a295b8452cba349da6ce01126396df55f3367a`，
冻结产物、11 文件增量和证据位于 `logs/selinux-auto-20261024/`，此前未提交修改保留。
**正式安装的库仍为 `5f5be52ae9d6…`，并未部署候选库或新镜像。**
185 个原有应用/UID、配置和多窗口/64 MiB/ahead=1/monitor=0 保留；测试挂载/服务/仓库清理完毕。
宿主机未重启，SELinux 始终 Disabled，Waydroid 恢复 STOPPED。私有候选在
`/data/local/tmp/selinux-auto-20261024/candidate/`，未提交/推送。

## 2026-10-24 系统 AOT/JIT 集成（已实现、未正式部署）

新增 UID 1000 的 init 编译 broker、独立 nobody 编译进程、系统私有仓库与只读 FD 接口，
默认自动探测 fs-verity，并支持 `persist.berberis.aot_fs_verity=off`；不支持时继续使用普通 AOT。
包协调组件采用常驻系统应用和 PackageManager `PackageMonitor` 回调，覆盖开机、更新、
卸载和用户变化，定期完整核对；支持 APK 内未压缩 ARM64 ELF 切片。SELinux 域、
文件/属性上下文与 ioctl allowlist 已集成。系统仓库只接受系统配置，待编译队列有
1024 项控制内存保护，未限制 AOT 文件总容量。详见
[实现、验证及限制](BERBERIS_SYSTEM_AOT_20261024.zh-CN.md)。

完整 system/vendor 镜像和 SELinux 静态检查通过；最终原生套件 4026 通过、4 项按条件跳过，
独立新旧跨 exec、68,159,000 字节 AOT、fs-verity 支持/不支持/off、鉴权与包生命周期实测通过。
物理宿主机 SELinux Disabled，不能声称已完成 Enforcing 端到端验证；未运行 CONFIG_FS_VERITY=n
内核，实际覆盖的是根 ext4 不支持和独立临时 verity ext4 支持两条路径。

最终候选库 SHA `70e5f921fa0f534df13016aa3bde75bc8d23119d0159e4d918486efd2719e0f1`，
管理组件 SHA `3fb46085637464a9bfe01764dcaf9ea176af4b383c69fe3800213ae6d3b03611`。
冻结证据和脚本在 `logs/aot-system-20261024/`；31 文件本轮增量 `implementation.patch`
基于本轮起始工作树，原有未提交修改保留。未提交或推送。

测试覆盖已移除，185 个原有包及 UID 保留；系统库仍为 `5f5be52ae9d6…`。
原有配置及多窗口、64 MiB/ahead=1/monitor=0 保留，宿主机未重启，Waydroid 恢复 STOPPED。
未替换 system/vendor 镜像对，也未改变宿主机根分区特性。设备私有候选保留在
`/data/local/tmp/aot-system-20261024/candidate/`，所有测试仓库和 loop 镜像已清理。

以下为 2026-10-23 及更早的历史记录；当前状态见上方 2026-10-24 条目。

## 2026-10-23 Berberis 文件映射 AOT/JIT 核心实现（未部署）

活动 Berberis 工作树新增不可变源视图、共享配置/运行时身份、独立 ELF 编译、
文件 RX 代码映射与私有绑定表、同 UID 编译服务及原有 JIT 回退。默认关闭，
通过 `BERBERIS_AOT_DIR` 启用；尚未接入系统 init/SELinux/包生命周期/fs-verity。
详细范围与限制见 [实现与验证](BERBERIS_MAPPED_AOT_IMPLEMENTATION_20261023.zh-CN.md)。

本轮 4,019 项完整回归通过、4 项有意跳过；新旧跨 exec 均单独通过。
真实生成 68,159,000 字节机器码（26,750 单元、9 个窗口），最后窗口按需映射
1,388,544 字节后执行成功。UID 2000 服务冷运行 JIT、暖进程 6 次 AOT 命中、
服务重启及失配/不可用回退通过。`m nothing`、systemimage/vendorimage 构建通过。

源码/产品输出已前进到**未部署候选**，不再等同于 10 月 11 日部署源码。
候选库 SHA `8b33cd8dd9c599e0a00c3bd1f37d79713cd44df14dbfc103e08d34c79c11d8a0`，
build ID `f7fbb98c68ce2308ddd583cc4e6a32ff`。冻结于
`logs/aot-mapped-20261023/candidate-final/`。完整原工作树快照、21 文件任务增量和
日志在同目录父级；本轮开始时原有 117 项 dirty/untracked 状态保留，不能用 HEAD
单独重建旧部署。未提交/推送。集成仓库已有改动同样保留。

物理 AOSC 的系统库仍为 `5f5be52ae9d6…`，没有安装候选库或新镜像。
原 64 MiB/ahead=1/monitor=0 属性保持；私有测试服务已停止，物理 Waydroid 恢复
本轮开始时的 STOPPED 状态。设备私有候选留在 `/data/local/tmp/aot-mapped-20261023/`。
没有修改 Debian VM、应用数据、旧缓存或历史备份。无全应用性能收益声明。

## 2026-10-18 Waydroid Desktop 0.3 内嵌页签原型

独立本地仓库 `waydroid-desktop/` 实现 Electron/React 页签；Android 实际画面通过
私有 headless Sway → WayVNC Unix socket → 有界 Electron IPC → noVNC 接入。
桌面固定页签、按应用分组、同一应用多个任务、输入、返回、切换/关闭和主窗口退出回收
已实现。选中应用请求内部全屏，导航保持同一个视频/输入连接；关闭会重新查询窗口，
旧轮询结果不会覆盖操作后的状态。默认 1280×800、最高 30 fps、像素复制，尚未验证
真实 GPU/高帧率游戏。标题栏和尺寸过渡仍有产品化工作；不是多 Android 实例。

**只修改 `/data` 上的 Debian loong64 测试 VM，没有修改物理 AOSC 的 Android、
Berberis、数据或运行配置。** 物理设备状态仍参考下方 10 月 11 日记录。
VM 先备份后加装 10 月 10 日十个 Seamless 配套组件，再修复软件 HWC 的三处问题：
RGB565 SHM 格式、viewport 裁剪越界、默认 gralloc 旁路元数据错配造成的像素读取越界。
最后一处由原生 GDB 确认：921×54 的标题栏缓冲区被描述成 921×576。
最终 VM HWC SHA-256：`e419d1f2e0fac39aebf20c5a11fad1652b7a6fec42795adc3dd6137cf3777eb6`。
源码增量在 `features/seamless-a16/follow-ups/` 的三个 20261018 补丁，必须按
SHM → viewport → default-gralloc-metadata 顺序应用；不属于旧 artifact manifest。
三个补丁逆向/重新应用后精确还原十个文件；保留了已有 Android 未提交改动。

63 项 Python、4 项 Node、8 项 C++ 像素/裁剪测试通过；真实本机和 loong64 Electron
界面冒烟通过。常规计算器/文件页签流程及私有 Canvas/RGB565 双任务/输入流程通过。
Android 首次配置标记均为 0，Launcher HOME 与设置首页断言明确跳过；未代办向导。
系统设置源码和日志确认未配置时主动退出。此前一次 system_server pre-watchdog/
递归信号处理崩溃仍未证明修复，不得将有限回归表述为全场景稳定。
完整验证与限制见 `waydroid-desktop/docs/VALIDATION.md`。

VM 备份在 `/var/lib/waydroid/deploy-backups/20261018-tabs-seamless`、`20261018-tabs-shm`、
`20261018-tabs-viewport`、`20261018-tabs-metadata`，全部保留。停止 Android/LXC 后才能
用原始 overlay 回滚脚本或相应 `.before` 文件回滚，不清除数据。
证据在 `logs/waydroid-desktop-tabs-20261018/`，截图在
`waydroid-desktop/build/screenshots/tabs/`。

桌面包 `waydroid-desktop/dist/waydroid-desktop_0.3.0_loong64.deb`，SHA-256
`3228f4e5081546b5c8d5d2db494bd47cc7212550ae058125a3f497d17a3c9023`。
**桌面包没有捆绑这些新 Android 组件，安装器仍固定旧公开镜像。** 下一步应先制作
一致的配套镜像，再做稳定性与真实 GPU 验收，之后再扩展 Arch/AOSC 安装适配。
最终包已在测试 VM 安装，20 个已安装源码/UI/文档文件与本地哈希一致。
测试私有 probe 已卸载并刷新确认原有 14 个应用。最终普通 Electron 界面保持打开，
Android 已正常停止；私有显示进程/目录已回收，VM 9223 和本地 19223 调试转发关闭。
渲染进程确认 `NoNewPrivs=1`、`Seccomp=2`，没有禁用沙箱；用户可点击“启动 Android”
继续体验。最终包/普通启动校验分别见 `installed-hashes-final.txt`、`normal-launch-final.txt`。
尚未创建远程仓库或发布/推送本轮改动。

## 2026-10-11 16:21 CST 持久缓存后台维护优化已部署

按用户要求部署 **5f5be52ae9d623f35d048dcbe7043b67b600808505aa0ddd25628cc0d7cc097b**，
build ID `9b4241d28d098c819fbcc70f2e4f6be3`。安装 16:17:42，验收 16:21:03 CST。
权威产物 `logs/jit-cache-maintenance-20261011/candidate-final/`，源码/产品输出对应此版。
[实现、维护成本对照及部署记录](BERBERIS_CACHE_MAINTENANCE_20261011.md)。默认批量映射校验、
1 秒写入合批、64 KiB 分片 I/O 合并，并在分片写入之间处理需求读取。
部署前同二进制三轮维护对照 CPU −71.7%、写入量约 −27.6%；尚无原神整应用性能数据。

部署后 **4,010 常规测试通过/3 opt-in 跳过**，独立跨 exec 通过；实际安装库 8 类 ARM
负载正确，8 份私有记录对应新 build ID，JIT 拒绝/缓存解释入口/证据丢失均为 0。
另用实际安装库开启缓存执行冷/暖 vector_mix，结果均正确，暖进程观察到持久命中和提前安装。
boot=1、session/container RUNNING，框架 PID 206/251/463 验收期间稳定，新库无 deleted 映射，
最终 crash buffer 为空。69 个运行文件、11 overlays、31 属性、30 第三方包/UID 核对通过。

64 MiB/ahead=1/monitor=0、disk=128 MiB、cache/prewarm/IR/bundles=1 自动保持；多窗口 true，
十个 seamless overlays、宿主 boot ID `e49a5f58-73a1-43fb-85f5-e27944722431` 保持。
cfg/base.prop 及生成属性保持。仅重启 Waydroid，完整镜像仍为 9 月 26 日版。
应用数据、持久缓存、原监控记录和历史备份均保留，未提交/推送源码。

本轮回滚目录 **`/var/lib/waydroid/deploy-backups/20261011-161736-cache-maintenance/`**。
旧 **9a8e6a2f** 库、配置和 25 份历史记录已备份；旧库和记录归档下载后校验通过。
停止 noctis 会话，以 root 运行该目录的 `rollback-library.py`（python3），再以 noctis
启动 session/UI，核对 `saved-runtime-properties.json`。仅恢复 Berberis，保留 seamless。
13:19 那轮回滚脚本恢复更早的 8332b6aa，不能代替本轮回滚点。

验收证据在 `logs/jit-cache-maintenance-20261011/deployment-verified/`，配套
`deploy/`、`installed-full-suite/`、`installed-cross-exec/`、`installed-workloads/`、
`installed-cache-smoke/`。根目录 `result.json`/`device-final.json` 仍为部署前历史证据。
仅清理本轮 3 项 Android 私有测试上传和 1 项宿主候选上传。
历史原神启动崩溃未作为本轮修复项；实际缓存填充/热缓存窗口的 CPU/I/O 收益待后续采样。



## 2026-10-11 16:13 CST 持久缓存维护优化候选完成，尚未部署

[实现、测试、三轮维护对照及限制](BERBERIS_CACHE_MAINTENANCE_20261011.md)。针对下方原神采样
暴露的后台成本，新增前后两次批量映射/源校验、默认 1 秒写入合批、64 KiB 分片 I/O 合并，
并在各分片写入之间优先处理需求读取。原 128 条/2 MiB 队列上限、v3 格式、配额和源验证保留。
队列压力、显式 drain 和正常退出提前写入；不跨批次缓存 VMA 权威信息。

候选 **5f5be52ae9d623f35d048dcbe7043b67b600808505aa0ddd25628cc0d7cc097b**，
build ID `9b4241d28d098c819fbcc70f2e4f6be3`；权威产物
`logs/jit-cache-maintenance-20261011/candidate-final/`。源码/产品输出现在对应此候选，
**实际安装仍为 9a8e6a2f**，不可把产品输出当成已部署版本。

最终版构建成功，4,010 常规测试通过/3 opt-in 跳过，独立跨 exec 通过；父写 3 条，
不同 guest/host 地址的子进程命中 3 条且无重新入队，提前安装 3 条/4 入口。
标准微基准及 23 项 perf 运行完成。同二进制新旧维护策略交替三轮，中位 CPU
749.8→212.3 ms（−71.7%）、映射扫描 256→12、写入量约 −27.6%，读/写系统调用
约 −93.3%/−89.4%；六轮都重载并逐字节核对 256 条机器码。
这是合成维护成本，尚无部署后的原神 CPU/FPS 数据，不能换算为整应用提升。
上一轮独立旧版短微基准的性能门限限制仍保留，未重新宣称全部通过。

16:12:51 核对 boot=1、session/container RUNNING；宿主 boot ID
`e49a5f58-73a1-43fb-85f5-e27944722431`、LXC init 41110、框架 207/258/462、
11 overlays 和安装库均未变。64 MiB/ahead=1/monitor=0、disk=128 MiB、
cache/prewarm/IR/bundles=1 保持。未部署、重启或清理应用缓存/数据/旧备份。
仅清理本轮 9 项测试上传，维护脚本的两个私有上传已自动清理。

源码未提交/推送。起点 117 个脏/未跟踪文件中仅 6 个改变，其余 111 个 SHA 保持；
源快照、任务增量、冻结候选、完整验证均在 `logs/jit-cache-maintenance-20261011/`。
新增可复现脚本 `scripts/run-berberis-cache-maintenance.py`。
后续部署以 candidate-final manifest 为准，为实际安装 9a8e6a2f 新建回滚点，保留 seamless。
部署后应分别复查缓存填充和热缓存阶段的维护线程 CPU/I/O、需求等待；历史启动崩溃未作为本轮修复项。

## 2026-10-11 15:11 CST 原神 CPU 采样

[采样结果、方法、开销与限制](GENSHIN_CPU_PROFILE_20261011.md)。用户明确是了解正常游戏
负载，不是报告卡顿。未修改代码/属性、部署、重启或清理缓存。仍运行下方 9a8e6a2f 库，
64 MiB/ahead=1/monitor=0 保持。B 服原神宿主 PID 57951 / Android PID 10306。

最后固定 27 个持续存活线程，覆盖 98.19% 进程 CPU，40 秒/49 Hz/7,981 样本，
丢失/限流 0。用户态落点：生成代码 77.07%、bionic 10.81%、Berberis 原生库 4.02%、
Mesa 3.27%、ART 1.72%；可恢复原生翻译调用链约 0.19%。原神约 4.62 个逻辑 CPU，
UnityMain 0.90、NativeThread 0.77、缓存后台线程 0.43。JIT 失败累计/增量 0，
普通冷解释仍有增量。不能把生成代码执行当成现场编译，也不能推广 ART 占比到 UX 应用。

明确的通用优化候选是持久缓存：调用栈证实逐 job `FileIdentity`→`CaptureHotProfileRecord`
反复解析 maps，以及 `Persist` 重写分片。单独 20 秒缓存线程 I/O 的 `write_bytes` 增加
约 736 MiB。建议审计批量映射校验/可靠失效和写入合批/减少分片写放大；本轮未实现。
这是启动后继续填充缓存的窗口，不能断言完全热缓存成本或据此承诺 FPS 收益。

原始证据 `logs/genshin-bottleneck-20261011-1454/`，主要窗口 **stable-threads**。
早期全进程 perf 自身占约 0.7～0.94 个逻辑 CPU；改固定热点线程后的 perf 约 0.38% 单核，
另有约 0.1 核 Python 采集开销。DWARF 展开失败，FP 原生栈有效，生成代码完整 ARM 栈未解析。
不要把早期 `scene-final` 目录名当作最终低开销结果。部署/备份/原有脏源码状态保持。

## 2026-10-11 13:19 CST 扩展值 IR 优化已部署

按用户要求部署 **9a8e6a2f3e9df7b746a93ef664e0fb95929971382faef4af766241ee82e69530**，
build ID `00cd7e1ab1c45a07d19c3f6ec9c3db1a`。安装 13:14:41，验收 13:19:15 CST。
权威产物 `logs/jit-expanded-20261011/candidate-verified/`，源码和产品输出对应此版。
[实现、性能限制及部署记录](BERBERIS_EXPANDED_VALUES_20261011.md)。五类通用优化默认开启；
部署前三个独立旧版短微基准超门限的限制仍保留，没有重新声称整应用性能提升。

部署后 **4,003 常规测试通过、2 项 opt-in 跳过**，单独跨 exec 缓存复用通过。
实际安装库的 8 类 ARM 负载校验正确，8 份私有监控记录对应新 build ID，JIT 拒绝、
缓存解释入口和证据丢失均为 0。boot=1，session/container RUNNING，
zygote64/surfaceflinger/system_server 为 207/258/462，验收期间稳定；新库映射无 deleted 标记。
重启后的最终 crash buffer 为空；重启前的 09:45 Settings/Task 异常已归档，未声称修复。

69 个运行文件、11 个 overlays、31 项运行属性和 30 个第三方包/UID 核对通过。
十个 seamless overlays、64 MiB/ahead=1/monitor=0、disk=128 MiB、cache/prewarm/IR/bundles=1
及多窗口 true 保持。宿主 boot ID `e49a5f58-73a1-43fb-85f5-e27944722431` 未变。
仅重启 Waydroid；完整镜像仍为 9 月 26 日版本，应用数据、持久缓存和历史监控记录保留。
持久 cfg/base.prop 保持；生成的 `waydroid.prop` 唯一语义变化为
`waydroid.background_start=false→true`，来自 CLI session start，已核对宿主生成逻辑。
早期属性读取一次退出 127；等待 Android 启动完成后原有严格核对通过，未再次重启或修改库。

本轮回滚目录 **`/var/lib/waydroid/deploy-backups/20261011-131435-expanded-values/`**。
旧 **8332b6aa** 库、配置、25 份历史记录归档已备份并下载校验；原记录未删除。
停止 noctis 会话后，以 root 运行其中 `rollback-library.py`（`python3`），再以 noctis
启动会话/UI 并核对 `saved-runtime-properties.json`；该脚本仅恢复 Berberis，保留 seamless。
10 月 10 日的 Berberis 回滚脚本恢复更早的 0d0fbcca，不能代替本轮回滚点。
证据 `logs/jit-expanded-20261011/{deploy,installed-full-suite,installed-cross-exec,installed-workloads,deployment-verified}/`。
源码未提交/推送；旧备份均保留，仅清理本轮 3 项 Android 私有测试上传和 1 项宿主候选上传。

## 2026-10-11 12:52 CST 扩展值 IR 候选完成，尚未部署

[实现、性能与验证限制](BERBERIS_EXPANDED_VALUES_20261011.md)。五个通用方向已实现这一轮有界版本：
整数/SIMD 值图扩展、FP 环境与值分配统一、跨 FP 选择性寄存器保存、汇合边寄存器搬运、
更短的间接查表。标量新纳入 ABS/NEG；任意 CFG/栈 spill/其他标量算术保持原路径，无应用特判。

候选 **9a8e6a2f3e9df7b746a93ef664e0fb95929971382faef4af766241ee82e69530**，
build ID `00cd7e1ab1c45a07d19c3f6ec9c3db1a`，权威 `logs/jit-expanded-20261011/candidate-verified/`。
源码与产品输出对应候选；**实际安装仍为 8332b6aa（10 月 10 日版）**，不得误认已部署。
4,003 常规测试通过/2 opt-in 跳过，单独跨 exec、5 项 ASan/UBSan、16 项五轮开关对照、
8 类 ARM 五轮负载、7 个开源负载三轮/147 条结果通过。向量混合约 -38%、间接调用约 -15%，
开源负载整体持平。部分复杂块编译耗时增加；没有新 Geekbench 或原神帧率数据。

独立旧 microbench 三个短控制用例仍超 3% 门限，七轮长采样约 +3.2%～+8.5%。
反汇编证实 JIT 序列仅退出地址常量不同，退出 trampoline 68 字节相同；同二进制开关无同样退化。
具体封装/ELF 布局影响尚未分离，失败结果保留，不能声称所有性能门限通过，详见报告。

设备 boot=1，session/container RUNNING；宿主 boot ID `e49a5f58-73a1-43fb-85f5-e27944722431`
及 LXC init PID 2352 前后未变。11 overlays、安装库和 Berberis 属性保持；
64 MiB/ahead=1/monitor=0、cache/prewarm/IR/bundles=1、disk=128 MiB 保持。
恢复 FROZEN UI 后运行私有测试，未部署/重启/清理应用数据或旧备份；仅删除 24 项本轮私有上传。
crash buffer 有早于本轮的 09:45 Settings/Task 空指针，已归档未清除。原神本轮未运行。
现有 ART 仍主要以 switch 解释 Java/Dex，缺 LA64 优化 JIT/AOT 与 nterp；本轮未实现 ART 后端。
源码未提交/推送；相对本轮起点的 15 文件改动、原有脏源码快照及完整测试证据均保留。
后续部署应以候选 manifest 为准，新建旧 8332b6aa 的备份并保留下面 seamless 11 overlays。

## 2026-10-10 23:30 CST seamless 宿主缩放与全屏已部署

[实现、实机验收、限制与回滚](SEAMLESS_HOST_RESIZE_20261010.md)。window@1.4 将鼠标边缘/
角落缩放、最大化/全屏及 configure 尺寸连接到 Android 16 Shell。修复共享画布裁剪、
隐藏系统栏截获全屏输入、创建窗口时的 Wayland 队列死锁及首帧背景错误放大。
四边/角落拖拽、1920×1030 最大化、1920×1080 真正宿主全屏、标题栏还原、KWin
全屏/左半屏切换、边缘输入、SurfaceView 缩放/键盘及双窗口持续合成通过。
全屏保留 Android 标题栏，独立 DPI/跨屏比例仍未验证。

权威十文件 `logs/seamless-resize-20261010/candidate-final/`，完整 SHA 在 feature manifest。
services `a2c89c7a…`、HWC `067f7942…`、SystemUI `f0b22de6…`，新增 window@1.4 库
及配套 XML；window@1.3 保留。产品构建通过，宿主状态机 6/6；Android WmTests 被
五个原有编译错误阻塞，WMShellUnitTests 编译通过但设备安装未完成，不能称单测全通过。
安装会话已取消、探针已卸载，测试熄屏时间恢复 60000。完整界面及多窗口关闭重启已检查。

最终 boot=1、session/container RUNNING，框架 PID 206/256/450，crash buffer 为空。
30 个第三方包/UID 和宿主 boot ID 保持；多窗口 true，TapTap 独立窗口 543×761。
清除了旧 `wm size 1340x800` override；当前共享画布 1920×1080。persist width/height
仍为 1340/800，关闭多窗口重启仍使用该尺寸。完整界面没有新增整桌面视口缩放。
Berberis `8332b6aa…`、64 MiB/ahead=1/monitor=0 及其余缓存配置不变，11 个 overlays
全部核对；完整镜像只构建未部署。应用数据/缓存/旧备份及原有源码修改保留，未提交/推送。

本轮完整回退目录 `/var/lib/waydroid/deploy-backups/20261010-220026-seamless-resize/`。
停止会话和容器后用其中 `overlay.py rollback`，启动后再恢复 `wm size 1340x800`。
4/6/7/8/9 次迭代备份也保留，但不能代替本轮起点。回退全部 seamless 时，先回退本轮，
再按报告回退 10 月 8 日 geometry、210729、204039。不要删除备份或清理应用数据。

## 2026-10-10 20:56 CST 通用值 IR 优化已部署

按用户要求部署 **8332b6aa70e931ad5d6af022bdcf8310d44471c5639016b19e2abbc7ccfd959f**，
build ID `56e7434c1f588bc2e84e3e38d06042cc`。安装时间 20:53:50，验收时间 20:56:57 CST。
权威产物 `logs/jit-general-20261010/candidate-verified/`，源码/产品输出对应此版。
[实现、性能、边界及回滚](BERBERIS_GENERAL_VALUES_20261010.md)。五类通用优化默认开启，
没有应用身份特判；复杂 CFG、任意 spill 和未审计 FP 仍不在本轮范围。

部署后 **3,992 常规测试通过、2 个 opt-in 跳过**；单独跨 exec 通过。
实际安装库 8 类 ARM 负载校验正确，8 份私有记录对应新 build ID，JIT 拒绝/缓存解释入口/
证据丢失均为 0。boot=1，session/container RUNNING；框架 PID 206/251/479 在验收期间稳定，
zygote64/system_server 映射新库且无 deleted 映射，重启后最终 crash buffer 为空。
68 个运行文件、10 个 overlays、31 项运行属性和 30 个第三方包/UID 检查通过。
九个 seamless 文件 SHA 不变，多窗口 true；64 MiB/ahead=1/monitor=0、disk=128 MiB、
cache/prewarm/IR/bundles=1 保持，宿主 boot ID `f63e03e1-ec72-491b-aa48-deae6115c125` 未变。
完整镜像仍为 9 月 26 日版，应用数据、持久缓存、原监控记录和所有旧备份保留。

本轮回滚目录 `/var/lib/waydroid/deploy-backups/20261010-205344-general-values/`。
旧 **0d0fbcca** 库和记录归档已下载并校验。停止 noctis 会话后以 root 运行此目录
`rollback-library.py`，再以 noctis 启动会话和 UI，按 `saved-runtime-properties.json` 核对属性。
该脚本保留 seamless；旧 9 月 29 日脚本恢复更早的 61369f49，不能替代。
证据 `logs/jit-general-20261010/{deploy,installed-full-suite,installed-cross-exec,installed-workloads,deployment-verified}/`。
原 `verification.json` 仍是部署前快照，当前验收以 `deployment-verified/result.json` 为准。
只清理本轮私有测试上传。源码未提交/推送；未重跑 Geekbench 或游戏帧率，历史原神启动崩溃未作为本轮修复项。

## 2026-10-10 20:40 CST 通用值 IR 优化候选已验证（部署前历史）

[实现、性能、边界与证据](BERBERIS_GENERAL_VALUES_20261010.md)。完成 FP 环境跨整数/访存共享、
局部整数公共表达式/纯循环不变量、压力拆分、循环条件汇合、共享解码与更少活跃区间扫描。
没有应用身份特判；复杂 CFG、任意 spill 和未审计 FP 不在本轮范围。

源码及产品输出对应 **8332b6aa70e931ad5d6af022bdcf8310d44471c5639016b19e2abbc7ccfd959f**，
build ID `56e7434c1f588bc2e84e3e38d06042cc`。权威目录 `logs/jit-general-20261010/candidate-verified/`。
**实际安装仍为 0d0fbcca（9 月 29 日版）**，不要把候选构建误认成已部署。
3,992 常规测试通过/2 opt-in 跳过、独立跨 exec、5 个 ASan/UBSan 随机计划测试通过；
16 项五轮开关对照、8 类 ARM 五轮长采样、7 个开源负载三轮/147 条结果通过。
四类新增构造用例耗时约 -26%～-46%；真实负载整体持平。编译收益和额外成本均在报告中，
没有新的 Geekbench 或游戏帧率数据。早期失败/噪声数据保留，不作为最终性能结论。

恢复连接后从 STOPPED 启动 Waydroid 用于私有测试；boot=1、session/container RUNNING，
宿主 boot ID `f63e03e1-ec72-491b-aa48-deae6115c125`。安装库和 Berberis 属性前后相同，
64 MiB/ahead=1/monitor=0 保持，10 月 8 日九个 seamless overlays 保留。
没有清理应用数据、持久缓存、监控记录或部署备份；仅清理本轮私有临时上传。
crash buffer 包含早期私有断言失败，完整归档保留，不能称为空。源码未提交/推送。
后续部署为 0d0fbcca 新建备份，保留所有 seamless overlays；旧 9 月 29 日脚本恢复 61369f49。

## 2026-10-08 22:40 CST seamless 宿主边界与标题栏拖动修正已部署

[实现、验证、限制与回滚](SEAMLESS_HOST_GEOMETRY_20261008.md)。HWC 按任务图层并集设置宿主窗口，
输入保留 Android 坐标；Shell 鼠标标题栏拖动经 window@1.3 交给 KWin，按钮点击保留。
最终 Canvas 宿主 x=1515，Android bounds 不变；空白处/应用名称拖动、移动后输入、菜单、
单独关闭通过。同一 HWC 的 SurfaceView 纵向移动和右下角 resize 通过；完整界面也已检查。
原生宿主缩放/独立 DPI、触摸屏拖动及已有 Desk 根任务迁移限制仍在，不能宣称全部窗口管理完成。

权威九文件集合 `logs/seamless-geometry-20261008/candidate-final/`；本轮更新 HWC/SystemUI，
新增 window@1.3 库、vendor manifest、product compatibility matrix，配合原基础版其余四文件。
HWC `4d7e60a8…`，SystemUI `acc1ac33…`；完整 SHA 在 feature manifest。
最终 boot=1、session/container RUNNING，框架 PID 206/250/454，crash buffer 为空。
30 个第三方包/UID 保持，probe 已卸载；TapTap/小红书独立窗口分别 421×576 / 964×576。
多窗口 true，共享尺寸 1340×800，active_apps=com.taptap。宿主 boot ID 未变。
Berberis `0d0fbcca…`、64 MiB/ahead=1/monitor=0 及其他缓存配置保持，完整镜像仍是 9 月 26 日版。
源码未提交/推送，原有 ViewRootImpl/WaydroidAppCompat 修改保留，六项目补丁队列可重放。

本轮完整回退：停止容器后使用 `20261008-220911-seamless-geometry/overlay.py rollback`。
`20261008-222740-seamless-caption` 另存中间 SystemUI，不是本轮开始前的版本。
回退整个 seamless 必须先回退 geometry，再按基础报告回退 210729 和 204039 两个备份。
不要跳过新库/XML 的恢复；所有旧备份保留。下方 21:32 记录为历史状态。

## 2026-10-08 21:32 CST Android 16 seamless 基础适配已部署

已部署六文件 overlay：services.jar、surfaceflinger、Waydroid task service、
org.lineageos.platform.jar、SystemUI.apk 和 hwcomposer.waydroid.so。
最终产物 `logs/seamless-a16-20261008/candidate-final/`，完整路径和 SHA 见
[适配、验证与回滚记录](SEAMLESS_ANDROID16_20261008.md)。
`persist.waydroid.multi_windows=true`，当前 `waydroid.active_apps=Waydroid` 显示完整界面；
从宿主应用菜单或 `waydroid app launch` 启动可调整大小的应用会请求独立 freeform 窗口。

119/119 图层快照测试、原生 Binder 编号检查及剪贴板读取测试通过，system/vendor 镜像构建通过。
Canvas/SurfaceView 双任务持续刷新、Android task bounds 调整、宿主焦点/键盘提交、
单独关闭任务，以及设置/计算器双窗口通过；完整界面和关掉多窗口后的重启也验证。
多窗口使用直角等简化效果；已有前台全屏任务转换时的 Desktop 根任务归属仍有边界，
遇到被另一个任务隐藏时先关闭该任务再从宿主启动。游戏、复杂弹窗、独立 DPI 和完整宿主缩放未验收。

最终 boot=1，session/container RUNNING；zygote64/surfaceflinger/system_server 为 204/261/453，
crash buffer 为空，30 个第三方包/UID 与操作前一致，测试 APK 已卸载。
宿主 boot ID `db356e9c-67af-40fc-b6ee-dda219e41407` 未变。
Berberis `0d0fbcca…` 和 memory=64/ahead=1/monitor=0、disk=128、cache/prewarm/IR/bundles=1 保持。
完整镜像仍为 9 月 26 日部署版本，应用数据/缓存/旧备份保留；没有重跑游戏或翻译器全套性能测试。

源码未提交或推送；五个 owning projects 的功能增量已保存到 `features/seamless-a16/patches/`，
可用 `scripts/apply-seamless-patches.sh` 重放。原有 ViewRootImpl/WaydroidAppCompat 修改没有改变。
完整回滚需停止容器，先执行 `20261008-210729-seamless-a16/overlay.py rollback`，再执行
`20261008-204039-seamless-a16/overlay.py rollback`；二者均位于设备 deploy-backups，
精确命令见上方记录。最后 HWC 的前后库另存于 `20261008-211600-seamless-focus/`。
不要部署早期 candidate 或 candidate-v2，它们包含已观察到的显示/锁等待问题。



## 2026-09-29 19:50 CST 跨访存/浮点/分支值分配已部署

按用户要求部署最终验证库 **0d0fbccac2a479e67a6839592047474abc717f0826e640c63f125c98494d514f**，build ID `4465499366001b8df922749c289e562d`。
权威产物 `logs/jit-extended-values-20260929/candidate-verified/`；安装时间19:46:40，
验收时间19:50:34 CST。部署后 **3,982常规测试通过、2个opt-in跳过**，单独跨exec通过；
实际安装库8类ARM负载校验正确，8份私有监控记录对应新build ID。
boot=1，zygote64/surfaceflinger/system_server PID 207/249/476 在验收期间稳定；
zygote64/system_server已映射新库，无deleted映射，最终crash buffer为空。
58个固定运行文件、生成启动属性和30包/UID检查通过。
64 MiB/ahead=1/monitor=0、disk=128 MiB及cache/prewarm/IR/bundles=1保持。
本次替换Berberis库overlay并重启Waydroid，应用数据、持久缓存及监控记录保留。
完整镜像仍为9月26日，宿主boot ID `62cfecfb-4711-4349-afc1-7f0d0a6d0cae`未变。

回滚目录 `/var/lib/waydroid/deploy-backups/20260929-194633-extended-values/`，旧 **61369f49** 库及60份记录归档已下载并逐项校验SHA。
停止noctis会话后，以root运行同目录`rollback-library.py`恢复61369f49，再以noctis启动
会话并及时打开UI，恢复`saved-runtime-properties.json`。
证据 `logs/jit-extended-values-20260929/{deploy,installed-full-suite,installed-cross-exec,installed-workloads,deployment-verified}/`。
[实现、部署前性能及边界](BERBERIS_EXTENDED_VALUES_20260929.md)。本轮未重跑Geekbench或游戏帧率；
历史提前安装崩溃及应用ANR未作为本轮修复项。源码未提交或推送。

## 2026-09-29 19:42 CST 跨访存/浮点/分支分配部署前验证（历史）

[实现、性能及边界](BERBERIS_EXTENDED_VALUES_20260929.md)。新增普通整数访存和已审计浮点之间的
值存活分配、条件前向汇合及简单循环回边。不同版本在汇合处协调，循环用并行移动；
异常检查点保留精确架构状态，包括上一轮尚未写回的值。相邻浮点共享环境及未采用新计划的小片段
保留旧路径；压力溢出、复杂控制流、helper和未审计路径仍由既有JIT处理。

冻结库SHA `0d0fbccac2a479e67a6839592047474abc717f0826e640c63f125c98494d514f`，build ID `4465499366001b8df922749c289e562d`，
权威目录 `logs/jit-extended-values-20260929/candidate-verified/`。源码及产品输出对应此候选，
**实际安装仍为61369f49**；没有部署/重启、清理应用数据/应用持久缓存或全局属性更改。
3,982常规测试通过、2个opt-in跳过；单独跨exec、12项五轮开关对照、8类ARM和7个开源负载通过。
构造跨访存/分支/循环用例有收益，浮点用例基本持平；编译成本和体积代价详见报告，不能外推游戏或跑分提升。
安装库、宿主boot和Berberis属性前后相同，64 MiB/ahead=1/monitor=0保持。
新部署需为当前61369f新建回滚备份；现有20260929-170259脚本恢复bc7f595d。
未提交/推送；`history/`中的候选不可部署，最终权威证据为`verification.json`。

## 2026-09-29 17:06 CST 通用整数值 IR 已部署

按用户要求部署最终验证库 **61369f493a84ab879cabf322f96a64f46a10a8ae5c79fb6b084bc0eaada4ded4**，build ID `3e6eb3c202e26d3ff9f5f8916e677b8e`。
冻结产物 `logs/jit-value-ir-20260929/candidate-verified/`；安装时间17:03:08，
验收时间17:06:23 CST。部署后 **3,968 常规测试通过、2 个 opt-in 跳过**，
独立跨 exec 通过；实际安装库8类ARM负载全部校验正确，8份私有监控记录均对应新build ID。
boot=1，zygote64/surfaceflinger/system_server PID 208/262/476 在验收期间稳定；
zygote64/system_server映射新库且无deleted映射，最终crash buffer为空。
58个固定运行文件、生成启动属性和30包/UID核对通过；
64 MiB/ahead=1/monitor=0、disk=128 MiB及cache/prewarm/IR/bundles=1保持。
本次仅替换Berberis库overlay并重启Waydroid，应用数据、持久缓存、监控记录保留。
完整镜像仍为9月26日；宿主boot ID `62cfecfb-4711-4349-afc1-7f0d0a6d0cae`未变。

回滚目录 `/var/lib/waydroid/deploy-backups/20260929-170259-value-ir/`，旧 **bc7f595d** 库和60份记录归档已下载并校验SHA。
停止noctis会话后，以root运行该目录`rollback-library.py`恢复bc7f595d，再以noctis启动
会话并及时打开UI，恢复同目录`saved-runtime-properties.json`。
证据 `logs/jit-value-ir-20260929/{deploy,installed-full-suite,installed-cross-exec,installed-workloads,deployment-verified}/`。
[实现、部署前性能和边界](BERBERIS_VALUE_IR_20260929.md)。本轮未重跑Geekbench或游戏帧率；
历史提前安装崩溃及应用ANR未作为本轮修复项。源码未提交或推送。

## 2026-09-29 15:39 CST 通用整数值 IR 部署前验证（历史）

[实现、性能和限制](BERBERIS_VALUE_IR_20260929.md)。每次纯整数定义使用独立值编号，
反向活跃分析删除无用中间结果，九个 caller-saved 临时寄存器做线性扫描分配和末次源复用。
按指令数据流及缓存映射判断收益，没有应用身份特判；压力过高沿用原 JIT。
这一阶段为单入口纯整数片段，不跨访存/浮点/分支/helper，不是全局 SSA 或跨块分配。
保留现有 dirty-state/recovery 协议和全部寄存器保留规则。

最终库 SHA `61369f493a84ab879cabf322f96a64f46a10a8ae5c79fb6b084bc0eaada4ded4`，
build ID `3e6eb3c202e26d3ff9f5f8916e677b8e`，权威冻结目录
`logs/jit-value-ir-20260929/candidate-verified/`。源码和产品产物对应此候选；
**实际安装仍为 bc7f595d**，本轮没有部署或重启。其他候选是历史实验。
3,968 常规测试通过、2 个 opt-in 跳过；单独跨 exec 通过，child 3 hits、queued=written=0。
标准23项微基准/perf和12项五轮开关对照通过；构造整数序列耗时-57%～-80%，
8 类 ARM 和 7 个开源负载均正确且稳态没有超过3%退化门限，实际负载整体基本持平。
无收益 ADD 链编译成本仍约+4.55%；全活跃链约+7%，不能只报告运行收益。
真实故障及协作信号专项通过，不等于完整 guest 信号 ABI 验证。

结束时安装库、宿主boot和全部Berberis属性与开始时相同：64 MiB/ahead=1/monitor=0，
boot=1。未清数据/缓存/记录、未提交/推送。部署前为当前bc7f新建回滚备份；
现有20260928-205103脚本恢复0a8db1。没有新的游戏帧率或Geekbench结果。
后续扩大值IR覆盖到内存/浮点之间和热点分支需另做恢复语义设计，不能视为本轮已实现。
证据 `logs/jit-value-ir-20260929/verification.json` 及各 verified 目录。

## 2026-09-29 Geekbench 总分持平复查（只读）

[完整数据与后续方向](GEEKBENCH_OPTIMIZATION_REVIEW_20260929.md)。history.db记录4/5/6为
66/286、67/248、64/282；最新9月29日11:40开始，13:04完成。部署前→最新：
Photo Editor单核11→14（耗时-17.92%），Video Player20→26（-22.15%），
Structure from Motion50→55（-9.14%），Photo Editor多核77→87（-11.93%）。
最新前几项明显下降且波动：File Compression264→177，HTML5 68→53；后者四轮跨度38.3%。
不能认定优化无效，也不能没有采样就将退化归因缓存/温度/后台或JIT回归。
当前Geekbench Android3251/host6262于11:39启动，映射bc7f，无deleted映射；
宿主已重启，boot ID `62cfecfb-4711-4349-afc1-7f0d0a6d0cae`。boot=1，
64 MiB/ahead=1/monitor=0和其他Berberis配置保持，当前crash buffer为空。
只读采集，不改源码/库/配置、不重启或启动新跑分。未取得该轮逐阶段CPU样本。
下一步优先实际阶段采样/受控复测，随后评估FP区段跨整数/访存、虚拟寄存器/活跃分析、
热点循环边保留状态；已有块间连接、ReadV、局部IR和延迟写回，不应重复当成缺失功能。
证据 `logs/geekbench-review-20260929/`。部署与回滚身份仍以下方20:53记录为准。

## 2026-09-28 20:53 CST 连续向量浮点优化已部署

按用户要求部署最终验证库 **bc7f595d43a62606f5779c4b41ca684c5240ccba6a81db384937769e9b0b04ce**，
build ID `e8aa681dae9b8641cacbbab2d75e0c69`，冻结产物位于
`logs/jit-fp-span-20260928/candidate-verified/`。安装时间20:51:10，验收20:53:52 CST。
部署后 **3,960常规测试通过、2个opt-in跳过**；独立跨exec通过，实际安装库8类ARM负载
校验全部正确，8份私有监控记录的build ID均对应新库。
Android boot=1，zygote64/surfaceflinger/system_server的PID 207/248/476在验收期间稳定；
zygote64/system_server已映射新库且无deleted映射，最终crash buffer为空。
58个固定运行文件、生成启动属性及30包/UID检查通过；
64 MiB/ahead=1/monitor=0、disk=128 MiB和cache/prewarm/IR/bundles=1保持。
本次替换库overlay并重启Waydroid，应用数据、持久缓存和监控记录保留，完整镜像仍为9月26日。

回滚目录 `/var/lib/waydroid/deploy-backups/20260928-205103-fp-span/`；旧0a8db1库和60份记录归档已下载并校验SHA。
停止noctis会话后以root运行该目录`rollback-library.py`可恢复 **0a8db1**；
再以noctis启动会话、及时打开UI，恢复同目录`saved-runtime-properties.json`。
宿主boot ID `4e694abe-6228-48c6-a690-9b0c80a2add3`未变。
证据 `logs/jit-fp-span-20260928/{deploy,installed-full-suite,installed-cross-exec,installed-workloads,deployment-verified}/`。
这次部署未重测游戏帧率/Geekbench；性能与语义限制见[实现报告](BERBERIS_FP_SPANS_20260928.md)。
历史提前安装崩溃及Instagram/Play启动ANR未作为本轮修复项。

## 2026-09-28 19:57 CST 连续向量浮点部署前验证（历史）

[实现、最终性能、限制和证据](BERBERIS_FP_SPANS_20260928.md)。本轮先完成下方0a8db1部署，
再实现FP执行区段、缓存目标延迟写回、FPCR/FPSR共享和双精度输入检查复用。
至少两条相邻同精度的适用向量指令才启用，保留单精度比较/minmax、普通向量加乘、
标量/转换等旧路径；不是SSA或通用寄存器分配器。a3–a6仅在审计后的FP区段使用；
慢入口携带自己的脏位快照，在共同提交点更新目标；访存/分支/未知指令前结束环境。
新目标缓存只扩展到实际启用区段的指令，冷区域保留旧映射。
宿主FCSR相同时跳过串行化写回；此修正消除了LU的早期性能退化。

权威冻结目录 `logs/jit-fp-span-20260928/candidate-verified/`，库SHA
`bc7f595d43a62606f5779c4b41ca684c5240ccba6a81db384937769e9b0b04ce`，
build ID `e8aa681dae9b8641cacbbab2d75e0c69`。其他candidate目录是历史实验，不应部署。
工作区源码/产品产物对应此候选；**实际安装仍为0a8db1**，64 MiB/ahead=1/monitor=0保持。
新候选没有部署或额外重启/清数据/缓存/记录；没有提交/推送。

最终3,960常规测试通过、2个opt-in跳过；独立跨exec父子通过，child 3次命中、queued=written=0。
标准23项微基准/perf完成；4,608组独立ARM前缀参考分别验证两种检查设置，已有608数学形式
增加映射IR参考模式。真实PROT_NONE和SIGUSR1测试通过，但不等于完整guest信号ABI验证。
12项五轮同程序开关对照通过3%门限：连续单/双精度FMA耗时-41.92%/-52.85%。
8类ARM负载全部正确并通过门限；5个开源负载105组结果与LA64原生参考一致，LU稳态
**-14.73%**，其余约-0.54%～+0.42%。双精度FMA/比较代码体积有增加，不能只报速度。
没有新游戏帧率/Geekbench结果；早期失败候选和复测原始数据均保留。

已知旧问题：普通向量FADD/FSUB/FMUL/FDIV路径未完整维护FPCR/FPSR，本轮没有混入
该语义修复；不得因为无解释器回退就认为数值语义全覆盖。历史提前安装崩溃和应用ANR
原因未作为本轮修复项。部署本候选前按DEVICE.md核对当前0a8db1并新建回滚备份。

## 2026-09-28 18:56 FP IR / 受限延迟写回候选已部署

按用户要求安装冻结候选 **0a8db1e789665e832211f394840ae8e5af2fe14a01d668cbc44f1fef9ad3f9d7**，
build ID `9e8681a59de18f8713ff1c6f43c75f97`。安装时间18:52:09，验收18:56:16 CST。
部署后3,955常规测试通过、2个opt-in跳过，独立跨exec及实际安装库8类ARM负载全部通过。
Android boot=1，框架PID 206/252/484（zygote64/surfaceflinger/system_server）稳定，
前两类需映射库的进程zygote64/system_server已映射新库；最终crash buffer为空。
58个固定文件、生成启动属性、30包/UID检查通过；64 MiB/ahead=1/monitor=0保持。
仅替换库overlay并重启Waydroid，未清数据/缓存/记录，9月26日完整镜像不变。
宿主boot ID `4e694abe-6228-48c6-a690-9b0c80a2add3`未变。

回滚目录 `/var/lib/waydroid/deploy-backups/20260928-185204-fp-writeback/`，
`rollback-library.py`恢复上一版 **efc7**；旧库和记录归档均下载SHA校验。
停止noctis会话后以root运行脚本，再以noctis启动会话并及时打开界面，恢复同目录
`saved-runtime-properties.json`。历史提前安装崩溃、Instagram/Play启动ANR原因未处理。
证据 `logs/jit-fp-writeback-20260928/{deploy,installed-full-suite,installed-cross-exec,installed-workloads,deployment-verified}/`。
后续FP span优化在 `logs/jit-fp-span-20260928/` 单独开展，不能把新工作区候选当成安装库。

## 2026-09-28 18:43 部署前浮点 IR 与受限延迟写回验证记录（历史）

[实现、验证、性能和限制](BERBERIS_FP_IR_WRITEBACK_20260928.md)。最新工作区候选 SHA
`0a8db1e789665e832211f394840ae8e5af2fe14a01d668cbc44f1fef9ad3f9d7`，
build ID `9e8681a59de18f8713ff1c6f43c75f97`；匹配符号、测试和微基准已冻结。
设备仍是下方 **efc7**，本轮没有部署/重启；不要把工作区产物误当作已安装库。
宿主boot及全部berberis属性前后相同，64 MiB/ahead=1/monitor=0保持，boot=1。

热点 IR 增加浮点效果节点，保留未被改写的 GPR/向量事实，保持 FPCR/FPSR/NZCV
顺序；复用原浮点 lowering，无 fast-math/浮点死码删除。已审计纯整数/整数SIMD
路径可延迟写回缓存寄存器，整数立即数可直接写缓存目标；未缓存寄存器仍写穿。
分支、内部入口、普通出口、helper/系统/FP/未知指令前同步。普通整数访存可携带
脏状态，其故障出口按精确快照写回；成功的访存结果仍正常提交。FP 结果和标志
尚未延迟，不跨区域携带脏状态，不是全局分配器/SSA。不要扩大到未经审计的路径。
持久配置key现包含SIMD/FP/写回/快照开关，磁盘格式仍v3，build ID隔离旧代码。

最终冻结测试二进制 **3,955常规测试通过**，2个opt-in跳过；独立跨exec父子通过，
子进程3次命中、queued=written=0，guest/host地址不同。真实PROT_NONE故障验证
回退前ThreadState仍旧、恢复后精确；磁盘重载和重定位后也通过。SIGUSR1测试
用自定义host handler设置pending，验证同步回边退出，不等于全套guest信号ABI验证。
320独立编码、288独立ARM FPSR样本通过；旧解释器FPSR不完整，不能作通用浮点oracle。

同一微基准开关五轮对照：构造整数链耗时-50.59%、混合访存-30.46%；向量链+1.43%、
跨FP事实+2.90%、实际FP算术-0.23%，不能据代码变小断言提速。29常规控制和23项
标准微基准/perf完成。少数编译开销增加11%～38%，IR节点120→136字节，需保留此代价。
八类ARM负载全对：数字解析-9.29%、哈希-3.62%、RLE-3.25%，其余基本持平；
五个开源负载165次调用全对并通过3%运行时间门限，详见报告。没有新游戏帧率/Geekbench。

证据 `logs/jit-fp-writeback-20260928/`；`source-before/`、`source-after/`、`task.patch`、
`candidate-sha256.json`、`final-state.json`区分本轮与原有未提交改动。全局监控保持关闭，
未新采集全应用回退记录；旧提前安装崩溃、Instagram/Play启动ANR未作为本轮修复项。
未提交/推送。后续若用户要求部署，使用此冻结候选并按DEVICE.md执行库overlay流程；
当前实际安装与回滚备份仍以下方17:20部署记录为准，完整镜像仍为9月26日版本。

## 2026-09-28 整数 SIMD IR 扩展已部署

[实现、验证、性能及回滚](BERBERIS_SIMD_IR_20260928.md)。热点 IR 新增 MOVI/MVNI、向量
逻辑/NOT 和非饱和 ADD/SUB，跨 GPR/SIMD 保留常量信息，折叠常量与恒等运算；
每条客体状态仍写穿，Lite/内部入口截断事实，无浮点 IR、SSA 或延迟写回。
已部署冻结候选 SHA `efc700a1062f440e52cd1dbd5451ba85a96da364adef2b705f77c9f370910412`，
build ID `e18c1f09d756c77700de58e96b9ff54b`，替换上一版 7f81。
安装时间 2026-09-28T17:13:08.290008+08:00；验收时间 2026-09-28T17:17:48+08:00。

部署后 **3,945 常规测试通过**，2 个 opt-in 跳过；独立跨 exec 父子均通过，
子进程3次命中且 queued=written=0，guest/host地址不同。实际安装库八类 ARM 工作负载
checksum 全部正确，私有测试记录 build ID 与安装库一致；全局 monitor=0 保持。
boot=1、容器/会话 RUNNING；zygote64/system_server/surfaceflinger PID 为208/480/254，
验收期间稳定，前两者映射新库。30 包/UID、58 个固定文件及生成的启动属性文件验证通过。
启动属性文件采用此前保存的64 MiB/ahead=1/monitor=0，不能套用9月26日旧哈希；
base.prop与部署前备份逐字相等，cfg只有空行格式变化，解析内容相等。

部署前498独立编码检查、23标准微基准/perf、30项五轮同程序后端对照通过。
27项生成代码逐字节相同；三项构造负载耗时下降85.93%/12.59%/83.87%。
部分既有整数编译耗时增加约10%，不可忽略。八类通用负载稳态变化-0.20%～+2.27%；
五个开源负载165次校验一致，LU稳态下降6.73%，另四项约0%～+1.03%。
这些是部署前受控测量，未测新Geekbench分数、游戏帧率或多核。

回滚目录 `/var/lib/waydroid/deploy-backups/20260928-171301-simd-ir/`；`rollback-library.py` 恢复 **7f81**，
先以noctis停止会话，root运行脚本，再以noctis启动会话和界面并恢复同目录
`saved-runtime-properties.json`。旧库、60份记录归档均已下载SHA校验；原记录/缓存/数据保留。
仅更新库overlay并重启Waydroid，9月26日完整镜像不变；宿主boot ID
`4e694abe-6228-48c6-a690-9b0c80a2add3`未变。64 MiB/ahead=1/monitor=0、disk128及cache/prewarm/IR/bundles=1保持。

验收脚本晚开界面，曾观察到LXC自动FROZEN，getprop超时；打开界面后恢复，完整测试通过。
脚本已改为哈希检查前打开界面。恢复附近Instagram和Play商店各记录一次启动超时ANR；
最终crash buffer为空，但这不等于没有ANR，尚未证明其原因或与新IR的关系。
随后两个应用前台WARM启动均Status: ok（2.125秒/2.324秒）；17:20:41复查没有新增
ANR或fatal，framework PID不变。此复查不是重新冷启动或完整应用功能测试。
历史提前安装崩溃及Instagram子进程FD告警未处理。
证据 `logs/jit-simd-ir-20260928/`：`deploy/`、`installed-full-suite/`、
`installed-cross-exec/`、`installed-workloads/`、`deployment-verified/`；
冻结源码/候选和全部性能原始结果保留。未提交/推送。


## 2026-09-28 开源负载原生 / 翻译对照完成

[结果与限制](NATIVE_TRANSLATION_BENCH_20260928.md)。同一 Clang 21 编译 Android LA64 / ARM64，
同一设备/容器/逻辑 CPU 0；SciMark2-C、TSVC、Bullet、7zip LZMA 共14子项，
开启/关闭自动向量化两组，各三轮，504次调用全部校验通过，校验输出跨架构/模式完全一致。
向量组稳态翻译/原生耗时：LU25.15×、FFT15.99×、稀疏19.55×、间接寻址17.80–19.96×、
Bullet6.26–8.32×、LZMA4.16×。非官方综合得分，非JIT可实现提升倍数，也不能换算成游戏帧率。
Monte Carlo ARM向量版比标量版慢30.4%；反汇编有短整数SIMD状态更新，具体归因待专项采样。
复测脚本 `scripts/{build,run}-native-translation-bench.py`，说明 `tests/native-translation-bench/README.md`。
源码固定 LLVM test-suite `4c0824abd6755705b37248be0c83dc614154adbe`，保持干净；
构建 `../benchmark-workspace/build-{vector,scalar}`，证据 `../logs/native-translation-bench-20260928/`。
只部署独立测试ELF，未更新库/镜像或重启应用；benchmark单独env关闭持久缓存/监控，普通JIT保持。
全局64/ahead1/monitor0及库/boot身份前后相同。未采集新全应用回退记录；单线程，尚未测多核。
后续可对 LU 双精度、间接访存、短SIMD生成代码进行有原生基线的优化和回归检查。

## 2026-09-28 Geekbench新成绩与剩余空间评估

[本轮完整比较与限制](GEEKBENCH_OPTIMIZATION_REVIEW_20260928.md)。新成绩66/284，上轮52/213，
单/多核+26.92%/+33.33%；整轮122.11→82.94分钟。Photo Editor单核6→11、多核35→76，
Video Player13→20，物理/重建/光追明显改善；若干整数分项基本不变。
热身与正式计时接近的弱项仍偏慢，后续优先实际Photo Editor/Video Player阶段采样，
再评估浮点保护/状态成本、寄存器搬运和区域入口；缓存写放大是另一个已知候选。
未做严格构建/配置A/B，没有原生同算法基线，不承诺极限分数/剩余提升倍数。
当前Geekbench进程晚于成绩结束，未冒充完整跑分的回退或缓存计数证据。
本轮只读分析，库、64 MiB/ahead=1/monitor=0和启动默认保持。未跑新基准或部署。
证据 `logs/geekbench-review-20260928/`。下方的进程身份和11:19状态是此前观察。

## 2026-09-28 原神重启后卡顿排查与启动默认设置

[证据、处理、限制及回滚](GENSHIN_REBOOT_CACHE_SETTINGS_20260928.md)。宿主已重启，boot ID
`4e694abe-6228-48c6-a690-9b0c80a2add3`。原神以旧启动配置 16 MiB/ahead=0 启动；虽然此前 setprop 为64/1，
设备 waydroid.cfg 和生成的 base.prop 仍旧。用户明确要求 64 MiB 和提前安装默认开启，
已同时更新 `/var/lib/waydroid/waydroid.cfg` 与 `waydroid_base.prop`，并恢复当前 Android 属性。
monitor=0、disk=128、cache/prewarm/IR/bundles=1；不要恢复下面旧段落中的 16 MiB 或 monitor=1。
这次为本机启动默认设置，通用库 C++ 默认未变。未换库/镜像、清缓存/数据/记录或重启应用/容器。

场景内 31 秒：jit_fallbacks 累计/增量均0，缓存等待超时776，缓存线程占56.2%单逻辑CPU；
全进程写入约1 GiB，后续独立10秒确认缓存线程写入约103 MiB。UnityMain主要执行生成代码；
GPU累计引擎约7.18%。配置回落及写放大是已确认问题，但没有同场景新旧设置/库 A/B，
不能宣称持续卡顿已修复。原进程6619/2582检查期间结束，最终没有原神主进程，crash buffer空；
没有认定退出原因。下次启动时还应验证64/1实际对象及帧间隔，历史 ahead 崩溃/FD告警仍未解决。

配置备份 `/var/lib/waydroid/deploy-backups/20260928-111646-cache-settings/`（cfg/base.prop原文件，已下载SHA校验）。
只回滚配置时恢复两份.before，不要套用库回滚脚本。证据 `logs/genshin-reboot-lag-20260928/`。
下方进程/宿主身份与非持久试用描述都是历史状态，最新本机默认以上为准。

## 2026-09-27 通用 LSX 优化已部署，日常回退监控关闭

[实现、测试、性能及回滚](BERBERIS_LSX_COMPLETION_20260927.md)。
库 SHA `7f81c317c9dd10b93885b3c19d69a5290889f69081be194863034210cc9e0e06`，build ID `1a6b5819e96e43dd3ae92adf7a58d461`。
最终 3,933 常规测试通过、2 opt-in 跳过；独立跨 exec、八类安装库 ARM checksum、
普通/特殊 FP 参考共 3,735,552 次运算通过。首次测试脚本强制 monitor=0 导致三个
动态属性开关 fixture 失败，移除环境覆盖后全套通过；原始日志保留，未改库或断言。
部署前 38 汇编测试、23 标准微基准/perf 和三轮 A/B 通过，测量限制见报告。
32 位元素结构访存实测退化，保留原路径；写穿状态和异常语义规则保持。

安装时间 2026-09-27T21:56:08.822056+08:00。boot=1，framework PID 为
207/482/253，验收期间稳定，最终 crash buffer 为空。
宿主 boot ID `b1822023-e5d2-40d6-9801-4422932606ec` 未变；59 文件、30 包/UID 验证通过。
用户在部署验收期间要求关闭回退监控，最终 `berberis.fallback_monitor=0`。
memory=64、disk=128、ahead/cache/prewarm/IR/bundles=1；保存于本轮 `runtime-settings.json`。
**不要按旧段落或旧基线自动恢复 monitor=1。** 关闭期间没有实时缺口明细；需要时再开。
缓存和普通 JIT 运行保持；未量化监控关闭的性能收益。

回滚目录 `/var/lib/waydroid/deploy-backups/20260927-215604-lsx-completion/`，脚本 `rollback-library.py` 恢复上一版 **8064**。
旧库与 61 profiles 已下载校验，原始记录、应用数据、缓存、镜像、旧备份保留。
回滚后按同目录 `saved-runtime-properties.json` 恢复最新偏好（monitor=0）。
证据 `logs/lsx-completion-20260927/`；冻结候选和 8 文件源码 delta 保留，未提交/推送。
历史提前安装崩溃及 Instagram 子进程 FD 告警仍未解决；未重跑整场游戏或完整跑分。
没有新全应用缺口结论；下方应用进程身份和回退数据均为历史部署观察。

## 2026-09-27 19:54 原神索引 FMUL 与 TBZ/TBNZ 优化已部署

[实现、同机对照、验收和回滚](BERBERIS_INDEXED_FMUL_OPTIMIZATION_20260927.md)。库 SHA
`8064a78a1a2861ffda076e62c0e11b7a25aee9e76fb523c3944dfc63d7145d7f`，
build ID `322a803d0762a46f5887b72effc4c08a`，19:43:30 安装。
索引 FMUL 2S/4S 的普通输入使用 LSX 广播/乘法，保留浮点控制、异常和精确慢路径；
TBZ/TBNZ 直接提取缓存源的指定位，仍逐条写穿 ThreadState。
五轮同机 A/B：FMUL 4S/2S 耗时下降 88.19%/73.58%，对应构造区域字节减少 82.38%/71.47%；
分支与 ADD 交替基准下降 29.95%。八项对照在约 1.01% 内，不是游戏 FPS 或 Geekbench 新分数。

3,626 项常规测试通过（2 opt-in 跳过），独立跨 exec、23 项标准微基准/perf、八类安装库
ARM checksum 通过；旧/新安装库均完成 1,861,632 次 FP 参考运算，输出与 QEMU 相等。
初次全套一个缓存 prefix 用例失败；测试补上非阻塞写入的严格入队/落盘检查后 100/100
与全套通过，生产缓存策略未变。未在旧版 100 次或未改 fixture 的候选 30 次重复中复现。

原神 B 服 `com.miHoYo.ys.bilibili` 当前 Android 2725 / host 113409，
starttime_ticks=3808494，已核对实际新库映射；截至 19:54，累计 jit_fallbacks=0。
普通冷入口解释另计，不代表缺指令。已看到进入游戏后的剧情画面，保留进程供继续体验；
没有跳过剧情、进行战斗或测量同场景 FPS。截图和逐次身份记录见本轮 genshin-* 证据。
最终 crash buffer 为空，zygote/system_server/SurfaceFlinger=206/482/252 保持；
宿主 boot ID `b1822023-e5d2-40d6-9801-4422932606ec` 未变。
59 挂载文件与 30 包/UID 校验通过，唯一 overlay 为 Berberis。
memory=64、disk=128、ahead/cache/prewarm/monitor/IR/bundles=1 已在启动游戏前恢复。
这些属性仍非持久；历史提前安装崩溃和 Instagram 子进程 FD 告警仍未解决。

回滚本轮使用 `/var/lib/waydroid/deploy-backups/20260927-194324-indexed-mul/rollback-library.py`，
恢复上一版 **445f**，不要套用上一轮撤回 ff75 的脚本。备份保存旧覆盖库和 55 份 profile，
已下载逐文件校验；原始记录、数据、缓存、备份、GPU/Helper/Mesa/APEX 和镜像保留。
证据 `logs/genshin-indexed-mul-20260927-1925/`，source-before/source-after、五文件 task.patch、
release-candidate 和 release-sha256.json 对应最终部署。工作区原有脏状态保留，未提交/推送。
没有建立新全应用回退基线，后续按新 build 与进程身份比较。下一步是实际相同场景的体验/帧时间
对照；区域入口状态加载与缓存写入负载仍未优化。

## 2026-09-27 17:33 浮点优化已部署，应用子进程仍有独立告警

[实现、对照、验收及回滚](BERBERIS_FP_OPTIMIZATION_20260927.md)。最新库 SHA
`445f72c16a7186b4c7c46b2965709dd11419a359f1a70b0db77d65cd72d2e522`，
build ID `298871ad0099c5dbc03434d78edf4374`，17:23:49 安装。
共享区域内精确浮点慢路径、缩短 FMA 分类/状态读取、直接读取安全的 SIMD 缓存输入；
仍逐条写回 ThreadState。最终同机三轮 A/B 中 mixed/FMAX/FMA/reciprocal steps 耗时
分别下降约 6.85%/5.48%/11.36%/13.65%，对应构造区域代码缩小 85–91%。
没有重跑完整 Geekbench，不能宣称新分数或等比例应用收益。

验收中确认 Instagram guest fork 子进程继承默认 CodePool 锁的死锁；新增 pool →
TranslationCache 冻结/释放及修复前失败的并发回归。部署前后 3,625 常规用例通过，
两个 opt-in 跳过，独立跨 exec 另行通过；23 项微基准/perf、八类安装库 ARM checksum 通过。
八份探针 profile 无实际 opcode/build 缺口记录，不是全应用缺口结论。提前安装 fixture
一次失败后补上符合 try_lock 通知合同的有界重试；原失败事件未直接复现，生产策略不变。

Instagram 四轮主进程冷启动及两轮 Home/resume 通过，轮间及最终关闭后无残留进程；
第二轮截图确认 feed 加载。**第三轮 GPU 探测子进程 6112 有 fdsan fd 334 归属告警**，
栈在 FallbackMonitor::Open/close，signal 35 debuggerd 转储。主进程未退出，但此子进程
任务是否成功不能据此判断。FD 生命周期问题尚未修复；不能称后台完全干净，也不能称所有
Instagram/fork 问题已解决。日志保留在 release-launch-verification/logcat-3.txt 与 final-state。

Geekbench Android 6898 / host 85628，starttime_ticks=2994929，主页正常；17:30:20
精确库校验后 jit_fallbacks=0、普通冷入口解释=76,123。17:33:30 boot=1，zygote/
system_server/SurfaceFlinger=208/472/265；宿主 boot ID
`b1822023-e5d2-40d6-9801-4422932606ec` 不变。59 个挂载文件中仅 Berberis 改变，
30 个第三方包/UID 保留；唯一 overlay 是 system/system/lib64/libberberis_arm64.so。
memory=64、disk=128、ahead/cache/prewarm/monitor/IR/bundles=1 已在新应用启动前恢复。
非持久属性仍需重启后恢复；历史原神提前安装启动异常仍未定因，新 build 独立积累缓存。

本轮原始 ff75 库备份在 `/var/lib/waydroid/deploy-backups/20260927-170752-fp-opt/`
（37 份 profile），最终备份 `20260927-172346-fp-opt/` 保存中间 5ac1 库（47 份 profile）。
**完整撤销本轮需恢复基础镜像的 ff75，不能停在中间 5ac1**；以 noctis 停会话后，使用
最终备份目录中的 rollback-original-library.py 核对并移除本轮新 overlay，再重启/恢复属性。
没有换镜像、清数据/缓存/记录/备份，GPU/Helper/APEX 保留。

Berberis 七个源码/测试文件未提交，保留原有脏状态。证据
`logs/geekbench-fp-opt-20260927/`；release-source、release-candidate、task-release.patch
对应最终部署，ab-release 是最终三轮，ab-final 是浮点候选五轮。下一步重点是新完整成绩及
Photo Editor/Video Player 实际阶段采样；子进程 FD 告警单独跟踪。

## 2026-09-27 Geekbench 7 结果与优化方向

[详细分析](GEEKBENCH_OPTIMIZATION_REVIEW_20260927.md)。本次有效成绩单核 52、多核 213，
运行约 122 分钟；9 月 25 日历史成绩 52/209，不是受控 A/B。主要弱项 Photo Editor 6/35、
Video Player 13、Game Physics 25、Ray Tracer 27/158。多核八项均为 8 线程。
活进程 Android 12120 / host 19001，starttime_ticks=542354，仍映射 ff75 / e050 库。
累计 jit_fallbacks=0，普通冷入口解释=2,349,434；本次不支持继续把低分主要归于缺指令。
优先调查精确浮点/FMA/minmax 的状态维护、慢路径体积及 SIMD 寄存器搬运成本。
历史微基准已有明显成本证据，但尚无本轮分项 CPU 热点，未承诺 Geekbench 提升倍数。

宿主已重启为 `b1822023-e5d2-40d6-9801-4422932606ec`。采集时 memory=16，ahead/monitor
未设置；此 Geekbench 进程没有 opcode profile，不可套用旧记录。缓存 hits=5、
misses=387,734（99.963% Missing），prewarmed/index/preinstalled=0；三次采样不增长。
13:11:05 已按先前明确选择恢复 memory=64、disk=128、ahead/cache/prewarm/monitor/IR/bundles=1。
**未重启 Geekbench，其现有缓存对象仍是 16 MiB/ahead=false；下次新进程才采用新参数。**
属性仍非持久，未改镜像/库/生产源码/应用数据/GPU 选择，未重跑跑分或清理旧记录。
证据 `logs/geekbench-review-20260927-1305/`；没有新全应用缺口比较基线。


## 2026-09-26 19:10 最新完整镜像已部署

[镜像、验证及回滚记录](FULL_IMAGES_DEPLOY_20260926.md)。19:18:37 最终验收通过。
新 system SHA `73e264204667589729bf8b846a448bff04085ac9b5dbec79dbb7b33194fcc79c`，
vendor SHA `6b55e9495a7ce053b6d82292905e2b36190e41c19f2d9c29f65a7fe80f40701d`，
两分区 incremental=1790420521。Berberis 仍为下述 ff75 / e050 库，现直接来自镜像。
13 个旧覆盖文件的修复/配置均已合入，overlay_rw 当前无文件；Mesa、ART/runtime APEX、
Instagram 修复和 GPU 能力标记均保留。产品配置补入 unwind，避免完整更新漏装该工具。
未提交已有脏源码，未发布新版本；本地产物 `lineage-waydroid-23.2/out/full-images-20260926-185749/`。

boot=1，会话/容器 RUNNING，59 个运行文件哈希通过，30 个第三方包及 UID 保持不变。
3,623 常规测试、独立跨 exec、八类安装库 ARM 校验、14 组 GL、8 项原生媒体和
10 组 Java 媒体探针通过。Instagram 两轮冷启动（5832/6375）及前后台切换通过；
第一轮截图被通知栏遮挡，收起后第二轮确认首页已加载，不能称两轮都做了首页视觉验收。
最终 crash buffer 为空，zygote/system_server/SurfaceFlinger=207/484/262 保持稳定。
宿主 boot ID `bf0f7a04-7d87-4288-89b5-39e104a55ff8` 未变。

完整回滚目录 `/var/lib/waydroid/deploy-backups/20260926-191039-full-images/`，
保留旧镜像、覆盖目录、配置和 86 份 profile，哈希与下载归档已校验；原始数据/缓存/记录
未清理，Helper 与真实应用 GPU 选择未改。回滚用该目录的 rollback-images.sh 整套恢复，
随后按 DEVICE.md 以 noctis 启动并恢复属性，不要仅恢复历史单库覆盖文件。
memory=64、disk=128、ahead/IR/cache/prewarm/monitor/bundles=1，属性仍不跨重启持久保存。
无新全应用缺口基线或原神性能/稳定性结论，先前提前安装异常仍未定因。
证据 `logs/full-images-20260926-185749/`；解包临时目录已清理，镜像、日志与所有备份保留。


## 2026-09-26 18:45 Instagram 闪退与重开阻塞修复已部署

[根因、前后对照、验证与回滚](INSTAGRAM_STARTUP_FIX_20260926.md)。最新库 SHA
`ff75cbca2b503eea9a09cc974d7a80994a31fb654de8a5c70ac10a61852d4dec`，
build ID `e050522a27d0ca0b0b3829e148678da0`。修复 ARM64 陷阱字 `0xf4ccffcc`
被误解码为 CBZ 导致非法跳转，以及 guest fork 继承宿主调用表锁导致孤儿子进程死锁。
新增解码和 fork 回归均有修复前失败对照；19 项解码测试、3,623 项设备测试、独立
跨 exec 缓存用例和安装库八类 ARM 校验通过。四轮冷启动及前后台切换通过，轮间
关闭后无残留进程。18:50:28 Android 5587 主进程及 5842 fbns 正常，首页前台，
crash buffer 为空；本轮未出现 checksum mismatch，但不宣称独立修复所有历史故障。

最终备份 `/var/lib/waydroid/deploy-backups/20260926-184503-instagram-final/`
保存 ad3f 解码中间候选；**完整回滚的原 ac2ef 库在**
`/var/lib/waydroid/deploy-backups/20260926-183153-instagram-decoder/`。
两次各 85 份 profile 归档已下载校验，原始记录/应用数据/缓存保留；诊断阶段清理过
一个已确认死锁的孤儿，最终四轮验收无手工杀子进程。仅换 Berberis overlay，
Mesa/Helper/APEX 不变，无新镜像或源码提交，宿主 boot ID 不变。

IR/cache/prewarm/monitor/bundles/ahead=1、memory=64、disk=128，非持久属性仍需重启后
恢复。新 build 独立积累缓存；ac2ef 的全应用缺口基线已属历史，**本次未建新全应用
基线**。安装库探针只有八个独立进程，不可当作真实应用覆盖结论。
证据与最终源码六文件快照：`logs/instagram-fix-20260926-182036/`；用 `task-final.patch`
区分本轮修改与工作区原有大量未提交修改。中间 `launch-verification` 的第 3 轮原成功
输出作废（pidof 误认孤儿）；最终正确验收是 `final-launch-verification` 和 `final-state`。


## 2026-09-26 17:21 原神 B 服缓存命中复查（只读）

`logs/jit-cache-live-20260926-172055/REPORT.md`。当前为 B 服 `com.miHoYo.ys.bilibili`，
Android 5190 / host 138490（starttime_ticks=2975504），仍映射 ac2ef 库。
memory=64、disk=128、ahead/cache/prewarm/monitor/IR/bundles=1。17:20:50–17:21:00：
hits=39,071（含 alias=4,047）、misses=447,319，加载查询口径约 8.03%；该值包含
后台提前加载，不是 JIT 执行命中率。提前安装 16,825 条/66,089 入口，机器码约
39.81 MiB；驻留 67,107,740 字节/16,822 条，接近 64 MiB 上限。
10.02 秒 hits/读盘/淘汰/超时增量均 0；misses +320 全部 Missing，持久写入 +266，
jit_fallbacks=0。缓存确实复用，但不能用不同包/不同进程累计值宣称扩容性能收益。
先前 13:21 是官服，两者私有缓存分别积累。未改设置或重启，未更新缺口 profile 基线。

## 2026-09-26 16:19 Helper 逐应用 GPU 信息配置已部署

[功能合同](PER_APP_GPU_IDENTITY.md)与[部署、校验、回滚](PER_APP_GPU_IDENTITY_DEPLOY_20260926.md)。
Helper“实例详情 → 设置 → 应用 GPU 信息 → 管理应用”提供默认、真实 GPU、Mali、Adreno、自定义。
已同步更新 Mesa 两个 vendor 库、`ro.waydroid.gpu_identity_per_app=1` 与用户 Helper 安装目录；
Waydroid 重启后 boot=1，宿主未重启。Gallium SHA `34ae0b1352e7…`，EGL Mesa `89df7b39d378…`。
Berberis 仍为 ac2ef 最终库、drirc 原样保留；无全镜像构建/发布、无源码提交或数据/缓存清理。

备份 `/var/lib/waydroid/deploy-backups/20260926-161802-per-app-gpu-identity/`（旧图形库、
build.prop、overlay 状态和 81 份回退 profile）；Helper 备份
`~/.local/state/waydroid-helper-la64/gpu-identity-backup-20260926-161900/`。两份归档已下载校验。
候选构建与 19 Mesa、165 Helper + 11 subtests、元数据/GTK 检查通过；部署后真实系统 EGL
入口的 14 组 GLES 对照通过，能力/像素一致。安装版 Helper 加载 41 个实际应用，真实 CLI
保存/回读/恢复默认通过，完整 Settings 入口与原神编辑器截图通过。未做游戏画面或性能回归。
当前安装原神是 B 服 `com.miHoYo.ys.bilibili`，默认选择为空；现有内置 Mali 规则仅对应
官服 `com.miHoYo.Yuanshen`，不要把两者混同。未替用户改任何真实游戏的 GPU 选择。

重启前只读配置为 memory=16、ahead/monitor 空；部署后按用户先前明确选择恢复
memory=64、ahead=1、IR/cache/prewarm/bundles/monitor=1、disk=128，均回读确认。
这些 Berberis 运行属性仍不跨 Waydroid 重启持久保存；提前安装历史 SIGSEGV 原因仍未定。
16:23 Instagram 自动运行又报旧 setjmp checksum/SIGILL，未归为图形更新回归，也未声称修复。
完整 Helper 仍有原有可选 monitor-service/Spinner 销毁告警，新入口功能验证通过。
证据 `logs/helper-gpu-identity-20260926/deploy/`；此次没有生成新的回退缺口比较基线。

## 2026-09-26 13:21 用户试用：64 MiB + 提前安装

用户明确要求扩容并开启提前安装自行测试。已设 `berberis.code_cache_memory_mb=64`、
`berberis.code_cache_install_ahead=1`，cache/prewarm/monitor=1、disk_mb=128。
原神重启为 Android 13475 / host 87932（starttime_ticks=1852962），映射仍为 ac2ef
最终库；没有重编译、换库或清理数据/缓存。13:21:37 驻留 65,357,724 字节（62.33 MiB）/
16,111 条，提前安装 1,120 条/3,415 入口，证明两个开关均实际生效；hits=2,056、
alias_hits=113、evicted=0、jit_fallbacks=0。仅短启动采样，游戏体验由用户接着测试。
**用户本次显式选择覆盖此前保持 ahead=0 的运行建议，不要自动关闭试用开关。**
属性不跨 Waydroid 重启持久保存；源码仍默认 16 MiB / ahead=false，旧 SIGSEGV
原因仍未定。证据 `logs/jit-cache-64m-ahead-20260926/REPORT.md`；重启前原神 profile
另存该目录 tar.gz，旧全应用基线不变，后续比较注意新进程身份和四槽复用。

## 2026-09-26 13:09 原神缓存容量复查（只读）

`logs/jit-cache-capacity-20260926/REPORT.md`。仍为同一原神主进程 5537 / host 77194、
同一最终库。hits=16,131、alias_hits=2,507，驻留 16,777,096 字节/3,710 条，几乎满
16 MiB；累计淘汰 17,585，正式分片 50,658 条/82.44 MiB。10.03 秒命中/读盘/淘汰/
超时增量均 0；未命中 +1,056，均记 Missing，写入 +171，jit_fallbacks=0。
16 MiB 是持久记录池，非已安装机器码上限；容量偏紧，但当前新增 miss 不能主要解释
为淘汰。源码子入口索引启动时建立，当前 18,309 条；新写入仅更新 Bloom/驻留，不
增量更新子入口索引，下次启动重扫。建议同场景 16/64 MiB 对照，现有开关即可，
需应用重启；没有修改属性或重启。宿主可用 4.789 GiB、内存 PSI=0。
未导出回退 profile，下面部署的缺口比较基线保持不变；提前安装继续为 0。

## 2026-09-26 12:31 持久缓存复用已部署，提前安装默认关闭

[实现、测试与异常记录](BERBERIS_CACHE_REUSE_20260926.md)。部署 SHA
`ac2ef342ab62e16d1f08c43c80613ebcc1f428893a9bb053b4a474d95dfac7dc`，
build ID `f06cd37bd2b2454bbfda91de65b95825`；备份
`/var/lib/waydroid/deploy-backups/20260926-123147-cache-reuse-safe/`（保存 f659 候选）。
本轮前的 e28 多入口库在 `/var/lib/waydroid/deploy-backups/20260926-120434-cache-reuse/`。
已实现 v3 全入口索引、按需有限等待及独立启动顺序；**提前安装为实验功能，默认关闭，
部署时设备属性为 `berberis.code_cache_install_ahead=0`；13:21 用户显式试用设置见上。**
初始 f659 候选首次暖启动于 12:10:08 发生原神 SIGSEGV，Unity 先报 PlayableGraph
递归求值，随后 guest 空指针访问。用户确认此前未遇到。关闭提前安装的对照及后续
两次开启复测未重现（一次已进入实际场景），但不能排除疑似回归，也没有已修复结论。
因此源码与最终部署都将提前安装改为需显式 opt-in。
最终安全配置通过 3,622 常规用例与独立 exec；三种独立复用配置均通过，显式开启的
提前安装保留测试覆盖。源码未提交，冻结和日志 `logs/jit-cache-reuse-20260926/`，
最终设备证据在 `deploy-safe/`，早期 `deploy/` 属于 f659 候选。
最终部署后全套与独立 exec 再次通过，安装库八类探针通过，monitor=1、
install_ahead=0。原神冷运行 Android 4798 / host 76178 到达登录入口；随后暖运行
Android 5537 / host 77194（starttime_ticks=1598253）已进入实际游戏场景。
12:43:32 hits=16,078、alias_hits=2,501、index_records=18,309，preinstalled=0、
jit_fallbacks=0；最终配置下本轮未再见原神致命信号。没有 FPS/启动加速或长期稳定性结论。
**最新全应用/原神基线** `logs/jit-cache-reuse-20260926/deploy-safe/snapshot-postchecks/`：
当前 build 31 进程/16 包（原神 4 身份），dropped=0、缺口表实际解释=0；6 个编码仅
DC ZVA/BRK/GCS 拒绝。普通冷解释仍存在，skipped=66,847,998。缓存等待超时 7,009、
缓存写入 dropped=20,630 与监控 dropped 不同；后续可继续测量这些资源限制。
四槽会复用，比较需核对 build/pid/uid/started_ns。旧库/82 份 profile 已备份校验、
原始数据保留。现存 Instagram 旧 setjmp/SIGILL 不在本轮处理范围。

## 2026-09-26 11:14 持久缓存策略复查（只读）

[现状、Ryujinx/Ryubing 与 RPCS3 源码对照、后续建议](BERBERIS_CACHE_POLICY_REVIEW_20260926.md)。
原神仍是部署后首次运行的 Android 2705 / host 39920，同一 build。11:14:33–43 采样
hits=0、misses=419,139（+8,457）、prewarmed=0、disk_hits=5（+0）、written=31,246（+954）、
dropped=28,613（+2,121）；16 MiB 驻留记录池有 4,660 条，正式分片约 44.44 MiB/31,262 条。
该首次运行不能用于证明新库暖重启命中率；没有重启或改设置。源码仍是 resident miss
排队读盘后立即编译，预热只放入记录池、没有提前安装；新增多入口组尚无子入口→所属组
的持久索引。Ryujinx 启动前加载/安装并按 profile 补编译；RPCS3 PPU 分阶段检查、编译缺失
对象、链接并发布，SPU 另有已见 guest 程序记录和 LLVM 对象缓存。推荐下一步：全入口索引、
模块加载时有预算的提前安装、区分 Pending/Missing、避免读盘与热编译重复工作及细分统计。
本轮未实现或部署新改动，也未更新缺口 profile 基线。原始证据 `logs/jit-cache-policy-review-20260926/`。

## 2026-09-26 11:04 多入口 JIT 区域合并已部署

[实现、测试与回滚](BERBERIS_REGION_BUNDLES_20260926.md)。在默认 64 条源指令窗口内，
将热入口、BL/BLR 后续段和可达直接分支目标一起编译/持久化，最多 16 入口；
保留各入口的独立序言、寄存器写穿、调度与异常恢复。并非全函数 SSA 或原生调用栈。
初级入口可随同升级，已优化入口不再重复 gear-up；发布与失效共用锁，并保留旧代码范围。
持久记录为 BLA64JC3，外层仍是 v2 分片；新 build 重新积累缓存，不手动清理应用数据。
SHA `e28a61f01d5c0ee003ba8fa5d0e82c6df88067ecffa0154c84e0dbaa2ae7c0a7`，
build ID `6d5d2958adbd710cb1ceda70781aba3e`。库 overlay 更新，源码未提交，无新镜像。
部署前后各 3,612 常规用例及独立跨 exec 通过；29 个新增常规用例，另有开关对照负载。
实际候选/旧库 8 类 ARM 负载、6 配置、3 轮全部正确，稳态差异 -0.76%～+0.58%；
安装库 8 类独立校验通过，无缺口 profile 编码。调用对照缓存 18→3，启动 CPU -14.58%，
稳态 +0.53%；不能据此推断游戏帧率。
备份 `/var/lib/waydroid/deploy-backups/20260926-110358-region-bundles/`，旧库和 78 份
回退记录已下载校验，原始数据/缓存/记录保留。11:08 boot=1，IR/cache/prewarm/monitor/bundles=1，
zygote 205/system_server 451，宿主 boot ID 不变。Instagram 旧 setjmp/SIGILL 仍重现。
原神已重启，Android 2705 / host 39920 加载新库；11:08 采样 10,614 条记录含 53,583 入口，
其中 8,097 条为多入口；运行中的实际发布入口数从 12,856 增至 51,726，jit_fallbacks=0。
这是启动/当时执行观测，没有场景帧率或完整覆盖验证；计数不能与旧库不同路径直接作 A/B。
**最新全应用/原神比较基线** `logs/jit-region-bundles-20260926/deploy/snapshot-postchecks/`：
当前 build 30 进程/16 包，含原神 4 身份，dropped=0、缺口表实际解释=0；仅 DC ZVA/BRK/GCS 拒绝。
普通冷解释仍存在。保持比较时核对 build/pid/uid/started_ns，监控属性重启后需恢复。
任务冻结、增量补丁、测试与性能日志：`logs/jit-region-bundles-20260926/`。

## 2026-09-26 10:15 原神缓存块长度核查

`logs/jit-cache-block-length-20260926/REPORT.md`。同一库和主进程 host 24500，只读验证并解码
64 个正式分片的 129,072 条记录。实际 guest 长度平均 12.92 条、中位数 8 条，只有 2.61%
达到 live 配置的 64 条上限；56.27% 以 BL/BLR 结束、25.66% B/BR、15.53% RET。
88.59% 来自 libyuanshen.so；全部 key 和“文件身份 + 起始偏移”唯一，没有同入口多份记录。
短块主要遇到控制流边界，简单提高窗口不会跨调用/跳转自动合并。条件分支并非一律结束块，
块间已有生成代码连接路径，结束块不等于解释回退。所有记录保留 64 条 source window，
固定元数据与机器码展开也影响空间。分布按持久记录计数，不按执行次数加权；非全局原子快照。
没有改属性/缓存/源码或部署，未更新回退基线，也未测帧率收益。

## 2026-09-26 10:02 原神重启后缓存核查

`logs/jit-cache-restart-20260926-100157/REPORT.md`。用户重启游戏，events 确认旧主进程 4910
于 09:56:49 结束、新主进程 9681 于 09:56:51 启动；host PID 24500，库与开关不变。
新进程 prewarmed=7,970、hits=128、disk_hits=30,925、misses=484,006、written=22,169。
10.06 秒内 hits +0、misses +4,550、written +589、JIT installs +3,012、gear-ups +1,538，jit_fallbacks=0。
确实使用了跨启动保留的缓存，但实际复用仍少；不能把预热/后台读盘数当作实际命中，也未测启动时间或帧率收益。
当前正式磁盘分片约 105.01 MiB、驻留约 16 MiB。缓存写入 dropped=91,618（+1,026），与回退监控 dropped 无关。
两次进程累计值不可直接相减。只读采样，无重启/清理/属性修改；未导出 fallback profile，缺口基线未更新。
后续回退比较必须处理主进程身份变化，旧 4910 的记录可能被四槽机制覆盖。

## 2026-09-26 09:35 原神持久缓存复查

`logs/jit-cache-live-20260926-093331/REPORT.md`。只读原神 Android PID 4910 / host 15493，
按当前 build 重新确认内存偏移。hits=16、misses=728,345、written=103,517、prewarmed=0。
10.02 秒 hits +0、misses +218、written +74、JIT installs +144、gear-ups +74，jit_fallbacks=0。
64 个正式分片均为当前 build，合计 92,359,813 字节（约 88.08 MiB）；驻留记录 9,209 条/约 16 MiB。
确有持久复用，但本轮复用少，主要积累新库缓存。hits 不包含进程内已安装代码的反复执行，
也不能独立证明来自哪次启动；未做重启 A/B 或帧率测试。第二次采样的 pending 不计入正式分片总量。
本轮未改属性、重启、清理或部署，未重新采回退 profile，缺口基线仍是下方 09:22 目录。

## 2026-09-26 09:22 原神复查：实际缺口回退仍为 0

`logs/genshin-fallback-20260926-092245/REPORT.md`。主进程仍为 4910，库/运行映射/monitor=1 不变。
与 09:12 的 second 基线比较，4 个完整身份全部匹配，计数无倒退、dropped=0。
无新增编码，FMADD 未重现；5 个既有 DC ZVA/BRK/GCS 编码合计拒绝 13、增量 0，实际解释累计及增量均 0。
skipped=52,538,012、增量 1,077,403，增量全部来自主进程；普通解释活动仍存在。
本目录为最新原神定向基线；全应用基线不变。本轮只读，没有更改属性或部署。

## 2026-09-26 09:12 原神实际运行复查：无新增缺口，FMADD 未重现

`logs/genshin-fallback-20260926-091159/REPORT.md`。主进程 4910 存活，加载新库
`6cf920ae5ae2...` / build `a31d93ad28b134ef3a1210392c13c2ae`，monitor=1。
两次采样 4 个进程身份全部匹配、dropped=0；缺口表实际解释累计及增量均为 0，
修复前的 71 个 FMADD 编码均未重现。只有原神此前已有的 DC ZVA、两个 BRK、
GCSPOPM/GCSPUSHM 共 5 编码、13 次拒绝，各编码实际解释均 0，拒绝数两次未增长。
skipped=51,460,609；两次增量 71,971 全部来自主进程，说明普通解释活动仍存在，不能称完全不经过解释器。
**原神定向比较基线为本目录 second/**；全应用基线仍为下方部署的 snapshot-postchecks。
本次只读，不改属性/重启/清理/部署；结论限于当前已运行路径，不保证所有新场景零回退。

## 2026-09-26 08:33 原神 FMA 回退已修复并部署

[实现、验证和回滚](BERBERIS_FMA_DECODE_20260926.md)。修正 SQSHL/UQSHL immediate
过宽匹配，翻译与寄存器缓存分析共用合法形状检查，全部 71 个原神 FMADD 编码恢复 JIT。
另修正独立参考发现的 S/D FMSUB 精确抵消正负零错误。18 项新测试；部署前后各
3,584 项设备测试通过（含独立跨 exec）；1,863 编码/7,452 次 ARM 参考匹配，
候选及实际安装库探针未生成缺失 JIT profile。原有合法饱和移位覆盖通过。
SHA `6cf920ae5ae235f67264cd379bc044a9a0bd38b782ecfadd6b8be00943e08eb1`，
build ID `a31d93ad28b134ef3a1210392c13c2ae`。库 overlay 更新，无新镜像。
备份 `/var/lib/waydroid/deploy-backups/20260926-083326-fma-decode/`，旧库与 78 份记录
已下载校验；原始记录、缓存和应用数据保留。源码未提交，冻结源码 101 份在任务日志目录。
08:36 核对 boot=1，IR/cache/prewarm/monitor=1，zygote 207/system_server 472；
宿主 boot ID `c5164938-ab04-40b3-8368-8cea70f86e84`，此次测试/部署中未改变。
**新比较基线** `logs/jit-fma-decode-20260926/deploy/snapshot-postchecks/`：当前 build
27 进程/15 包，dropped=0，实际解释记录 0；仅已有 DC ZVA/BRK 拒绝。
原神尚未重新进入场景；此基线没有其主进程，不能宣称所有游戏路径无回退。
Instagram 自启动重现旧 setjmp checksum mismatch/SIGILL；其他 scalar FP 控制/异常语义仍待审计。
回退文件四槽会在进程退出后重用；比较必须核对 build/pid/uid/started_ns，保留已导出的旧主进程证据。

以下 00:10 和前一天 23:40 为修复前历史记录；其中 FMA 译码回归已由上方部署修复。

## 2026-09-26 00:10 原神退出后复查：主进程记录已轮换，FMADD 未修复

`logs/genshin-fallback-20260926-001013/REPORT.md`。当前库不变、monitor=1、dropped=0。
当前保留记录无新编码，仅 DC ZVA 拒绝 4、实际解释 0；**不能据此认定游戏无回退**。
原神主进程 15418 于 00:07:10 因 USER REQUESTED / REMOVE TASK 结束，现只剩推送服务 20254。
新服务复用了 `fallback-v2-2.bin`，旧主进程 profile 被覆盖；另 3 个历史身份匹配且计数不变。
因此无法计算上次采集到退出之间的主进程增量，也无法完整判断该区间有无新增编码。
下面 23:40 已保存的 69 个实际 FMADD 编码/15,599,389 次仍是未修复证据；当前表归零不代表修复。
本次只读，没有清理、重启或部署。本快照不取代旧主进程证据及全应用 22:40 基线。

## 2026-09-25 23:40 原神出现高频 FMADD 回退：译码回归已定位，未修复

`logs/genshin-fallback-20260925-234016/REPORT.md`。主进程 15418，当前库不变、monitor=1、dropped=0。
4 个身份两次全部匹配；71 个 FMADD S 编码，其中 69 个实际解释，累计 **15,599,389** 次，
两次采样增加 **94,214**，全部加数寄存器 S29，热点位于 libyuanshen.so。其余 DC/BRK/GCS 仅拒绝。
**原因是上一批 SQSHL/UQSHL immediate 提前匹配掩码过宽**：lite_translate_region.cc:930
把上述 FMADD 误送入 TranslateSaturatingLeftImmediate，后者拒绝 scalar=1/q=0，未到原有 FMADD 实现。
缓存分析 :482 也使用同一过宽模式。静态核对全部 71 编码成立；尚未修复/构建/部署。
当前原神缺口清单 `second/actual-gaps.json`（69 条）；完整含仅拒绝编码在 `second/current-build/report.json`。
此原神定向快照不替换全应用基线。后续修复需要负向译码/寄存器组合回归测试，避免只测新增 SIMD 本身。

## 2026-09-25 23:18 JIT 缓存定向核查

`logs/jit-cache-live-20260925-231552/REPORT.md`：当前库/运行映射已核对，cache/prewarm=1。
只读进程内原子计数：原神 PID 15418 的持久缓存 hits=6、misses=537,900、prewarmed=0、
written=59,886；10 秒 hits +0、written +401。金铲铲 PID 15571 hits=263、prewarmed=10,100。
缓存确实被调用并复用，但原神这轮持久复用量小。hits 不包含进程内已安装 JIT 块的反复执行；
disk_hits/预热不等于执行时命中，hits 也不单独证明跨哪次启动复用。build ID 更新会失效旧缓存。
未做重启 A/B 或帧率收益测试，未改属性/缓存/部署；此目录不是新的 fallback 比较基线。
用户明确不再要求前一轮“补齐”；SVC 直达处理函数已在 21:44 部署，没有新增 syscall 代码改动。

## 2026-09-25 22:59 金铲铲之战定向核对

`logs/jkchess-fallback-20260925-225835/REPORT.md`：3 个存活进程身份均与 22:40 匹配，monitor=1，
dropped=0。仅 DC ZVA 累计拒绝 4、实际解释 0，无新缺口。但 skipped 为 45,028,276，
相比 22:40 增加 2,063,413；源码确认这是未纳入缺口表的普通解释指令事件，包含冷执行/批次伴随解释。
因此“缺口表实际解释 0”不等于“完全不经过解释器”；不得混淆指令事件、回退切换次数或耗时占比。
该目录仅金铲铲单包快照，全应用基线仍是下方 22:40 目录。本轮设备只读。

后续源码核对：JIT/解释器均返回 DCZID_EL0=0x10（DZP=1，禁止 ZVA），正常清零函数会走普通存储。
**未修复隐患**：共享解码器的通用 SYS 分支把 DC ZVA 也处理成 NOP，解释器没有正确清零语义；
当前实际解释计数为 0 并不等于解释器已支持。若保留禁止声明需正确异常处理，若开放则须先实现并验证
清零/块大小/内存故障和 JIT，再同步能力声明。详情见上述金铲铲报告的源码核对段；本轮未改代码或部署。
用户随后明确接受当前禁用策略，暂不要求实现或开放 DC ZVA；上述潜在问题保留记录，不作为自动扩展任务。

## 2026-09-25 22:40 最新回退复查

`logs/fallback-after-boundary-20260925-224004/REPORT.md`：无新增编码，当前实际解释记录仍为 0，
上轮补齐 19 编码未重现。37 进程/17 包，dropped=0；仅已有 DC ZVA/BRK 拒绝。
23/27 旧身份匹配，4 个 Instagram 旧身份不再保留，新增 14 个身份；匹配身份无计数倒退。
部署 SHA/build、monitor=1、框架 PID 均不变。本轮设备只读，本目录为最新比较基线。
Instagram 再次出现既有 setjmp checksum mismatch/SIGILL，另见同错误 SIGABRT，未诊断根因。
当前 profile 集合不含 Geekbench/原神，不能推出已完成全应用复测。

## 2026-09-25 21:44 系统边界与 SIMD 缺口已部署

[实现、验证、部署及限制](BERBERIS_BOUNDARY_SIMD_20260925.md)。
ISB、SVC、MSR FPCR/FPSR、MRS counter、IC/DC 和 B 站 5 类 SIMD，
当前实际解释过的 19 个编码已全部覆盖。SVC 经现有 syscall 兼容层而不经解释器。
新增 83 项；部署前后设备 3,566 项通过（含独立跨 exec），宿主汇编 38 项通过。
独立 ARM 3,535 编码/961,520 次执行匹配；候选/安装库均通过信号、fork、线程、
计时器和自修改代码探针，均未生成缺口 profile。源码未提交。
SHA `5b0bc856a0f544a7cfbd181761b6bac08b7aa27383a2a79744c8a09a8eca9f58`，build ID `16721ce2940696c03368cc66ee6599f9`。
备份 `/var/lib/waydroid/deploy-backups/20260925-214421-boundary-simd/`：旧库与 71 份记录下载校验，原始记录保留。
21:47 检查 boot=1，IR/cache/prewarm/monitor=1，zygote 208/system_server 459，crash buffer 为空。
**部署后基线（已被上方 22:40 复查取代）** `logs/jit-boundary-simd-20260925/deploy/snapshot-final/`：
27 进程/15 包，dropped=0、实际解释记录 0；仅 DC ZVA/BRK 拒绝。
仍需用户复跑完整应用后比较，不能推断全部路径零回退。仅更新库，无新镜像发布。
监控非持久，重启后须恢复。另发现旧 scalar FADD 的 FPCR/FPSR/FCSR 语义问题待审计，
详见报告和 tests/boundary-simd/README.md；ART UX/Instagram 旧问题不属于本次已修复项。
以下日期的未修复状态为历史；21:08 ISB 和18:55 B站新缺口已由本次覆盖。


## 21:08 完整 Geekbench 之后的新比较基线

`logs/fallback-full-geekbench-20260925-210809/REPORT.md`：用户确认完整跑分完成，
多线程阶段占满 CPU、单核/多核有倍数差距。新编码 0，31/31 身份匹配，dropped=0。
B 站仍 5 类/10 普通编码，增量 0；原 61 编码未重现。
**但 Geekbench ISB（0xd5033fdf）从仅拒绝/实际解释 0，变为实际解释 27,791,107 次。**
样例和拒绝 PC 都在 libgeekbench.so；这是新的高频实际回退，需要后续排查，尚未修复。
不能把“没有新编码”说成“完整测试没有回退”。另 MSR FPCR/FPSR 增加 12,445 次，
该进程 SVC 增加 1,250,465 次。具体子测试/线程归因和耗时比例未采到。
当前库/monitor/框架 PID 不变；本轮只读，未部署或重启。此目录为最新基线。

## CPU 核数与 Geekbench Video Player 核查

`logs/cpu-report-check-20260925/REPORT.md`：当前 Geekbench 7.1.0 显示 Running Video Player。
官方同版本结果中该项属于单核套件，多核八项不含它。16 秒实测一个 worker 约 96.6% 单核占用。
实际 ARM64 探针 sysconf/get_nprocs/affinity 与 cpuinfo 均返回 8 个逻辑 CPU；
应用所有检查线程允许 0-7，逐级 cgroup 无 CPU 配额限制。宿主 4 核 8 线程。
因此没有支持“核数报成 1 导致这项单线程”的证据。ARM CPU 型号仍是兼容模拟值。
10 秒 perf 989 样本中 99.49% 在 memfd:exec 动态代码；未展开 guest 符号，未实测多核阶段。
未部署/改属性/重启/启动跑分。HomeActivity 可承载测试对话框，不能据此认为 benchmark 空闲。

## 20:44 最新回退复查

`logs/fallback-after-geekbench2-20260925-204401/REPORT.md`：普通与系统寄存器均无新增编码。
31/31 身份匹配，dropped=0。B 站仍 5 类/10 编码，累计 624,765 次、增量 0。
已有 SVC 增加 201,728 次，MSR FPCR 合计增加 4 次；原 61 编码未重现。
库/monitor/框架 PID 不变。本轮只读，此目录为最新比较基线。

## 20:36 最新回退复查

`logs/fallback-after-geekbench2-20260925-203607/REPORT.md`：普通和系统寄存器均无新增编码。
31/31 身份匹配，dropped=0。B 站仍 5 类/10 编码，累计 624,765 次、增量 0。
已有 SVC 增加 946,360 次，MSR FPCR/FPSR 合计增加 63 次；原 61 编码未重现。
库/monitor/框架 PID 不变，本轮只读。此目录为最新比较基线。

## 20:12 最新回退复查

`logs/fallback-after-geekbench2-20260925-201143/REPORT.md`：无新增普通缺口，
B 站仍 5 类/10 编码、累计 624,765 次，普通解释增量 0；原 61 编码未重现。
新增 Geekbench PID 7473，只有 7 个新系统寄存器编码：3 个 MSR FPCR/FPSR
实际解释 8,253 次，4 个 MRS CNTVCT_EL0 仅拒绝、解释 0。
30 个旧身份全匹配，共 31 进程/17 包，dropped=0；库/monitor/框架 PID 不变。
此目录是最新比较基线；当前待补齐 ordinary-gaps.json 仍为 B 站的 10 编码。
本轮只读，未修改、清理或重启。

## 19:04 最新回退复查

`logs/fallback-after-geekbench2-20260925-190333/REPORT.md`：无新增编码，
仍为 B 站 5 类/10 个普通缺口，保留累计解释 624,765 次。原 61 编码未重现，dropped=0。
28/30 旧身份匹配；B 站 2 个旧身份不再保留，另有 2 个新身份，不能当作完全相同身份增量。
部署哈希/monitor=1/框架 PID 206、470 不变；本轮只读，未清理或重启。
此目录为最新比较基线，ordinary-gaps.json 是当前待补齐清单。

## 当前部署：Geekbench 第二批 14 类/61 编码

[实现、验证、部署与回滚](BERBERIS_GEEKBENCH2_COVERAGE_20260925.md)。
SHA `8b9ca9a3f03670b75ce52e91746f5fdc999a393622ab240700397bddeed7bf49`，
build ID `a6594ae3cb21c9d8f3dfdbe07882fa4b`。
18:06/18:38 的 61 个普通缺口已全部可翻译，并覆盖同族合法形态。
新增 790 项测试；独立 ARM 参考 2,627 编码/4,417,856 次执行。
部署前后完整回归均 3,483 项通过（含独立跨 exec），候选与安装库探针输出均匹配 QEMU、
被测普通编码无回退、dropped=0。最终框架 PID 206/470 稳定；18:58 Instagram 重现已知
setjmp checksum mismatch/SIGILL，见 deploy/post-crash.log，本轮未修复该旧问题。
boot=1，session/container RUNNING，IR/cache/prewarm/monitor=1；monitor 重启后须恢复。
新备份 `/var/lib/waydroid/deploy-backups/20260925-185550-geekbench2-coverage/`，
旧库及 66 份记录归档已下载校验。原记录、应用数据、持久缓存、镜像保持。
最终新基线 `logs/jit-geekbench2-coverage-20260925/deploy/snapshot-final/`：30 进程/16 包，
dropped=0。本轮原 61 编码未重现，但另出现 **5 类/10 新普通缺口**，累计解释 235327 次：
USQADD、LD4R、LD2R、URSHL、立即数 SQSHL。完整清单 ordinary-gaps.json，汇总 REPORT.md。
**这 10 个新编码尚未补齐，是下一步工作。** 初始 snapshot/ 的 13 进程启动基线已被此最终基线取代。
本轮还修复解释器 SQABS/SQNEG/scalar SQXTN 漏写 FPSR.QC。
源码未提交；本轮前态/差分/最终源码与产物 SHA 都在 `logs/jit-geekbench2-coverage-20260925/`。
后续用户复跑后按新 build 和进程身份比较，不能由启动基线或探针推断全应用零回退。
ART UX/JIT 后端、Instagram setjmp 旧问题不在本轮范围；15:25 回溯修复保留。
以下条目均为历史。

## 2026-09-25 旧备份清理

已按用户要求清理本地 17 份过期镜像解包树及 LA64 78 个旧镜像/传输副本，
实测分别释放约 35.8 / 49.7 GiB；记录 `logs/backup-cleanup-20260925/REPORT.md`。
源码、当前输出、最新回退证据、当前运行数据/镜像/overlay 均保留。
完整回滚点保留 09-19 full-images、09-25 unwindstack、09-25 geekbench-coverage。
历史报告中的更早镜像路径/解包树可能已删除，使用前查清理清单。
8 月 9 日约 56 GiB 的旧应用数据快照保留，尚未收到单独删除回复。
清理后 boot/monitor=1、框架 PID 205/459，当前库哈希一致。

## 历史部署：17:07 Geekbench 7 类/23 编码

[实现、验证、部署与回滚](BERBERIS_GEEKBENCH_COVERAGE_20260925.md)。
SHA `a81234d19e3049a40dcc58d28a720f1b658dbccf926783abcfc5bb16f0649c9a`，build ID `e08aef58933ef4dd015e23fd60dd5e05`。
新增 42 项，最终库部署前后 2,693 项设备用例通过（含独立跨 exec），宿主汇编 37 项通过。
实际安装库 ARM 探针匹配 QEMU 的 359,040 次执行，本轮普通编码没有回退，dropped=0。
boot=1、session/container RUNNING，IR/cache/prewarm/monitor=1。monitor 重启后须恢复。
备份 `/var/lib/waydroid/deploy-backups/20260925-170720-geekbench-coverage/`：旧库与 64 份记录下载校验通过；原始记录未删除。
新基线 `logs/jit-geekbench-coverage-20260925/deploy/snapshot/`，
10 个新 build 进程/6 个包，dropped=0。
源码未提交；本轮改动/冻结源码/产物在 `logs/jit-geekbench-coverage-20260925/`。
下一步用户复跑 Geekbench 后按新 build/进程身份比较回退，不能从探针推断全应用零回退。
ART UX/JIT 后端和 Instagram setjmp 旧问题不在本轮修改范围；15:25 回溯修复保留。
下文为历史采样/部署记录，旧库哈希和旧 PID 不能用作当前值。

## 18:38 缺口采样（已由 18:55 部署补齐）

`logs/fallback-geekbench-after-deploy-20260925-183747/REPORT.md`：新增普通缺口 **11 类/57 编码**，
全部 Geekbench，新增解释 241,867,447 次；主要为 SABD、SHSUB、SADALP、SQABS、SHADD。
另有 UHSUB、SRHADD、UABAL、SCVTF 4S、scalar SQXTN、SQNEG。
加上 18:06 未修复项，现为 **14 类/61 普通编码**，完整清单 ordinary-gaps.json。
额外 5 个 MRS CNTVCT_EL0 仅拒绝、实际解释 0；24 身份均匹配，dropped=0。
先前已部署 23 编码未重现。监控开启，尚未补齐/部署这轮新缺口。

## 18:06 缺口采样（已由 18:55 部署补齐）

`/home/noctis/aosp-la64/logs/fallback-geekbench-after-deploy-20260925-180604/REPORT.md`：Geekbench PID 4887 新出现普通缺口 **3 类/4 编码**，
FACGT 4S 两个编码合计 37,045,931 次、STNP D pair 366,263 次、FCVTZS 2S #8 110 次。
另新增 MSR FPSR,x8 5,289 次边界解释。24 身份均匹配 17:38，dropped=0；
上轮 23 编码未重现。编码与进程证据在该目录 ordinary-gaps.json / analysis.json。
本轮只读采集，尚未修改/部署；优先 FACGT，再 STNP/FCVTZS。

## 17:38 回退复查（最新比较基线）

`logs/fallback-geekbench-after-deploy-20260925-1738/`：24/24 身份匹配 17:19，
新增编码 0、无普通运算缺口，dropped=0。Geekbench PID 4887 增量仅 SVC 58,942、
MSR FPCR 370；前台仍为 HomeActivity。系统库/monitor/框架 PID 均不变。

## 17:19 部署后回退复查

`logs/fallback-geekbench-after-deploy-20260925-1719/REPORT.md`：当前 build 24 进程/16 包，
dropped=0，部署基线 10 身份均保留。无新普通运算指令缺口，已补齐 23 编码均未重现。
Geekbench PID 4887 当前进程累计 SVC 26,906、MSR FPCR 1,642；Google Play 服务另有
少量 DC CIVAC/IC IVAU/ISB 解释。monitor=1，框架 PID 205/459 稳定。
本次只读采集，未清理或重启；继续复测后可按此新快照比较。

## 最新回退采集（2026-09-25 16:38 续查）

16:38 相比 16:28 新增 3 编码，普通缺口现为 7 类/23 编码，累计 328,038,499 次；
新增普通解释 287,461,635 次。52 身份均匹配，dropped=0。
增量证据 `logs/fallback-geekbench-20260925-next/`，仍未补齐/部署。

### 16:28 初次记录

[Geekbench 回退报告](GEEKBENCH_FALLBACK_20260925.md)：`com.primatelabs.parkdale` PID 10067，
新出现 7 类/20 个普通拒绝编码，其中 19 个实际解释，累计 40,576,864 次。
SRI、scalar D 整数 ADD、SADDLP、SRSHL、SADDLV、UABDL、SABA；另一个 SADDLP 仅拒绝。
当前库 build `10f5ced967cfe2984b2cc207b1149029`，全应用 monitor=1，dropped=0。
具体清单 `logs/fallback-geekbench-20260925-1628/ordinary-gaps.json`；尚未修改或补齐这些编码。
这是新进程留存累计，不能作为几秒内采集增量；本次没有清理数据或重启应用。

## 最新 UX 现场采样（2026-09-25 16:15–16:19）

[采样报告](ANTUTU_UX_SAMPLE_20260925.md)：安兔兔 7408 的 ActivityUILagTest 仍在运行。
独立 20 秒主线程 perf 样本 98.31% 在 libart，明确 OSR 热点桶合计 33.75%；
自然 ANR 栈为 RecyclerView 滚动下的 ConstraintLayout 求解/测量，主动栈为文字 Emoji 处理。
ART JIT code entries/成功编译均 0，源码缺 LoongArch64 优化编译后端；usejit 却为 true，
存在无效编译/OSR 重试。优先排查 ART 执行开销；本轮未改代码/属性或重启。
应用 7408、zygote 207、system_server 455 均存活，monitor=1。
另外真实应用 generic JNI trampoline 的 native 回溯重复 PC 至 512 帧；Java 栈有效，
但主动全线程转储约 14 秒，不能作为低开销采样。证据 `logs/antutu-ux-sampling-20260925-1615/`。

## LoongArch64 堆栈回溯已部署（2026-09-25 15:25）

[实现与验证](UNWINDSTACK_LOONGARCH64_20260925.md)。`system/unwinding` 已补本机/远程/
ucontext 寄存器、DWARF、信号帧、ELF 架构和 ART JIT/DEX 描述符等路径；PC 独立于
32 个 GPR，避免与 DWARF f0 编号冲突。Perfetto 堆分析的寄存器传递同步适配。
当前候选修复的是 ANR 堆栈采集递归 abort；安兔兔 UX 卡顿热点仍未确定。

设备完整套件 1,092 通过/6 跳过，宿主 1,081 通过/13 跳过；零失败。
Perfetto 专项 11 项设备测试通过。隔离命名空间中，重编译 ART 连续三次 SIGQUIT
写出 Java/native 栈并存活；主动 SIGABRT 探针输出含 8 帧的符号化 native tombstone。
system/vendor 镜像构建及最终校验完成；部署使用 APEX/文件 overlay，未替换镜像。
部署后设备 1,092 项与 Perfetto 11 项再次通过；实际安装 ART 三次 SIGQUIT 生成完整栈并存活。
详见 [部署报告与回滚](UNWINDSTACK_DEPLOY_20260925.md)。

证据与冻结产物：`logs/unwindstack-la64-20260925/`。`deployment-artifacts.json` 记录
10 个配套文件的路径/哈希，`candidate-sha256.json` 覆盖测试与产物，`image-sha256.json`
记录镜像哈希。部分部署不能只换 system libunwindstack：须包括 ART APEX 库、
内联寄存器读取方 libart、静态链接回溯器的 linker，以及 heap profiler 配套组件。
实际设备使用封装的 APEX，已部署 ART/runtime 两包和 6 个系统文件。
备份 `/var/lib/waydroid/deploy-backups/20260925-152545-unwindstack/`，下载校验通过。

部署后最终复查：容器 99855，zygote 207，system_server 455，boot=1、monitor=1；
新库和 APEX 哈希/映射核对通过，Berberis SHA 仍 `b54600f6da72...`，见 `deploy/final-state.txt`。
15:28:21 Instagram 的启动广播进程 6167 重现旧 setjmp 校验错误，框架未重启；
不能称 crash buffer 为空，也未验证安兔兔完整 UX 跑分。
未清理回退记录、缓存或备份，源码未提交/推送。
构建曾遇 host i686 Rust 既有版本不匹配；设备及 host x86_64 目标已通过。
Perfetto 聚合单测构建主动收窄为上述专项，未宣称整个 Perfetto 套件通过。

## 历史：13:55 Berberis 部署与验证

[部署报告](BERBERIS_ANTUTU_DEPLOY_20260925.md)，[实现与测试](BERBERIS_ANTUTU_COVERAGE_20260925.md)。
SHA `b54600f6da72eb100413d6aced7d56eff47c17af1322adab1a1ae2356fae3bcd`，build ID `10f5ced967cfe2984b2cc207b1149029`。
实际库 `/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so`。
旧 SIMD-tail 库和 53 份记录备份：`/var/lib/waydroid/deploy-backups/20260925-135515-antutu-coverage/`。
原始记录、应用数据、持久缓存、镜像、历史备份均保留。

boot completed=1，session/container RUNNING，挂载库及 zygote 207/system_server 462 映射核对通过。
最终检查 2026-09-25T13:59:03,564573730+08:00；13:57:39/13:57:56 Instagram 重现既有 setjmp 错误，
框架进程未重启。宿主 boot ID `5ba34642-d7af-43a4-b858-99e1ad2e5862` 不变。
mode=lite-translate-or-interpret；integer_ir、code_cache、code_cache_prewarm、fallback_monitor 均为 1。
缓存磁盘/内存 128/16 MiB；monitor 非持久，重启 Waydroid 后须恢复。

2,651 项完整设备用例（含跨 exec）部署前后通过。宿主汇编器 36 项、603,232 次独立 ARM
参考执行通过；已安装系统库三组 ARM 探针逐字节一致，被测普通编码零回退、零丢弃。
16/21 位远条件标签保持代码布局、恢复/重定位偏移；超 128 KiB 浮点区域回归通过。
FP16 精确值快速路径约 18×，饱和缩窄约 26–27×，indexed UMULL 约 108×；不是应用 FPS。
分支密集控制内核约增加 9.05%，FP 特殊值语义成本仍存在。
安兔兔完整跑分未重跑，第一次退出缺少断言正文；Instagram 旧问题仍独立未解决。

## 当前采集基线

`logs/jit-antutu-coverage-20260925/deploy/initial-records-compressed/`：54 份新旧导出，
筛选当前 build 为 9 进程/6 包，dropped=0、skipped=8,213,628。
只有 SVC（19,100 次解释）、DC ZVA/BRK（只拒绝）；没有本 build 安兔兔或原神基线。
用户可继续复测跑分/应用，再按进程身份扣除基线。旧 build 记录不能计为本次缺口。

## 部署后回退复查（2026-09-25 14:10 CST）

`logs/fallback-antutu-after-deploy-20260925-140948/`：当前 build 28 进程/17 包，基线 9 身份全部匹配。
新增解释 6,062,382，普通缺失编码 **0**，上一批 79 编码没有再出现。SVC 6,061,930；
DC CIVAC/ISB/IC IVAU 合计 452；BRK/DC ZVA 只有拒绝。安兔兔主包和 3D 包解释全部为 SVC。
dropped=0，解析错误/计数下降=0，无本 build 原神记录。只读采集；不是应用全路径或跑分完成证明。

## UX 卡顿与框架重启（2026-09-25 14:34–14:40 CST）

`logs/fallback-antutu-ux-20260925-143431/REPORT.md`：相比 14:10，新增解释 89,307,161，
普通缺失编码仍为 **0**，dropped=0；主要为 SVC 83,789,889 和 ISB 5,515,944，次数不代表耗时。
安兔兔 PID 4652 的 ActivityUILagTest 最长帧约 23.3 秒，主线程动画阶段约 20.1 秒；
14:34:18 触发 25 秒输入超时。系统采集 ANR 时 libc 报 `recursed signal handler call, aborting`，
安兔兔 SIGABRT 并重启。ANR 堆栈采集失败，具体 UX 热点未确定。
随后 14:35:08 system_server 也 SIGABRT，core 栈定位到 debuggerd fallback 递归 abort 路径；
14:35:20 框架自动重启。当前 zygote=7200、system_server=7286、容器 PID=64787 不变，
boot_completed=1、berberis.fallback_monitor=1。这是上面部署时框架未重启记录之后的新故障。
未见旧分支越界断言重现；不要把零普通缺口当作 UX 性能/稳定性通过。
本次只读采集，未主动发送调试信号或重启。
后续 core 诊断已确认：ART SIGQUIT → DumpNativeStack → Regs::CurrentArch() 缺少 LoongArch 分支而 abort，
报告器重复调用后递归崩溃。41 帧调用栈、4 库 build ID 匹配；详见
[UX 与转储根因诊断](ANTUTU_UX_DIAGNOSIS_20260925.md)。这是独立 native unwind 缺口。
UX 主线程 AnimationStart→Traversal 从约 0.42 秒增至 20.14 秒，render sync→完成仅 6–18 ms。
具体 Java/native 热点仍需 UX 复现采样，诊断时无安兔兔活进程可采；后续回溯修复及部署见本文顶部。

## 当前源码与证据

`logs/jit-antutu-coverage-20260925/`：`final-candidate/`、前后源码、12 文件增量 patch/哈希清单、
完整验证、独立参考、微基准和 `deploy/`。生成器在集成仓库 `tests/antutu-coverage/`。
工作区既有未提交工作保留，未 commit/push。HEAD 不能重现当前库；不要 reset/checkout 清理。
实际宿主数据根 `/home/noctis/.local/share/waydroid/data`，停机记录在 `data/<package>/code_cache/berberis-fallback/`。

## 历史诊断（2026-09-25 13:09 CST）

[安兔兔停止与新回退报告](ANTUTU_JIT_BRANCH_RANGE_20260925.md)。两次主进程在 12:05:27 / 13:07:26
SIGABRT 后重启到首页；第二次明确 `loongarch64.h:1236 CHECK failed: 32772 <= 32767`，
16 位跳转位移 131,088 字节超出 131,068 字节上界。优先修复生成代码的超范围跳转处理并补回归；
第一轮缺少断言正文，具体 guest 区域尚未捕获，不能断言同一根因或特定浮点指令导致。
crash buffer 只有 Instagram 旧错误；断言在 logcat all。主包退出不是 LOW_MEMORY，框架/宿主未重启。

本 build 35 个留存进程/17 包新增解释约 1.403 亿次；79 个普通回退编码、14 组，主要来自安兔兔：
SQSHRN/SQRSHRN、SQXTN/UQXTN、indexed UMULL、FRECPE 2S、TBX、H↔S FCVT、FMAXV。
普通部分 123,605,543 次，dropped=0；4 个初始身份已不再留存。上批 6 个编码本轮没有再出现。
原始导出/分析/日志在 `logs/fallback-antutu-review-20260925-1309/`，`ordinary-gaps.json` 可供下一批。
未修改源码、部署、运行属性或清理记录；monitor 仍为 1。

## 此前部署（11:32，历史）

[SIMD 剩余指令覆盖报告](BERBERIS_SIMD_TAIL_COVERAGE_20260925.md)。
SHA-256 `7344d01db2274207f77bc5b3870cf49a19ece49a4e7ff850c577f3e777179278`，build ID `91761299673d782e25660e8279772305`。
实际库 `/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so`。
旧数学库（SHA `5599f2fc4149c3aeedc00da8968d3215a6d6431db88d2954e4d7a9ee2a50dd83`）及 37 份记录备份：
`/var/lib/waydroid/deploy-backups/20260925-113255-simd-tail/`。
停机归档并本地逐文件校验；**本轮保留原回退文件，没有清理**，后续须按 build ID 筛选。
应用数据、持久代码缓存、镜像、历史备份均保留。

Android 启动完成，session/container RUNNING，库及 zygote/system_server 映射核对通过。
11:36:30 Instagram PID 5251 出现 `setjmp checksum mismatch`，与既有未解决症状一致；
11:37:37 同一进程出现启动超时 ANR。本轮触发原因及与新指令的关系未确定，
最终 11:38:10 复查 zygote PID 206/system_server PID 457 未变，未观察到框架重启。证据 `deploy/post-crash.log`、`post-processes.txt`、`post-logcat.txt`。
宿主 boot ID `5ba34642-d7af-43a4-b858-99e1ad2e5862` 在本次部署前后不变。
`berberis.mode=lite-translate-or-interpret`；integer_ir、code_cache、code_cache_prewarm、fallback_monitor 均为 1。
缓存限额磁盘 128 MiB、内存 16 MiB；monitor 非持久属性，重启 Waydroid 后须恢复。

## 实现与验证

本批 4 类、6 个实际普通编码全部可 JIT。SSRA/USRA、SLI 覆盖合法向量和 scalar D，
SDOT/UDOT 覆盖全向量/indexed 和全部 lane，REV16 覆盖 8B/16B，保持缓存写穿与 Q=0/scalar 高半部清零。
36 项专项测试、2,576 项完整设备用例（含跨 exec）通过，部署后完整套件再次通过。
GNU/LLVM 3,710 个编码一致；独立 ARM 参考执行 29,680 次。
已安装系统库/live-property 验证输出等于 QEMU，2,988 个不同被测编码均无回退，零丢弃。
探针仅记录设置状态的 MSR FPCR/FPSR 与 SVC 边界。

4 组专项小基准 JIT 相比解释约 12–94 倍，不是游戏 FPS 结论。
旧数学批次 FMLA/FMAX 路径的精确语义成本未修复（mixed 0.5276→8.1932 ns/guest，
simd_fmax4s 0.8899→3.5864，相对更早 VP9 库）。
SVC、IC/DC、ISB、BRK/GCS 仍保留运行时/异常边界；不能宣称所有应用全路径零回退。

## 此前采集基线（11:32，历史）

`logs/jit-simd-tail-20260925/deploy/initial-records-compressed/`。
39 份新旧 profile 导出，筛选 `91761299673d782e25660e8279772305` 后为 10 进程、7 包；dropped=0，skipped=5,784,167。
只有 SVC（15,918 次解释）、DC ZVA（10 次拒绝）和 BRK #1（4 次拒绝），后两者零解释。
本次新 build 基线没有原神进程，用户可继续运行目标应用采集。

按 `(app, build_id, pid, uid, started_ns)` 去重并取累计最大值，再减同身份基线；新身份计留存累计值。
每包最多四份文件，旧记录可能被后续进程覆盖；在线导出不是原子快照。skipped 不是 dropped，
次数不是 CPU 时间或 FPS，拒绝也可能受区域条件影响。
**旧数学 build 的 SSRA/SLI/SDOT/REV16 记录不能算本次部署的新缺口。**

```bash
python3 lineage-waydroid-loongarch64/scripts/berberis-fallback-monitor.py collect \
    --output logs/fallback-after-simd-tail-001
```

输出目录须新建。压缩采集脚本在 `logs/jit-simd-tail-20260925/deploy/collect-compressed.py`，
重用前设置新输出路径。重启后脚本 `start` 恢复监控。
历史 FRINTX-unsupported 监控探针预期已经过时；本批使用完整 ARM oracle 与 live property。

## 历史回退复查

11:12 数学 build 有 SSRA 34,730、SLI 2,684、indexed SDOT 1,733、REV16 4 次，均已纳入本批。
[详细分析](BERBERIS_FALLBACK_REVIEW_AFTER_MATH_20260925.md)，证据 `logs/fallback-review-20260925-1112/`。
11:19 原神新场景未新增编码，仅 SVC +4,957,149、SSRA +5,151，37 个身份均匹配，dropped=0。
证据 `logs/fallback-review-20260925-scene-111939/`；这些均发生于本次部署前。

## 源码与证据

Berberis HEAD `3647dbf15a7350f8a289d9bc262534c4870482af`，集成仓库 HEAD `0b2b2afba59387ad70aae11cbba4e509145be164`。
两仓库大量未提交工作，HEAD 不能重现部署库。不要 reset/checkout 清理；未提交、推送。

当前根目录 `logs/jit-simd-tail-20260925/`：冻结产物 `final-candidate/`，5 文件增量
`this-turn-source.patch`、前后源码与 `source-change-manifest.json`；部署前 `final-validation/`、
独立 `oracle/`、动态库 `release-oracle/`、`microbench/`；部署与备份/验证证据 `deploy/`。
可重现生成器在集成仓库 `tests/simd-tail/`。实际宿主数据根 `/home/noctis/.local/share/waydroid/data`；
停机后 user 0 记录在 `data/<package>/code_cache/berberis-fallback/`，不要只扫描空 user/0。

## 保留的未解决事项

Instagram 448 启动退出仍未修复，本轮未宣称修复它。此前 guest-fork 修复仍在，
`setjmp checksum mismatch` 更早就出现；还观察到报告 guest 信号时 native unwindstack
缺少 LoongArch 分支而 abort。现有证据不足以排除 JIT 或确定坏跳转状态的来源。
详见 `logs/instagram-regression-20260924/REPORT.md` 和 [运行状态](RUNTIME_STATUS.md)。

原神水面问题、整机重启历史与本轮指令覆盖不要混为一谈。用户报告将超频 BIOS 换回标准 BIOS 后
安兔兔固定重启不再复现；这是用户的复测结果，不是本轮新做的硬件稳定性验证。

继续修改时保留 GPR/SIMD 写穿、寄存器保留规则、信号/访存恢复、CFI-safe 回调池和持久缓存重定位。
构建最多 `-j8`。测试入口和部署流程见根目录 `DEVICE.md`；当前部署已验证，无需仅为接续窗口重跑整套测试。
