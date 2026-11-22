# 包清单对账被拒（2026-11-22）

## 现象

Geekbench（`com.primatelabs.parkdale`）关掉之后，翻译缓存页仍显示"等待 profile"。查的过程中在 logcat 里发现：

```
W BerberisAotManager: Package reconciliation deferred
W BerberisAotManager: java.io.IOException: Compiler service rejected package inventory
```

编译服务存的包清单 `misc/berberis-aot/packages` 停在 2026-11-19 21:39。

## 原因

`a0b36c40` 把系统 AOT 协议升到 3（`BATOSYS3`，请求带 `flags_high`，64 字节），2026-11-19 21:45 随库 `4a7506e4` 部署。包管理端 `BerberisAotManager`（`aot_manager/`，`ReconcileJob.java`）在系统镜像里，换库不会跟着更新，仍发协议 2 的 56 字节对账请求。编译服务按 64 字节收，长度不对就直接关掉连接，Java 端读不到回复，报"rejected"。

影响：11-19 以后安装或更新的应用进不了系统 AOT 清单，被替换掉的源文件的产物和 profile 也不会回收。查的时候清单里 1314 个 `/data` 路径都还在，30 个第三方应用也都在，所以还没有应用实际丢掉 AOT。

## 修复（Berberis `3159d085`，库 `b8055929`）

- `ReceiveSystemRequest`：协议 3 请求照旧；56 字节的协议 2 请求只对 `kReconcile` 放行，转成协议 3 形式交给 `Handle`，回复用协议 2 的魔数（Java 端校验它）。其他协议 2 请求仍然拒绝。
- `ReconcileJob.java` 改发协议 3（64 字节），随下次系统镜像生效；这次只编译检查，不安装。
- 测试 `AotTransportTest.ProtocolTwoReconcileRequests`。

设备测试（`reconcile-round.sh`，测试二进制 `96d172c2`）：默认开关和生产开关各 4474 个全部通过（`reconcile-round.out`）。

## Geekbench 的"等待 profile"

和对账无关，单独记一下。Geekbench 的 `libgeekbench.so` 放在 `split_config.arm64_v8a.apk` 里（`extractNativeLibs=false`），代码超过 32 MiB，系统清单里这份走 profile 选择模式。但 native bridge 对 `apk!/lib/...` 路径的 `LoadLibrary` 总是先把库解压到应用自己的 `cache/berberis_extract/` 再加载（`native_bridge.cc`，当初为 Qt 6 应用加的），JIT 起点和 profile 都落在副本上。副本归应用 UID 所有，查找走私有通道，整库编进应用私有存储（450.8 MB，18:52 编完）；系统服务不认识副本，副本的 profile 被拒，APK 那份的 profile 永远是 0，状态一直显示等待。作为依赖被 `libgeekbench.so` 加载的 `libc++_shared.so` 由链接器直接从 APK 映射，用系统产物（7.9 MB）。
