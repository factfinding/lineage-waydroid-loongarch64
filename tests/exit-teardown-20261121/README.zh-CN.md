# exit() 时用到已销毁的锁：FORTIFY destroyed mutex（2026-11-21）

Berberis 提交 `93cafb5e`。已在 17:09 和 `4e366e86`、`8acb3807`、`a0bbe057` 一起部署，库是 `5d66eb0e`，部署记录见 `../deploy-20261121b/`。

## 现象

客户程序退出时打印：

```
FORTIFY: pthread_mutex_trylock called on a destroyed mutex (0x7fffaa7ade10)
```

- bionic 在 `HandleUsingDestroyedMutex` 里，对目标 SDK ≥ 28 的进程会调用 `__fortify_fatal` 直接 abort，SDK 更低的只返回 EBUSY。
- 用 `berberis_program_runner_arm64` 运行 libc_workout 300 轮时，**每次都会出现**。这时 abort 输给了主线程的 `exit_group`，所以退出码仍是 0。
- 真实 app 调用 `System.exit()` 后会走同一条路径，只是 abort 不一定输。

## 定位

| 步骤 | 脚本 | 结果 |
|---|---|---|
| 是哪个线程 | `fortify-repro.sh`、`fortify-threads.sh` | logcat 里的 tid 是 pid+2，也就是 `berberis-gearup`（后台热升级 worker）。只在短运行、快速退出时出现；20000 轮的长运行不出现 |
| 锁在哪里 | `fortify-maps.sh` | 运行时不断复制 `/proc/PID/maps`，地址落在 `libberberis_arm64.so` 的可写数据段 |
| 是哪个符号 | `evidence.txt` | 换算成虚拟地址后，符号是 `berberis::(anonymous namespace)::g_aot_mutex`（`aot/runtime.cc`） |
| 退出顺序 | `strace` | 主线程 `exit_group(0)` 的同时，worker 收到了 SIGABRT |

静态锁只会被 `exit()` 的静态析构销毁。也就是说，退出时 `exit()` 已经运行了静态析构，而其他线程还在翻译代码。这些线程包括后台热升级 worker，以及 app 在 `System.exit()` 之后仍在运行的自己的线程。

只把这一把锁改成永不析构是不够的：

- 锁旁边的 map 同样已经析构了。
- 现在锁处于"已销毁"状态时，trylock 返回 EBUSY，反倒挡住了后面对 map 的访问。只修锁，就会变成真正的释放后使用。

## 修法

翻译和执行路径上的全局状态，以及函数内的静态对象，统一改用 `NewForever` 分配，永不析构。`TranslationCache` 和 `GuestMapShadow` 原本就是这么做的。改动范围：

- **AOT 查找**：锁、modules、source ranges、segments、profile batches；
- **FileKey 缓存**；
- **映射源缓存**；
- **两把锁**：fallback monitor 和缓存 I/O；
- **宿主调用表**；
- **JNI 和 ART 钩子表**。

变量名和所有使用处都没有改。

## 测试

**新测试** `ExitTeardownTest.TranslationStateOutlivesStaticDestructors`：fork 出子进程，子进程里一个线程循环调用映射源查询、FileKey 和 AOT 查找，主线程调用 `exit()`。

- 修复前 8 次全部打印 `pthread_mutex_lock called on a destroyed mutex`；
- 修复后连跑 3 轮都通过。

**libc_workout 300 轮**（`evidence.txt`）：

| 库 | 出现这条消息的次数 |
|---|---|
| 部署中的 `dadb8988` | 10 次里 10 次 |
| `5d66eb0e` | 10 次里 0 次 |

**全量设备测试**：4455 个通过，24 个跳过，都是基准测试和需要手动开启的用例。

**还没查清**：程序运行器的客户代码最后走的是 `exit_group`，但静态析构确实运行了，说明退出路径上有地方调用了宿主的 `exit()`，具体是哪里还没找到。这次修复不依赖这一点：不管从哪条路径进入静态析构，相关状态都已经不会被销毁。
