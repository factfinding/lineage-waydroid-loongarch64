# 按应用的窗口大小，去掉 desktop 页签（2026-12-01）

## 改动

- lineage-sdk `a1d6cd0c`（`window-size.diff`）：`WayDroidService` 从宿主启动应用时，读取 `persist.waydroid.window_size.<包名>` 并设置启动边界：
  - `W:H` 是比例，取屏幕八成范围内能放下的最大窗口；
  - `WxH` 是宿主逻辑像素，乘以 `waydroid.display_scale`；
  - 窗口居中；留空则交给 Android 决定。

  服务启动时设置 `waydroid.window_size_per_app=1`。用未修改的源码编出来的 jar，和设备覆盖层里原来的 `03c3e7e2` 逐字节相同。
- waydroid-desktop 0.9.0 `5366a45`：
  - 删除页签工作区（私有 Sway、WayVNC、noVNC），应用以独立窗口打开；
  - 工作台分为"启动 Android"（后台启动）和"打开 Android 桌面"两个动作；
  - 关闭本应用不再停止 Android；
  - 应用设置新增"窗口"一组：默认、16:9、16:10、4:3、3:4、20:9、9:20、9:16，或自定义宽×高。

## 部署（`deploy.sh`，`deploy.log`）

- jar `7f75c8a1` 放进系统覆盖层，备份在 `deploy-backups/20261201-221532-window-size/`；desktop 0.9.0（`02e837c6`）用 apt-get 安装。
- 启动用了 54 秒；标记属性为 1；`display.py` 已不在安装目录里；崩溃缓冲区为空。

## 窗口大小实测（计算器，1920×1080 屏幕）

| 设置 | Android 启动边界 | 约 0.3 秒后的任务边界 |
|---|---|---|
| 9:20 | (765,108) 389×864 | 381×847 |
| 1280x720 | (320,180) 1280×720 | 1254×705、1254×706、1264×711（三次） |

位置每次都准确，尺寸却总比请求的小 1–2%，而且每次不同。

日志（`configure-probe.sh`）显示，`TaskLaunchParamsModifier` 和 `DesktopModeLaunchParamsModifier` 都采用了请求的边界；约 0.28 秒后，`WaydroidHostWindow` 按宿主第一次 configure 的尺寸改了任务大小。KWin 那边窗口的边框、客户区和缓冲区一样大（`kwin-geometry.sh`）。

推测（未证实）：宿主窗口的第一帧取自 Android 打开窗口时的放大动画中途，KWin 按这一帧的尺寸发了 configure，hwcomposer 又把它当作用户在宿主上改了窗口大小，转给了 Android。这应该影响所有应用窗口，与本改动无关。要验证，需要临时把 Android 的动画时长设为 0，这属于用户设置，需要先征得同意。
