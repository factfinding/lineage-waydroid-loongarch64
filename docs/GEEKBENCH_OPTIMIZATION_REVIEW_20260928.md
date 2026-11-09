# Geekbench 新成绩与剩余优化空间（2026-09-28）

最新有效完整成绩为 **单核66、多核284**；相对9月27日52/213，分别增加26.92%和33.33%。
整轮内部耗时由7,326.64秒降至4,976.58秒（122.11→82.94分钟，减少32.08%）。
数据来自只读事务导出的设备 history.db 第3条记录；开始 2026-09-28T11:21:39+08:00，
历史记录完成时间 2026-09-28T12:44:40+08:00。两次均为 Geekbench 7.1.0 / build703456，
iterations=5、cpu_workers=0、workload_gap=5000，valid=1、complete_benchmark=1。
没有重跑基准、停止应用、部署或改变设置。

## 分项比较

| 类别 | 分项 | 上轮 | 本轮 | 分数变化 | 正式每轮秒数 | 本轮热身秒数 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Single-Core | File Compression | 264 | 263 | -0.38% | 10.246 → 10.308 | 10.667 |
| Single-Core | Navigation | 525 | 517 | -1.52% | 8.303 → 8.426 | 8.482 |
| Single-Core | HTML5 Browser | 68 | 68 | +0.00% | 9.384 → 9.375 | 10.308 |
| Single-Core | PDF Viewer | 179 | 178 | -0.56% | 8.985 → 9.025 | 9.553 |
| Single-Core | Photo Library | 36 | 51 | +41.67% | 97.164 → 69.292 | 69.557 |
| Single-Core | Clang | 74 | 72 | -2.70% | 19.654 → 20.018 | 27.681 |
| Single-Core | Text Processing | 66 | 65 | -1.52% | 49.157 → 49.825 | 50.510 |
| Single-Core | Asset Compression | 44 | 60 | +36.36% | 86.973 → 64.454 | 64.950 |
| Single-Core | HDR | 39 | 52 | +33.33% | 28.184 → 21.314 | 21.176 |
| Single-Core | Photo Editor | 6 | 11 | +83.33% | 85.625 → 48.531 | 48.564 |
| Single-Core | Ray Tracer | 27 | 47 | +74.07% | 108.236 → 62.687 | 86.605 |
| Single-Core | Structure from Motion | 28 | 50 | +78.57% | 160.707 → 88.177 | 88.639 |
| Single-Core | Game Physics | 25 | 43 | +72.00% | 126.077 → 72.247 | 72.322 |
| Single-Core | Video Encoder | 87 | 89 | +2.30% | 23.812 → 23.063 | 24.140 |
| Single-Core | Audio Encoder | 49 | 55 | +12.24% | 23.871 → 21.309 | 21.630 |
| Single-Core | Video Player | 13 | 20 | +53.85% | 360.505 → 225.327 | 225.769 |
| Multi-Core | File Compression | 831 | 848 | +2.05% | 3.260 → 3.195 | 3.080 |
| Multi-Core | Photo Library | 173 | 259 | +49.71% | 40.498 → 27.018 | 27.124 |
| Multi-Core | Clang | 345 | 331 | -4.06% | 16.767 → 17.460 | 18.709 |
| Multi-Core | Text Processing | 281 | 267 | -4.98% | 11.454 → 12.041 | 12.003 |
| Multi-Core | Asset Compression | 236 | 326 | +38.14% | 16.361 → 11.814 | 11.794 |
| Multi-Core | HDR | 235 | 308 | +31.06% | 4.670 → 3.571 | 3.637 |
| Multi-Core | Photo Editor | 35 | 76 | +117.14% | 15.696 → 7.138 | 7.076 |
| Multi-Core | Ray Tracer | 158 | 289 | +82.91% | 82.945 → 45.404 | 50.719 |

Photo Editor单核6→11、多核35→76；Structure from Motion28→50、Game Physics25→43、
Ray Tracer27→47、Video Player13→20。这些提升与此前浮点/LSX优化的方向一致，
但期间有多次库与配置更新，未隔离背景负载和缓存状态，不能把全部提升归给单一提交。
File Compression、Navigation、HTML5、PDF基本不变；Clang/Text Processing多核分别下降
约4.06%/4.98%，Clang本轮四轮计时跨度约均值的15.94%，需要重复对照，不能直接称为确定回归。

Photo Editor单核热身48.564秒、正式48.531秒，Video Player225.769/225.327秒，
Game Physics72.322/72.247秒。三者正式四轮跨度分别约均值0.40%/0.20%/0.91%。
持续慢项热身后没有明显下降，不能期望仅靠更大持久缓存消除其主要运行耗时。
Ray Tracer和Clang热身差距仍存在，初始化/翻译复用也值得单独区分。

## 是否达到极限

没有证据表明达到硬件或翻译执行性能极限。指令有JIT实现只说明不会因该指令缺失
退回解释器，不代表已生成序列接近原生优化编译器。当前源码还有具体的候选优化开销：

1. **浮点正常路径的保护与状态处理。** `MathFpFastVector` / `MathFpFastExtended`
   已使用LSX并共享精确慢路径，但普通路径仍产生输入分类、掩码常量、FPCR读取、宿主FCSR
   进入/恢复、边界检查和FPSR合并。重点应是减少可证明多余的重复工作，继续保留NaN、
   有符号零、舍入、异常标志及逐指令可见状态；不能通过放松语义制造分数提升。
2. **寄存器搬运与区域入口。** 当前缓存7个GPR、5个SIMD；LoadV命中时可能复制到临时，
   StoreV逐条写穿后可能再刷新缓存。已有ReadV优化覆盖部分常见浮点路径；扩展路径和其他
   lowerings仍需具体审计，不能笼统再声称“尚未实现直接读缓存”。区域入口仍会装载选中源，
   是否值得改进连接与入口加载，需用动态热点支持，不能盲目增加所有块的长度或占用保留寄存器。
3. **持久缓存写放大。** worker按小批次分片写入，Persist复制保留记录并同步替代分片；
   今天原神已观察到缓存线程较高CPU与持续写盘。此证据属于原神，不能当成本轮Geekbench
   的热点比例；其优化优先改善后台负担与加载/卡顿，未必同比改善所有热计算分数。

下一步有价值的测量是 Photo Editor / Video Player 实际执行阶段的低开销采样，区分
生成代码、FP精确慢路径、调用/分派、内存和缓存worker；再用代表性客体指令序列做独立对照。
当前没有这轮逐阶段动态样本，也没有同一算法的原生LA64执行基线，不能可靠估计最终分数
或承诺再提高某个百分比。可确认存在可研究开销，尚不能量化剩余可回收比例。

## 当前状态与证据边界

设备库SHA仍为7f81c317c9dd10b93885b3c19d69a5290889f69081be194863034210cc9e0e06，
当前属性memory=64、disk=128、ahead/cache/prewarm/IR/bundles=1、monitor=0。
宿主boot ID `4e694abe-6228-48c6-a690-9b0c80a2add3`。现存Geekbench host PID32118，
启动于2026-09-28T13:40:25.496284+08:00，**晚于成绩完成时间**；所以没有用它的计数冒充本轮完整
跑分的回退/缓存证据。回退明细监控维持关闭，当前crash buffer为空。

只读采集及比较数据位于 `logs/geekbench-review-20260928/`：history-records.json、latest.gb7、
comparison.json、runtime.json、properties.txt、library-sha.txt、processes.txt和crash.txt。
源码核对位置：lite_translate_region.cc的LoadV/ReadV/StoreV、MathFpFastVector、
MathFpFastExtended、区域入口；persistent_code_cache.cc的Run/Persist。
