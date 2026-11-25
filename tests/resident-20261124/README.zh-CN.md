# 常驻客户机寄存器第 1 阶段：实现与测量（2026-11-24/25）

设计：`docs/BERBERIS_RESIDENT_REGISTERS_20261124.zh-CN.md`。结论：**两组常驻寄存器都没有让调用变快，还让寄存器紧张的负载变慢，开关不提交，代码只存档。**

## 实现（未提交，补丁存档）

开关 `berberis.resident_registers`（codegen 字 2）。

- 统一后端：常驻槽位的 home 是宿主寄存器，`LoadHome`/`StoreHome` 变成寄存器移动；可分配集合去掉常驻寄存器；运行库操作的参数改用 t6/t7。
- 跳板：全局字节 `berberis_resident_registers`。进入生成代码时读入，离开时写回；往返入口在调用 C++ 前写回、回来后读入。
- 一档 Lite：入口写回，每个出口离开前读入。
- 恢复表：常驻槽位从 `sc_regs` 读，恢复后写回 `sc_regs`。
- 测试约定：
  - 监听器把标志钉为 0；
  - `Compile()` 和 AOT 测试的参数按 `BERBERIS_TEST_RESIDENT_REGISTERS` 设置，并同步标志；
  - `ExecuteGuest` 把标志设回配置值；
  - 混用两种参数的测试改读同一个变量。
- 新测试 `UnifiedNativeTest.ResidentRegistersPassBetweenLiteAndUnifiedRegions`。

补丁：

- `resident-set1.diff`：x0–x7→a0–a7、x30→fp、SP→s5。
- `resident-set2.diff`：x19–x24→a0–a5、x29→a6、x30→fp、SP→s5。

两组都在设备上通过完整测试（默认、生产开关、生产开关加常驻，各 4476 个，`suite-set1.out`）。

## 测量（向量构建，3 轮，生产开关，候选库各自编译，基线为 JIT 热区域）

| 用例 | 第 1 组 JIT / AOT | 第 2 组 JIT / AOT | 关闭时 AOT |
|---|---|---|---|
| call | 1.007 / 0.882 | 1.058 / 0.882 | 0.884 |
| call_recursive | 1.016 / 0.944 | 1.018 / 0.893 | 0.924–0.928 |
| call_indirect | 1.027 / 0.931 | 1.040 / 1.001 | 0.955–0.963 |
| sparse | 1.156 / 1.121 | 1.142 / 1.098 | 1.068–1.071 |
| lzma | 1.033 / 1.201 | 1.008 / 1.144 | 0.996–1.007 |
| atomic | 1.076 / 1.079 | 1.218 / 1.209 | 0.996 |
| 几何平均 | 1.010 / 1.002 | 1.018 / 1.005 | 0.992–0.993 |

（`phase1-args-vector-summary.txt`、`phase1-callee-vector-summary.txt`。）

- 热代码（`hot-call-res/`，第 1 组）显示常驻确实生效：被调函数不再读写 x0、x1、x30。第 1 组没有收益的原因看起来是循环状态在 x19/x20 里，于是换了第 2 组。第 2 组同样没有收益。
- 所以调用的瓶颈既不是信号检查（`forward_exit_no_poll`），也不是寄存器经过内存的往返。下一步先用性能计数器直接测前端和后端的停顿，再决定方向。
- 回退来自可分配寄存器从 21 个降到 12–13 个：sparse、lzma 溢出变多；原子操作的窄位宽序列要临时占用 t2–t8，保存的值变多（指令 ×1.35）。
