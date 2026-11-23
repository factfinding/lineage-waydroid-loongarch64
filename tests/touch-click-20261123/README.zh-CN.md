# 触屏兼容下每次点击都多一次左上角点击（2026-11-23）

## 现象

水果忍者（`com.halfbrick.fruitninjafree`，Unity）开了触屏兼容（`persist.waydroid.fake_touch.<包名>=1`）后，每次鼠标点击都同时多出一次左上角的点击。

## 排查

1. **宿主到 Android 的指针管道是干净的。** `ptr-strace.sh` 用 strace（seccomp 过滤，只跟 write）记录 hwcomposer 写进 `/dev/input/wl_pointer_events` 的原始事件，`decode_ptr.py` 解码（`ptr-events.txt`）。坐标最小 (371, 129)，每次点击都是在当前位置单独一帧 `BTN_LEFT`，没有任何事件发往左上角。
2. **Android 读鼠标也没问题。** `CursorInputMapper` 的 Waydroid 绝对坐标（`CursorPositionAccumulator`）在只有按键的那一帧沿用上一帧的位置，不会清零。系统层的入站事件日志在 `ro.debuggable=0` 的镜像上只在 system_server 启动时读一次开关，没法临时打开。
3. **应用收到的事件。** 探针应用 `org.waydroid.touchcompatprobe`（`app/`，`build-probe.sh` 用 SDK 工具构建）记录 `dispatchTouchEvent` 和 `dispatchGenericMotionEvent` 收到的每个事件。开着触屏兼容，25 秒里收到 920 条来源被改成触摸屏（`0x1002`）的 `ACTION_MOVE`，全部来自设备 6，也就是连着的 DualSense 手柄，坐标全是 (0, 0)（`probe-compat-on.txt`）。鼠标点击本身转换得正确，`DOWN`/`UP` 都在点击位置。

## 原因

`ViewRootImpl.deliverInputEvent` 里 Waydroid 原有的转换：只要动作是 `ACTION_DOWN`/`MOVE`/`UP`，就把来源改成触摸屏，不看事件来自哪个设备。手柄摇杆的抖动一直在发 `ACTION_MOVE`，摇杆轴值接近 0，被当成像素坐标后就是左上角。Unity 把它们当成一根一直按在左上角的手指。

## 修复（frameworks/base `18b11d83a`）

只转换来自鼠标（`isFromSource(SOURCE_MOUSE)`）的事件，其他来源保持原样。

- 用未改动的源码编出的 `framework.jar` 和设备上的 `39fa5c78` 逐字节相同，所以修复版 `50d08ca7` 只差这一处。注意装进系统的 jar 由 `framework-minus-apex` 生成，`m framework` 不会更新它。
- 2026-11-23 23:05 按 09-19 的方式部署进 system overlay（`deploy-framework.sh`，`deploy.log`）：开机 59 s，容器里是 `50d08ca7`，崩溃日志为空。备份记录 `deploy-backups/20261123-230555-touch-mouse-only`（部署前 overlay 里没有 `framework.jar`，回滚就是删掉它）。系统镜像里没有预编译的启动镜像，只换这一个 jar 就行。
- 验证：注入的鼠标点击仍转成触摸 `DOWN`/`UP`（`probe-after-fix.txt`）；DualSense 摇杆以 `SOURCE_JOYSTICK`（`0x1000010`）的普通运动事件到达（`probe-after-fix-manual.txt`）。
