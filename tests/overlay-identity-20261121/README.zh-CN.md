# overlay 上客户库的文件身份（2026-11-21）

Berberis 提交 `40fba234`，开关 `berberis.overlay_identity`：默认开，不进缓存键；设为 `0` 时恢复原来的精确设备号比较。

候选库是 `dadb8988`，**已于 2026-11-21 15:55 部署**，部署记录见 `../deploy-20261121/`。`0dca2ca0` 只更正了注释（见下表下方的说明）。

## 1. 问题

Waydroid 的 `/system` 和 `/vendor` 都是 overlay，下层是 erofs 镜像（`system.img` 以文件方式挂载）。挂载时用了 `xino=off`，见 `/var/lib/waydroid/waydroid.log`。

同一个客户库，内核对两种查询给出的设备号不一样：

| 查询方式 | 设备号 | inode |
|---|---|---|
| `/proc/PID/maps` 文本 | `00:44`（overlay 自己的设备号） | 16706816 |
| `PROCMAP_QUERY` ioctl | `00:44` | 16706816 |
| 经 overlay 路径 `fstat` | `00:4b`（overlay 给 erofs 层分配的伪设备号） | 16706816 |

**更正（部署后核实）**：最初以为 `00:44` 是 erofs 层的设备号。`/proc/self/mountinfo` 显示 erofs 是 `0:67`（0x43），overlay 是 `0:68`（0x44）。所以映射报的是 overlay 自己的设备号。
- 放在 ext4 上层的 `libberberis_arm64.so` 映射出来也是 `00:44`；`fstat` 得到的是上层的伪设备号 `0x45`。
- 结论不变：两者都是挂载时分配的，修法也不变。
- Berberis `0dca2ca0` 只更正了注释。

见 `procmap_query.py` 和 `procmap_query.txt`。另外，`../aot-profile-20261121/overlay-evidence.txt` 显示，各个 app 进程看到的也都是这样。

下面三处都要求映射的设备号和 `fstat` 的设备号相等，所以 `/system` 下的客户库全部过不了：

- `aot/runtime.cc` 的 `TryMappedAot`，AOT 查找；
- `aot/loader.cc`，AOT 单元装载；
- `persistent_code_cache.cc` 的 `FileIdentity`，JIT 持久缓存。

这几处检查从 11-09 的代码起就有，内核（7.1.13）和挂载方式这段时间都没变过。所以 overlay 上的系统库，JIT 持久缓存很可能从来就没生效过。

`identity-probe.sh` 用私有目录模式做了对照：源文件只要通过身份检查、又没有产物，consumer 就会去连目录里的 socket。结果见 `identity-probe.txt`：

| 库 | 走到产物查找的源文件 |
|---|---|
| 部署库 `ada77d75` | 只有 `/data/local/tmp/libc_workout` |
| 候选库 `dadb8988` | libc_workout、linker64、libc、libc++、libm |

**更正**：`tests/tier2-p0app-20261119` 和 `tests/aot-profile-20261121` 第 4 节里，有两处判断要更正。

- 原说法："11-19 的 AOT 命中来自系统 ARM64 库"。更正：系统 AOT 的清单里只有包文件，也就是 APK 和 `/data/app` 下的库，`/system/lib64` 下的客户库根本不在清单里。11-19 的命中应该来自原神放在 `/data/app` 下的 `libyuanshen.so`，它有一个 v1 产物，在 ext4 上，不受这个问题影响。
- 原说法："这个问题是后来才出现的"。更正：它一直都存在。

## 2. 修法

新增 `source_identity.h` / `source_identity.cc`：

- **`MappedFileMatches`**：inode 必须相同；设备号也必须相同，只有被打开的文件在 overlayfs 上时例外（用 `fstatfs` 判断）。
  - 误判需要满足的条件是：同一路径下，另一层里恰好有一个 inode 号相同的文件。
  - 就算误判，AOT 装载器和 JIT 缓存仍然会比较它们实际使用的字节。
- **`PersistentDevice`**：overlay 上的文件返回 0，其他文件返回 `st_dev`。
  - overlay 的伪设备号每次挂载都重新分配，所以 `FileKey`、`ProfileKey` 和 JIT 持久缓存的身份对 overlay 文件都不再包含设备号。
  - 其他文件的 key 不变。

**还没解决的**：系统 AOT 清单里仍然只有包文件，`/system/lib64` 下的客户库还是不会有系统 AOT 产物。现在就能受益的是三类：JIT 持久缓存、私有存储、`/system` 下内嵌未压缩原生库的 APK。

## 3. 测试

设备单元测试：

- `SourceIdentityTest.OverlayMappingMatchesItsFileOnly`：用容器里 overlay 上的 libc。映射设备号 44，fstat 设备号 4b，判定为匹配；用精确比较则不匹配；libm 不匹配 libc 的映射；`PersistentDevice` 为 0。
- `SourceIdentityTest.OtherFilesNeedTheExactDevice`：`/data` 上的文件仍然要求设备号精确相等。
- `PersistentCodeCacheTest.OverlaySourceRecordsSurviveReopen`：overlay 上 libc 里的一条 RET，存进缓存后再读回来。设置 `BERBERIS_OVERLAY_IDENTITY=0` 时，这个用例在 `stats.written` 处失败，也就是修复前的行为。
- 全量设备测试：4453 个通过，24 个跳过，跳过的都是基准和需要手动开启的用例。

端到端测试（`e2e-overlay.py`、`e2e-overlay.log`）在设备宿主上运行，不部署：

1. **AOT**：在容器里另起一个 broker，用候选库，清单里只有客户 `/system/lib64/arm64/libc.so`。broker 编译并发布了 libc 的产物。

   | 运行设置 | AOT 命中 |
   |---|---|
   | `BERBERIS_OVERLAY_IDENTITY=0` | 0 次 |
   | 默认 | 命中 libc 的单元（file_offset 0xabba0 等），输出相同 |

2. **JIT 持久缓存**：libc_workout 跑 20000 轮，让代码热到触发热升级；持久缓存只保存热升级以后的区域。每种设置用一个新的缓存目录跑两次：

   | 设置 | 第一次运行后的记录 | 第二次运行的缓存命中 |
   |---|---|---|
   | `overlay_identity=0` | 31 条，53 KB（只有程序自己的代码） | 至少 1 次 |
   | 默认 | 126 条，1.37 MB（加上了 libc/libm 的热区域） | 至少 21 次 |

   命中数来自 compile-hist，它按 2 的幂采样，所以只是下限。两种设置的运行时间差不多，约 2.3 秒：这个负载以执行为主，而且热升级本来就在后台线程。启动阶段的收益要在 app 冷启动时看。

   `jit-probe.sh` 是单独的探测脚本，输出见 `jit-probe-20000.txt`。

## 4. 另一个已有问题（未修）

用部署库运行客户程序时，退出时会打印 `FORTIFY: pthread_mutex_trylock called on a destroyed mutex`。

- **原因**：全局的 `std::mutex g_aot_mutex`（`aot/runtime.cc`）在静态析构时被销毁了，之后退出流程里还在翻译代码，又对它调用了 `TryMappedAot` 的 trylock。
- **影响**：bionic 对目标 SDK 低于 28 的进程只打印警告；对 SDK 不低于 28 的进程会直接 abort。
- **修法**：让这个锁永不析构。可以单独修。
