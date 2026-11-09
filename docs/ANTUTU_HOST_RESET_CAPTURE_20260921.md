# Antutu 3D Lite host-reset capture — 2026-09-21

The user reports a reproducible whole-host reset near the end of the second
GPU scene, launched by Antutu into its 3D Lite companion. This is separate
from the fixed Antutu JNI/linker startup failure. No reset cause or offending
instruction has yet been established by this capture setup.

Verified packages are `com.antutu.ABenchMark`, `com.antutu.benchmark.full.lite`
and `com.antutu.benchmark.full`. The Lite scene also runs in a `:unity` process.

## Capture and durability

`scripts/capture-la64-host-reset.py` now supports:

- `--perf`: system-wide CPU IP and frame-pointer call-chain sampling, streamed
  over SSH as binary perf pipe data, separately for each connection. Default
  event is `cpu-clock`, at 99 Hz per CPU; both kernel and user samples are kept.
- `--sync-interval`: flush and `fdatasync` received evidence on the development
  computer, default every 250 ms. Status exposes received and durable perf byte
  counts. The limit is a target cadence under normal operation, not an end-to-end
  delivery guarantee during a device/network failure.
- `--trace-reset`: a private, filtered ftrace instance for available panic,
  software restart, amdgpu job timeout, VM fault and GPU recovery functions.
  Cleanup removes only this collector's instance. No existing trace instance
  is changed and no fault is deliberately injected to test the filters.
- A separate sensor worker, so a blocked GPU sysfs read cannot block kernel
  messages and perf consumption. App maps are saved every five seconds.
- A configurable total binary perf size cap across reconnects. Reaching the
  cap stops perf; the other logs continue. Data is stored on the development
  computer, not in the space-constrained device filesystem.

The binary files are perf **pipe format**. Decode through stdin, for example:

```sh
perf script -i - --ns -F comm,pid,tid,cpu,time,event,ip,sym,dso < perf-0001.data
```

Keep the boot ID, matching `/proc/kallsyms`, executable mappings and matching
ELFs for symbolization. A reset can truncate the final record. Preserve the
original stream and recover complete preceding records when necessary.
CPU sampling is not instruction-by-instruction recording; it does not record
GPU shader instructions or prove that the last sampled IP caused the reset.
JIT host IPs additionally need validated generated-code/guest mappings before
claiming an ARM64 instruction attribution.

## Device checks and first live window

Host kernel is `7.1.13-aosc-main-4k`, GPU PCI ID `1002:67df` (amdgpu), boot ID
`1ac2449d-fb0f-4798-a274-357123092ffd`. Berberis remains
`23f59ef0d30b8bdb7c6c3e06d7ddd7ef66402e8639cb2c84eb7bc8a16fdb9fc8`.
No product library, JIT switch, GPU clock or game data was changed.

Preflight found no reserved/loaded crash kernel, EFI pstore disabled, empty
pstore directories and no `/dev/watchdog*`. Systemd's runtime watchdog is off;
the kernel has the buddy hard-lockup detector enabled. These are observations,
not proof excluding a kernel, GPU, firmware or hardware reset.

In this boot only, `kernel.panic` was changed from 30 to 0 to retain a normal
panic screen, and `kernel.kptr_restrict` from 2 to 1 to allow root to capture
kernel symbol addresses. A local watcher restores the original settings when
the collector exits, only if the boot ID and modified values still match.
A subsequent boot restores the normal configured values; the collector does
not reapply these changes after reboot. Sensors record the effective panic
settings in each sample.

The first live window is **21:43:16–22:43:16 China time**, with a 2 GiB perf cap.
It reported kernel/sensor readiness at 21:43:38; perf reception and reset trace
setup were separately verified before inviting reproduction. Always check
`status.json` and freshness before treating a later reproduction as covered.
SSH still depends on functioning userspace and networking; an instantaneous
hardware reset or severe kernel failure may leave no final exception record.

## Validation and artifacts

- Local Python syntax and whitespace checks pass.
- A reconnect/truncated-JSON test verifies binary byte preservation, separation
  between connections and final durable byte accounting.
- A 12-second device smoke produced decodable IP/call-chain samples. Kernel
  symbols were initially hidden by `kptr_restrict=2`.
- A 10-second trace smoke expired while configuring ftrace and was **not ready**.
  A 35-second smoke completed setup, recorded all streams, and decoded kernel
  function names after the temporary root symbol-access adjustment. One
  pre-existing thread's map synthesis timed out; this warning is retained.
- No deliberate host crash was performed to validate the sampler.

Private evidence is in `logs/antutu-host-reset-20260921/`, including
`preflight.txt`, `temporary-settings.json`, `kallsyms-1ac2449d.txt`, smoke
captures, `live-01/`, launch metadata and the restoration watcher. The previous
boot's saved kernel tail ends with recurring EDAC correctable-error reports;
it does not itself identify the reset mechanism.

## First reproduction: capture survives, final interval is missing

The user reproduced the reset. The old boot changed from `1ac2449d…` to
`2f7424ad-8537-4c99-8958-56891239981c`. Before-reset `perf-0001.data` retains
19,506,768 bytes and decodes into 66,294 samples, 11,204 in the three Antutu
processes. The decoded range is monotonic 1115.259709600–1198.952488140.
The last sampled UnityMain IP is in anonymous generated code; the final audio
thread sample resolves to `InterpretBatch`. Neither is a captured fault PC.
Matching Berberis ELF executable bytes/build ID and saved process maps were
checked, and resolved addresses are saved in `last-berberis-addresses.json`.

The last externally saved sensors/kernel messages were received around
21:45:02. The sensors report CPU 41°C, GPU edge 63°C, GPU power about 59 W,
and approximately 8 GiB MemAvailable. `kernel.panic=0` was still recorded at
that sample, not continuously proved until the reset instant. There is no
received panic, GPU timeout/recovery or traced restart event. Pstore remains
empty after reboot. These absences do not rule out an unrecorded kernel fault.

**Coverage gap:** SSH timed out at 21:45:08, then connected at 21:45:10 to
the **same old boot**, monotonic 1206.599. Thus the received perf stream ended
at least 7.65 seconds before the host was last known alive. The second reader
was still preparing its private ftrace filter when that connection timed out.
The device journal also reports repeated Wi-Fi beacon losses. Reconnection to
the new boot succeeded at 21:46:09. No exact hardware-reset timestamp can be
assigned from these observations. Do not present the final sampled IP or the
21:45:02 telemetry as an immediate pre-reset instruction/measurement.

The first collector was stopped after recovery. The setting-restoration watcher
verified the boot had changed and left its restored defaults (`panic=30`,
`kptr_restrict=2`) alone.

## Second window: device spool independent of SSH

The generated remote collector is now launched by a bounded transient systemd
service, with a regular file as stdout and `sync_stdout=true`. Received data
is fdatasynced on the device every 250 ms as records arrive; a separate SSH
follower mirrors the file to the development computer and independently syncs
it there. Network loss cannot kill or block the device collector. Reconnection
resumes at the exact byte offset instead of restarting perf/ftrace.

- Unit: `la64-reset-live-02-20260921.service`, not enabled for subsequent boots.
- Device data: `/var/log/la64-reset-20260921/live-02.jsonl`; private directory.
- Local mirror: `logs/antutu-host-reset-20260921/device-spool/live-02-mirror.jsonl`.
- Window: **21:54:02–22:24:02 China time**, plus bounded cleanup.
- Perf: `cycles`, 49 Hz, at most 32 frame-pointer entries, 512 MiB binary cap.
  Transport groups chunks for at most 50 ms to reduce Python overhead.
- Native app/JIT/GPU settings are unchanged. The same temporary panic/symbol
  settings were reapplied for this boot, with guarded `ExecStopPost` restoration.
- A 12-second service smoke continued after its launching SSH session exited,
  produced decodable samples and ended with no remaining children. Readiness
  and live disk growth were verified for the second window.

On reboot, retrieve the **device file**, even if the mirror appears complete.
Extract its base64 perf chunks in record order into one pipe-format data file,
and retain the device's `kallsyms-live-02.txt` from the matching boot. Both SSD
and userspace recording may still stop during a severe kernel/hardware failure;
this is improved evidence retention, not guaranteed panic-time recording.

## Second reproduction: device evidence recovered, no fault PC

The user reproduced another whole-host reset, changing boot `2f7424ad…` to
`fc7e179b-e09f-4ec8-832c-0359fcc784c1`. The device spool was retrieved and its
SHA-256 verified as `fd714d0282a80a81e8e484ecb74d200dfb55a9a073425bff2af9913d1855348b`.
It contains 56,594,077 bytes and 9,874 valid records. The local mirror retains
two additional complete records, about 58 ms beyond the device file's endpoint.
After reboot, GNU tail restarted from the beginning when it detected a shorter
file, duplicating records in the mirror. Both originals are preserved; exact
record deduplication precedes perf reconstruction. No duplicate samples were
counted. The later mirror helper exits on file shrink instead of restarting.

The combined stream reconstructs 15,845,808 binary perf bytes, decoding to
**50,070 samples**, including **24,743 Antutu samples**, between monotonic
521.310779960 and 804.663309150. The device's saved kernel journal ends around
21:58:53; the independent spool reaches 21:59:04.388 and the mirror's final
complete record is at 21:59:04.447. This confirms retention beyond the normal
journal, but does not timestamp the exact electrical/hardware reset.

Unity logs establish `Marooned` at 21:57:12.261 and **`Coastline` at
21:58:54.037**. Its last records repeatedly warn that a Depth/ShadowMap
RenderTexture without a depth buffer is being changed to a 16-bit depth buffer.
This is a scene/rendering clue, not an established cause of a host reset.

The last UnityMain sample is host IP `0x7ffcbe9490e0`, symbolized against the
matching ELF as `InterpretBatch+416` (ELF VA `0x1400e0`), instruction
`ld.d $a3, $a3, 0`. This is an ordinary sampled PC, **not an exception PC**.
The last samples on the other CPUs include ordinary ART, interpreter, GPU ioctl,
RCU and signal-mask paths. An AOSC `la_ow_syscall` compatibility module appears
in a syscall stack; it is shipped in-tree and the kernel is untainted. Its
appearance alone does not establish a module defect.

No panic/oops, amdgpu timeout/recovery, or selected restart-function event was
saved. The last sensor record reports CPU 48°C, GPU edge 52°C, MemAvailable
7,897,704 KiB, VRAM use about 2.12 GiB and `kernel.panic=0`. These samples do
not measure instantaneous power transients or prove the setting at the exact
reset instant. No pstore record was available; that backend was still disabled
for this reproduction. The cause and offending instruction remain unresolved.

Evidence: `logs/antutu-host-reset-20260921/device-spool/repro-02/`, especially
`extraction.json`, `sample-analysis.json`, `last-berberis-addresses.json`,
`last-unity-sample-disassembly.txt`, kernel/app logs and both original streams.

## Third window: EFI kernel crash retention enabled

The running kernel contains `efi_pstore_disable_set`; its upstream
[runtime parameter callback](https://github.com/torvalds/linux/blob/master/drivers/firmware/efi/efi-pstore.c)
registers the backend when `pstore_disable` changes to false. In this boot,
writing `N` succeeded and dmesg explicitly confirmed
`Registered efi_pstore as persistent store backend`. The backend parameter reads
`efi_pstore`; defaults remain 10,240 kmsg bytes and 1,024-byte EFI records.
No synthetic crash was triggered, so panic-time firmware writes are untested.

The third bounded service is `la64-reset-live-03-20260921.service`, with device
file `/var/log/la64-reset-20260921/live-03.jsonl` and local
`device-spool/live-03-mirror.jsonl`. Its window is **22:06:49–22:36:49 China
time**, with the same 49 Hz perf/device spool configuration. The private trace
instance and kernel/sensor/perf streams are verified. `ExecStopPost` restores
panic, symbol access and EFI backend settings only in the matching boot and
only when their temporary values still match.

After a reboot, EFI pstore defaults to disabled again: **re-enable its runtime
backend before checking `/sys/fs/pstore`**, then retrieve any records and inspect
`/var/lib/systemd/pstore` as well. Preserve captured files before any cleanup.
Absence of EFI records still cannot exclude a fault that prevents the firmware
write path from working, nor can EFI pstore record a power cut that bypasses
kernel crash handling.

## Third reproduction: first scene also triggers the reset

The user confirmed that this reproduction reset during **the first scene**.
The saved Unity log records `Marooned` at 22:13:14.850 and contains no
`Coastline` entry. Consequently, the earlier second-scene observation does not
establish a scene-specific trigger. No GPU frequency, JIT, image or application
setting was changed between these two reproductions.

The boot changed from `fc7e179b-e09f-4ec8-832c-0359fcc784c1` to
`24715827-687f-4f3e-8775-b6d1d708dd72`. The device spool and SSH mirror are
identical: **55,742,510 bytes**, 11,735 complete JSON records, SHA-256
`fa6406bd449c047adb7785006ec7af774f139e153581a6878a1bf26ffd3e6cf2`.
They reconstruct 23,873,792 perf bytes, containing **82,508 sample records**,
including 11,968 samples from the three Antutu processes. The raw pipe parses
to its exact end with no partial record and no recorded `PERF_RECORD_LOST`.
This describes retained data, not a guarantee that the reset's final events
reached userspace or disk. Perf warned about one pre-existing thread's map
timeout; a separate `get_bpf_prog_info_linear` metadata warning was recorded.

The final decoded sample is at monotonic 865.125848830. The last collector
record has wall time **22:13:54.102**; kernel messages reach 22:13:52.162 and
sensors reach 22:13:53.763. Perf's kernel timestamps and Python's monotonic
timestamps have a small observed offset and should not be treated as an exact
reset timestamp. The last sensor read reports CPU 46°C, GPU edge 62°C,
MemAvailable 8,279,036 KiB, VRAM use 1,097,330,688 bytes and `kernel.panic=0`.
No memory-pressure stall was recorded in that read. Post-reset NVMe SMART
reports zero media/data-integrity errors and zero error-log entries; these
observations do not exclude transient hardware faults.

The final UnityMain sample is in generated code at host IP `0x7ffaaf7795c0`,
inside `/memfd:exec (deleted)`. The audio thread's last sampled Berberis frame
is `DecodeLoadStoreUnsignedImm+160`; other final samples include Mesa's driver
thread, normal interrupt handling and idle/scheduler paths. The deployed
Berberis SHA and local symbol build ID still match the second reproduction.
These are sampled execution locations, **not exception PCs**. There is no
matching fault record or saved JIT-code mapping that identifies a responsible
ARM64 instruction, and the observations do not prove or disprove a translator
defect.

EFI pstore was verified registered in the failing boot. After reboot, its
runtime backend was explicitly enabled again and registration verified before
checking `/sys/fs/pstore`, `/var/lib/systemd/pstore`, and EFI `dump-*` variable
names. All were empty. No saved panic/oops, amdgpu timeout/recovery, or selected
restart-function trace was found. Panic-time firmware writes have not been
validated, so an empty EFI store does not prove a power fault or exclude a
kernel failure. No synthetic crash was triggered.

The local mirror was stopped, the transient device collector did not survive
reboot, and the temporary EFI readback setting was restored to `Y` after the
final empty-store check. The current boot has `panic=30`, `kptr_restrict=2`,
GPU performance level `auto`, and Waydroid stopped. Product files and GPU/JIT
settings remain unchanged. No fourth capture or benchmark was started.

Evidence is in `logs/antutu-host-reset-20260921/device-spool/repro-03/`:
`extraction.json`, `perf-record-check.json`, `sample-analysis.json`,
`last-berberis-addresses.json`, `post-reset.txt`, `hardware-after.txt`,
`final-state.txt` and the original/decoded streams. The matching old-boot
symbol table is `device-spool/kallsyms-live-03.txt`.

Further unchanged perf-only reproductions are unlikely to supply an exception
PC. A useful next controlled comparison is to keep the translator and graphics
software fixed while temporarily selecting a lower GPU performance level,
recording the actual clocks and restoring the prior setting afterward. A
successful run would implicate a load/timing-sensitive path, not uniquely the
PSU or GPU hardware; failure would also not exonerate them. A native LoongArch
GPU workload provides a separate way to test for a trigger without ARM64
translation. Neither comparison has been performed yet. A definitive kernel
instruction still requires an actual exception record, for example through a
working crash dump or external kernel console, rather than the final perf PC.

## Sampling removed at the user's request

A subsequent cleanup check found two residual device-side file-following
processes (the bounded timeout wrapper and its Python reader). Both were
terminated after verifying their exact capture-file argument. The collector
and perf recorder were already absent. Verification now finds no capture
processes or units, no private trace instances, the root tracer set to `nop`
with no enabled events, and the original panic/symbol/EFI settings restored.
No local mirror process remains. Saved logs and reusable diagnostic scripts
are retained; no reboot or product change was needed. The cleanup record is
`logs/antutu-host-reset-20260921/sampling-removed.txt`.
