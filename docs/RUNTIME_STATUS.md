> **Current development handoff / 最新开发状态：2026-11-11** — [PROJECT_STATE_20261111.zh-CN.md](PROJECT_STATE_20261111.zh-CN.md). Deployed dc1c1514 with opt-in native FP, lazy FPSR and host-call mask cache.
> Previous handoff: [PROJECT_STATE_20261109.zh-CN.md](PROJECT_STATE_20261109.zh-CN.md).
> Last verified runtime: native88d, 2026-11-03. Earlier “current” entries below are historical.

# Runtime and Translation Status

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

[实现、性能、验收及回滚](BERBERIS_GENERAL_VALUES_20261010.md)。部署库 SHA-256
`8332b6aa70e931ad5d6af022bdcf8310d44471c5639016b19e2abbc7ccfd959f`，
build ID `56e7434c1f588bc2e84e3e38d06042cc`；产物 `logs/jit-general-20261010/candidate-verified/`。
新增 FP 环境跨整数/访存共享、整数公共表达式/循环不变量、压力拆分、循环条件汇合及编译扫描优化。
按指令数据流选择，无应用身份特判。构造场景有收益，已测真实负载整体持平；没有新的整应用跑分结论。

部署后 3,992 常规测试通过、2 个 opt-in 跳过，单独跨 exec 和实际安装库的 8 类 ARM 负载通过。
私有记录 JIT 拒绝/缓存解释入口/证据丢失均为 0。boot=1，session/container RUNNING，
框架 PID 206/251/479 在验收期间稳定，新库已映射，重启后最终 crash buffer 为空。
68 个运行文件、10 个 overlays、31 项属性和 30 个第三方包/UID 核对通过；九个 seamless 文件不变。
64 MiB/ahead=1/monitor=0、disk=128 MiB、cache/prewarm/IR/bundles=1 和多窗口 true 保持。
完整镜像仍为 9 月 26 日版，宿主 boot ID `f63e03e1-ec72-491b-aa48-deae6115c125` 未变。

回滚目录 `/var/lib/waydroid/deploy-backups/20261010-205344-general-values/` 保留旧 0d0fbcca 库、
属性和监控记录归档；库/归档已下载并校验，`rollback-library.py` 只恢复 Berberis。
应用数据、持久缓存、监控记录、所有旧备份保留；源码未提交/推送。
部署后证据 `logs/jit-general-20261010/deployment-verified/result.json`，完整过程见上述报告。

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

Last updated: 2026-09-28

This page tracks development-branch runtime results. It is not a statement about the older `v0.2.2` release unless explicitly noted.

For continuation in the local workspace, start with the
[current handoff](WORKSPACE_HANDOFF.md): deployed artifact, uncommitted source,
monitor baseline, validation limits and next steps. The latest local full-image
deployment below is newer than the `v0.2.3` image snapshot; no new release was published.

## 2026-09-28 浮点 IR 与受限延迟写回已验证，尚未部署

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


## 2026-09-28 Open-source native LA64 / translated ARM64 comparison

[Measurements and reproducible drivers](NATIVE_TRANSLATION_BENCH_20260928.md).
Same Clang 21, Android container and logical CPU: 14 selected SciMark2-C, TSVC,
Bullet and 7zip LZMA workloads, with/without automatic vectorization, three rounds
per mode. All 504 timed invocations pass; checksum output agrees across architectures
and modes. Vector-build warm translated/native ratios include LU 25.15x, FFT 15.99x,
sparse matrix 19.55x, indirect addressing 17.80–19.96x, Bullet 6.26–8.32x, LZMA 4.16x.
ARM Monte Carlo is 30.4% slower with vectorization in this build comparison, providing
a short integer SIMD investigation case. These are adapted fixed-work single-thread
benchmarks, not official suite scores, pure translator overhead or attainable speedup
claims. Only private test binaries were deployed; installed 7f81, boot identity and
64 MiB/ahead=1/monitor=0 properties remain unchanged. Persistent caching/profiling/
monitoring are disabled only in benchmark environments. No multicore or new full-app
fallback-coverage claim. Scripts, raw evidence, disassembly and limitations are linked.

## 2026-09-28 New complete Geekbench result: 66 single / 284 multi

[Full subtest comparison and remaining-work assessment](GEEKBENCH_OPTIMIZATION_REVIEW_20260928.md).
Compared with 52/213, scores improve 26.92%/33.33%, and runtime falls from 122.11 to 82.94 minutes.
Photo Editor, Video Player, physics and other FP-heavy candidates improve; several integer tasks
remain similar. This is a cumulative observation across multiple changes, not an isolated A/B.
Warmup/steady timings still motivate profiling the weak tasks' execution costs. No native equivalent
baseline or current stage samples establish a performance ceiling or quantify remaining headroom.
The current Geekbench process was created after the result, so its counters are not used as evidence
for that full run. No deployment, restart, property changes or extra benchmark runs were performed.

## 2026-09-28 Persisted device cache defaults after reboot investigation

[Measurements, configuration changes and limits](GENSHIN_REBOOT_CACHE_SETTINGS_20260928.md).
The installed 7f81 library is unchanged. A host reboot restored stale device startup properties:
16 MiB resident records and install-ahead disabled. At the user's request, both waydroid.cfg and
waydroid_base.prop now specify memory=64, install_ahead=1, fallback_monitor=0, region_bundles=1;
current Android properties match. Other cache/IR settings remain. No app/container restart was performed.
This is the local device's boot configuration, not a change to generic C++ defaults.

The in-scene sample has zero JIT fallbacks but substantial cache demand waits and background shard
write amplification. UnityMain mostly executes translated code; GPU cumulative load is low.
Restored-setting performance has not been compared in the same scene, so the stutter is not claimed
fixed. The old game process exited during inspection; final crash buffer is empty and the next game
start remains the point to verify the new cache object. Original configuration files are backed up.

## 2026-09-27 General LSX optimizations deployed; routine fallback monitoring disabled

[Implementation, measurements, validation and rollback](BERBERIS_LSX_COMPLETION_20260927.md).
Installed SHA `7f81c317c9dd10b93885b3c19d69a5290889f69081be194863034210cc9e0e06`, build ID `1a6b5819e96e43dd3ae92adf7a58d461`.
Final verification 2026-09-27T22:02:43+08:00: 3,933 ordinary tests pass (two opt-in skipped),
independent cross-exec reuse, eight installed ARM workloads and 3,735,552 installed FP
reference executions pass. The initial test launcher incorrectly forced the monitor environment
off, defeating three property-toggle tests; removing this override gives the full pass with
unchanged production code and assertions. Both logs are retained.

Table lookup, register shifts, guarded FP/half conversion and structure memory optimizations
are active. Word-element structure memory keeps the original sequence after measured regressions.
The earlier 38 assembler tests, 23 benchmarks/perf and three A/B rounds remain the performance
evidence; no new application FPS or full benchmark score is claimed.
Boot and framework identities are stable, final crash buffer empty; 59 file hashes and
30 package/UID pairs verified. Only the Berberis overlay changed; September 26 images remain.

The user requested routine fallback monitoring OFF during deployment: `berberis.fallback_monitor=0`
supersedes previous restoration advice. memory=64, disk=128, ahead/cache/prewarm/IR/bundles=1.
No monitor-toggle speedup percentage was measured, and no new all-application fallback conclusion
is available while collection is off. Records and caches are retained.
Rollback `/var/lib/waydroid/deploy-backups/20260927-215604-lsx-completion/rollback-library.py` restores 8064;
the backup contains the original library, 61 verified profiles and the updated runtime preferences.
Historical warm-start and Instagram child FD issues remain unresolved.

## 2026-09-27 19:54 Indexed FMUL and test-bit branches deployed

[Implementation, validation, measurements and rollback](BERBERIS_INDEXED_FMUL_OPTIMIZATION_20260927.md).
S-vector indexed FMUL uses guarded LSX multiply with exact exceptional handling;
TBZ/TBNZ reads the cached source and extracts one bit. Write-through state rules remain.
Five alternating rounds reduce the constructed 4S/2S multiply workloads' time by
88.19%/73.58% and size by 82.38%/71.47%; the test-bit/ADD workload takes 29.95% less time.
Eight controls stay within about 1.01%. No application FPS or new Geekbench score is claimed.

3,626 ordinary cases, independent cross-exec reuse, 23 standard microbenchmarks/perf,
eight installed ARM workloads and 1,861,632 installed FP reference executions pass.
A prefix-cache fixture's nonblocking Store admission was made explicit after one
initial full-suite failure; production cache policy is unchanged. Final suite and
100 repeated prefix cases pass. Installed SHA `8064a78a1a2861ffda076e62c0e11b7a25aee9e76fb523c3944dfc63d7145d7f`,
build ID `322a803d0762a46f5887b72effc4c08a`. The single overlay preserves the September 26 image pair,
59 runtime-file checks, 30 package/UID pairs and 64 MiB/ahead=1/monitor settings.
Genshin B-server process 2725 maps the new library and has zero JIT fallbacks in the
startup/loading checks; framework identities remain stable and the final crash buffer
is empty. This is not a whole-game coverage or long-term stability result.
Previous library 445f and 55 profiles are retained in `20260927-194324-indexed-mul/`;
its rollback restores that overlay. Historical warm-start and Instagram FD issues remain.

## 2026-09-27 17:33 Floating-point JIT optimization deployed

[Implementation, A/B results, validation and rollback](BERBERIS_FP_OPTIMIZATION_20260927.md).
The new library shares exact FP slow paths within a region, shortens FMA guards
and state reads, and consumes audited SIMD cache sources directly. Every result
still writes through to ThreadState. Final alternating three-round medians reduce
mixed/FMAX/FMA/reciprocal-step time by 6.85%/5.48%/11.36%/13.65%; those constructed
regions generate 85–91% less code. These are microbenchmarks, not a new Geekbench
score or an application-wide memory/performance claim.

An Instagram validation orphan exposed a missing default-CodePool fork lock;
the child inherited a vanished installer's mutex. A reproducer fails before and
passes after the guard. Pre/post deployment: 3,625 ordinary cases, independent
cross-exec reuse, 23 microbenchmarks/perf runs and eight installed ARM checksums
pass. Four Instagram main-process cold starts and two Home/resume checks pass;
no Instagram process remains after force-stop. However, round three's GPU probe
child reports a separate fdsan ownership warning from FallbackMonitor::Open/close
(signal 35 debuggerd dump). Its FD lifecycle remains unresolved; the crash buffer
is not empty and child task success is not established. Geekbench starts normally;
its startup snapshot has zero JIT fallbacks. No complete benchmark was rerun.

Installed SHA `445f72c16a7186b4c7c46b2965709dd11419a359f1a70b0db77d65cd72d2e522`,
build ID `298871ad0099c5dbc03434d78edf4374`. Only a Berberis overlay changes the
September 26 base images. Boot, 59 mounted hashes and 30 package/UID pairs pass;
64 MiB/ahead=1 and monitoring are restored. Data, profiles, backups and GPU/Helper
choices are retained. The report distinguishes original ff75 rollback from the
intermediate candidate. The earlier Genshin warm-start crash remains unresolved.

## 2026-09-27 Geekbench 7 result reviewed

[Result, counters, limits and optimization priorities](GEEKBENCH_OPTIMIZATION_REVIEW_20260927.md).
The completed 7.1.0 run scores 52 single-core / 213 multi-core; its eight multi-core
workloads use eight workers. The live ff75 process reports zero JIT compilation
fallbacks, while ordinary cold interpretation remains. Weak image/video workloads
stay slow after warmup. Exact floating-point path cost/code size and redundant
SIMD moves are prioritized for targeted sampling; no new performance change or
score gain is claimed. After a host restart the run used 16 MiB with ahead and
monitor disabled. The prior 64 MiB/ahead=1 trial and monitoring were restored
without restarting the app; its existing cache object keeps its original options
until a fresh process. Images, code, data, results and old profiles were retained.

## 2026-09-26 19:10 Latest full system/vendor pair deployed

[Artifacts, validation and rollback](FULL_IMAGES_DEPLOY_20260926.md). The recent
Berberis/Instagram, Mesa GPU identity and native unwinder/APEX fixes are now in
the base images; all 13 previous overrides are incorporated and writable
overlays are empty. Both partition incremental versions are 1790420521.
The LoongArch64 product now includes the previously overlay-only unwind tool.
Boot and 59 mounted hashes pass; 30 third-party package/UID pairs are unchanged.
3,623 Berberis cases, separate cross-exec reuse, eight installed ARM workloads,
14 GL controls, eight native media tests and ten Java media groups pass.
Two Instagram cold launches and Home/resume pass; the final home feed is visible.
At 19:18:37 the crash buffer is empty and framework PIDs remain stable.
The user's 64 MiB/ahead=1 trial and monitor are restored. Data, caches, profiles,
Helper, GPU choices and earlier backups remain; no game performance or long-term
stability claim. Complete pair/overlay rollback is in the dated report.

## 2026-09-26 18:45 Instagram startup and repeated-launch fixes deployed

[Root causes, validation and rollback](INSTAGRAM_STARTUP_FIX_20260926.md).
The ARM64 decoder now rejects the reserved bit-30 branch encoding used by the
runtime trap word `0xf4ccffcc`, delivering the guest exception instead of an
unmapped branch. Fork-style guest clone also freezes/releases the wrapped-host
call registry so a child cannot inherit another thread's locked mutex.
Both regressions fail before the fix and pass after it. Decoder 19/19, device
3,623 cases, separate cross-exec reuse and eight installed-library ARM workloads
pass. Four cold starts, force-stop cleanup and background/resume pass; the final
home feed is visible, no orphan remains and the crash buffer is empty.
SHA `ff75cbca2b503eea9a09cc974d7a80994a31fb654de8a5c70ac10a61852d4dec`,
build ID `e050522a27d0ca0b0b3829e148678da0`. Only the library overlay changed;
app data, cache files, graphics/Helper/APEX and the host boot were preserved.
The user's 64 MiB/ahead=1 trial and monitor are restored. No long-term app or
performance claim; historical native setjmp failures were not independently
root-caused. See the report for exact rollback (original ac2ef versus the
intermediate decoder-only candidate) and the corrected process checks.

## 2026-09-26 16:19 Per-app GPU identity deployed

The coordinated Mesa overlay, capability marker and private Helper update is
installed. Settings offers per-app default rules, real GPU, Mali, Adreno and
custom OpenGL vendor/renderer names; settings persist, requiring an app restart.
The installed driver passes 14 native GL controls through the system EGL wrapper,
including unchanged capabilities and pixel readback. Installed Helper loads 41
real apps and passes save/readback/reset and full Settings-entry checks.
Waydroid boot=1; host boot unchanged; Berberis and drirc hashes unchanged.
The explicitly requested 64 MiB/ahead=1 trial and fallback monitor are restored.
Old Instagram setjmp/SIGILL and Helper teardown warnings remain; no game visual
or performance conclusion. No new full images, cache/data clearing or publication.
See [implementation](PER_APP_GPU_IDENTITY.md) and
[deployment evidence, exact backups and rollback](PER_APP_GPU_IDENTITY_DEPLOY_20260926.md).

## 2026-09-26 13:21 用户启用 64 MiB 缓存与提前安装试用

按用户明确要求设置 `berberis.code_cache_memory_mb=64`、
`berberis.code_cache_install_ahead=1` 并重启原神；沿用下述 ac2ef 库和现有缓存。
新进程 Android 13475 / host 87932，13:21:37 驻留记录占 62.33 MiB，
已提前安装 1,120 条/3,415 入口，jit_fallbacks=0。用户继续游戏测试；这只是
生效检查，没有新增稳定性或帧率结论。运行时属性不跨 Waydroid 重启持久保存，
源码默认仍为 16 MiB / ahead=false。证据 `logs/jit-cache-64m-ahead-20260926/`。

## 2026-09-26 12:31 持久缓存复用已部署，提前安装默认关闭

[实现、验证、异常与回滚](BERBERIS_CACHE_REUSE_20260926.md)。启用 v3 全入口索引、
子入口按原区域重定位复用、按需最多 8 ms 读盘等待及独立启动顺序记录。
模块提前安装也已实现并有测试，但**默认关闭，部署时设备 `berberis.code_cache_install_ahead=0`**。
初始开启版原神暖启动曾出现 PlayableGraph 递归错误后 guest 空指针 SIGSEGV；
用户反馈此前没有遇到。关闭对照及随后两次开启未复现（一次进入实际场景），
仍按疑似回归隔离，根因未定，不能称已修复或游戏稳定性全通过。
最终 SHA `ac2ef342ab62e16d1f08c43c80613ebcc1f428893a9bb053b4a474d95dfac7dc`，
build ID `f06cd37bd2b2454bbfda91de65b95825`。部署前后各 3,622 常规用例及独立
跨 exec 通过；三种独立缓存复用配置通过，安装库八类 ARM 校验正确且无缺失编码。
最终只调整初始候选的提前安装默认值/显式 opt-in；初始候选 144 次负载全正确，
受干扰的 +3.94% 单项计时经安静交错复测为 −0.24%，无游戏 FPS 收益结论。
备份 `/var/lib/waydroid/deploy-backups/20260926-123147-cache-reuse-safe/` 保存 f659
候选与 82 份 profile，已下载校验，原始应用数据/缓存/记录保留。本轮前 e28 库
在 `/var/lib/waydroid/deploy-backups/20260926-120434-cache-reuse/`。
12:33:56 boot=1，IR/cache/prewarm/monitor/bundles=1、install_ahead=0，宿主 boot ID
不变。库 overlay 更新，无新镜像，源码未提交。原神最终暖运行进入实际场景，
hits=16,078、子入口命中=2,501、preinstalled=0、jit_fallbacks=0；本轮未复现崩溃。
新基线 31 进程/16 包，dropped=0、缺口表实际解释=0，仅 DC ZVA/BRK/GCS 拒绝。
详细进程身份、基线及未验证范围见 handoff。
证据 `logs/jit-cache-reuse-20260926/`，其中 `deploy-safe/` 是最终版本、`deploy/`
是初始开启版；不要混用不同 build 的采样。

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

## 2026-09-26 08:33 原神 FMA 译码回归已修复并部署

[实现、验证与回滚](BERBERIS_FMA_DECODE_20260926.md)。修正上一批饱和移位匹配过宽，
同步修复寄存器缓存分类，原神全部 71 个已记录 FMADD 编码恢复 JIT；另修复独立对照
发现的 FMSUB 精确抵消正负零错误。部署前后各 3,584 项设备测试通过（含独立跨 exec）；
1,863 编码/7,452 次独立 ARM 执行匹配，候选与安装库探针均无被测 FMA 回退。
SHA `6cf920ae5ae235f67264cd379bc044a9a0bd38b782ecfadd6b8be00943e08eb1`，
build ID `a31d93ad28b134ef3a1210392c13c2ae`。仅库 overlay，无新完整镜像。
旧库及 78 份记录已备份校验，原始数据/缓存/记录保留；boot=1、IR/cache/prewarm/monitor=1。
新基线 `logs/jit-fma-decode-20260926/deploy/snapshot-postchecks/`：27 进程/15 包，
dropped=0、缺口表实际解释 0，仅 DC ZVA/BRK 拒绝。尚未重新进入原神场景，不能宣称全路径零回退。
Instagram 旧 setjmp/SIGILL 问题仍重现；其他 scalar FPCR/FPSR 语义仍未完成审计。源码未提交。

以下为历史部署与当时观测。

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
**最新基线** `logs/jit-boundary-simd-20260925/deploy/snapshot-final/`：
27 进程/15 包，dropped=0、实际解释记录 0；仅 DC ZVA/BRK 拒绝。
仍需用户复跑完整应用后比较，不能推断全部路径零回退。仅更新库，无新镜像发布。
监控非持久，重启后须恢复。另发现旧 scalar FADD 的 FPCR/FPSR/FCSR 语义问题待审计，
详见报告和 tests/boundary-simd/README.md；ART UX/Instagram 旧问题不属于本次已修复项。
以下日期的未修复状态为历史；21:08 ISB 和18:55 B站新缺口已由本次覆盖。


## 2026-09-25 18:55 Geekbench 第二批覆盖库已部署

[实现与部署](BERBERIS_GEEKBENCH2_COVERAGE_20260925.md)：14 类/61 个普通缺失编码
及同族形式已补齐，另外修复解释器饱和标志遗漏。新增 790 项测试，
部署前后设备回归均 3,483 项通过（含独立跨 exec），候选及实际安装库 ARM 探针
4,417,856 次结果匹配 QEMU，被测普通编码无回退，dropped=0。
SHA `8b9ca9a3f03670b75ce52e91746f5fdc999a393622ab240700397bddeed7bf49`，
build ID `a6594ae3cb21c9d8f3dfdbe07882fa4b`。
仅更新库 overlay，旧库/66 份回退记录备份验证，原始记录和应用数据保留。
boot=1，IR/cache/prewarm/monitor=1；最终新 build 基线 30 进程/16 包，dropped=0。
原 61 编码未重现，但应用启动又触发 USQADD/LD4R/LD2R/URSHL/SQSHL
共 5 类/10 个新普通编码，尚未补齐，见报告的最终采样清单。
框架 PID 206/470 稳定；18:58 Instagram 重现已知 setjmp checksum mismatch/SIGILL。
完整应用跑分仍待复测；没有宣称 ART UX 卡顿或 Instagram 旧问题已解决。

## 2026-09-25 17:07 Geekbench 整数 SIMD 覆盖库已部署

[实现与部署](BERBERIS_GEEKBENCH_COVERAGE_20260925.md)。补齐 SRI、scalar D ADD、
SADDLP、SADDLV、SRSHL、UABDL/2、SABA 共 7 类/23 个观察编码及同族合法形式。
SHA `a81234d19e3049a40dcc58d28a720f1b658dbccf926783abcfc5bb16f0649c9a`，build ID `e08aef58933ef4dd015e23fd60dd5e05`。
部署前后 2,693 项设备测试通过；独立 ARM 参考 359,040 次执行结果一致，
实际安装库未回退被测普通编码。库 overlay 更新，旧库/64 份记录备份校验，原始记录保留。
boot=1，IR/cache/prewarm/monitor=1，新基线已保存；完整 Geekbench 跑分仍待用户复测。
15:25 回溯修复保持，ART UX 卡顿与 Instagram setjmp 旧问题未在本轮解决。

## 2026-09-25 15:25 原生堆栈回溯修复已部署

[部署与回滚](UNWINDSTACK_DEPLOY_20260925.md)。ART/runtime 两个 APEX 与 6 个系统文件
通过 overlay 部署，镜像和 Berberis 保持原状。部署后设备回溯套件 1,092 通过/6 跳过，
Perfetto 11/11，通过实际安装 ART 连续三次 SIGQUIT 堆栈采集；框架进程稳定。
boot=1、monitor=1，旧回退记录保留。Instagram 仍出现既有 setjmp 错误；
安兔兔 UX 卡顿未宣称修复，等待复测/采样。

## 2026-09-25 13:55 安兔兔修复库已部署

[部署报告](BERBERIS_ANTUTU_DEPLOY_20260925.md)。修复 16/21 位远条件跳转并补齐 79 个普通编码。
SHA `b54600f6da72eb100413d6aced7d56eff47c17af1322adab1a1ae2356fae3bcd`，build ID `10f5ced967cfe2984b2cc207b1149029`。
2,651 项设备用例部署前后通过，实际系统库 ARM 探针无被测普通编码回退；Instagram 仍重现既有 setjmp 错误，框架未重启。
IR/cache/prewarm/monitor 均为 1。旧库与 53 份记录已备份，原始记录保留，新基线已存。
安兔兔完整跑分尚待用户复测，不能据此保证没有其他应用问题。

## 2026-09-25 Antutu benchmark abort and further coverage gaps

[Evidence and diagnosis](ANTUTU_JIT_BRANCH_RANGE_20260925.md). Antutu main processes
exit with SIGABRT at 12:05:27 and 13:07:26. The second has a concrete Berberis
assembler CHECK: scaled offset 32772 exceeds signed-16 maximum 32767 (131,088
bytes versus 131,068). Android then starts its home activity again. The first
exit lacks a retained assertion message; the guest region and causal call stack
are not captured. This is a JIT code-generation correctness blocker to prioritize
before further instruction coverage, not a successful benchmark completion.
No host/framework restart accompanies these exits. No fix or deployment in this review.

Current-build fallback export finds 79 ordinary words (14 mnemonic groups), mostly
Antutu saturating narrowing, unsigned indexed widening multiply, FRECPE 2S, TBX,
FP16 conversions and FMAXV. Ordinary interpreter attempts total 123,605,543; zero
dropped events, but four initial process identities are no longer retained.
The previous six SIMD-tail words do not recur. Counts do not establish CPU cost
or causation of the branch-range abort. Monitoring remains enabled.

## 2026-09-25 Remaining SIMD fallback coverage (deployed)

[Detailed report](BERBERIS_SIMD_TAIL_COVERAGE_20260925.md). All six ordinary
words from the 11:12 snapshot now translate: SSRA, SLI, indexed SDOT and REV16.
Coverage includes legal vector/scalar shift widths, signed/unsigned whole-vector
and indexed dot products, and both byte-reverse widths, with write-through
register caching, upper-half clearing and preserved NZCV/FPCR/FPSR.

Candidate SHA-256 `7344d01db2274207f77bc5b3870cf49a19ece49a4e7ff850c577f3e777179278`,
build ID `91761299673d782e25660e8279772305`. All 2,576 distinct device cases pass,
including fresh-exec reuse; 36 new cases cover independent ARM hashes, aliasing,
all shifts/lanes and reserved encodings. GNU/LLVM agree on 3,710 encodings;
QEMU executes 29,680 reference cases. The isolated release library reproduces
the reference output without fallback on any of the 2,988 distinct test words.
Four small kernels run about 12–94 times faster than interpretation; this is
not an application FPS result or a claim that the prior FMLA/FMAX cost is fixed.

A second Genshin snapshot at 11:19 adds only known SSRA (5,151 attempts) and SVC
(4,957,149 attempts), with no new opcode. The SIMD library was deployed at 11:32:56 CST; monitoring remains on.
All 2,576 device cases pass again. The installed-library/live-property oracle
matches QEMU without fallback on the covered words. Boot and process mappings
are verified. Instagram PID 5251 logs a `setjmp checksum mismatch` at 11:36:30,
matching a previously documented unresolved symptom; causality is not established.
The same Instagram process timed out during startup at 11:37:37. No framework
restart was observed through 11:38:10 (zygote 206/system_server 457 unchanged). The previous library and 37 profiles are
archived in `/var/lib/waydroid/deploy-backups/20260925-113255-simd-tail/`.
Existing profile files were retained. The fresh baseline filters 39 exported
old/new files to 10 current-build processes across 7 packages, with zero drops
and only SVC/DC/BRK evidence; no new Genshin process yet. Artifacts and deployment
evidence: `logs/jit-simd-tail-20260925/`. No app data or code cache was cleared;
no full images replaced, commit or push.

## 2026-09-25 Application math fallback coverage (deployed)

[Detailed coverage and validation](BERBERIS_MATH_COVERAGE_20260924.md).
The candidate accepts all 1,317 ordinary words in the 22:08 retained snapshot
(84 shape groups), corresponding to 98.3037% of its interpreter-attempt count.
This is static coverage, not a measured post-deployment reduction. SVC,
cache-maintenance and exception/feature-probe boundaries remain intact.

The batch adds scalar/vector math, saturation/reductions, signed pair and
small SIMD memory, structure operations, CRC and selected system-register
accesses. FP handling preserves guest flags, NaN payloads, rounding, FZ/DN,
ARM before-rounding tininess and the host FCSR; reciprocal-square-root
estimates use the ARM table. Common vector arithmetic has LSX paths with
outlined exceptional handling. Integer saturation QC and interpreter min/max
NaN behavior are corrected as well.

Candidate SHA-256 `5599f2fc4149c3aeedc00da8968d3215a6d6431db88d2954e4d7a9ee2a50dd83`,
build ID `052a02bf52ff24b2d3eee948243008ae`.
2,540 device cases, including fresh-exec table and cold-path relocation,
and 160 relevant host cases pass. Independent GNU/LLVM/QEMU oracles perform
1,888,056 ARM executions. Frozen artifacts and final logs are under
`logs/jit-math-coverage-20260924/{final-candidate,final-validation-v3}/`.

Ten new microbenchmarks run about 1.14–147 times faster than the current
interpreter. Existing paths have a material correctness cost: `mixed` rises
from 0.5276 to 8.1932 ns/guest and `simd_fmax4s` from 0.8899 to 3.5864, with
larger generated code. No application FPS or no-regression claim is made.
Deployed at 10:09:59 CST on September 25. Archived and locally hash-verified
38 previous profiles while stopped before removing only those files. The old
library and profiles are in `/var/lib/waydroid/deploy-backups/20260925-101000-math-coverage/`.
All 2,540 distinct device cases pass again, including cross-exec reuse. An
installed-library/live-property probe records 10,001 SVC attempts and no FRINTX
fallback across 10,000 FRINTX executions, with zero drops. Boot, library mappings,
IR/cache/prewarm and all-app monitoring are verified; crash buffer is empty.
The new baseline has 10 processes across 6 packages and only SVC/DC evidence,
zero drops. It contains no Genshin process, so fresh game coverage remains to
be measured. Evidence: `logs/jit-math-coverage-20260924/deploy/`.

## 2026-09-24 CRI Mana VP9 integer fallback coverage (deployed at 21:04 CST)

Covers the 32 integer instruction families identified in the running game's
VP9 decoder, including all 1,417 observed instruction words. Direct LSX lowering
handles narrowing/rounding, wide and indexed arithmetic, saturating operations,
comparisons and lane stores, preserving QC, register aliases and recovery.
Interpreter saturation paths now accumulate QC and avoid 64-bit overflow.

1,949 ordinary tests plus the separate fresh-exec cache case pass (1,950 total),
as do 34 assembler tests. GNU/LLVM agree on 5,229 encodings; 41,832 independent
AArch64 QEMU executions provide the result oracle. Nine instruction kernels
measure about 58–524x interpretation throughput; this is not a playback FPS result.

Deployed SHA-256: `79d7db313e49eef234fb32f62579dd2ef59b2bb1b247b6a1b8659ca9159b6d95`;
build ID `00b84817dbb05375fca9ea2c1033ab76`. Waydroid restarted and booted;
IR/cache/prewarm and all-app fallback monitoring are enabled. Archived and
hash-verified 30 old profiles before removing them; app data and code caches remain.
Post-deployment 1,950 distinct tests pass; the installed-library monitor probe
records all 10,000 FRINTX attempts with zero drops. Fresh baseline: 24 processes
across 14 packages, all on this build, dropped=0.
Backup: `/var/lib/waydroid/deploy-backups/20260924-210400-vp9-coverage/`.
Evidence: `logs/jit-vp9-coverage-20260924/deploy/`.
Other game-thread FP fallbacks are outside this decoder batch. See the
[VP9 coverage report](BERBERIS_VP9_COVERAGE_20260924.md) for retained artifacts,
validation and limitations.

## 2026-09-24 Third application-fallback coverage batch (deployed at 19:17 CST)

The 18:16 profile drove additional SIMD copies/permutations/widening, unsigned
wide arithmetic, vector integer operations, USHL, PMULL, ST2, bitwise LSE
atomics, fixed-point FP-to-integer conversion, scalar S/D sqrt and S/D
conversion/narrow/widen forms. NaN/FZ/FPSR and before-rounding tininess handling
are independently checked; ordinary FP execution avoids unnecessary FCSR writes.

1,729 ordinary device tests plus the separate cross-exec case pass (1,730 total),
with 32 assembler tests, 21 decoder-related tests and 8,322,108 independent
AArch64 QEMU executions. Eight general workloads pass five alternating rounds,
with steady-state changes from -1.16% to +0.91%. Five existing control kernels
retain byte-identical generated code. The existing scalar S-to-D kernel has a
measured correctness cost: 0.6687 to 2.7587 ns/instruction (+312.55%), 1,056 to
11,808 generated bytes and +356.62% compile time. This is not a blanket
no-regression result or an application FPS claim.

Deployed SHA-256:
`8b549bbd0f386ab928b0a53c57ee99d9d59be8fba05142bc7607684de423e562`;
build ID `f1527cf72e99fcc90462b6914b26aee7`.
Deployed as a library overlay at 19:17 CST and Waydroid restarted successfully.
Archived and hash-verified 99 old fallback profiles before removing them while
the container was stopped. App data, code caches, images and backups are retained.
IR, cache, prewarm and live fallback monitoring are enabled. The installed-library
FRINTX monitor probe passes with 10,000 observations and zero drops. The fresh
baseline contains 4 processes across 3 packages, all on this build, with zero drops.
Backup: `/var/lib/waydroid/deploy-backups/20260924-191638-fallback-coverage3/`.
Evidence and baseline: `logs/jit-fallback-coverage3-20260924/deploy/`.
After deployment, the same test binary passes 1,729 ordinary tests plus the
separate cross-exec case again (1,730 total); the final crash buffer is empty.
Sources are uncommitted. See the
[third-batch implementation, evidence and limits](BERBERIS_FALLBACK_COVERAGE3_20260924.md).

## 2026-09-24 Second general fallback coverage batch (library deployed)

Adds W/X carry arithmetic, relocatable W/X/LDRSW/S/D/Q literal loads, S/D-to-W/X
FCVTZS/FCVTZU, complete legal CMEQ forms, vector REV32/UMAXP and LD1R element/Q/
addressing forms. Independent testing also fixes the scalar CMEQ-zero decoder
entry and scalar truncation's explicit FP exception/saturation handling.
The W-from-S exceptional path stays inside the same generated region; it does
not split translation blocks or enter the interpreter/runtime dispatcher.

1,202 ordinary device tests plus the separate cross-exec case pass (1,203 total),
as do 31 assembler and 18 decoder tests. New independent GNU/LLVM/QEMU fixtures
add 524,120 ARM64 executions. Fault recovery, register-cache coherence, literal
ASLR relocation and long cold-path return are covered.

The candidate's eight general workloads pass five alternating rounds with
steady-state changes from -0.33% to +0.35%. New-path microbenchmarks are about
5–251x faster than interpretation; these are not application speedups. The
existing W-from-S conversion has an explicit correctness cost in a dedicated
paired microbenchmark: +39% latency (about 0.38 ns/instruction), +95% compilation
and larger generated code. This is not a blanket microbenchmark regression pass.

Deployed SHA-256:
`4ce4b5c36a4cffe79dddfeb157cc106d2130e634a8bde16b1c6c59f260dadc3c`.
Deployed at 18:04 CST; Android booted, mounted hash/build ID and process mappings
match, and all 1,203 correctness/cross-exec cases pass again. The installed
library records 10,000 FRINTX fixture attempts through the live monitor property,
with zero evidence drops. IR, cache and prewarm remain enabled; fallback
recording was re-enabled after restart. The 18:06 CST crash buffer was empty and
the host boot ID remained unchanged. The prior library is backed up under
`/var/lib/waydroid/deploy-backups/20260924-180434-fallback-coverage2-fpflags/`.
No full image rebuild/deployment was performed; application performance remains
to be tested. See
[implementation, independent tests and measured limits](BERBERIS_FALLBACK_COVERAGE2_20260924.md).

## 2026-09-24 Post-coverage multi-application fallback review

The 17:04 export retains 43 current-build process profiles across 16 packages.
After matched-identity deployment-baseline subtraction, 83.85 million admitted
instruction attempts remain, with zero evidence drops; deliberately skipped
cold/companion observations and overwritten process files are separate limits.
Bilibili, Google Play services and QQ dominate this sample. Confirmed general
gaps include ADCS/SBC/SBCS, literal loads, scalar FCVTZU X-from-D, additional
CMEQ/REV32/UMAXP/LD1R forms, and media/crypto SIMD variants. Recording remains
enabled, and no code/settings were changed. See the
[current-build review and priorities](BERBERIS_FALLBACK_REVIEW_V2_20260924.md).

## 2026-09-24 Instagram recurrence investigation

The September 16 guest-fork fix remains present, and all four original fork
regression cases pass in the current build. Its earlier successful application
validation does not cover all current startup paths. The application is now
448.0.0.52.84 (updated September 22), compared with 442.0.0.46.79 in that test;
the checksum-error signature already occurred September 19/21, before this
update and before persistent caching/live fallback monitoring.

Fresh foreground starts still exit. GDB caught a native LoongArch libc
`siglongjmp` checksum failure with recording disabled, plus a separate startup
path where an unmapped guest-PC fetch is followed by an abort in native
`unwindstack::Regs::CurrentArch` while reporting the signal. That function lacks
a LoongArch branch. Neither trace establishes the original source of the bad
jump buffer/guest PC or excludes JIT involvement. No repair was deployed;
recording was restored to `1`, and IR/cache/decoder settings were retained.
Evidence and unresolved distinctions:
`logs/instagram-regression-20260924/REPORT.md`.

## 2026-09-24 General fallback instruction coverage (library deployed)

The application-record-driven candidate broadens FMOV/MOVI/MVNI, UMOV,
consecutive LD1/ST1, CMHS and ADDV, adds S/D conditional/unconditional floating
comparisons and vector FCVTZS/FCVTZU, and preserves architectural FP flags.
Monitor v2 reserves admission for real fallback evidence, expands to 65,536
slots and separates deliberately skipped cold events from evidence overflow.

1,145 ordinary device tests plus the separate cross-exec cache case pass;
30 assembler and six reporter tests pass. Independent GNU/LLVM encodings and
QEMU execution provide 565,944 oracle executions, checked in three device
execution modes. Validation includes memory fault recovery and long cold-stub
branches. A local FCMP S microbenchmark retains a measured 3.38% execution and
96% compilation cost increase for complete exceptional-case semantics; this
is explicitly tracked, not described as passing the 3% microbenchmark gate.

Deployed SHA-256:
`59e876bd87c4b7eb6f561849e746a5c322274a815dd1f1ac2948c82b753ca0e0`.
New-path microbenchmarks are 4.4–99x faster than interpretation; five rounds
over eight general workloads pass the steady-state gate (-0.95% to +0.56%).
Deployed at 16:17 CST; Android booted, the mounted hash and process mappings
match, and post-deployment correctness/cross-exec checks pass again. The
installed library writes v2 records through the live monitor property; the
dispatcher fixture retains 10,000 FRINTX attempts with zero evidence drops.
Monitoring remains enabled for all ARM64 apps, with IR/cache/prewarm enabled.
The 16:20:08 crash buffer was empty; at 16:20:32 a background Instagram process
reported `setjmp checksum mismatch`, with its relation to this change unproven.
Android system_server and the host boot ID remain unchanged. The initial
snapshot includes 21 current-build process profiles from 14 packages with zero
evidence drops. The preceding library is backed up under
`/var/lib/waydroid/deploy-backups/20260924-161755-general-coverage-monitor-v2/`.
No full image rebuild/deployment was performed. See
[coverage, evidence and performance limits](BERBERIS_GENERAL_COVERAGE_20260924.md).

## 2026-09-24 Multi-application fallback recording review

A live export after application use retained 30 final-build process profiles
across 14 packages. After subtracting matching deployment-check counters,
Genshin, JKChess, Bilibili and QQ expose frequent double-precision FP, SIMD
comparison/conversion, reduction, lane-copy and vector-load gaps. Source
review confirms examples such as FMOV D immediate, CMHS .2D, vector FCVTZS,
double FCMP and ADDV are not covered by the existing narrower lowerings.

The collector is saturated: about 72.1% of record events in the retained
increment were dropped. Counts are lower bounds with admission bias, not CPU
time or projected speedups. Monitoring remains enabled; no applications,
translator implementation or settings were changed. See
[the per-application review and candidate priorities](BERBERIS_FALLBACK_REVIEW_20260924.md).

## 2026-09-24 Live fallback monitor (library deployed)

Added a default-off `berberis.fallback_monitor` switch, full-word ARM64
histograms, separate JIT-rejection/cached-interpreter/cold-entry counters, and
bounded app-private file-backed recording. Existing processes can be enabled
without restarting; the exporter preserves translator build identity and
distinguishes rejection evidence from instructions interpreted alongside it.
Storage is limited to about 4 MiB per app-private directory, with reserved
capacity for fallback evidence and explicit drop counts.

880 regular device tests, a separate cross-exec cache test, five host reporter
tests and a real ARM64 dispatcher fixture pass. Eight general workloads pass
the 3% steady-state gate with recording off; a dense fallback loop has about
1% disabled overhead. Recording that intentionally dense loop costs about
124% extra, so it is a diagnostic mode. Deployment review also reproduced
and fixed a stale observer after fork inside an interpreter batch; all of the
correctness checks pass again. The monitor preserves the SIMD/cache changes
below. No full images were rebuilt or replaced.

Deployed SHA-256:
`bf493a7b094da81511e0fa2ac4cda3a495788f4a16a62db414e823a194273add`;
build ID `a3f710d92215b4909d0b8f6be04ba5ff`. Rollback to the SIMD-only library:
`/var/lib/waydroid/deploy-backups/20260924-133205-fallback-monitor/`.

The first deployment encountered a launcher ANR that began before recording
was enabled. system_server later aborted in the known missing LoongArch
`unwindstack::Regs::CurrentArch` path while initializing native stack unwinding;
its crash reporter hit the same abort. The host did not reboot. The original
launcher ANR cause remains unproven; this separate native diagnostic gap is
not fixed by the Berberis library deployment.
Final verification leaves `berberis.fallback_monitor=1` for all ARM64 apps,
with IR/cache still enabled. The same game process produced growing counters
across two exports and remained alive; system_server and the host boot ID
stayed unchanged during this final check. Background Instagram fatal signals
were also captured; their relation to recording is not established.
See [controls, evidence limits and validation](BERBERIS_FALLBACK_MONITOR.md).

## 2026-09-24 General SIMD JIT and cache ownership (library deployed)

Built and validated a general translator candidate covering the observed XTN,
fixed-point UCVTF and LD2 gaps as full instruction families: XTN/XTN2 B/H/S,
SCVTF/UCVTF W/X→S/D with every legal fixed scale, and all seven LD2 vector shapes
with three addressing modes. Independent ARM execution also exposed and verified
fixes for interpreter WZR/XZR handling and binary64→binary32 double rounding.

The persistent cache now preserves the parent address space's instance across
CLONE_VM process children, resets only true-fork child state, protects prewarmed
records from newly compiled-record eviction, and releases the fork/I/O lock
between worker identity checks and shard writes. Old-code reproductions and
regression tests cover the ownership and eviction faults; actual Genshin cache
hit-rate improvement is still unmeasured.

Validation: 871 ordinary device tests plus the separate cross-exec reuse test,
27 host assembler tests, GNU/LLVM agreement on 1,233 instruction words, and
56,484 independent ARM executions checked in interpreter and both JIT mapping
modes. Library/test/microbenchmark builds and product-configuration validation
passed. Three focused instruction microbenchmarks improve by 22.7–107.7× versus
the interpreter, which is not a whole-game speedup. Eight general workloads
pass correctness and the steady-state regression gate; see the report for cold
cache variability and an independently observed native-libm FCSR issue.

Deployed library SHA-256:
`9804f691a4da28da4814323d00a66ed591f512c47fccc33986aea0ad1082e2f1`,
build ID `883acb994c540950933d50df86bb96ee`. The 12:42 CST overlay deployment
reached Android boot completion and passed 871 regular tests plus cross-exec
reuse again; the crash buffer is empty and the host did not reboot. Rollback:
`/var/lib/waydroid/deploy-backups/20260924-124245-simd-cache/`.
No image was rebuilt or replaced. An updated
translator build invalidates old machine-code records by exact build identity;
no application-data deletion is needed.

Details: [SIMD and cache implementation/validation](BERBERIS_SIMD_CACHE_20260924.md).
Evidence: `logs/jit-genshin-general-20260924/`; final artifacts: `candidate/`.

## 2026-09-24 Genshin cache and steady-scene observation

The deployed v2 library does load cached code in Genshin, but reuse is limited:
two retained cache instances confirm at least 443 successful loads, about 0.095%
of their recorded lookups. Both retain almost 16 MiB, so the nominal resident
budget is not a strict per-process cap in this observed lifecycle. Disk shards
occupy about 58.75 MiB. The duplicate-instance cause remains unresolved.

In a 30-second open-world sample UnityMain uses about 94% of one logical CPU;
35.1% of its user-cycle samples are in named interpreter/decoder functions and
52.7% in generated executable memory. GPU busy averages 14.3%, with brief peaks.
This favors addressing remaining SIMD/floating-point fallback coverage before
attributing current steady-scene slowness to IR compilation. Cache worker CPU
and writes are also measurable. No code/configuration changes were made.
See [GENSHIN_CACHE_PROFILE_20260924.md](GENSHIN_CACHE_PROFILE_20260924.md) for
evidence, counter scope, independently decoded instruction examples and limits.

## 2026-09-23 Persistent cache v2 (library deployed, enabled)

The deployed cache implementation separates a configurable 128 MiB per-app disk
quota from a 16 MiB per-process resident-record budget. It compresses records
individually, reads misses on a bounded background queue and prewarms records
using recent cross-process history. Normal JIT handles records not yet resident;
this does not add background compilation or AOT. Existing relocation, source
validation, invalidation, fork and exit behavior remain covered.

All 457 distinct device cases pass, including fresh-exec reuse and a shard
larger than the old per-shard cap under a small independent memory budget.
Eight actual ARM64 workload families confirm cache hits and correct checksums;
five-round matched-mode steady comparisons against v1 stay below the 3%
regression threshold. First-call/game frame-time improvement is not established;
cold persistence still has overhead compared with caching off. An offline
estimate over the game's real old cache suggests about 30% less disk space
including v2 metadata/history. The candidate builds and product configuration
passes; no shared-library dependencies were added and no images were rebuilt.

Installed SHA-256:
`df9ca1bdc8f15e38267b74c3a8e28cdc6eac2adba991ddc1df46157499802ab0`.
Waydroid was restarted and Android boots with persistence enabled, disk quota
128 MiB, resident budget 16 MiB and historical prewarming enabled in saved startup
properties. IR remains enabled. The host boot ID is unchanged. Post-deployment
457-case validation and all eight installed-library checksum/cache-hit checks
pass; normal applications are creating private v2 shards/history. 金铲铲 will
accumulate fresh v2 records at its next launch. Backup:
`/var/lib/waydroid/deploy-backups/20260923-175219-jit-persistent-v2/`.
The crash buffer contains Instagram boot-receiver `setjmp checksum mismatch`
messages. The same signature predates persistent caching, but the cause of this
occurrence and any relationship to v2 have not been isolated; this is not a
cross-application crash-free pass.
See [BERBERIS_PERSISTENT_CACHE_V2_20260923.md](BERBERIS_PERSISTENT_CACHE_V2_20260923.md)
for controls, exact bounds, measurements and validation evidence.

## 2026-09-23 Persistent machine-code cache v1 (earlier deployment, superseded by v2)

An opt-in candidate persists optimized immutable file-backed ARM64 regions as
relocatable LoongArch machine code. Fresh processes validate source identity,
rebind guest/helper/dispatch references, restore recovery metadata and install
through the existing translation cache. Private storage is capped at 16 MiB
per app plus one temporary shard. Invalid, changed or unsupported records miss
back to JIT. Worker fork and last-guest-exit handling are covered, including
preserving nonzero exit status.

All 440 device tests pass across the full suite and dedicated cross-exec run;
26 native host assembler tests pass. All 49 paired cache-disabled controls
produce identical machine code, with median timing differences within ±0.76%.
Actual isolated shared-library workloads confirm cross-process hits in eight
families. First-call validation and cold-cache overhead remain explicit costs;
this is not evidence of improved game frame times. The library is now deployed
and `berberis.code_cache=1` is saved in Waydroid startup configuration. The product
default remains off; full images were not rebuilt. Post-deployment 440-test
validation and eight installed-library checksum/cache-hit checks pass. Actual
app-private cache files are populated. Android boots, the host boot ID is unchanged
and the crash buffer is empty. Backup:
`/var/lib/waydroid/deploy-backups/20260923-144500-jit-persistent/`.
Installed library SHA-256:
`e7472ac1134d11fa6c4640bdbb8a3308c44558191f6234a0d1eae6e978a8468c`.
See [BERBERIS_PERSISTENT_CODE_CACHE_20260923.md](BERBERIS_PERSISTENT_CODE_CACHE_20260923.md)
for design limits, performance results and the isolated validation helper.

## 2026-09-21 SIMD, AES/SHA and unary bit-operation JIT coverage (library deployed)

A candidate adds direct AES, SHA-1/SHA-256 and additional integer SIMD/bit
lowerings while preserving architectural write-through and cache rules.
GNU/LLVM agree on 650 encodings; 7,800 independent QEMU reference executions
validate 130 instruction forms. All 417 device tests and 26 host assembler
tests pass. The 49-control paired execution/size gate and eight general
workload gates pass. Targeted AES sequences run 4.5–5.0x faster than the
interpreter, SHA-1 2.39x and SHA-256 1.31x; these are not application speedups.
Some existing SIMD block compilation controls cost 6–16% more, while general
workload sustained changes remain within ±0.4%. Full images were not rebuilt.
The library is now deployed; 417 post-deployment tests, eight installed-library
workload checks and 7,800 independent ARM64 result comparisons pass. Android
boots, the host boot ID is unchanged and the crash buffer is empty. IR and
existing optimization settings remain enabled. Backup:
`/var/lib/waydroid/deploy-backups/20260921-233200-jit-crypto-simd/`.
Installed SHA-256:
`51304fdb0b8a4de1ad729596d9b2ededc5d355b22473a3be932c4224adbffc8f`.
See [BERBERIS_CRYPTO_SIMD_20260921.md](BERBERIS_CRYPTO_SIMD_20260921.md) for
scope, exact forms, retained initial timing outliers and validation limits.

## 2026-09-21 Antutu guest-linker view compatibility (library deployed)

Antutu 12.0.1(OB-1) failed during OAID SDK startup because its packed loader
looked up the native LoongArch linker instead of the ARM64 guest linker. The
ARM64 guest now sees its actual linker at the conventional `/system/bin/linker64`
name in emulated maps and read-only opens. Native APEX linker access is preserved.
The unpacked static JNI symbols become visible and Antutu reaches its home page.
This change does not alter JIT lowering or optimization settings.

Four new device tests and the complete 286-test correctness suite pass. Three
normal cold starts reach MainActivity without an Antutu crash; the final process
survives an additional 60-second observation. Full images build and pass
filesystem/embedded-library checks, but only the overlay library was deployed:
`23f59ef0d30b8bdb7c6c3e06d7ddd7ef66402e8639cb2c84eb7bc8a16fdb9fc8`.
Backup: `/var/lib/waydroid/deploy-backups/20260921-antutu-linker-view/`.
Android boots and the host boot ID is unchanged. A separate Instagram boot-receiver
process logged a setjmp-checksum error and later failed startup; its relationship
to this change remains untested. This is not a cross-application regression pass.
See [ANTUTU_LINKER_VIEW_20260921.md](ANTUTU_LINKER_VIEW_20260921.md) for evidence,
validation limits and rollback details.

## 2026-09-20 Memory IR, address folding and conditional forward edges (library deployed)

The candidate adds ordinary integer memory IR, known address/store operands,
consecutive address reuse, and in-region conditional forward linking with
conservative cache initialization and entry invalidation. All state remains
write-through; each memory access retains its own recovery PC. Three independent
runtime switches support rollback and combination testing.

It passes 282 device tests, 1,404 independent encoding checks, 80 private runtime
configuration checks and all eight complete workload gates. The 49-case paired
matrix passes all changed-code controls; an unchanged SIMD outlier (+3.18%) was
byte-checked and remeasured with longer samples (-0.41%). Targeted forward
transitions improve 63.2%, two memory controls 10–11%, and several memory-region
compilation controls 30–38%; the complete workloads are mostly unchanged.
Rejected dense-store regressions remain documented. Full image filesystem and
embedded-library checks pass. Installed library:
`83f57f2e657651280132c10a0a3f69e13ea16e3fbb0b7d65f26d6baf69d0fe99`.
After the authorized Waydroid restart, 282/282 device tests and 13 installed-
library checks pass (eight workloads and five independent disable controls).
The new zygote maps this library; integer IR remains on and all three new
switches use their enabled defaults. LBT spans and branchless selection are
also enabled. Android boot and the user session are healthy, the crash buffer
is empty and the host boot ID is unchanged. Previous library backup:
`/var/lib/waydroid/deploy-backups/20260920-225900-jit-memory-cfg/`.
Full images are built but not deployed. See
[BERBERIS_MEMORY_CFG_20260920.md](BERBERIS_MEMORY_CFG_20260920.md) for exact
scope, performance controls, artifacts and deployment evidence.

## 2026-09-20 LBT flag spans and selective branchless choices (included in deployed library)

The candidate extends hardware flag reuse through audited pure integer lowering
and adds measured, cost-gated branchless select/alias forms. Unrestricted masks
and software-flag constant choices were rejected after predictable-condition
regressions. The final policy passes 270 device tests, 25 assembler tests, 43
paired execution gates and eight compiler-generated workload gates. Forty
private runtime-switch workload checks also pass. Full images build and pass
filesystem/embedded-library checks. Candidate library: `a6637217e0129ebcb9e06f3a2f374bfda40eeedda38d7bb0496aeb600bd5872d`.
This candidate was not installed separately; these changes are now included in
the deployed `83f57f2e…` library above. See
[BERBERIS_CONDITION_SPANS_20260920.md](BERBERIS_CONDITION_SPANS_20260920.md)
for exact accepted/rejected results and limitations.

## 2026-09-20 SIMD fallbacks and adjacent LBT conditions (included in deployed library)

The next candidate lowers every legal vector USRA/UADDLV form to LSX and reuses
adjacent arithmetic flags for mapped-region conditions. Architectural state
remains write-through; subtraction carry conventions, internal entries and
conditional merges are handled explicitly. It passes 267 device tests, including
asynchronous LBT-clobbering signals, 24 assembler tests, 724 independent guest
encodings, 34 paired microbenchmark gates and all eight extended workload gates.
The initial hash regression and its longer/identical-code controls remain
documented. Full images build and pass filesystem/embedded-library checks.
The separate candidate library was `3974f320…`; these changes are now included
in the deployed `83f57f2e…` library above.
See [BERBERIS_SIMD_LBT_CONDITIONS_20260920.md](BERBERIS_SIMD_LBT_CONDITIONS_20260920.md)
for exact measurements, scope, controls and artifacts.

## 2026-09-20 LBT arithmetic flags (library deployed, IR and LBT enabled)

The latest candidate adds HWCAP-gated hardware NZCV computation for W/X
add/sub/compare and conditional compare, preserving architectural write-through
and converting LBT subtraction borrow into ARM64 no-borrow. Software fallbacks
and a process-start `berberis.lbt=0` / `BERBERIS_LBT=0` switch remain available.
Hardware flags are not cached across guest instructions or helpers.

It passes 260 device tests, 22 assembler tests, all 34 paired microbenchmark
execution gates and all eight general workload gates. Comparisons are against
the preceding `ee65abd9…` hot-loop candidate. The installed library is now
`16d35692…`, including both the hot-loop and LBT changes. Complete images are
built and the embedded library is verified, but images have not been deployed.
After restarting Waydroid, Android boots and 260/260 tests, all eight installed-
library workload checksums and an LBT-off control pass. The new zygote maps the
installed library. IR stays on; LBT uses its enabled default with both required
HWCAP bits present. Global profiling/journaling stay off, the crash buffer is
empty and the host boot ID is unchanged. Backup of the previous `5cc76b4e…`:
`/var/lib/waydroid/deploy-backups/20260920-210600-jit-lbt/`.
See [BERBERIS_LBT_FLAGS_20260920.md](BERBERIS_LBT_FLAGS_20260920.md) for incremental
measurements, hashes, deployment evidence and remaining LBT opportunities.

## 2026-09-20 common hot-loop lowering (included in deployed LBT library)

The next development candidate reduces flag-generation, indexed-address and
multiply overhead in common Lite code paths, including IR fallback instructions.
It preserves write-through state and existing signal/memory recovery contracts.
Five-round isolated-library tests improve parsing, hashing, RLE expansion,
pointer traversal, floating point and indirect calls by about 17%, 20%, 12%,
11%, 6% and 8%. SIMD/atomic and first-invocation times are essentially unchanged.
These are compiler-generated workload results, not application loading results.

The final candidate passes 258/258 device tests, 21/21 assembler tests, all 34
paired microbenchmark gates and all eight general steady-state gates. Independent
encoding/arithmetic checks and the measured regressions are documented. Complete
system/vendor images build; EROFS extraction confirms the embedded candidate.
The standalone candidate hash is `ee65abd9…`; it was not installed separately.
These changes are now included in the deployed `16d35692…` LBT library above,
with IR enabled. See
[BERBERIS_HOT_LOOPS_20260920.md](BERBERIS_HOT_LOOPS_20260920.md) for exact results,
artifacts, rejected versions and reproduction.

## 2026-09-20 register/shift IR expansion (library deployed, IR enabled)

The candidate extends IR to non-flag-setting shifted-register integer/bitwise
operations and immediate LSL/LSR/ASR aliases. Shared decoding validates the
encoding families; direct usage analysis also covers audited flag-setting and
bitfield forms. Architectural updates remain write-through. Loop cache
eligibility removed by folding is preserved without promoting unrelated
single-read loop values; no application/package selection is used.

The final candidate passes 253/253 device tests, 20 host decoder tests and a
48,032-encoding differential corpus. Five-round paired tests pass all 34
microbenchmark execution gates and all eight general ARM64 steady-state gates.
The register/shift constant-chain control executes about 31% faster and compiles
47% faster; byte hashing improves about 3%. Most general workloads are unchanged.
Some existing controls compile 6–13% slower, and the pointer workload's first
invocation is about 10% slower. These are not measured application speedups.
Two rejected policies and their hash/pointer regressions remain documented.

The tested library and complete system/vendor images build successfully; EROFS
extraction confirms the system image contains the matching candidate library.
The library is deployed through the writable overlay and the effective hash is
`5cc76b4e…`. After restarting Waydroid, 253/253 tests and all eight installed-library
workload checksums pass. Logs verify IR plus the new direct legacy analysis;
the IR-off control returns the same checksum with zero IR spans. JIT
configuration is unchanged, IR stays on, profiling/journaling stay off, the
crash buffer is empty and the host boot ID is unchanged. Full images are not
deployed. Backup: `/var/lib/waydroid/deploy-backups/20260920-125523-jit-integer-ir/`.
See
[BERBERIS_INTEGER_IR_20260920.md](BERBERIS_INTEGER_IR_20260920.md) for scope,
tradeoffs, hashes, regression analysis and evidence.

## 2026-09-19 general IR expansion (library deployed, IR enabled)

Direct IR register-usage analysis and eligible integer spans inside mixed Lite
regions are implemented. No ARM64 encoding families were added; architectural
updates remain write-through. The final candidate passes 246/246 device tests,
23 existing code-identity/execution controls and an eight-family ARM64 workload
matrix with five alternating old/new rounds. Pure IR compilation is 28–31%
faster in two controls; four mixed controls execute 2–17% faster, with up to
12% additional compilation cost in two cases. Decimal parsing improves about
7%; most other general workloads are unchanged. These are not application
loading measurements or evidence that most apps now run faster.

The library and full system/vendor images build successfully, and the system
image's library hash matches the tested candidate. The library is now deployed
through the writable overlay; Waydroid restarts successfully and the effective
hash matches. Post-deployment validation passes 246/246 tests and all eight
ARM64 workload checksum checks through the installed shared library. Runtime
logs confirm IR/direct analysis with the persistent property and zero IR in
the explicit off control. IR remains on, profiling/journaling remain off,
the crash buffer is empty, and the host boot ID is unchanged. The full images
were not deployed. Backup:
`/var/lib/waydroid/deploy-backups/20260919-224020-jit-general-ir/`. See
[BERBERIS_GENERAL_IR.md](BERBERIS_GENERAL_IR.md) for exact scope, tradeoffs,
hashes, reproducible workloads and raw evidence locations.

## 2026-09-19 experimental JIT foundation (library deployed, IR enabled)

A first optimization-roadmap slice adds shared immediate-instruction decoding,
compile-stage measurements, opt-in portable hot-region observations, and a
restricted integer IR for hot upgrades. The prototype preserves write-through
state updates and falls back to Lite for unsupported or excluded regions.
It does not yet load persistent profiles or cached executable code, or perform
AOT. IR and hot-profile collection are disabled by default in the product;
the local device now explicitly enables `berberis.integer_ir=1` through its
Waydroid startup configuration. Hot-profile collection remains disabled.

Standalone device tests pass 239/239, host decoder tests check 48,032 encodings
without misdispatch, and all 23 existing execution controls pass with old/new
backends linked into the same timing harness. Two synthetic integer workloads
reduce execution time by 34.14% and 23.87%, with additional compilation cost;
actual game-loading improvement remains unmeasured. The all-X simple-integer
subset retains Lite after measured IR regressions. Full-image build validation
is complete, including a final 239/239 device run and image-library hash check.
The library was subsequently deployed as an overlay and Waydroid restarted;
Android boot, the effective library hash, persistent IR property and another
239/239 device run pass. An ARM64 executable using the deployed shared library
confirms actual tier-2 IR installation with the device property, and zero IR
regions with an explicit off control; both produce the correct result.
Full images remain unchanged. Backup:
`/var/lib/waydroid/deploy-backups/20260919-212407-jit-integer-ir/`. See
[BERBERIS_JIT_FOUNDATION.md](BERBERIS_JIT_FOUNDATION.md) for scope, controls and
the remaining milestones.

## 2026-09-19 Clash Royale startup compatibility work

Three confirmed runtime defects are repaired and deployed as a Berberis overlay:
guest BRK siginfo / ARM64 ptrace register sets, guest/native JNI FindClass
table aliasing, and unwrapped native linker dlopen/dlsym entry points. The
runtime suite passes 227/227; application tracing confirms breakpoint edits
and no recurrence of the captured JNI/native-linker instruction faults.

The game still exits with `dzmxszrox.aZ: 02`. A positive access check for
`/sys/bus/platform/drivers/goldfish_events` sets internal result bit `0x200`,
which remains set when the report is emitted. The host kernel really has
`CONFIG_KEYBOARD_GOLDFISH_EVENTS=y`; this specific trigger is an environment
check, not evidence of an ARM64 decoder failure. Other startup requirements
remain unvalidated. No kernel/environment masking was applied.
See [CLASH_ROYALE_BRK_PTRACE_20260919.md](CLASH_ROYALE_BRK_PTRACE_20260919.md)
for evidence, boundaries, hashes and rollback. Full images are unchanged.

## 2026-09-19 Helper per-application touch settings

Helper now provides a searchable app list with individual mouse-as-touch switches
and restore-default controls. Framework per-package overrides take priority over
the unchanged legacy wildcard list, eliminating its shared 91-byte limit. The
installed UI, 133 Helper tests plus 11 subtests, 214 framework checks, and actual
mouse/touch event-source controls pass. Helper, framework.jar and a capability
property were deployed; full images were not rebuilt. See
[PER_APP_TOUCH_COMPAT.md](PER_APP_TOUCH_COMPAT.md) for usage, evidence and rollback.

## 2026-09-19 Xiaohongshu startup JNI hook fix

Xiaohongshu 9.46.1 now reaches its home screen on two cold launches, and the
login entry responds. Its ARM64 `CallVoidMethodV` hook now uses an isolated
guest JNI table and a typed native dispatcher with varargs conversion. The
new tests pass 5/5 and the full runtime suite passes 216/216. Only a Berberis
library overlay was deployed; this fix is not in the published v0.2.3 images.
Account login, feed loading and playback remain unvalidated. See
[XIAOHONGSHU_JNI_HOOKS_20260919.md](XIAOHONGSHU_JNI_HOOKS_20260919.md)
for evidence, scope, hashes and rollback.

## 2026-09-19 source snapshot and full image rebuild

The paired image build and deployment are complete. Both destination image
hashes and fifteen effective runtime file hashes match; all eleven previous
component overrides are now supplied by the images, with an empty writable
overlay. Android boots to the desktop. Berberis passes 211/211 tests, native
color/GPU/AAC tests pass 8/8, and H.264/VP9/native AV1 controls each deliver 60/60
frames. AAC and Instagram compatibility policies pass their probes. The final
crash buffer is empty, and the host boot ID is unchanged. Backup:
`/var/lib/waydroid/deploy-backups/20260919-112402-full-images/`.

The current application, JIT, media and Helper changes are published on GitHub;
the coordinated Android source and image snapshot is `v0.2.3`.
This full system/vendor snapshot incorporates the recent component deployments.
Source revisions and build/deployment results are recorded in
[FULL_IMAGES_20260919.md](FULL_IMAGES_20260919.md).
The automatic host reset remains unresolved; this snapshot is not a host-reset fix.

## 2026-09-19 FFmpeg per-instance output negotiation fix

The temporary global YUV workaround below is superseded by a component fix.
FFmpeg now converts to the pixel format negotiated for each codec instance;
`debug.ffmpeg-codec2.pixel_format` is used only for opaque Surface output.
Explicit YUV420 requests allocate planar YV12 and pass separate Y/U/V strides
to swscale. RGBA, RGBX and BGRA use the matching packed FFmpeg layouts; BGRA
starts at logical B. Unsupported byte-buffer RGB565/P010 requests fail during
configure instead of silently retaining the old format and failing on frames.
Hardware download respects explicit formats in source, but VAAPI is not
runtime-validated on this device.

The RGB control exposed additional framework defects. Gralloc's RGBA/BGRA
layouts omitted alpha and BGRA named the wrong root plane. The MediaImage
converter lacked a complete packed RGBA copy layout and could not wrap BGRA
from its physical first byte. Finally, CCodecBuffers applied a YUV-only plane
offset calculation to RGB, shifting BGRA data by two bytes. These are fixed
alongside format negotiation. RGBX opaque Surface output remains supported.

Validation on the 4 KiB LoongArch host:

- Component builds completed with `-j8`, without rebuilding full images.
- Native `ColorLayoutTest.*` passes, covering RGBA/BGRA channel and alpha
  values, wrapping, forced copying, and final client buffer range.
- Concurrent YUV420-planar and RGBAFlexible decoders each emit 12/12 correct
  red frames and EOS under both global YUV_420 and RGBX_8888 preferences.
- Flexible YUV420 emits 12/12 correct frames; RGB565 and P010 configure are
  rejected as expected.
- Under RGBX_8888, H.264 byte-buffer, H.264 Surface and VP9 Surface controls
  each emit 60/60 frames and EOS. Surface controls check delivery/timestamps,
  not screen pixels. All probes run in native ART without ARM64 translation.

Five component files were installed in writable overlays; full images were
not rebuilt. Original effective files and pre-existing overlay state are in
`/var/lib/waydroid/deploy-backups/20260919-codec-format-negotiation/`.
Restore the five saved relative paths to their matching system/vendor overlay
locations with the container stopped to roll back; then restart the session.
Keep RGBX_8888 as the product default. Game data and the deployed FMAX JIT fix
are preserved. The separate software-codec APEX was not replaced; these
runtime results cover the FFmpeg vendor service and system client libraries.

Deployed SHA-256:

| Component | SHA-256 |
| --- | --- |
| system/lib64/libsfplugin_ccodec.so | `d28c09983e423185fd51a8cca5f6d0ae5c727b3b5192e61a773fe2c476a8f0f5` |
| system/lib64/libcodec2_vndk.so | `79be97a543169dcfae2e1254db89eab475adf88c8befe474617c943391a5a188` |
| system/lib64/libsfplugin_ccodec_utils.so | `630971a1ae041338f2beb887804f45dc2660cb9184ae3e7674148eecdbcdd7f7` |
| vendor/lib64/libcodec2_vndk.so | `eb9e37c9ff448a73e9ff68c5ea174e801451a03cea993727e9a632f035a03c55` |
| vendor/bin/hw/android.hardware.media.c2-ffmpeg-service | `a4bbf81c1d9fb3482b7634c0dcb5af8756e9b0d117a0b384478a4d552bba79b2` |

After restarting Waydroid, `sys.boot_completed=1`, all five effective hashes,
RGBX_8888, and the existing Berberis hash/mode were verified. Concurrent YUV
and RGBA pixel controls passed again. Honor of Kings PID 1529 created its
1280x720 H.264 byte-buffer decoder at 09:42:53; conversion remained
`yuv420p => yuv420p` despite RGBX being the global default. Successive screenshots
show its background video advancing while startup loading reached 96.5%.
The previous format-rejection/Released-state loop did not recur during this
capture. The crash buffer contains a separate Launcher3 taskbar null reference
at 09:40:48; no game crash was observed. After the Start Game control, the
game reached its lobby by 09:45, showing the optional non-Wi-Fi resource
download prompt. That preference was left for the user. Match completion
remains untested.

Evidence: `logs/media-format-negotiation-20260919/`. Reusable probes and
commands: `tests/media-codec/README.md`.

## 2026-09-19 Honor of Kings FFmpeg RGBX/YUV diagnosis (temporary setting)

The Start Game screen's codec error loop is traced to the product-wide
`debug.ffmpeg-codec2.pixel_format=RGBX_8888` setting. The game's libPixVideo
requests YUV420 byte-buffer output from native `c2.ffmpeg.h264.decoder`;
the actual RGB layout is rejected by GraphicView2MediaImageConverter with
`-22`. MediaCodec subsequently reports UNKNOWN_ERROR and enters Released
state, while the application continues dequeuing buffers. This is distinct
from the champion-selection FMAX fallback bug below.

A public CodecProbe running entirely in native LoongArch ART reproduces the
same converter error and Released-state exception. Temporarily changing the
property to `YUV_420` gives 60/60 output frames with EOS for H.264 byte-buffer,
H.264 Surface, and VP9 Surface controls. Restarting the game under YUV restores
its background video and eliminates the observed converter/error loop. The
sampled NDK codec thread drops from about 95% to 3% of one CPU; this is not a
controlled whole-game benchmark. A diagnostic Start Game tap at 09:11:24 then
advances through login to the S44 initial-rank page. Match loading/completion
and the earlier champion-selection scene remain untested in this run.

At this diagnostic stage the device used **temporary `YUV_420`**; source and
image defaults remained RGBX_8888. The per-instance fix above supersedes that
workaround and restores the product default. Original evidence:
`logs/honor-of-kings-20260919/codec-trace/`.

## 2026-09-19 Honor of Kings NaN fallback progress fix

Champion selection froze at 00:22 while a Unity job worker used one CPU and
UnityMain waited on a futex. A 1000-sample capture found the worker unchanged
at `libunity.so + 0x14487b4`: word `0x1e214881`, `fmax s1, s4, s1`, with a
quiet NaN in s4. The earlier MediaCodec log flood was absent during this stall.

The scalar min/max NaN fallback returned to the dispatcher at the same guest
PC without interpreting the instruction. The dispatcher then re-entered the
same cached translation. The candidate enters the interpreter directly when
dispatch is enabled; isolated non-dispatch translations retain their existing
fallback contract. Ordinary finite arithmetic and cache write-through rules
are unchanged.

The new dispatch-progress test covers nine instruction forms and three NaN
placements. It fails on the old translator and passes after the fix. Component
builds and **211/211** device runtime tests pass on the 4 KiB kernel. Candidate
Berberis SHA-256:
`f4645ccd9a8ea4083761c38f656343e11c519fc6ed03d858a3a098c95b7911a6`.
Evidence: `logs/honor-of-kings-20260919/deep-stall/`.

The user authorized deployment after confirming the game was still frozen.
The shared library was installed in the system overlay and Waydroid restarted.
`sys.boot_completed=1`, the effective Android library hash, JIT-enabled mode,
and 4096-byte host pages were verified. The previous `dc93c133...` library is
backed up at
`/var/lib/waydroid/deploy-backups/20260919-sgame-fmax-progress-084900/`.
No full images were rebuilt and game data was preserved. Actual recovery in
the champion-selection scene and the exact synchronization dependency between
UnityMain and the worker still require verification.

## 2026-09-18 Hearthstone TACT child-process follow-up

After restoring the 4 KiB kernel, the main process reached the updater but
reported repair-required error 11. Game logs identify `Failed to send TACT
initialization request`; Android exit-info records three SIGABRT exits for
`com.blizzard.wtcg.hearthstone:tact_service`. A debugger reproduction confirms
that native libartbase read/mmap imports again point into ARM64 libunisec,
with the host PC at the guest read callback and the FD at protected classes.dex.

The initial hook repair's exact main-process name check missed this child
process. The compatibility gate now explicitly includes this audited TACT
process as well. It does not enable arbitrary applications or subprocesses.
Both component builds passed and **210/210** runtime tests passed on the
current 4 KiB device. This follow-up does not change the typed callback
implementation or the ELF alignment repair.

- Deployed Berberis SHA-256: `dc93c13376fc6caa901a2be5519e9877e223581288969b7729f0f2148d988d80`.
- Backup: `/var/lib/waydroid/deploy-backups/20260918-hearthstone-tact-hooks-v2`.
- Waydroid restart completed; effective hash and 4096-byte page size verified.
- Evidence: `logs/hearthstone-20260918/error-followup/`.
- No full images were rebuilt and no game data was manually cleared.

After deployment, the TACT child remains alive and publishes its Binder
service. Logs confirm successful TACT initialization; the DBF/string phase
completes and the 4.72 GB content phase downloads at approximately 17–19 MB/s.
The saved log advances beyond 344 MB downloaded with an empty Android crash
buffer, and the screen shows "正在布置旅店……" instead of error 11.
The game is left downloading; full download, login and matches remain untested.

## 2026-09-18 Hearthstone startup repair

Hearthstone 36.6.251952 (25195200), package `com.blizzard.wtcg.hearthstone`,
exposed two independent compatibility defects during startup:

1. Its ARM64 protection library replaces native `libartbase.so` read/mmap
   imports with ARM64 callbacks. Native ART previously jumped directly into
   guest code. Berberis now registers the native originals before guest JNI
   initialization and wraps guest replacements on JNI return using the
   existing CFI-safe static trampoline pool. The typed callbacks preserve the
   protection library's DEX decryption and calls to the originals. This path
   is restricted to this package and the audited synchronous initialization
   hooks; it is not a general concurrent GOT-write interception mechanism.
2. The protected `libunity.so` tail segment declares 16 KiB alignment, but its
   virtual and file offsets agree only modulo 4 KiB (`p_vaddr=0x1c32000`,
   `p_offset=0x1acc000`). On the 16 KiB host the ordinary mapping places zeros
   at the constructor address instead of the actual code. Bionic now checks
   actual congruence and selects its existing 4 KiB compatibility copying
   loader. This does not relax the 4 KiB congruence requirement.

Component builds passed. The Berberis device suite passed **210/210**, including
six new typed-hook tests. An independent native ELF mapping probe reproduces
zero bytes with the old linker and the correct magic with the candidate;
normal 16 KiB and declared 4 KiB layouts pass with both. See
[`tests/linker-segment-alignment`](../tests/linker-segment-alignment/README.md).

Only Berberis and the ARM64 guest linker overlays were deployed. The native
linker candidate was used temporarily for the regression probe; the native
runtime APEX was not replaced. No full images were rebuilt and no app data
was cleared. Effective hashes were verified after Android boot completed:

- Berberis: `edc6ed84910ed4bc13a6084bedae9b0c96f9174c887b037eaeb84dd379dd71a5`.
- ARM64 linker: `190379f64df40d08b20927a07d2ba23b0c5c9c376669fef370a45b43bed15913`.
- Backups: `/var/lib/waydroid/deploy-backups/20260918-hearthstone-art-hooks-v1`
  and `/var/lib/waydroid/deploy-backups/20260918-hearthstone-linker-alignment`.
- Local evidence: `logs/hearthstone-20260918/REPORT.md` and `fix/` build,
  regression, deployment, logcat and screenshot records.

An ordinary launch (no debugger) passes protected DEX, Unity 6000.3.11f1 and
IL2CPP initialization and reaches the game's first-use privacy/license
agreement screen. The same process stays alive beyond two minutes with an
empty Android crash buffer and unchanged host boot ID. Agreement acceptance
is left to the user; login, resource downloads and matches are not validated.
JIT remains enabled and the Instagram native decoder policy remains true.

A follow-up on the user's restored 4 KiB kernel isolated an input issue:
touch-source drag/tap worked, but mouse-source drag/tap did not; wheel scroll
still worked. Adding `com.blizzard.wtcg.hearthstone` to the device's existing
`persist.waydroid.fake_touch` list (preserving `com.kurogame.mingchao`) and
restarting the app made the same injected mouse drag and privacy-link click
work. This uses Waydroid's existing per-app ViewRootImpl source conversion;
no JIT/framework rebuild is involved. The app was returned to the agreement
screen without accepting it. Evidence: `logs/hearthstone-20260918/input/`.

At the user's request, `com.tencent.tmgp.sgame` (Honor of Kings) was subsequently
added to the same persistent device list, preserving both existing entries.
Property readback passed. Existing Honor of Kings windows require a full app
reopen; its background process was left running while Hearthstone was foreground.
Honor of Kings input behavior is not yet validated. Evidence:
`logs/honor-of-kings-input-20260918/`.

To roll back, stop Waydroid, restore each saved `.overlay` file to its matching
`overlay_rw/system/system/` destination (or remove that single overlay file if
its backup has an `.overlay-absent` marker), then start Waydroid and the desktop
user's graphical session. Do not replace full images or remove app data.

## 2026-09-18 NetEase Cloud Music executable-segment tracking repair

NetEase Cloud Music 9.5.61 (9005061) rewrites the in-memory ELF header of
`libnesec.so`. When another library (`libpoison.so`) loads, Berberis previously
reparsed every ELF header and treated the rejected header as an unloaded
object. It cleared guest executable bits while libnesec was still present in
`link_map`. App-filtered tracing records both erroneous clears immediately
before `HandleNoExec` at libnesec+0x68194, matching the original crash core.
The host mapping being read-only is normal for translated code and is not
itself evidence of missing guest execute permission.

The linker synchronizer now caches executable segments by link_map node and
load bias for each live object, clearing them only when that object leaves
the list. It preserves explicit guest permission revocation and registers
replacement ranges after clearing removed objects. This changes loader
bookkeeping, not ARM64 instruction decoding or JIT optimizations.

`m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests` passed;
all **204/204** device runtime tests pass, including six new cases for altered
headers, explicit revocation, actual unload, reload and address reuse.
Only the library overlay was deployed; no full images were rebuilt and no
app data was cleared.

- Library SHA-256: `a9805966db7d8f9d7754d5fca29a66f94d7405fdd6225e3a0e96e2cd37fa1528`.
- Backup: `/var/lib/waydroid/deploy-backups/20260918-netease-link-map`.
- Evidence: local `logs/netease-music-20260918/`, including trace, crash analysis,
  build and device test logs. Private app libraries/core files are not published.

After the Waydroid restart, Android reached boot-completed and the effective
library hash matched. An ordinary app launch (no debugger or tracing) loaded
libpoison successfully and reached the first-use terms/privacy dialog. The
same process remained foreground/alive for 127 seconds with an empty crash
buffer and unchanged host boot ID. The notification permission prompt was
declined during validation. Terms acceptance is left to the user, so home,
login and music playback are not yet validated. Berberis tracing is disabled;
JIT remains enabled and the Instagram decoder policy remains true.

The original no-exec fault also exposed missing LoongArch architecture
selection in unwindstack, which aborted while ART tried to report the fault.
That separate diagnostic limitation remains outside this repair.

## 2026-09-17 Instagram process-local decoder policy

An opt-in framework hook changes `Build.MODEL` to `Waydroid Emulator` only in
`com.instagram.android` processes using the Berberis native bridge, before
application initialization. The LoongArch64 product now sets
`debug.waydroid.instagram_native_av1=true` in vendor/build.prop at every boot.
The property name is retained from the original AV1 investigation. Set false
and restart the app to temporarily undo the policy; Android restart restores
the product default. To disable it permanently, change the product property
or the device's vendor/build.prop overlay. The framework fallback is still
false on other products. Global
device properties and other packages are unchanged. No app data was cleared.

Instagram 442.0.0.46.79 contains an emulator branch preferring platform dav1d,
but **the observed application playback after the override selected native
`c2.ffmpeg.vp9.decoder`, not platform AV1**. Multiple clips played, clip changes
and background/foreground return worked, and the user confirmed substantially
smoother video. This verifies a useful native VP9 route; it does not establish
Instagram platform-AV1 playback or isolate why stream selection changed.
Model substitution can also affect other app policies; validation is limited
to this Instagram version. The user requested the validated policy as the default.

Before the switch, two bundled ARM64 dav1d threads used 91.84% and 90.19% of one
logical CPU; Instagram totaled 235.5%. A stable 20-second VP9 sample afterward
used 48.78% in Instagram, 16.35% in the FFmpeg service and 0.25% in swcodec,
with no guest dav1d decoding load. Startup/clip loading had higher transient
costs. These are different clips/codecs, not a matched-content speedup or a
measurement of displayed frame rate.

`m -j8 framework-minus-apex` passed. `InstagramCompatProbe` passed fresh-process
false/true/false tests, checking package exclusion, an unchanged global model,
and no model leakage into a new process. Android reached boot-completed, the
crash buffer stayed empty, and the host boot ID did not change. Only the
framework jar was deployed, not a new full image pair:

- Framework SHA-256: `7da9b0729c0282c814f83039961af8cb64b5d78ac9b753b2ef3b6668b5acddc8`.
- Backup: `/var/lib/waydroid/deploy-backups/20260917-instagram-native-av1`.
- Original framework overlay was absent; full rollback stops the container,
  removes only the newly introduced framework jar overlay, and restarts the
  container/user session. The backup also contains the original deployed jar.
- Local evidence: `logs/instagram-native-av1-20260917/switch/`.
- Probe and usage: `tests/media-codec/InstagramCompatProbe.java` and README.

The subsequent permanent-default deployment changed only vendor/build.prop,
preserving the existing AAC/FFmpeg settings. Its backup is
`/var/lib/waydroid/deploy-backups/20260917-instagram-native-default`.
After a full Waydroid restart, the property automatically read true (no setprop
after restart), `InstagramCompatProbe true` passed, boot-completed was 1, the
global model remained `2509FPN0BC`, and Instagram again created native VP9 and
AAC decoders with an empty crash buffer. Source default:
`device/waydroid/waydroid/waydroid_loongarch64/lineage_waydroid_loongarch64.mk`.
The full image rebuild was cancelled at the user's request; no new image pair
was completed or deployed for the permanent-default change. Product source and
the device overlay retain the setting. Evidence is tracked separately in
`logs/instagram-native-av1-20260917/permanent/`.

## 2026-09-16/17 AV1 fallback, planar YUV and ARM64 SIMD decoding repair

The FFmpeg Codec2 store no longer publishes the built-in hardware-only AV1
implementation when acceleration is disabled, host AV1 capability is missing,
or its hardware context cannot be created. The framework now recognizes
`minigbm_` gralloc variants, exposing native Android software video decoders.
The LoongArch swcodec sandbox includes the common crash-reporting policy and
Mesa affinity calls; the newly exposed dav1d path otherwise died on `geteuid`
and affinity syscalls.

The original public MediaCodec reproduction accepted 60 AV1 input frames and
emitted zero. Native `c2.android.av1-dav1d.decoder` now emits all 60 frames in
both byte-buffer and Surface tests. H.264 and VP9 Surface regressions each
also deliver all 60 frames. FFmpeg byte-buffer RGBX/YUV conversion remains a
separate known limitation; these changes do not repair that mode.

Instagram chooses its bundled ARM64 dav1d on the tested software fallback path.
That exposed a native gralloc/EGL problem: unaligned planar YUV strides could
not be imported, and CPU mapping used a one-row extent for a two-dimensional
R8 backing allocation. gbm_mesa now aligns planes for queried pre-Navi amdgpu
families, following the native amdgpu backend, and maps the same 4096-wide
backing layout used by allocation/import. The alignment adjustment leaves
other GPU families unchanged; other hardware has not been runtime-validated.

The new `minigbm_yuv_import_tests` reproduce the issue without ARM64 translation.
All **6/6** tests pass after repair, including CPU pixel readback, EGL import,
external-texture sampling and exact red output on flexible YUV and YV12 widths
720, 736, 768 and 1024. The original gralloc failed four import cases and the
aligned control's color check. Tests require a device graphics stack and are
not added to generic host presubmit.

Independent ARM64 decoder tests also exposed incorrect Berberis INS (element)
decoding. Its width test checked imm5 bit 2/3 without first excluding
smaller element widths. For example, `0x6e051cc0` (`mov v0.b[2],v6.b[3]`) was
translated as a 32-bit copy, overwriting adjacent bytes. The decoder now uses
the lowest set bit, supports all four widths and preserves untouched lanes.
A second overly broad match treated FMLA/FMLS 2D as 4S. This corrupted the
floating-point forward transform used to create checkasm coefficients; the
remaining inverse-transform failures were downstream of those incorrect inputs.
The 4S lowering and its cache audit now require bit 22 to be zero, leaving 2D
in the interpreter. Existing single-precision JIT optimizations and the
independent fork fix remain enabled.

An ARM64-only APK built from public dav1d sources reproduces the problem without
Instagram. Interpret-only matched reference pixels; old JIT failed 17/1176
checkasm cases. The corrected single-instruction scan passed 4,179 translated
opcodes with twelve random register states each. The temporary generated opcode
scan remains in local evidence, while two durable tests cover 1,920 combinations
of width, lane, alias and register mapping, plus reserved encodings. An additional regression checks that 2D FMLA/FMLS cannot enter the 4S lowering.
The INS/FMLA build passed **197/197**, and unmodified upstream dav1d ARM64
checkasm passed **1176/1176** with JIT enabled. Both scalar and NEON decoding
match reference pixels for 64x64 and three-frame 720x1280 samples; four-thread
720p and a cached 1176x646 Instagram stream also match. The public diagnostic
APK is under `tests/media-codec/dav1d/`; `trim_dsp=false` retains the C fallback.

The bundled Instagram decoder still produced corrupt raw YUV in an isolated
local diagnostic, while interpret-only matched the same reference frames.
A further opcode scan found `0x4e2440a6` (ADDHN2) incorrectly entering TBL:
the TBL mask omitted fixed bit 21. Requiring that bit to be zero preserves all
four TBL lengths and sends SADDL2/SSUBL2/ADDHN2/SUBHN2 to their correct interpreter
fallback. The new regression covers these neighbors, aliases and both cache
modes; the existing TBL test now covers all four table lengths with an independent
byte oracle. A temporary scan passed another **3,585** translated integer SIMD
opcodes with 32 random register states each and was removed from production tests.
The final durable Berberis suite passes **198/198**. After deployment, the exact
bundled decoder matches all three reference frame hashes with normal JIT enabled.
Private application libraries/media are confined to local diagnostic evidence.
The image corruption disappeared, but playback still stalled on xHE-AAC audio.
The product's global FFmpeg rank of zero selected an incomplete USAC decoder:
five stereo cache samples each consumed 106 packets with zero PCM output.
The audio rank is now 272 (native audio rank is 8), and the FFmpeg interface
enumerates supported AAC profiles without advertising xHE-AAC. Mono xHE-AAC
alone did not reproduce this limitation.

The native AAC alternative then exposed a separate integer-sanitizer abort in
`SpatialDecApplyPhase`: conjugating a sine coefficient of `INT_MIN` overflowed.
The two conjugated hybrid-band paths now saturate negative unity to the largest
positive Q31 value. Sanitizers remain enabled. `aac_spatial_phase_test` passes
on x86_64 and LoongArch64 across 64 phases, two channels and four bands.
All five stereo xHE-AAC samples and one mono sample now produce 106/106 PCM
buffers with EOS; ordinary AAC-LC passes through both platform and FFmpeg
decoders (88 packets, 87 PCM buffers after priming). The native AV1 Surface
regression still produces 60/60 frames. `tests/media-codec/AudioCodecProbe.java`
checks profile declaration, default selection and optional local PCM decoding.

After the final component deployment, Instagram Reels screenshots show
continuous motion and the player completes/repeats a 33-second clip. The
application AudioTrack is started, unmuted, stereo 44.1 kHz, on the output device.
The post-restart crash buffer is empty. Earlier clip initialization also emitted
an invalid 1x1 native-window warning; this observation remains in the local
report and is not treated as proof of another corrected graphics defect.

The framework library, FFmpeg service, swcodec APEX, gralloc library and
Berberis are installed as overlays. Backup and rollback state are under
`/var/lib/waydroid/deploy-backups/20260916-instagram-av1-fix`.
The subsequent AAC service/APEX and vendor-property overlay backup is
`/var/lib/waydroid/deploy-backups/20260917-aac-profile-phase`.
The rebuilt system/vendor images have not replaced the deployed image pair.
Application data and the independent Berberis fork fix are preserved. Builds
use `-j8`; source changes remain uncommitted. Detailed tests, component hashes,
application observations and rollback instructions are recorded locally in
`logs/instagram-av1-fix-20260916/REPORT.md`.

## 2026-09-16 Instagram guest-fork recovery

Instagram's `BloksDeviceGpuM` child was stranded in
`TranslationCache::AddAndLockForTranslation`. After the main process exited,
the child retained its Binder descriptor; ActivityManager kept the old process
in its dying state and cancelled subsequent launches with `refused to die`.
Killing only the diagnosed orphan immediately delivered the old process's
Binder death notification and restored startup.

GDB then confirmed the application uses `CloneGuestThread`'s non-CLONE_VM
syscall path, bypassing libc fork callbacks. That path now locks the translation
cache across clone, removes unfinished translation/wrapping/invalidation
records in the child, and preserves the parent's records and completed code.
The bionic path uses its null-entry clone wrapper so host PID/TID caches are
updated. The non-bionic LoongArch syscall fallback also uses the correct
child_tid-before-TLS argument order.

Four new device tests cover inherited lock contention, unfinished transactions,
host identity/guest TID writes, and failure cleanup. Both original reproductions
failed before the clone-path fix; the candidate passes **194/194** tests.
All microbenchmarks ran successfully; no controlled performance comparison is
claimed. Library/test/benchmark and system/vendor image builds passed with
`-j8`. The source changes remain local and uncommitted.

The library is deployed as an overlay, SHA-256
`ef6979c8acb50b898ff7dd3027e9d1e5456181e487fccd5639a9549f37234ea1`.
Backup: `/var/lib/waydroid/deploy-backups/20260916-instagram-fork-fix`.
Four application startup rounds completed without retaining the stuck GPU
child. A new GDB capture confirmed the same guest fork path reaches bionic
clone and its child subsequently exits. The final untraced cold launch took
17943 ms; the app stays foreground and the crash buffer is empty. Background
startup load and a temporary Waydroid container freeze invalidate timing
comparisons with the earlier diagnostic runs.

Only Waydroid restarted; the host boot ID remained
`9d147f15-2b8c-4097-9d2c-366bf83ea015`. Application data and shader caches
were preserved. The rebuilt image pair has not replaced the September 16
RenderScript images on the device. To roll back this library-only deployment,
stop the session/container, verify the exact backup's `overlay-state=absent`,
preserve and remove the new Berberis overlay, then restart as the desktop user.
The image library should again hash to
`8265edf0a3149872d02eef3256489f36b98b60165037a889104059ffa9c6033b`.
Local evidence, artifact hashes and limitations:
`logs/instagram-fork-fix-20260916/REPORT.md`.

## 2026-09-16 ARM64 RenderScript JNI packaged and deployed

The LoongArch64 product now explicitly selects `librs_jni.native_bridge` and
allows `system/lib64/arm64/librs_jni.so` in its artifact paths. The disabled
native `librs_jni` selection did not pull in that independently named guest
module. Earlier manual module builds populated the output directory and
`installed-files.txt`, but the system-image input file list excluded the library.
The earlier statement that the product already included it was incorrect.

`m -j8 librs_jni.native_bridge` and `m -j8 systemimage vendorimage` passed.
Extracting the actual rebuilt EROFS image confirms the library is AArch64 and
matches the previously validated overlay byte for byte (SHA-256
`a448293d3148b56c6923b8090717d6b4f537d76ad75b756f739c807a8ab2b218`).
All ten direct dependencies are present as AArch64 libraries. The unsupported
native JNI variant remains absent, and `config.disable_renderscript=1` remains
set. EROFS and read-only vendor filesystem checks passed. Berberis remains
`8265edf0a3149872d02eef3256489f36b98b60165037a889104059ffa9c6033b`.

| Rebuilt artifact | SHA-256 |
| --- | --- |
| system.img | `3f284813456f54c481238791a04fca1a61142d65d0da949ce953b6c5165cdc3b` |
| vendor.img | `2ce85d34dc1f5dec2079190cada7dd7c5b6b072b38fcab4024c48b25a5783d00` |

The rebuilt pair was subsequently **deployed on September 16** at the user's
request. Both images and the former RenderScript overlay were backed up in
`/var/lib/waydroid/deploy-backups/20260916-195740-renderscript-images`.
Fresh upper/work directories now contain no supplemental file overrides.
Compared with the September 14 system image, the only added regular file is
the ARM64 JNI library; the other modified regular files are build properties
and the license notice. No existing regular file was removed.

Android reaches `sys.boot_completed=1`, build incremental `1789559296`, with
ADB authenticated using the existing key. All **190/190** Berberis correctness
tests pass. The existing ARM64 `com.example.rsnb` test app displays
`RenderScript.create: PASS`, confirmed through both a screenshot and its UI
hierarchy. Its process maps the image's `librs_jni.so`, `libRSDriver.so` and
`libRSCpuRef.so`; no JNI library override remains. The test covers context
creation, finish and destruction, not all RenderScript compute or graphics APIs.

The post-test crash buffer is empty. Host boot ID remained
`f467261d-9c56-42ce-bc7d-d286758da9b3`; only Waydroid restarted. Both games
remain installed, user data and shader caches were preserved, and Helper's
host installation was not changed. The probe was stopped and the launcher
restored after verification. The source change remains local and uncommitted.

For rollback, stop the desktop session and container, preserve the current
image/overlay state, and restore both images and the upper/work directories
from the exact backup above, then start the desktop user's session. Do not
clear Android data. Packaging evidence is in
`logs/renderscript-packaging-20260916/`; deployment, runtime checks and the
PASS captures are in `logs/renderscript-deploy-20260916/`. See also the
[build guidance](BUILDING.md#development-branch-renderscript-note).

## 2026-09-14 full image pair deployed

Replaced both Waydroid images with the accepted September 13 build. Android
reached `sys.boot_completed=1`; all 190 Berberis correctness tests passed and
the post-boot crash buffer was empty. The latest JIT, ART, framework, launcher
and Genshin graphics profile now come directly from the images, with matching
hashes. Only the ARM64 RenderScript JNI supplement remains in the writable
overlay because it is not yet packaged in system.img. Game data, shader caches
and the host Helper installation were preserved. The user also confirmed the
Helper coordinate fix works before requesting this deployment.

The old image pair and complete overlay state are backed up in
`/var/lib/waydroid/deploy-backups/20260914-215615-full-images`.
See [artifacts, checks, limitations and rollback](FULL_IMAGES_20260914.md).

## 2026-09-13 stack and memory JIT optimization deployed

The new candidate removes obsolete branches to the next instruction at 16
memory-emitter sites and consumes cached SP directly for non-flag-setting
ADD/SUB immediates. It keeps the existing region-local register cache,
write-through state model and baseline runtime entry/exit code.

The device passed **190/190** correctness tests, including 1680 new SP-immediate
boundary executions. A same-harness, five-pair comparison across **23 scenarios**
passed the unchanged 3% latency/size gate: fixed-offset memory −25.58%, stack
reads −25.46%, stack writeback −17.88%, and SP region chains −6.35% in median
execution time. System/vendor images built successfully. These are synthetic
results; actual game-loading improvement remains unmeasured.

Library `8265edf0a3149872d02eef3256489f36b98b60165037a889104059ffa9c6033b`
is now deployed through the system library overlay. Waydroid restarted and booted
successfully; the host stayed in the same boot. All 190 tests passed again, and
the fresh game process mapped the exact new library with active JIT compilation,
Unity and IL2CPP loaded, and an empty crash buffer. The previous `c2183d42…`
library is retained in
`/var/lib/waydroid/deploy-backups/20260913-195656-jit-stack-memory`.
Images, game data and shader caches were not changed. Larger SP-residency and
runtime-exit experiments failed performance checks and were withdrawn. See
[changes, exact artifacts, deployment and rollback](BERBERIS_STACK_MEMORY.md).

## 2026-09-13 development source committed

The previously uncommitted runtime work is now recorded on each owning
repository's local `loongarch64/lineage-23.2` branch:

| Repository | Commit | Change |
| --- | --- | --- |
| Berberis | `bae6ed23` | Empty JNI arguments and mixed callback coverage |
| Berberis | `bf312782` | UCVTF fixed-point conversion with 64 fractional bits |
| Berberis | `7c40567f` | Explicit guest linker execution through the ARM64 runner |
| Berberis | `e7781782` | Runtime diagnostics enabled only by profiling |
| Berberis | `aad4bb61` | Five batches of game-loading JIT optimization and tests |
| Mesa | `3bbcc85` | Package-scoped Genshin GPU identity profile |

All ten Berberis working files retain their pre-commit content. The six files
in the fifth-batch candidate snapshot match the committed source byte for byte,
preserving the existing 189/189 runtime, 20/20 assembler and image-build evidence.
The Mesa file matches the deployed profile hash. This source checkpoint does
not rebuild or deploy the device, change release tags, or establish additional
gameplay or host-reset validation. These new commits have not been pushed as
part of this checkpoint; the helper branch was published earlier.

## 2026-09-13 Waydroid Helper keyboard mapping validated

The LoongArch64 helper fork is published on `factfinding/waydroid-helper`, branch
`loongarch64/main`, at `030d85e7d417a86818cba986d12cabd55bd83335`.
It supports the host architecture and explicit ADB targets with instance-owned
scrcpy cleanup. The device passes 110 Python tests, 11 subtests and three Meson
validation checks; the user confirms keyboard mapping works in Genshin.
The current mapper remains running. An earlier automatic host restart during
the trial has no established cause. See [installation and validation details](WAYDROID_HELPER.md).

## 2026-09-13 Genshin GPU identity profile deployed

The radeonsi drirc profile now returns ARM / Mali-G77MC9 only for the China
package `com.miHoYo.Yuanshen`. Five native Android EGL process controls verify
the package-name scope and unchanged versions, extensions and limits. The
restarted real game stores the new identity and initial instancing sizes
32/32, replacing its earlier 32/2 settings. The original strategy byte and
program-binary permission remain enabled.

Only `/vendor/etc/drirc` in the writable vendor overlay was replaced, with a
complete backup and restored read-only mount. The host and Waydroid stayed
in the same boot/session; only Genshin restarted. No cache data or JIT setting
was changed manually. The game may recompile entries automatically because
its source keys and graphics fingerprint can change. Stable gameplay now shows
visible water and reflected sky. A fresh trace and immediate inspection read
all 90 program objects identified by uniform events; water program 284 has a
32-element instance interface.
Three stable reads confirm its ten sampler locations 398–407 map to units 0–9
in both CPU uniform storage and fragment `SamplerUnits`, without manual sampler
correction. Fifth-batch JIT remains enabled. This validates the current scene;
the earlier host-reset cause remains a separate question. See
[the deployed profile and rollback](GENSHIN_GPU_PROFILE.md).

## 2026-09-13 renderer identity explains an instancing-path distinction

A native x86_64 EGL control in LDPlayer changes only its process-name
configuration and receives Adreno 750 under an ordinary name, Mali-G77MC9
under Genshin's name. The running game's capability object stores Mali and
uses initial instancing settings 32/32; la64 stores 32/2. LDPlayer water
program 1247 has a single initial key-0 owner and a reflected 32-element
instance interface. The current la64 water programs 276/278 both expose two
elements, with identical uniform interfaces. A subsequent bounded scan and
repeat reads establish their shared guest owner: key 0 maps to 276, selected
key 2 to 278, and key 32 to 277. Its vertex template is byte-identical to
the LDPlayer owner's template.

Original ARM64 reflection code computes that extent from parsed uniform-name
indices. The instancing metadata constructor clears its dynamic flag unless
the extent is exactly two, alongside other layout conditions. This identifies
a concrete route by which the graphics-identity difference avoids the faulty
reuse path. The current failure involves a same-size key-2 variant; expansion
is unnecessary. Original ARM64 fragments pass 10,384 independent Unicorn
checks. The owner snapshot does not trace historical calls or validate all
Berberis execution. No persistent fix is deployed;
the earlier temporary sampler correction and fifth-batch JIT remain in place.
See [the instancing-path audit](GENSHIN_INSTANCING_PATH.md).

## 2026-09-13 LDPlayer game control captures separate sampler locations and units

The same ARM64 Genshin version renders visible water through Houdini in
LDPlayer. Its live game capability snapshot has version enum 4 and strategy
byte 1, matching la64. Native GLES tracing captures 68 sampler assignments
across six water-interface programs: all use consecutive units, with zero
location-as-value assignments. Paired system/vendor arguments and query
returns agree; the startup trace reports no dropped events.

This establishes an actual initialization difference beyond independent shader
probes. It does not yet identify the guest branch or explain why corresponding
variants follow different initialization paths. Shader interfaces and graphics
settings also differ, so this is not a matched-variant control. See
[the emulator comparison](GENSHIN_EMULATOR_COMPARISON.md) for measured values,
probe validation, the isolated Houdini startup crash and remaining limits.

## 2026-09-13 water restored in a reversible sampler-binding control

In the running Genshin swimming scene, water program 278 assigned its ten
samplers to empty units 128–137. Reference program 276 has the same 99-uniform
interface and uses units 0–9, where the textures are actually bound. Correcting
only those sampler values through Mesa restored the water; rolling back made
it disappear; reapplying restored it again. CPU uniform storage and fragment
`SamplerUnits` agree in each state. The game is left with the corrected mapping.

This is a temporary change to the current program, not a persistent deployed
fix. Fifth-batch JIT remains enabled with the same library hash. The host and
game remained in the same boot/process through the final 13:06 check; debugger
and probes are gone. This establishes the current water symptom's dependence
on sampler bindings, without determining the earlier host-reset cause. See
[the controlled repair](GENSHIN_WATER_SAMPLER_REPAIR.md) for exact mapping,
reversal evidence, coverage limits and remaining work.

## 2026-09-13 12:29 gameplay reached after data clearing; water still missing

The user confirms successful entry into gameplay after clearing Genshin data,
with the water surface still missing. A read-only screenshot confirms gameplay;
host boot ID and game PID remain the same as the 09:28 check, about three hours
earlier. The game still maps fifth-batch Berberis and reports mode 1, 347,752 JIT
successes and 118,222 gear-ups. No device setting or game state was changed by
the agent during this check.

This advances the previous download-only observation. Data clearing has not
fixed the water symptom, while the host has remained in the same boot through
the download-to-gameplay interval. It does not prove permanent reset resolution
or independent root causes. Continue tracking the symptoms separately; the
previous water sampler-binding evidence remains a candidate requiring a fresh
program/sampler mapping and a controlled visual correction in this process.
Evidence: outer-workspace `logs/genshin-cleared-data-20260913/`,
`runtime-in-world.json` and `observation-in-world.json`.

## 2026-09-13 09:28 user cleared Genshin data; no reset reported so far

After JIT restoration, the user reports clearing Genshin's application data and
no further host reset so far. Read-only checks find the same host boot as the
restoration and Genshin host PID 15306 / Android PID 5072 using fifth-batch
Berberis, mode 1, 130,945 JIT successes and 43,395 gear-ups. The screenshot shows
a full resource download at 342.45 / 48,552.73 MB (0.71%). This differs from the
earlier 174.51 MB update download and resource-verification failure paths.

The observation prioritizes application data/cache and the execution paths they
select, but does not isolate a shader cache, prove data corruption, or identify
the mechanism of a whole-host reset. At that check, download completion,
in-world stability and water rendering were unverified. The agent performed only read-only
checks; the user's exact clearing operation/time was not captured. Evidence:
`logs/genshin-cleared-data-20260913/` in the outer workspace.

## 2026-09-13 09:15 Berberis JIT restored on user request

The interpreter control has ended. Only `berberis.mode` was restored to
`lite-translate-or-interpret` in the three Waydroid configuration/property files;
ART retains `dalvik.vm.usejit=true`. The fifth-batch library remains
`c2183d42f05ed207619f9b5e8291ab75b9f58df7ccc0e5897021147cd70f16c4`.
The preceding configuration is backed up at
`/var/lib/waydroid/deploy-backups/20260913-091517-restore-berberis-jit/`.

Waydroid and the noctis graphical session were restarted, and Android reached
`sys.boot_completed=1`. A normal WaterProbe launch (automatic matrix disabled)
verified mode 1, 34,616 JIT successes and 15,656 gear-ups in host PID 13050 /
Android PID 2949. The verifier checks both the installed and mapped library
content before reading known-build offsets. No Genshin launch or host-reset
reproduction was performed during restoration. This is configuration validation,
not a fix for the rendering or whole-host reset problems. Evidence is in
`logs/genshin-restore-jit-20260913/` in the outer workspace.

## 2026-09-13 earlier Berberis JIT-disabled host-reset control

At the user's request, the September 12 23:55 configuration change sets
`berberis.mode=interpret-only`; native ART remains enabled for this control.
The fifth-batch library hash is unchanged. Android booted and Genshin launched
once as host PID 6867 / Android PID 3804 in boot `ebd8ae9f…`. Direct process
checks through 00:12:52 verify mode 0, zero JIT successes and zero gear-ups.
The host has not rebooted during approximately 15 minutes of this run, but the
app remains on a white startup surface with repeated `NullReferenceException`
in `GameManager.Update` and `LateUpdate`. It has not reached the earlier
resource-download failure stage, so this does not establish whether JIT caused
the host reset. The configuration remains in place. See
[the interpreter control](GENSHIN_NO_JIT_RESET_CONTROL.md)
for configuration backups, live evidence and observation status.

## 2026-09-12 Genshin-associated host resets under investigation

Seven unexpected whole-host resets are confirmed by boot/journal boundaries.
The fifth was covered by an external reconnecting collector: Genshin's last
identifiable stage was resource verification of 1,684 files, about 94 seconds
after its main process started. The final sensor sample shows CPU 44°C,
GPU 54°C and 7.237 GiB available RAM. Neither direct dmesg nor the saved journal
contains a panic, GPU timeout or OOM identifying the cause. These observations
do not establish a hardware fault, JIT regression or connection to missing water.

Following that reset, `kernel.panic` was temporarily changed from 30 to 0 in
boot `1415cf78cb35488080c7d5f8143d341f` so a possible panic can remain onscreen;
the existing `drm.panic_screen=kmsg` setting was unchanged. This is diagnostic
preparation, not a fix, and may require manual restart after a panic. No
persistent configuration, product library or optimization setting was changed.
The next boot restores the configured timeout; immediate rollback is
`ssh la64-root 'sysctl -w kernel.panic=30'`.
See [the host reset investigation](GENSHIN_HOST_RESETS.md) for coverage gaps,
clock offsets, exact evidence and remaining uncertainty.

## 2026-09-12 full optimization restoration rechecked

The user requested restoration of optimizations disabled during the Genshin
investigation. Read-only device checks confirmed that the September 11
restoration remains active: both the overlay and mounted Berberis library have
the complete fifth-batch SHA-256
`c2183d42f05ed207619f9b5e8291ab75b9f58df7ccc0e5897021147cd70f16c4`.
Live properties and all three persistent Waydroid configuration files agree on
`berberis.mode=lite-translate-or-interpret` and `dalvik.vm.usejit=true`.
No nonempty app wrapper properties or additional Berberis threshold overrides
were present. The audited host service/LXC configuration had no diagnostic
environment overrides. The requested configuration was already in effect, so
no redeployment, configuration rewrite or restart was needed.

Android boot completion and core processes were checked. Genshin started during
verification (host PID 6739 / Android PID 4087). Its mapped library hash/inode
matched the fifth batch; a bounded read-only runtime check found translation
mode 1, 15,200 JIT successes and 3,679 gear-ups. No `BERBERIS_MODE` environment
override was present. ART's enabling property is true; this check does not
claim new ART-generated executable code or a visual rendering fix. Evidence:
`logs/genshin-optimization-restoration-20260912/verified-state.json` and
`game-jit.json` in the outer workspace. The water sampler-binding investigation is recorded in
[the variant-binding report](GENSHIN_SHADER_VARIANT_BINDINGS.md).

## 2026-09-11 water-related GLES control

After the user identified possible missing water in OpenGL Genshin, a separate
ARM64/IL2CPP water probe tested alpha blending, sampled depth, GrabPass copy and
refraction, planar reflection with three render-target formats, and ordinary
versus instanced draws. Windows/D3D11 and la64/GLES3 completed all twelve cases;
all camera/screen captures were reviewed without reproducing missing water.
Fifteen selected GLES entry points were present. All 797 sampled GL diagnostic
events had zero GL errors and complete FBOs; the final Unity log had no errors.
Device JIT remains enabled and was verified in the probe process. These results
do not rule out game-specific shader, resource, JIT or driver defects. See the
[water test report](UNITY_WATER_PROBE.md) for artifacts and limitations.

## 2026-09-11 JIT restored; standalone Terrain probe

The interpreter-only Genshin control was too slow and reported a network failure
before a useful scene comparison. This run does **not** rule out JIT-related
rendering defects, nor establish that the network error was caused by a timeout.
The device has been restored to fifth-batch Berberis
`c2183d42f05ed207619f9b5e8291ab75b9f58df7ccc0e5897021147cd70f16c4`,
`berberis.mode=lite-translate-or-interpret`, and `dalvik.vm.usejit=true`.
Android boot completion and validated Ethernet connectivity were checked;
Genshin's process maps the restored library. In-game login success remains unverified.
Previous library/configuration backup:
`/var/lib/waydroid/deploy-backups/20260911-194856-genshin-restore-jit/`.

A standalone Unity Terrain/ordinary-Mesh matrix is under
`tests/unity-terrain/`. It avoids networking and game assets, records CPU data
checks and fixed-view screenshots, and supports separate GLES3/Vulkan ARM64
IL2CPP builds. All three builds succeeded; Windows/D3D11 and la64/GLES3 each
completed ten cases with passing CPU checks and visually continuous surfaces
in all camera and screen captures. Vulkan-only initialization could not load
its driver, and the per-app interpreter wrapper failed before entering Unity;
neither is a valid rendered comparison. See the
[Terrain probe report](UNITY_TERRAIN_PROBE.md) for evidence and limitations.
The initial
2022.3.72f1 Editor recommendation was unsuitable for the available Personal
license (Extended LTS restriction); 2022.3.62f3 was installed and used successfully.
Restoration and build logs: `logs/genshin-restore-jit-20260911/`.

## 2026-09-09 Genshin interpreter-only control

At the user's request, both Berberis and ART JIT compilation were disabled at
22:16 (UTC+8): `berberis.mode=interpret-only`, `dalvik.vm.usejit=false`.
Waydroid configuration and generated property files were backed up under
`/var/lib/waydroid/deploy-backups/20260909-221655-genshin-no-jit-config/`.
These settings survive Waydroid restarts until restored. The installed library
remains `e76c0a2851c50314a7ac0779960949e43daf2173290db9f4a7784a8f2ab72c5b`.

Android booted and Genshin PID 2387 (host 9596) launched. Matching-Build-ID
symbols allow direct process verification: translation mode 0 (interpret-only),
JIT successes 0 and gear-ups 0 on two checks. ART has no executable jit-cache
mapping; its profiling-only cache/thread pool remains because profiling is
separate from compilation. AOT code, bridge stubs and GPU shader compilation
remain active. The captured crash buffer is empty; scene comparison is pending.
Evidence and detailed limitations: `logs/genshin-textures-20260909/REPORT.md`.

## 2026-09-09 Genshin terrain regression investigation

Fifth- and second-batch screenshots show extensive missing terrain with
characters/UI and some rocks/trees visible. The user also reports visual problems
on the third batch; its captured viewpoint differs. Each control's game-process
library hash/inode was verified in the scene. No known-good version is established.

At 12:45 (UTC+8), the ongoing comparison skipped the first batch and switched to
the **library preceding all five recent game-loading optimization batches**:
`e76c0a2851c50314a7ac0779960949e43daf2173290db9f4a7784a8f2ab72c5b`.
This still includes the earlier JIT and historical optimizations. Its visual
result is pending; installation alone does not establish a fix. Android boot
completed; Genshin PID 1596 (host 22951) maps the verified hash/inode. Launch
returned `Status: ok` and the captured crash buffer is empty.
Preserved libraries:

- Fifth batch: `/var/lib/waydroid/deploy-backups/20260909-122747-genshin-third-round-control/libberberis_arm64.so`.
- Third batch: `/var/lib/waydroid/deploy-backups/20260909-123702-genshin-second-round-control/libberberis_arm64.so`.
- Second batch: `/var/lib/waydroid/deploy-backups/20260909-124559-genshin-preoptimization-control/libberberis_arm64.so`.

No game data, images or graphics settings were changed. Evidence and control
scripts: `logs/genshin-textures-20260909/`.

## 2026-09-08 game-loading SIMD fallback deployment

The fifth batch adds seven observed fallback families: SHL/USHR 2S/4S,
CMTST 2S/4S, FMAX 4S, BIC 8B/16B, BSL 8B, and UMOV W from any S lane.
New vector writes normalize inactive lanes before updating ThreadState and
register caches. Unity/IL2CPP opcode evidence is recorded separately from
AkSoundEngine audio-thread evidence; no exact main-thread speedup is inferred
from shared opcode-bucket counts. See [scope and validation](BERBERIS_SIMD_FALLBACKS.md).

- Deployed on user request at 21:57 (UTC+8); Android reached `sys.boot_completed=1`.
- Device correctness: 189/189; host assembler tests: 20/20.
- Final translator module build: 01:25; system/vendor image build: 01:33.
  The subsequent benchmark CLI correction's module/image targets passed in 01:20.
- Fourteen original JIT scenarios pass the unchanged 3% latency/size gate in
  five A/B pairs, with unchanged generated sizes and matching checksums.
- Seven new scenarios pass five paired JIT/interpreter comparisons with matching
  checksums. These repeated-instruction gains are not game-loading speedups.
- Candidate SHA-256: `c2183d42f05ed207619f9b5e8291ab75b9f58df7ccc0e5897021147cd70f16c4`.
- Pre-deployment benchmark affinities were restored and verified. Deployment restarted Waydroid.
- Previous-library backup: `/var/lib/waydroid/deploy-backups/20260908-215745-simd-fallback/libberberis_arm64.so`.
- Game PID 1831 (host 33580) maps the hash/inode-verified new library and Unity;
  the captured crash buffer is empty. IL2CPP was not yet mapped at the last check,
  so full engine initialization and match loading remain unvalidated. Sampling has not started.

## 2026-09-08 cache initialization and width deployment

The fourth optimization batch adds single-instruction TBI/32-bit normalization, direct cached
sources for zero-shift non-flag-setting W arithmetic/logic, and control-flow-aware
GPR initialization. Write-first loads are omitted, later-block loads are delayed,
and loop-crossed loads are hoisted before backedge targets. ThreadState writes
remain immediate. Regions with active SIMD caching retain eager GPR initialization
after broader variants caused a repeatable mixed-SIMD regression.
See [validation and scope details](BERBERIS_DEMAND_WIDTH.md).

- Deployed on user request at 20:47 (UTC+8); Android boot completed and the
  noctis graphical session and LXC container are running.
- Device suite: 181/181, including a real memory-fault recovery test, pending signals,
  nested backedges, and W aliases; host assembler suite: 19/19.
- Final system/vendor image build passed in 01:30.
- Five A/B pairs for each of fourteen microbenchmarks pass the 3% latency/size gate.
  W arithmetic/logic latency -58.71%; memory scenarios -7.16% to -8.56%; mixed SIMD
  -0.17%. Cache-initialization cases change by less than 1%, not a clear speedup.
- Deployed SHA-256: `5f540b72a5571dada88b6caff75f275a2ee9ca1f2f1a249d43d05e37c5b0dc95`.
- Previous-library backup: `/var/lib/waydroid/deploy-backups/20260908-204709-demand-width/libberberis_arm64.so`.
- Game PID 1957 (host 16888) maps the verified new library, Unity and IL2CPP;
  the captured post-launch crash buffer is empty.
- Game affinities restored. First full loading capture: 228.10 s versus the prior
  235.83 s (3.28% shorter), main CPU 192.37 versus 199.21 s. Reads decreased from
  378.88 to 129.21 MiB, so this is not a controlled code speedup.
- GPR cache-initialization sampled share 20.54% → 17.16%; SLLI/SRLI share
  7.28% → 2.18%. ThreadState total remains 35.45%; interpreter hotspots persist.
  44,230 samples, lost=0, matching library hash and empty captured crash buffer.

## 2026-09-08 SP caching and logical-source deployment

A new candidate caches hot SP values in the existing seven GPR slots, keeps all
SP writes immediately visible in ThreadState, combines cached memory bases with
address offsets, and directly consumes cached sources for zero-shift 64-bit
AND/ORR/EOR. It was deployed on user request at 12:41 (UTC+8). Android boot
and a game-launch smoke check passed. See [SP/logical validation and
rollback](BERBERIS_SP_LOGICAL.md).

- Device tests: 175/175; system/vendor build passed in 01:32.
- Eleven microbenchmark scenarios pass the 3% latency/size gate. Three paired
  runs show stack-writeback latency -48.46%, stack reads -3.81%, and ordinary
  immediate memory -3.75%; logical code size -48.48% with unchanged latency.
- An initial +3.30% condition-select control result prompted ten fixed additional
  pairs; all thirteen pairs pooled show -0.20% median latency. No samples omitted.
- Deployed SHA-256: `e80a43d5dbc6996b3f643a806c1f0d6d5320bd52e27a3760ff37b97c81460cf8`.
- Previous-library backup: `/var/lib/waydroid/deploy-backups/20260908-124133-sp-logical/libberberis_arm64.so`.
- Android reached `sys.boot_completed=1`; game PID 1563 mapped the new library,
  Unity and IL2CPP, with an empty captured crash buffer.
- Game affinities restored and verified. These synthetic results do not quantify
  complete match-loading improvement.
- First post-deployment full loading window: 215.73 s versus 253.69 s (14.96%
  shorter), with main CPU time 185.91 s versus 216.37 s. Storage reads were
  much lower (86.31 versus 351.14 MiB), so this is not a controlled code speedup.
  See the linked report for SP/cache hotspots and attribution limits.
- Evening repeat with the same library: 235.83 s, main CPU 199.21 s, storage
  reads 378.88 MiB. This is 7.04% shorter than the second-batch window; it also
  shows why the earlier 215.73 s result should not be treated as a fixed speedup.
  SP/MOVE hotspot changes persist; GPR entry reloads now account for 20.54%.

## 2026-09-07 conditions and direct-source deployment

This earlier development-device library adds selective NZCV condition evaluation,
zero-shift removal, and direct cached sources for a narrow 64-bit ADD/SUB path.
It also fixes a shifted 32-bit SUBS carry boundary exposed by expanded tests.
ThreadState write-through and cache-register allocation rules are preserved.
See [validation and rollback details](BERBERIS_CONDITIONS.md).

- Device suite: 171/171; host assembler suite: 18/18.
- Final system/vendor image build passed in 01:28; deployment replaced only the library.
- All eight microbenchmarks passed the 3% regression gate with the game separated
  from the benchmark's physical core; original game affinities were restored.
- Deployed SHA-256: `723ad863b1d25ac5fc84a4d07e2dcf6b7e3e5ec493ee23c6419aa81a7e11afa9`.
- Previous-library backup: `/var/lib/waydroid/deploy-backups/20260907-230437-conditions/libberberis_arm64.so`.
- Android reached `sys.boot_completed=1`; 金铲铲之战 loaded the new library, Unity,
  and IL2CPP with an empty crash buffer in the post-launch smoke check.
- First user-controlled complete loading capture on 2026-09-08: 253.69 s versus
  the previous complete 273.38 s; main-thread CPU time 216.37 s versus 235.63 s.
  The 7.20% shorter window is a single cross-day observation, not a controlled
  optimization speedup. See the linked report for remaining hotspots and limitations.

## 2026-09-07 immediate-lowering deployment

This earlier deployment used the shorter-constant and immediate-address
Lite JIT candidate described in
[the immediate-lowering validation report](BERBERIS_SMALL_IMMEDIATES.md).
Device correctness passed 167/167 and host assembler tests passed 17/17.
After library-only deployment, Android reached `sys.boot_completed=1` and
金铲铲之战 loaded the new library, Unity, and IL2CPP with an empty crash buffer.
The user clarified that the baseline loading sample was incomplete and the
post-deployment sample complete; their window durations are not comparable.
The user reports somewhat faster loading, without a quantified speedup.
Main-thread constant-building instruction locations fell from 13.06% to
6.44%; see the linked report for workload and profiling limitations. The small-immediates system/vendor image build subsequently passed (34:16).

- Deployed SHA-256: `e222f893c44173802b100c3f56835e1fa120e279cb28dae2bb0328cc0b489807`.
- Previous-library backup: `/var/lib/waydroid/deploy-backups/20260907-221330-small-immediates/libberberis_arm64.so`.
- ThreadState write-through and register allocation rules remain unchanged.

## Validated platform

- LineageOS 23.2 / Android 16 runs under Waydroid on an AOSC OS LoongArch64 host.
- The container reaches `sys.boot_completed=1` with LXC 7.0.0 and seccomp enabled.
- Native LoongArch64 ART, bionic, system services, Chromium WebView, audio, networking, and Mesa GPU acceleration have runtime validation.
- The ABI list prefers `arm64-v8a` for Native Bridge applications while retaining native `loongarch64` and `lp64d` support.
- ARM64 application libraries are loaded through `libberberis_arm64.so`.
- Legacy RenderScript calls made by ARM64 applications use the ARM64
  `librs_jni.so`, `libRSDriver.so`, and `libRSCpuRef.so` stack through
  Berberis. Native LoongArch64 RenderScript remains disabled because libbcc
  has no LoongArch64 backend.

## ARM64 translation pipeline

The LoongArch64 Berberis port is no longer interpreter-only. The current development pipeline is:

```text
ARM64 region
  -> LoongArch64 Lite Translator
  -> generated LoongArch64 machine code
  -> interpreter fallback for unsupported instructions or regions
```

The Lite JIT covers a growing set of integer, branch, memory, atomic, floating-point, and NEON operations. Unsupported paths still enter `InterpretBatch()`, so translation coverage and generated-code quality remain the main CPU-performance limits.

## Write-through GPR cache

The validated development build enables region-local guest GPR mapping:

- Up to seven repeatedly read ARM64 GPRs are cached in LoongArch64 `$s0`-`$s6`.
- Commit `5f0c728d` obtains exact reads and writes through the real translator
  decoder, excluding destination-only registers and ranking write-heavy values
  below source-heavy values.
- Reads use the cached host register.
- Every guest-register write is immediately stored to `ThreadState` and then reflected in the cache.
- `$s8`/`r31` remains the `ThreadState` base. `r21` and `$tp` remain non-allocatable.

Immediate write-through is a correctness requirement, not merely a conservative setting. Generated code may be left through signal delivery, memory-fault recovery, helper calls, or other exceptional exits that bypass a normal region-end flush. A previous deferred-writeback design correlated with application crashes; the isolated write-through implementation has not reproduced them.

## Write-through SIMD cache

Commit `4f457388` added a conservative region-local cache for repeatedly read ARM64 SIMD registers. Commit `3bce713e` extends it to a narrow audited class of full-width floating-point destinations:

- Up to five repeatedly read guest vector registers are cached in LoongArch LSX `$vr4`-`$vr8`.
- Full-width `FMUL`, `FDIV`, `FADD`, `FSUB`, `FMLA`, and `FMLS` destinations may be cached because their audited `StoreV()` lowering writes through before updating the LSX copy.
- Partial writes, lane writes, structure-load destinations, and unaudited writers remain excluded.
- Guest vector writes remain immediately visible in `ThreadState`; there is no deferred SIMD writeback.
- Each directly dispatched target region reloads its own selected vector cache at entry.

In the device regression sequence, five repeated `FMUL V.4S` instructions reduced source-vector loads from ten to two while preserving the same result. This initial implementation deliberately favors correctness over aggressive cache coverage.

## CFI-safe native callback closures

ARM64 applications can pass guest callbacks to native host libraries. Berberis uses libffi closures to adapt these callbacks to the LoongArch64 host ABI. The earlier anonymous executable closure mapping could randomly occupy a 256 KiB CFI shadow slot owned by an unrelated CFI-enabled DSO. A host indirect call would then ask that unrelated DSO to validate the closure and could terminate with `SIGILL`.

Commit `e401483b` replaces anonymous executable closure mappings with a 256 KiB static trampoline table inside `libberberis_arm64.so`:

- 16,384 fixed 16-byte LoongArch64 trampoline entries are part of the library's registered executable segment.
- A dispatcher maps each entry to a process-lifetime `ffi_closure` without clobbering callback argument registers.
- Slot allocation and publication are atomic; concurrent wrapper construction is covered by tests.
- Pool exhaustion is fatal and explicit. There is no fallback to an unsafe anonymous executable mapping.

AAudio's `AAUDIO_ERROR_ILLEGAL_ARGUMENT` (`-898`) observed during rapid uninstall/reinstall stress was diagnosed separately. Audioserver reported that the newly assigned application UID had not yet reached `NativePermissionController`; those attempts never created a stream or entered a callback and are not CFI failures.

## Verification on 2026-08-16

- Built `libberberis_arm64.so` from `e401483b` on `loongarch64/lineage-23.2`; it includes the validated write-through GPR cache from `d0cfbe2` and the static closure trampoline fix.
- Passed `115/115` `LoongArch64RuntimeLibraryTest` tests on the LoongArch64 Waydroid device.
- Deployed library SHA-256: `d5c15d3d11eef579d4251b480303448d30af5563b66fd5e3b71011576d76ffa0`.
- Waydroid reached `sys.boot_completed=1`; the Android crash buffer was empty after deployment.
- Three consecutive AAudio mode-5 runs completed about 5,000 callbacks each with no CFI, `SIGILL`, or fatal signal. A concurrent stress mode containing 1,600 stream-open attempts also completed.
- A cold launch of `com.kurogame.mingchao` remained alive past 60 seconds. The LXC and `system_server` PIDs remained unchanged, and the process had no anonymous `berberis-ffi-closure` executable mapping.

## Verification on 2026-08-17

- Extended linear regions through conditional-branch fallthrough in `dbd1c9c9`; taken branches remain translation-cache side exits.
- Added the source-only SIMD cache in `4f457388` and independently verified the new LoongArch `VOR.V` encoding. Structure-load destinations, including `LD1R`, have explicit stale-cache regression coverage.
- Lowered ARM64 vector AND/OR/EOR directly to LSX in `54e4923e`, including the previously interpreted 64-bit AND/OR forms. Repeated logical sources now use the region SIMD cache instead of four scalar `ThreadState` loads per instruction.
- Passed `125/125` `LoongArch64RuntimeLibraryTest` tests on the LoongArch64 device.
- Deployed library SHA-256: `b429e9be5834bbe8dc5021cbb6593d41af2b22c839d14702bf3ba3bff59f129e`.
- Waydroid reached `sys.boot_completed=1`; Bilibili completed a cold launch, remained alive, and the Android crash buffer stayed empty.
- Deployment backup: `/var/lib/waydroid/deploy-backups/20260818-120201-lsx-logical`.

## Verification on 2026-08-18

- Commit `b9b6b447` routes `DUP V.16B`, `DUP V.2D`, zero/one `MOVI`, and
  `FABS V.4S` through LSX and the common cache-coherent vector helpers.
- `DUP V.16B` no longer uses a mask, 64-bit multiply, and two scalar stores;
  it lowers to an LSX byte broadcast plus the normal vector write-through.
- The SIMD liveness pass now recognizes `FABS V.4S` as unary instead of
  treating opcode bits as a phantom `Rm` source. Five repeated FABS operations
  therefore load their shared guest source once with register mapping enabled,
  versus five times without mapping.
- LLVM 21 independently verified the new `VREPLGR2VR.B` and
  `VREPLGR2VR.D` encodings. Host assembler tests and all `126/126`
  LoongArch64 runtime tests passed on the device.
- Deployed library SHA-256:
  `5aac25f6f7cc0ba546fe871e537f1f8b07d8856cf4cff1c8e84bcd314fa65519`.
- Waydroid reached `sys.boot_completed=1`; the graphical session and core
  Android processes remained running, and the crash buffer was empty.
- Deployment backup:
  `/var/lib/waydroid/deploy-backups/20260818-121818-lsx-broadcast-fabs`.
- Commit `fdde08fa` replaces scalar lane accesses for ARM64 `UZP1`, `UZP2`,
  `ZIP1`, `ZIP2`, and `TRN1` 4S forms with cache-aware LSX picks and
  interleaves. Source/destination alias cases match the interpreter.
- Five repeated ZIP operations reduce source-vector loads from ten to two with
  SIMD register mapping enabled. The expanded device suite passes `127/127`.
- Current deployed library SHA-256:
  `b7878c4162b72cf9b6ea13e5523e993840181ab7619c138aaeecf49e55232929`.
- Current deployment backup:
  `/var/lib/waydroid/deploy-backups/20260818-123045-lsx-permute`.
- Commit `41264228` replaces scalar chunk assembly for both ARM64 EXT forms
  with cache-aware LSX byte shifts. The 64-bit form explicitly concatenates
  only the low source lanes and clears the destination's upper half.
- All legal 64- and 128-bit offsets, destination/source aliasing, and repeated
  source caching pass differential tests. Five repeated EXT operations reduce
  source-vector loads from ten to two; the full device suite passes `128/128`.
- Current deployed library SHA-256:
  `2233be9a7dd0a9575ff2b13772c11176579271f0d3f41a83fc1faeaf25347899`.
- Current deployment backup:
  `/var/lib/waydroid/deploy-backups/20260818-125944-lsx-ext`.
- Commit `6c0eafa7` replaces scalar lane extraction for ARM64 `FADDP V.2S`
  with a cache-aware LSX interleave, split, and vector add sequence. Inactive
  lanes are zeroed before addition so they cannot raise extra FP exceptions.
- NaN, signed-zero, destination alias, and repeated-source tests match the
  interpreter. Five repeated FADDP operations reduce source-vector loads from
  ten to two; the full device suite passes `129/129`.
- Current deployed library SHA-256:
  `c77248a50a5ff5f25275ed4148243b000dec750aaf8a0041eb0ad7cbdd3b5240`.
- Current deployment backup:
  `/var/lib/waydroid/deploy-backups/20260818-131325-lsx-faddp`.

## Verification on 2026-08-21

- Commit `c83b7649` adds repeatable LoongArch64 JIT microbenchmarks for GPR
  caching, SIMD caching, conditional fallthrough, and mixed arithmetic.
- The integration runner executes the full correctness suite, emits JSONL
  latency/code-size data, collects hardware counters with `perf stat`, and can
  fail an A/B run automatically when latency or code size regresses by 3%.
- Commit `5f0c728d` replaces raw ARM64 instruction-field counting with exact
  GPR read/write collection through the existing translator decoder. Guest
  writes remain immediately visible in `ThreadState`.
- Against the `c83b7649` baseline, GPR latency fell 17.08% and generated size
  fell 16.41%; conditional-fallthrough latency fell 12.54% and size fell
  12.81%. The other two scenarios also remained within the regression gate.
- All `145/145` device runtime tests passed. Deployed library SHA-256:
  `be8140d98ce65302d5aef7712349daea699762555e49dbeb255c95b26f23cc94`.
- Waydroid reached `sys.boot_completed=1`; `zygote64`, `surfaceflinger`, and
  `system_server` are running and the Android crash buffer is empty.
- Deployment backup:
  `/var/lib/waydroid/deploy-backups/20260821-222249-berberis-source-aware-gpr`.

## Verification on 2026-08-23

- Commit `3bce713e` moves all guest-memory fault recovery exits after the normal
  region body and removes redundant hot-path branches from structure memory
  operations. Nearby exits update the guest PC relative to `$s7` with one
  `ADDI.D` instead of materializing a full address.
- Added immediate and register post-index lowering for 32-bit `LD1/ST1` lane
  forms, including the hot Unity `ST1 {Vt.S}[lane], [Xn], #4` pattern.
- Audited full-width floating-point accumulators can now remain in the
  write-through SIMD cache. A repeated-FMLA regression reduces vector loads
  from 15 to three and verifies the final `ThreadState` value.
- The gear-up threshold is runtime-selectable through
  `berberis.gear_switch_threshold`; the compiled default remains 1000.
- All `149/149` device runtime tests pass. The four automated microbenchmarks
  pass the 3% regression gate; generated size fell by 0.78% to 2.44% against
  the previous two-tier baseline.
- A controlled 40-second `com.tencent.jkchess` cold-launch comparison read the
  requested threshold in each new process. Threshold 1000 reported a 7.237 s
  activity start, while threshold 128 reported 3.463 s and geared substantially
  more regions. This is promising but order/cache effects mean it is not yet a
  definitive gameplay result.
- Deployed library SHA-256:
  `e019663468123fc740ed399fbf3a1bdccf51361ee9d0b9eb7318cfa01e93035a`.
- Deployment backup:
  `/var/lib/waydroid/deploy-backups/20260823-160628-five-items`.

## Verification on 2026-08-30

- Added an ARM64 Native Bridge variant of `librs_jni.so`. Public NDK bitmap
  and native-window APIs replace dependencies on host-private framework C++
  objects at the guest boundary.
- The framework keeps `config.disable_renderscript=1` for native LoongArch64
  processes, but lazily loads the guest JNI library when an `arm64-v8a`
  application runs with `ro.dalvik.vm.native.bridge=libberberis_arm64.so`.
- Berberis exposes only `librs_jni.so` through the ARM64 guest namespace link;
  the LoongArch64 host library is not made public to applications.
- A minimal ARM64 APK completed `RenderScript.create()` and displayed PASS
  after a container restart with no temporary property override. Its process
  mapped the guest JNI, driver, and CPU reference libraries.
- YouTube `21.34.243` loaded the guest RenderScript stack, fully drew its main
  activity, remained alive for the 90-second observation window, and left the
  Android crash buffer empty.
- All `163/163` LoongArch64 Berberis runtime tests passed on the device.
- Effective overlay SHA-256 values are
  `4a6973704d95a57bbd323bb06bde77e8b08381e6d4ad656eff962d54b66477ef`
  for `framework.jar`,
  `a448293d3148b56c6923b8090717d6b4f537d76ad75b756f739c807a8ab2b218`
  for the guest `librs_jni.so`, and
  `e76c0a2851c50314a7ac0779960949e43daf2173290db9f4a7784a8f2ab72c5b`
  for `libberberis_arm64.so`.
- Final source-matched deployment backup:
  `/var/lib/waydroid/deploy-backups/20260830-185315-arm64-renderscript-source-match`.
- Legacy RenderScript graphics surfaces, FileA3D assets, and font-asset APIs
  are deliberately unsupported across the Native Bridge boundary. The
  validated target is the compute/bitmap path used by current applications.

## Remaining work

- Increase Lite JIT instruction and region coverage to reduce interpreter re-entry.
- Profile region formation, dispatch, helper calls, memory access, and JNI transitions on real applications.
- Expand syscall, signal, JNI, and Native Bridge correctness coverage.
- Keep application protection or emulator-detection failures separate from translation correctness bugs.
- Include the validated development commits in a coordinated tagged release before treating the cache as released functionality.
