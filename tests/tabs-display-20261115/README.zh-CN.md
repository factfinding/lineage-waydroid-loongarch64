# 页签模式在 AMD 主机上没有画面：排查记录（2026-11-15）

**现象**：waydroid-desktop 的页签模式在 AOSC 设备上看不到 Android 画面（AMD Polaris 显卡，amdgpu 驱动，宿主桌面是 KDE/KWin，Android 的 gralloc 为 `minigbm_gbm_mesa`）。

**排查结论**：

1. **Sway 和 wayvnc 本身正常**（实验 1）：不接 Android 时，wayvnc 能正常取到 1280×800 的帧。
2. **Android 的显示连接被反复断开**（实验 2，Sway 端开启 `WAYLAND_DEBUG=server`）：
   - hwcomposer 先用 `[BBQ] BootAnimation` 这个 dma-buf 创建 wl_buffer，attach 并 commit，不到 1 ms 就把它销毁，又提交第二个缓冲（1600×900、XRGB8888、隐式修饰符、stride 7168）。
   - 第二个缓冲在 wlroots 用 `drmPrimeFDToHandle` 检查时返回 EINVAL，Sway 随即发出致命错误 `importing the supplied dmabufs failed`，断开客户端。
   - composer 服务（`android.hardware.graphics.composer@2.1-service`）因此退出重启，大约每 5 秒循环一次，页签里一直没有画面。
3. **第二个"缓冲"其实是同步栅栏**（实验 3b，`strace -yy` 跟踪 Sway 的 recvmsg）：每一轮 Sway 收到三个 fd：
   - `memfd:buffer`：1×1 的 shm 底色缓冲；
   - `dmabuf:[BBQ] BootAnimation…`：导入成功；
   - `anon_inode:sync_file`：被当作第二个 dma-buf 提交，导致 EINVAL。
4. **原因**：`hardware/waydroid/hwcomposer` 的 `get_wl_buffer()` 按 `buffer_handle_t` 指针缓存缓冲（源码里已有 FIXME，承认句柄可能被复用），并直接把 `cros_handle->fds[0]` 交给 `zwp_linux_buffer_params_v1_add`。这次传进去的句柄已经失效，`fds[0]` 的编号被同步栅栏复用了。
5. **为什么 KWin 下正常**：KWin 不在创建缓冲时校验导入结果，也不会因此断开连接，所以问题被掩盖了。wlroots 系的合成器（Sway、labwc 等）会直接断开。

**修复方向**（需要重建并部署 vendor 里的 hwcomposer）：

- 提交前先确认 fd 确实是 dma-buf（`/proc/self/fd` 的链接或 `fstat` 的结果），不是的话就跳过这一帧，不要提交。
- 查清失效句柄是从哪条路径来的。可疑的是客户端合成目标（FRAMEBUFFER_TARGET）的句柄，以及 HIDL 侧句柄的生命周期。
- 缓存不能只按指针作为键，还要比对 fd 对应的 inode。

原始数据：`tabs-exp2-sway.log.gz`、`tabs-exp3-strace.txt`；实验脚本：`tabs-exp*.sh`、`rfb-frames.py`。
