# Clash Royale: BRK signal metadata at the ptrace boundary

Date: 2026-09-19. Package `com.supercell.clashroyale`, version `160402012`,
ARM64. Host kernel `7.1.13-aosc-main-4k`, 4096-byte pages. The initial diagnosis
below records the pre-fix state; repair validation follows at the end.

## Confirmed failure chain

The application's startup library executes `BRK #1` at library-relative
address `0x669464`. The live instruction is `0xd4200020`; its next instruction
is `RET`. Runtime code was read from the process after initialization because
the corresponding bytes in the on-disk library are encoded. The interpreter
calls `berberis::BreakpointInsn` with that exact guest PC. This establishes
correct decoding of this particular instruction, not correctness of every
earlier instruction.

The application has a child process tracing its threads. Without an external
ptrace attachment, its `PTRACE_ATTACH`, `PTRACE_SETOPTIONS` and `PTRACE_CONT`
operations succeed. At the breakpoint, the monitor calls `PTRACE_GETSIGINFO`
(`0x4202`). A probe at the return path of `RunGuestSyscall` observes:

```
request=0x4202 result=0 sig=5 code=-1
```

The live monitor code at relative `0x66e010` supplies `sp+0x60` as the
siginfo buffer. At `0x66df04` it loads the 32-bit value at `sp+0x68`
(`si_code`), then compares it to 1 at `0x66df10`. Only that branch calls
the expected-breakpoint handling path at `0x6800a4`.

With the observed `-1`, the next ptrace operation is instead
`PTRACE_CONT(target, ..., SIGTRAP)`. Berberis then delivers the signal to
the guest's handler at relative `0x1c3ed4`, still with `si_code=-1` and
guest PC/address `base+0x669464`. Approximately 136 ms later another thread
writes the `!`-prefixed report to pipe FD 88. Java `Thread-2` reads this
report and dispatches its synthetic `dzmxszrox.z` exception to Android's
uncaught-exception handler.

The final captured sequence (host monotonic seconds) is:

| Time | Observation |
| --- | --- |
| 30276.291655 | `BreakpointInsn`, instruction `0xd4200020` |
| 30276.291764 | Guest GETSIGINFO returns success, signal 5, code -1 |
| 30276.291774 | Monitor requests CONT with signal 5 |
| 30276.291797 | Guest signal handler receives code -1 at the BRK PC |
| 30276.427590 | Report writer sends 402 bytes to FD 88 |

The caller chain captured at signal delivery includes relative addresses
`0x4b9b44`, `0x4b9908`, `0x1fcaf8`, and `0x5a8da4`. The caller prepares
arguments and invokes the BRK wrapper through `0x4a6df8` and `0x67d1a0`.
This supports a breakpoint-mediated interaction with the monitor; the
encoded report itself has not been decoded.

## Translator defect and repair boundary

`runtime_primitives/interpret_helpers_arm64.cc:BreakpointInsn` currently
uses `raise(SIGTRAP)` on Bionic. Bionic's `inline_raise` sends
`rt_tgsigqueueinfo` with `SI_QUEUE` (-1). The monitor expects the
breakpoint code 1. The signal number is right, but its metadata does not
represent the guest breakpoint.

The LoongArch `RunGuestSyscallImpl` switch currently forwards ptrace to the
host syscall without an architecture-specific conversion. The guest signal
queue later substitutes the guest fault address for SIGTRAP but preserves
the original code. That substitution is also **after** the other process
has already read GETSIGINFO and decided to forward the trap.

A repair therefore needs coherent guest BRK metadata at the **cross-process
ptrace boundary**, as well as in-process signal delivery. Merely changing
the Java exception, skipping BRK, or changing `si_code` only in the final
guest handler would not implement the required behavior. Guest register
access and continuation also need validation: GETREGSET/SETREGSET currently
have no ARM64-to-LoongArch conversion on this dispatch path. Their next
failure, if any, has not been observed because the current metadata failure
prevents reaching the expected breakpoint path.

Existing `BrkDeliversSigtrap` coverage checks the signal number using a host
handler. It does not validate siginfo, the external tracer's view, guest
register sets, or resumption after a tracer handles a breakpoint. Add a
standalone tracee/tracer regression for those semantics before deploying a
repair, then repeat the application startup check.

## Collection controls and retained evidence

Attaching strace directly changed the failure: the app's own PTRACE_ATTACH
returned EPERM, and its monitor killed the process. That run is explicitly
excluded as evidence of the ordinary startup cause.

Subsequent captures used an isolated tracefs instance with fork inheritance
from zygote, followed by narrowly filtered uprobes in Berberis. The
kernel-only run reproduced the same Java failure and the GETSIGINFO →
CONT(SIGTRAP) sequence. The uprobe runs added guest PCs, opcode, siginfo and
caller evidence without occupying the ptrace tracer slot. Kernel-only
buffers reported no overruns. No game code or branch was modified.

Private evidence is retained under `logs/clashroyale-20260919/`:
`kernel-trace/`, `uprobe-trace/`, `context-trace/`, `callers-trace/`,
`siginfo-trace/`, and `native-trace/`. Analysis-only ELF copies have expanded
section metadata and runtime code for disassembly; they must never be
deployed. Collectors contain offsets specific to the measured library and
container instance, and must be revalidated before reuse.

All diagnostic uprobes and their tracefs instances were removed. Existing
`bootreceiver` and `wifi` tracing instances were preserved. No properties,
application data, installed libraries, or images were changed. Android
remains booted. The deployed Berberis SHA-256 remains:

`2d47226661be907add0bedaef658909cedc47cd9af632b297c131ef7f223e50a`.

## Repair work and second failure (2026-09-19)

The first candidate replaces BRK's untyped `raise(SIGTRAP)` with a tagged,
thread-directed signal. Its stop descriptor identifies the guest CPU state.
The LoongArch guest syscall bridge converts GETSIGINFO to SIGTRAP/TRAP_BRKPT
with the ARM64 BRK address, and converts NT_PRSTATUS GETREGSET/SETREGSET to
272-byte ARM64 register sets. Register edits update the stopped guest CPU,
not the host PC/SP. PEEK/POKE retain kernel ptrace authorization. Invalid
caller buffers return EFAULT; unsupported register contexts fail rather
than expose host registers as ARM64. Ordinary untagged GETSIGINFO is unchanged.
The guest signal-delivery path also normalizes tagged BRK metadata.

The initial deployed candidate SHA-256 was
`1f8a2f92d93779489853f44577d23dc68e49ff6a3c57828364ce0df1f8686e41`.
Its pre-deployment suite passed 221/221, including five new regressions.
A subsequent source cleanup and two additional boundary tests passed 223/223.
The pre-task deployed library was backed up at
`/var/lib/waydroid/deploy-backups/20260919-185238-clashroyale-ptrace/libberberis_arm64.so`.

Application tracing confirms the initial failure is repaired:

```
GETSIGINFO request=0x4202 result=0 sig=5 code=1 addr=<guest BRK>
GETREGSET  request=0x4204 result=0 iov_len=272
SETREGSET  request=0x4205 result=0 iov_len=272
```

The next failure is a separate JNI function-table aliasing defect. The game
installs a FindClass hook at its relative address `0x68d874`. The captured
host signal has PC/fault address at that ARM64 function, while host RA is
Berberis `DoTrampoline_JNIEnv_FindClass+0x110`. Disassembly confirms the
trampoline rereads `host_env->functions->FindClass` (slot offset 48) and
calls it directly. Guest state still identifies native ART FindClass.
Thus this call is not a mistranslated BRK or a tracer writing the host PC:
the guest and host JNIEnv objects share the table, and a saved-original JNI
call redispatches the guest hook as a native function.

A second candidate isolates the application's guest JNI table while retaining
native entries in the host table. Guest table calls still enter the guest
hook; its saved original crosses the existing JNI trampoline into ART.
The package choice is retained from the first JNI entry because the game
renames its process during initialization. Xiaohongshu's separate typed
CallVoidMethodV host dispatcher remains in place.

Evidence and build/test logs are under `logs/clashroyale-fix-20260919/`.
`trace/` establishes repaired ptrace behavior; `callback-trace/` and
`initial-symbols.so` establish the subsequent native-call boundary. Test
collectors remove their own tracefs instances and uprobes, preserving
`bootreceiver` and `wifi`. No game code, app data, or complete image is modified.

The second candidate passed 225/225 tests, including guest FindClass hook →
saved original → host-table lookup, with the host table unchanged. It was
deployed as library-only SHA-256
`92e9526296e5eafa7c1abb601888566c8256b11301c3b2047e9fdf439237cad5`;
its immediate predecessor is backed up at
`/var/lib/waydroid/deploy-backups/20260919-190707-clashroyale-jni/`.
The direct native call into ARM64 no longer occurs, but the application still
emits its initialization report. This is not a successful game launch yet.

## Native linker entry-point gap

Further tracing (`jni-trace/`, `loader-trace/`) observes two successful guest
BRK register-edit cycles, followed by guest SIGILL at native linker functions.
ELF program-header mapping and symbols identify the exact native addresses as
`__loader_dlopen` (linker ELF virtual offset `0x83f20`) and `__loader_dlsym`
(`0x84140`). Captured arguments are `dlopen("libart.so", RTLD_LAZY, caller)`
and `dlsym(nullptr, "is_selinux_enabled", caller)`. These native addresses
lack translation wrappers and are being decoded as guest ARM64 instructions.

A third candidate adds typed bridges for these native loader ABIs, preserving
native handles and namespace checks, and registers the known `int(void)` ABI
for a successfully resolved `is_selinux_enabled`. It calls the real native
predicate rather than fabricating an environment/security result. Arbitrary
native symbol addresses are not automatically given guessed signatures.
The third candidate builds successfully and passes 227/227 device tests,
including real native-loader handle/symbol/error behavior and an equality check
between the wrapped and native SELinux predicate result. Deployed SHA-256:
`a480a6af1e01dd250f78aca8673ab0e5b64393c074fe54f0006401d39a21c655`.
Application validation still fails: repeated cold launches now emit
`dzmxszrox.aZ: 02` from a native worker through JNI. The earlier native-call
SIGSEGV and unwrapped-linker SIGILL are absent from these captures. Passing
227 runtime tests does not mean the game launches successfully.

## Remaining environment check: built-in Goldfish input driver

Read-only tracefs probes identify a concrete positive environment check:

```
ARM64 faccessat(AT_FDCWD, "/sys/bus/platform/drivers/goldfish_events", F_OK)
  -> 0
caller +0x269178 -> +0x18e114 -> +0x1848d0
```

The code at `+0x269154` calls access and returns true on success. At
`+0x18e114`, that result branches to `+0x18e348`, which ORs `0x200` into
the check result. The result at relative `+0x716d08` is still exactly
`0x200` when `NewStringUTF("02")` is called. Report callers include
`+0x3f4278` and `+0x3f3558`. The driver path really exists in Android and
on the host; `/proc/config.gz` confirms
`CONFIG_KEYBOARD_GOLDFISH_EVENTS=y`. The driver directory has no device
bindings and no loadable-module link. Thus this particular positive check
is explained by the host kernel, without assuming an ARM64 decode error.

This establishes one remaining trigger, not that every other environment
check passes. No kernel, sysfs visibility, security predicate, or game check
was changed to suppress it. A host kernel built without that unused driver
would be a useful next control; it is built in and cannot be removed with
`modprobe -r`. The current library repairs remain deployed, but game startup
is **not fixed**.

Evidence: `mask-trace/`, `file-check-live.txt`, and `file-check-trace/` in
`logs/clashroyale-fix-20260919/`. One preliminary file-trace collector failed
to decode non-UTF-8 argument bytes; its replacement preserves them using
replacement decoding and completed successfully. All temporary probes were
removed. The application data and complete system/vendor images are unchanged.
