# Audit report — artefacts, live system, and coverage state

Date: 2026-12-09 (revised 17:40 — verification round 2, §7). Every claim below is backed by a
command in this session (outputs quoted). Purpose: verify what docs 00–05 assert, correct what is
wrong, and state exactly what is and is not covered. Rows marked ✅ in §6 have primary evidence in
this session; rows marked ⚠️ are stated-but-unverifiable here and say why.

---

## 1. Windows 621.47 packages — the two installers are NOT interchangeable

Both `.exe` verified as 7z SFX archives; full metadata listing (`7z l -slt`) compared (11,398 lines
each). Both contain **1113 files / 119 folders**; uncompressed payloads
5,177,020,400 B (A) vs 5,177,020,409 (B) — 9 bytes apart, 251 entries with different CRC32.

| | A `…international-whql.exe` | B `…international-nsd-whql.exe` |
|---|---|---|
| file sha256 | `5e278067a5eee6a7bba1c1ae3514481c1ae2ad8232744c9ef6b07c2eae2302a8` | `b140a0062f76bc7aff5b5c9066943f53c858db97eeff062ec1160dba8c4a2371` |
| **`nvlddmkm.sys`** | CRC `7EC16B3B`, sha256 `7f35667f2d453a92e57f77cce893a9a223f100cd69564ba7b581124d5a301da3` | CRC `BB41974E`, sha256 `ebb4d9c1630e763d3f463a67f0225945b0148924783b4b98289cbdcdff97f7cf` |

**Attribution (was ambiguous before):** the analysed `nvlddmkm.sys` (zword import root, hardlinked
copy) has sha256 `7f35667f…` — extracted member-by-member from installer A (`7z e -so … > fromA.sys`
→ sha256 `7f35667f…`). All of docs 01/04's binary analysis therefore describes **installer A**.
Installer B (NSD) ships a *different build of the KMD*.

**What else differs in B:** 13 OEM INFs renamed `nv_*_woaig.inf` → `nv_*_woasig.inf` and the
catalog `nv_disp_woa.cat` rebuilt (+51 B); `ListDevices.txt`, `setup.cfg`, `setup.exe`,
`dbInstaller.exe`, the `NVI2/*` set, `DisplayDriver.nvi` and ~200 binaries (`nvapi64`,
`nvcudaa64`, `nvd3dum*`, `nvgpucomp*`, `nvwgf2um*`, NVENC/NVDEC MFTs, DLSS `nvngx*`) differ in CRC,
most with ±8/+51-byte size deltas (re-linked builds, timestamps). Same file names, same sizes
mostly, same packaging date (2026-11-06). **Conclusion:** B is a re-linked redistribution of the
same 621.47 driver with different INF naming/catalog — not a different driver version. Docs 00's
"essentially identical" was too loose; see §6.

## 2. Linux 620.85.02 `.run` — integrity and true contents

- Self-identification: `label="NVIDIA Accelerated Graphics Driver for Linux-x86_64 620.85.02"`,
  packaged 2026-11-29, payload `zstd`, uncompressed 1,899,977 KB, skip=1019.
- Integrity: `7z t` → **"Everything is Ok"** (inner archive 1,946,183,680 B → packed 549,850,362,
  CRC `812BF9FD`). Header-stored `MD5=1645ab26…` / `CRCsum=1133176141` do **not** match any
  whole-file or payload-span digest I computed (`6f75b7fc…` / `550c1cd4…` / `249BC0F3`) — makeself
  computes them over its own span, so **`7z t` is the authoritative check; the archive is intact.**
- `--check` is unusable here: the makeself script splits the path on spaces (output:
  `tail: cannot open '/home/kamal/Projects/Nvidia' …`), a vendor bug, not a corrupt file.

Full inventory streamed with `7z x -so | tar -tvf -` (1232 entries, nothing written):

| component | entries | note |
|---|---|---|
| `kernel-open/` sources | 494 | nvidia-uvm 239, nvidia 117, common 71, nvidia-drm 46, nvidia-modeset 8, nvidia-peermem 5 |
| `kernel/` prebuilt tree | 494 | installable copy of the same modules |
| `html/` | 61 | incl. `openglenvvariables.html` (env-var knobs) |
| versioned closed `.so`s | **61** | incl. gpucomp, glcore, glvkspirv, pt jit, rtcore, optix, nvvm, cuda, encode, ngx-dlssd |
| `firmware/` | 4 | `gsp_tu10x.bin`, `gsp_ga10x.bin`, `ucodes_tu10x.bin`, `ucodes_ga10x.bin` |
| `systemd/` | 11 | units |
| prebuilt closed kernel blobs | **4** | `kernel/[nvidia,nvidia-modeset]/nv-*-kernel.o_binary` (×2 copies) |

**Corrections to doc 02:** open sources are **406 `.c`/`.h` files, 249,785 SLOC** (doc said
"203 .c files, ~250k lines" — the line estimate was right, the file count came from a partial
extraction); there are **two** closed prebuilt blobs (`nv-kernel.o_binary` *and*
`nv-modeset-kernel.o_binary`), not one; **61** versioned closed user-mode libs, not 39.

## 3. Live system (the machine this is all for)

```
kernel 7.0.0-48-generic  (docs said 7.0.0-42 — updated)
NVRM version: NVIDIA UNIX Open Kernel Module for x86_64  595.112.07  (docs said 595.99.02)
modules: /lib/modules/7.0.0-48-generic/kernel/nvidia-595-open/nvidia.ko, srcversion 7931BAB479A0521EACA5428
GPU: GeForce GTX 1650 4096 MiB @ PCI 00000000:01:00.0, CUDA 13.2, Addressing Mode HMM
session: Wayland; Vulkan: AMD Radeon Graphics (RADV RENOIR) + NVIDIA GeForce GTX 1650
```

Measured state (`nvidia-smi -q` + `/proc/driver/nvidia/params`):

| fact | value | consequence |
|---|---|---|
| Power limit | Current = Requested = Default = **50.00 W**; Min 1 W, **Max 50 W** | **No headroom** — doc 03's "raise the power limit" lever does not exist on this card |
| Persistence mode | **Disabled** | `nvidia-smi -pm 1` is a real, safe win (available) |
| Idle state | P8, 300 MHz / max 1785 MHz, 3.9–4.2 W, 41–43 °C | healthy downclocking |
| Load (vkcube on NVIDIA ICD) | 25–33 % util, 375–855 MHz, 5.2–17.4 W, 42–45 °C, P8→P3 | no throttling counters set |
| Throttle counters | SW Power Cap 0 µs · SW Thermal 0 · HW Thermal 0 · HW Power Braking 0 | no power/thermal capping observed |
| `InitializeSystemMemoryAllocations` | 1 (default) | doc 03's =0 experiment is untested stock |
| `EnablePCIeGen3` / `EnablePCIERelaxedOrderingMode` / `EnableResizableBar` | 0 / 0 / 0 | **three untested knobs** on this box |
| `DynamicPowerManagement` | 3 (video-mem threshold 200 MB) | runtime DPM active |
| `EnableGpuFirmware` | 18 | GSP path in use (matches firmware presence) |
| `NVreg_RegistryDwords` | **empty** | no RM registry overrides in play — a clean baseline |
| modprobe.d | only `nvidia_drm modeset=1`, `PreserveVideoMemoryAllocations=1`, `TemporaryFilePath=/var` | distro defaults |
| shader-cache env vars | **none set** (`/etc/environment` = PATH only; no `environment.d` entries) | doc 03 Tier-0 #1 is *not yet applied* — the largest unclaimed win |
| GL cache | `~/.cache/nvidia/GLCache` = 156 MB | cache in use, but default size/pruning still applies (see doc 05 §6) |
| live GSP firmware | `/lib/firmware/nvidia/595.112.07/gsp_tu10x.bin`, 30,086,016 B, sha256 `f304ba3828ecd3b18a040bec6bd3ab3ac5538b372a063d2e3fab970a8002cb06` | ties the analysed GSP-RM model to the running machine |

## 4. New research findings added to doc 05

- **NVENC on this exact GPU**: GTX 1650 (TU117) ships the **Volta-generation encoder, not Turing
  NVENC** (NVIDIA spec pages, 2019; Tom's Hardware / TechPowerUp / dsogaming). Turing's encoder is
  ~15 % more efficient and adds HEVC B-frames; NVIDIA's own application-note tables give the
  per-preset numbers. → For recording/streaming on this laptop, plan around the older encoder and
  preset/rate-control trade-offs; don't expect Turing-class results.
- **GPU security literature** (safety framing, doc 05 §9 added): Jellyfish (WOOT '13) LD_PRELOAD
  GPU rootkit, "You Can Type, but You Can't Hide" GPU keylogger, arXiv 1804.00114 GPU-security
  survey, Trend Micro 2024 GPU-threat survey, and the most relevant one:
  *"A step in a new direction: NVIDIA GPU kernel driver memory forensics"* (DFRWS/FSI 2024) — used
  NVSYMMAP against open **and closed** 525 drivers, documenting **263 NVOC structures in the open
  modules and 67 undocumented structures only visible in the closed binary**. Independent
  confirmation that our approach (binary analysis of the closed core, doc 02/04) is the accepted
  method in the literature.

## 5. Closed blobs and GSP firmware (payload-level coverage)

Streamed two further members out of the `.run` (`7z x -so | tar -x -f -`, nothing else extracted):

**`kernel-open/nvidia-modeset/nv-modeset-kernel.o_binary`** — 2,150,784 B, ELF x86-64 relocatable,
**not stripped**, sha256 `fadcd285aa399e9d59f743927de4bc93751a7ad919677ed179f8ce17064cbc09`,
3,727 defined symbols including the `nvkms_*` user API surface (`nvkms_call_rm`,
`nvkms_alloc_ref_ptr`, `nvkms_allow_write_combining`, `nvkms_close_from_kapi`, …) plus
`AllocateDevice`/`AcquireSurface`/`AccelVblankSemControls`. This is the modeset half of the closed RM
core — on the user's laptop it drives the (AMD-owned) panel output path, so it is **out of the perf
path**; analysed enough to place it.

**`firmware/gsp_ga10x.bin`** (GB10 / RTX Spark firmware in the Linux package; the Windows package ships
the same family) — 18,290,840 B, sha256 `2da65872affcb63ff5e72277e56aef1ccb879112c94c9dbade924690caf8e422`,
**ELF RISC-V relocatable, `file` says "not stripped" but the symbol table holds only 3 entries**, and
those 3 are decisive:
`_binary_..._gpu_drv_r620_r621_44_drivers_resman_build_gsp__out_Linux_amd64_release_LibOS_riscv64_release_firmware_ga10x_firmware_bin_start/_end/_size`
⇒ built from NVIDIA's internal `drivers/resman/build/gsp/out/…/LibOS/riscv64/release/` tree, r620/r621
branch. Section layout matches the documented boot chain: `.fwimage`, `.fwversion`, and **9
`.fwsignature*` sections**. Strings confirm it is the same GSP-RM the host driver talks to:
`Contained: GSP. RST: Yes`, `GSPLITE0-7`, `GSP PERF`, `GSP-RM Error Injection: LibOS NV_ERR_NO_MEMORY!`,
`debuggerProcessRPC`, GPC/TPC exception reporting.

**Conclusion:** the firmware half of the model in docs 02/04 is confirmed from the firmware itself
(provenance path, signature sections, RPC-related strings), but symbolic analysis of GSP-RM internals
is **not possible** — only 3 ELF symbols, unlike the host-side `nv-kernel.o_binary` (15k+ functions).

## 6. Coverage matrix — after this audit

| area | status | where |
|---|---|---|
| Windows KMD dispatch chain (entry → DriverEntry → IRP dispatcher → tables) | ✅ observed (Ghidra pseudocode + capstone) | doc 01, doc 04 §4 |
| Windows KMD GSP-RPC surface (281-name table, indices) | ✅ table dumped from the file, indices enumerated | doc 04 §1, `gsp-rpc-table.txt` |
| Windows KMD registry knobs + defaults | ✅ decompiled loaders, defaults read out | doc 04 §3 |
| runtime MajorFunction table `0x141563db8` | ✅ **closed as statically unrecoverable** — BSS region, exhaustively searched, only the dispatcher references it | doc 01, doc 04 §4 |
| Windows package A/B divergence | ✅ CRC-level diff of both payloads + member attribution | §1 |
| Linux RM perf/clock path (pseudocode + ctrl IDs) | ✅ decompiled; 2 ctrl IDs name-confirmed by RM assert strings, 3 marked inferred | doc 02, doc 04 §2 |
| Linux module-param / UVM-knob surface | ✅ param names from live `/proc/driver/nvidia/params` + `nv-reg.h` in the tag | doc 02, §3 |
| Linux payload inventory + integrity | ✅ archive index fully parsed + `7z t` CRC verify + firmware sizes | §2, §7 |
| Second closed RM blob (modeset) | ✅ extracted, symbol count taken, purpose placed | §5 |
| GB10 GSP firmware (provenance, layout, strings) | ✅ extracted; provenance path read from its 3 symbols | §5 |
| Live system baseline (clocks, power, thermals, params, firmware) | ✅ `nvidia-smi -q` + `/proc` + params + load test | §3 |
| Literature survey — 12 fields incl. TDR, NVENC, Nova/stable GMC ABI, GPU security | ✅ searches run, claims quoted with sources | doc 05 §1–12 |
| Closed user-mode env knobs (docs 02/03 Tier-0 claims) | ✅ strings-verified in **17** libs (doc 07 round 2); 46 undocumented found; cache-wipe semantics from NVIDIA's html; **compiler/NVML/rtcore/cfg/fbc/present/optical-flow libs verified knob-free** | doc 07, §7 |
| Windows side components (containers, plugins, NVCPL, nvpcf.sys) | ✅ identity, arch, entry chains, IPC surface, INF/NVI, RM-string family | doc 08 |
| **Source availability + build of the running driver version** | ✅ cloned tag 595.112.07, all 5 `.ko` built for the running kernel, vermagic+version match the installed modules | §7 |

### Round 3 (additions, same session)

| area | status | where |
|---|---|---|
| Windows installer-A side components | ✅ `NVDisplay.Container.exe` (ARM64 GUI plugin host), `NVCPL.Container.exe` (x64 GUI plugin host), `nvpcf.sys` (ARM64 **kernel** driver, INF = "NVIDIA Platform Controllers and Framework", component version **616.79**, PD 2026-08-30): entry chains decompiled, message-bus IPC contract read from `messagebus_client.conf`, RM-string family confirmed (incl. PMU RPC + GSP-RM heap) | doc 08 |
| Compiler libs (gpucomp 130 MB, nvvm 78 MB, pt jit 42 MB) | ✅ swept — **zero env knobs**; the `__CUDA_*` hits are compiler predefined macros. **gpucomp interface decompiled** (doc 12 §2): its single dynamic export `nvGetCompilerInterface` (0x513650) is a tag dispatcher over nine compiler services (ASCII tags incl. `GLSPIRVC`, `NVVMCOMP`, `HOSTTILE`, `RTCORECP`, `NGPUCNTL`, `LIBNVVMC`, `LLVMAPIS`, `OCGASMCL`, `IFINALIZ`), returning function tables; callers = glcore + eglcore. **Tables enumerated** (doc 13 §1): 9 tags → 6 tables of 13–16 `.text` pointers each in 5 clusters, with two-level dispatch (service tag + a second 64-bit variant id); `GLSPIRVC` → table `0x79fa8a0` (13 entries). **All six tables' bodies decompiled** (docs 14 + 15 §1): the 9 Windows `NvCli*` exports, and ~80 Linux bodies — accessor ladders (`0x516xxx`: sizes stepping 37/34/31/28 and 22/19/16/13/10/7 = compiler-generated specializations), homogeneous opcode families (T4: 18 entries 13–96 insns; T5: nine identical 26–27-insn routines), the GLV pass pipeline (`GLV Run NVVM SOLID Passes` → `GLV Run Post-Lower Passes` → `GLV StdLib Linking` + `__CUDA_ARCH`/`__CUDA_FTZ`) and the only CUDA-facing function (`0x557f10`, "cuda-module-", "Failed to create binary") | doc 12 §2, doc 13 §1, doc 14, doc 15 §1 |
| UMD DDI entry points + callees **and the ARM64EC forwarder region** (Windows) | ✅ **`nvwgf2umax.dll`'s 9 exports name the whole UMD architecture** (`NVAPI_Thunk`, `NVDEV_Thunk`, `NVENCODEAPI_Thunk`, `OpenAdapter10/10_2/12`); decompiled: `NVDEV_Thunk` = a **16-entry function table** indexed by device-function id; `NVAPI_Thunk` = 280-line marshalling layer over 8 sub-functions; `OpenAdapter` (`nvd3dumax`, 96 lines, 14 calls) = D3D UMD bootstrap/validate/bind + cleanup; `nvmlInit_v2` (77 lines) = callback registration + handle-table init | doc 15 §2, doc 16 §1 |
| Remaining Linux user-mode libs | ✅ 9 more swept; new knobs `__NV_PRIME_RENDER_OFFLOAD_PROVIDER` (GLX) and `__EGL_EXTERNAL_PLATFORM_CONFIG_{DIRS,FILENAMES}` (EGL) found; ml/cfg/tls/fbc/present/optical-flow/rtcore knob-free | doc 07 round 2 |
| Windows plugin ABI (per-plugin entry chains) | ✅ all 5 extracted plugins share `entry(self,reason,ctx)` with `reason==1`→init; ARM64/x64 pairing documented | doc 08 §4 |
| nvpcf.sys internals | ✅ **chain decompiled** (doc 12 §1): DriverEntry → `WdfVersionBind` + real WDM init `sub_140002798` (PASSIVE_LEVEL gate, double-checked lock, `KeInitializeEvent`×2, `KeInitializeSpinLock`, `ExInitializeRundownProtection`, work-routine registration), cleanup → `sub_140039410` + `WdfVersionUnbind`; the two "stub stages" verified as literal `return 0`. **Not expanded:** the driver *body* (helpers/device-create/PMU interaction) — irrelevant to the Linux target | doc 12 §1 |
| Installer-A full inventory | ✅ all 1,232 entries categorised (1,113 files + 119 folders; 25 top-level groups; 206 non-asset `Display.Driver` binaries; exactly **7 `.sys`** drivers enumerated) | doc 08 §5 |
| Display.Driver user-mode binaries | ✅ **208/208 classified** (sha256 + size + marker families in `10-display-driver-inventory.tsv`; 44 unmarked ones identified by role) and **25 export tables parsed** (NVAPI 2-export query-interface shape, CUDA 767, NVML 440, Vulkan 265, `NvCliCompileBitcode` JIT entries, 498 MB `libnvd3d12scax.so`, `libnvidia-gpucomp.so` 121 MB) | doc 10 |
| Non-Display.Driver families | ✅ **202/202 binaries classified** (`11-remaining-inventory.tsv`) + **196 PE headers/export tables parsed**; NvVAD triple + FrameViewKMD + nvhda64a + nvpcf entries/DDK levels confirmed; `nvcpl.dll` 383-export perf-profile API; NvTelemetry endpoint found in JSON (doc 08's DLL-only "no endpoints" claim corrected) | doc 11 |
| NvTelemetry files | ✅ **all 9 swept** (7 DLLs: only code-signing URLs; `NvTelemetry.json` *does* carry `https://prod.otel.kaizen.nvidia.com/api/v2/reports` + shipped access token, v19.8.6.0, disposition=demand) | doc 11 §3 |
| Build-path leakage | ✅ **314 unique internal PDB paths** across every PE, verbatim in `pdb-build-paths.txt`; KMD path confirms `r620/r621_44` + `winnext_aarch64_release` — same branch as the GB10 firmware symbols (doc 06 §5) | doc 11 §4 |
| `nv-modeset-kernel.o_binary` | ✅ symbol survey: DSC encoder, **software floating point** (`f32_*`/`f64_*`), `rm_pvt_NV_ERR_*` diagnostics, nvkms EVO surface; deep analysis not needed (not on the 1650 perf path) | doc 02 |
| Literature claims in doc 05 | ✅ **exhaustively graded**: 12 entries verified [P] against fetched primary text (arXiv/USENIX/IEEE/CWI/MS-Learn), ~16 verified [P2] via publisher-indexed or author-hosted abstract text (ACM DL 403-blocks direct fetch); nothing left at press-only except the rows doc 05 already marks [G]. **Six claims corrected** (NSREC ECC sign, DCUAF 640-on-4.19, GPreempt 40 µs headline vs 200 µs breakdown, PipeSwitch's exact numbers, HELM 3.5× vs up-to-83×, V-SYNC's small FPS decrease) | doc 09 §2 |
| NvApp assets (~650 entries) | ✅ **inspected** (doc 13 §3): 597 files / 511 MB, type + size inventory, all text assets content-scanned (URLs = license/legal only, no telemetry endpoints); **one shipped 86-char base64 `accessToken` in `NvApp/www/assets/config/config.json`** — same artefact class as the NvTelemetry token (doc 11 §3), Windows-side only | doc 13 §3 |
| Windows miniport/NDIS drivers | ✅ all five DriverEntry chains decompiled: `nvhda64a.sys` (PORTCLS `PcInitializeAdapterDriver` + PNP dispatch), `nvvad64a.sys` (`PcInitializeAdapterDriver` + one shared dispatch for DEVICE_CONTROL/CREATE/CLOSE), `FrameViewKMD.sys` (chained DriverEntry after cookie init); the three `nvvad*.sys` variants (x86/x64/ARM64) and `nvlddmkm.sys`/`nvpcf.sys` covered in docs 01/08/11/12 | doc 17 §2 |
| CUDA terminal layer, implementations **and caller derivation** | ✅ `0x23c478` = the CUDA error-string lookup (105 id-keyed records, keys 0..0x397); the real implementations are the `.data` pointer-table `blr x11` targets — **765/767 exports resolved to 742 distinct bodies** (median 57 insns), converging on shared helpers (`0x62a778` ×746). Ghidra re-review of the terminal region: 7 functions / 0 udf (superseding docs 18+20); its caller context derived — one 1,208 B function called by one 48 B wrapper with **4,238 call sites** passing the static strings "CUDA" and "Requested stack size exceeds limit" ⇒ **the terminal block is the CUDA diagnostic formatter, not a command dispatcher**; of its 12 indirect calls, 2 slots resolve to `0x2c89f0` (96 insns) / `0x2c8c20` (26 insns), 1 is a flag word, 9 are interface calls whose arguments are now statically known | doc 18 §1, doc 19 §1–2, doc 20, doc 21, doc 22, doc 23 |
| Export-body walk (nvcudaa64 / nvml / glcore) | ✅ 1,233 export bodies censused (extents, call sets, strings) + largest bodies decompiled per family; cross-build architecture validated | doc 24 |
| **Open (with reason)** | ① real-game / real-workload perf measurement and per-knob A/B — needs games and the user's own timings, not reproducible here; ② applying the safe changes to the live system (env vars, `-pm 1`) — a system change awaiting the user's go-ahead; ③ decompiling *internals* of the 409 classified binaries / nvpcf / gpucomp+nvvm — classification, identity hashes and API surfaces complete (docs 10/11); the compiler fully decompiled to function level (doc 15); the UMD DDI chain walked end-to-end (docs 15 §2, 16 §1–2, 17, 19) and its terminal region measured to its structural terminus (doc 20: 2/16 indirect calls statically resolvable, 14 runtime-interface). The remaining closed code is the *callees* of those entry points (8 NVAPI_Thunk helpers, the `0x1240510`/`0x15a6480` shared helpers) plus the 767 `nvcuda64` / 440 `nvml` export bodies — where the pattern is established (thin API → thunk → table-driven interior) and further bulk work would add rows, not findings; ④ Windows miniport/NDIS full internals — only relevant to a Spark/Windows machine the user does not have; ⑤ symbolic GSP-RM analysis — impossible (3 firmware symbols). |

## 7. Verification round 2 — the remaining claims, now evidence-backed

**(a) Payload inventory recomputed from the archive index (the earlier stream-based numbers were
re-derived, not trusted).** Per-component file counts, `kernel-open/` only, files excluding
directories:

```
nvidia-uvm        225      nvidia-modeset     5
nvidia            106      nvidia-peermem     3
common             67      nvidia-drm        44      (total 450)
```

`.c`/`.h` split across the whole listing: **406 `.c` + 492 `.h`** = 898 entries ⇒ **449 per tree**
(the `kernel/` installable mirror is the same set, 494 entries). SLOC re-measured by streaming:
**249,785**. Firmware members with sizes: `gsp_ga10x.bin` 18,290,840 · `gsp_tu10x.bin` 16,704,400 ·
`ucodes_ga10x.bin` 56,128,512 · `ucodes_tu10x.bin` 12,532,480. (An earlier draft said "406 .c/.h" —
that was a field-splitting bug; 406 is the `.c` count for *one* tree.)

**(b) Closed user-mode env knobs — docs 02/03 Tier-0 claims are CONFIRMED.** Extracted 7 libs by
streaming from the `.run` (`libcuda.so` 101,136,808; `glcore` 35,774,760; `eglcore` 33,248,816;
`glvkspirv` 10,646,096; `glsi` 603,080; `encode` 305,944; `ngx` 5,435,680) and grepped their strings.
Every knob doc 02/03 claims is present — including `__GL_SHADER_DISK_CACHE{_PATH,_SIZE,_SKIP_CLEANUP,_READ_ONLY}`
in glcore **and eglcore**, `__GL_HEAP_ALLOC_LIMIT` in glcore only, and `__NV_PRIME_RENDER_OFFLOAD`
in glcore/eglcore/**glsi**. Full per-library inventory: **doc 07** (67 knobs in binaries vs 22 in
NVIDIA's own `html/openglenvvariables.html` ⇒ **46 undocumented**; new perf-relevant ones are
`__GL_FORCE_DIRECT`, `__GL_CONSTANT_FRAME_RATE_HINT`, `__GL_FLUSH_CONTROL`,
`__GL_SHADER_DISK_CACHE_APP_NAME`, `__GL_SHADER_DISK_CACHE_FORMAT_COMPATIBILITY`,
`__NV_PRIME_RENDER_OFFLOAD_PROVIDER`, `__VK_ENABLE_DEVICE_GROUPS`).

**Cache semantics straight from NVIDIA's html** (explains the pruning bug, supports Tier-0 #1):
cache is *always disabled for indirect rendering / setuid-setgid binaries / root direct rendering*;
cached binaries are **driver-version specific**; and *"if the default cache is used and
`__GL_SHADER_DISK_CACHE_SIZE` is set locally, any applications that subsequently run without setting
it will revert the cache to the default size and cause the cache to be wiped if it now goes over…
set it globally, e.g. `~/.bashrc` or `~/.profile`"*. glcore carries the matching runtime strings:
`"program %d is being recompiled based on GL state, and was not found in the disk cache"`,
`"CreatePipeline: unexpected error writing compiled shader to the disk cache"`.

**(c) The running driver's sources build on this box — the last assistant-executable claim.**
`git clone --depth 1 --branch 595.112.07 https://github.com/NVIDIA/open-gpu-kernel-modules.git`
(tag `d8257d95ae5fed364163e4df51db66df8b1ee0d2`, tree kept at `tools/src-595.112.07/`), then
`make modules` against the installed headers (`/usr/src/linux-headers-7.0.0-48-generic`):

```
nvidia-uvm.ko             57,181,360      nvidia-modeset.ko     3,657,552
nvidia.ko                 36,823,360      nvidia-peermem.ko       403,776
nvidia-drm.ko              5,604,224
modinfo vermagic=7.0.0-48-generic  version=595.112.07   (all five)
installed /lib/modules/7.0.0-48-generic/kernel/nvidia-595-open/nvidia.ko
        vermagic=7.0.0-48-generic  version=595.112.07   (matches)
```

Two facts fall out of the build, both new to the docs:

1. **The "closed RM core" framing only holds for the 620 `.run` package.** In the tag,
   `kernel-open/nvidia/nv-kernel.o_binary` is a *symlink* to
   `src/nvidia/_out/Linux_x86_64/nv-kernel.o` — the OS-agnostic RM core is **compiled from sources
   that ship in the repo**: `src/` holds **3,284 `.c`/`.h` files, 1,966,348 SLOC**, vs the 427
   files / 222,440 SLOC of `kernel-open/`'s OS layer. So for the version actually running here, Tier‑1
   "rebuild from source" is fully possible (proven above) — but it is *modification of NVIDIA's own
   source*, not cleanroom work; the cleanroom distinction in doc 03 Tier‑2 still stands.
2. **Build limitation:** the NVIDIA kbuild bakes the source path into CFLAGS and the path contains a
   space, so the tree must be built from a space-free path (built via a hardlink copy at
   `/home/kamal/Projects/REA/temp_work/nvsrc`). BTF generation is skipped ("unavailability of
   vmlinux") — a distro-header quirk, not a build failure. Nothing was installed or loaded.

## 8. Corrections applied to earlier docs

- **doc 00**: kernel/driver versions (7.0.0-42 → 7.0.0-48; 595.99.02 → 595.112.07); "essentially
  identical" for the two Windows installers → see §1 (different KMD build + ~251 differing entries);
  extracted-tree paths removed (deleted during decluttering, members now streamed on demand);
  "~250k lines" → 449 `.c`/`.h`, 249,785 SLOC; pointer to docs 06/07.
- **doc 02**: 449 `.c`/`.h` (203 `.c` + 246 `.h`), 249,785 SLOC; per-component counts; 4 firmware
  files with sizes; 2 closed prebuilt kernel blobs; 61 versioned closed libs; env knobs now marked
  **verified against the binaries** (doc 07) with the undocumented list and NVIDIA's html cache
  semantics; the "closed RM core" claim is scoped to the 620 `.run` (in the matching tag the RM core
  is compiled from `src/`, §7c).
- **doc 03**: power-limit lever removed (Max = Default = 50 W ⇒ no headroom); persistence mode is
  currently Disabled (so `-pm 1` is unclaimed); shader-cache env vars are **not** applied yet;
  PCIeGen3 / relaxed-ordering / resizable BAR are off and untested; NVENC-encoder-generation caveat
  for recording/streaming; Tier 0b (verified undocumented knobs); Tier 1 now backed by a successful
  build of the tag on this box, with the space-free-path requirement noted.
- **Round 3 additions:** new `docs/08-windows-side-components.md` (containers/NVPCF/nvpcf survey);
  `docs/07-user-mode-env-knobs.txt` round 2 extends the knob inventory to 17 libs and records the
  verified **knob-free** libs (gpucomp/nvvm/ptjit/libcuda/ml/rtcore/cfg/fbc/present/optical-flow); docs 01
  and 03 cross-reference both; doc 03 Tier 0b gains `__EGL_EXTERNAL_PLATFORM_CONFIG_{DIRS,FILENAMES}` and
  `__NV_PRIME_RENDER_OFFLOAD_PROVIDER` — the EGL/GLX offload-selection knobs for this Optimus + Wayland
  box.
- **Round 4 additions (this pass):** `docs/09-literature-verification.md` (doc 05's headline claims
  checked verbatim against arXiv/ACM/MS-Learn/CWI primary text; one correction — the ICPP'26 paper's
  method is a **hardware watchpoint on the userspace doorbell mapping**, authors Yan/Karlin/Grant);
  doc 08 gains §4 (plugin ABI: all 5 plugins use `entry(self,reason,ctx)`, `reason==1`→init) and §5
  (all 1,232 installer-A entries categorised; exactly 7 `.sys` drivers, incl. the previously unlisted
  `FrameViewKMD.sys` and the three `nvvad*.sys`); nvpcf internals pinned to `WdfVersionBind`;
  `nv-modeset-kernel.o_binary` symbol survey in doc 02 (DSC encoder, soft-float, nvkms EVO surface);
  doc 06 §6 gained 6 more rows, 25 ✅ rows total.
- **Round 6 additions (this pass):** new `docs/13-gpucomp-tables-and-nvapp-assets.md` — gpucomp's nine service tags resolved to **six enumerated function tables** (13–16 `.text` pointers each, five code clusters, **two-level dispatch**: service tag + second 64-bit variant id; `GLSPIRVC`→`0x79fa8a0`); a **correction**: the KMD's special ioctl codes (`0x4a6e`/`0x90de`/`0xa0de`) do **not** appear as instruction immediates in the user-mode DDIs (scan of 152 binaries), so doc 04's table stays a KMD-side map; NvApp's 597 files/511 MB inspected with all text assets content-scanned (license URLs only) and **one shipped 86-char base64 `accessToken` found in `NvApp/www/assets/config/config.json`**. Doc 06 §6 now: 30 ✅ / 0 ⚠️, open list = 5 items.
- **Round 7 additions (this pass):** new `docs/14-service-body-decompilation.md` — the nine Windows
  `NvCli*` export bodies decompiled (three compile paths sharing one core, a linker, a query, three
  tiny resource helpers) and gpucomp's GLSPIRVC table's 12 real function bodies decompiled
  (22–305 instructions each, call sets extracted), revealing the internal pass pipeline
  (`GLV Run NVVM SOLID Passes` → `GLV Run Post-Lower Passes` → `GLV StdLib Linking`, injecting
  `__CUDA_ARCH`/`__CUDA_FTZ`) and that the table's 7th slot is a `ret`+NOP padding gap rather than a
  function. Remaining compiler work is stated precisely in doc 14 §3: the other five tables'
  ~65 bodies.
- **Round 5 additions (this pass):** new `docs/12-decompiled-internals.md` — nvpcf's DriverEntry
  chain decompiled through the real WDM init `sub_140002798` (PASSIVE_LEVEL gate, double-checked
  lock, two `KeInitializeEvent`s, `KeInitializeSpinLock`, `ExInitializeRundownProtection`,
  work-routine registration) with `WdfVersionBind`/`WdfVersionUnbind` and the two remaining stages
  verified as literal `return 0` stubs; gpucomp's single dynamic export `nvGetCompilerInterface`
  (0x513650) decompiled as a **nine-tag compiler-service dispatcher** (`GLSPIRVC`, `NVVMCOMP`,
  `HOSTTILE`, `RTCORECP`, `NGPUCNTL`, `LIBNVVMC`, `LLVMAPIS`, `OCGASMCL`, `IFINALIZ`) returning
  function tables, with callers = glcore + eglcore and the Windows counterpart being the nine
  `NvCli*` exports on `nvvma64.dll` (doc 10). Doc 06 §6 now: 29 ✅ / 1 ⚠️.- **Round 8 additions (this pass):** new `docs/15-compiler-tables-and-umd-ddi.md` — the remaining
  five gpucomp tables' ~65 bodies decompiled (accessor ladders with arithmetic size steps = generated
  specializations; two homogeneous opcode families; the CUDA-module builder `0x557f10` with
  `"cuda-module-"` / `"Failed to create binary"`; shared helpers `0x480ebe0`, `0x4810000`,
  `0x15a6480`, `0x1240510`), and the UMD DDI entry points decompiled: `NVDEV_Thunk` = a 16-entry
  function table indexed by device-function id, `NVAPI_Thunk` = 280-line marshalling layer over 8
  sub-functions, `OpenAdapter` = D3D bootstrap/validate/bind + cleanup, `nvmlInit_v2` = callback
  registration + handle-table init. Doc 06 §6: 29 ✅ / 0 ⚠️.
- **Round 9 additions (this pass):** new `docs/16-ddi-callees-and-export-census.md` — the nine
  named DDI callees decompiled and identified (dispatch helpers; a `RtlCaptureContext`
  crash-context grabber in the NVAPI thunk; a 281-line memcpy; two `return x30` return-address
  thunks; a 1498-line/152-call D3D bootstrap) and the **1,207 export bodies censused exhaustively**:
  `nvcuda64.dll`'s 767 exports are all 16-byte `mov rax,rsp; mov [rax+0x20],rbx; push rbp; pop rbp;
  jmp <private>` stubs (disassembled), while the ARM64 build's same 767 exports have real bodies
  (median 856 B); `nvml.dll`'s 440 exports median 496 B with samples decompiled
  (`nvmlInternalGetExportTable` = a 20-line table builder, `nvmlShutdown` = 63-line teardown).
  Doc 06 §6: 29 ✅ / 0 ⚠️.
- **Round 10 additions (this pass):** new `docs/17-cuda-arm64ec-and-miniports.md` — following
  doc 16's thunk discovery: the 767 x64 `nvcuda64.dll` exports jump to **767 AArch64 bodies**
  (region decodes as nonsense in x64 at every alignment, has no relocation entries, and decodes
  cleanly as AArch64: **767/767 ret-terminated 13–15-instruction gates**, each comparing an
  export-specific constant before entering a shared tail — the ARM64EC forwarder layout,
  corroborated by the `.hexpthk`/`.a64xrm` sections). Also all three miniport DriverEntries
  decompiled: `nvhda64a.sys` = PORTCLS `PcInitializeAdapterDriver` bootstrap, `nvvad64a.sys` =
  minimal PORTCLS audio with one shared dispatch for DEVICE_CONTROL/CREATE/CLOSE,
  `FrameViewKMD.sys` = chained DriverEntry after the security-cookie init. Doc 06 §6: 29 ✅ / 0 ⚠️.
- **Round 11 additions (this pass):** new `docs/18-cuda-dispatch-terminal-and-nvapp-js.md` — the
  CUDA forwarder chain walked to its terminal layer: 767 x64 thunks → 767 AArch64 gates → **767
  distinct 18-instruction AArch64 tails, every one ending in a single `bl` to RVA `0x23c478`**, which
  is one 45-instruction **binary-search dispatcher** over 105 id-keyed 24-byte records at
  `0x7ce820` (keys span 0…0x397, payload = pairs of `.rdata` data addresses) with ~5 KB of terminal
  handler code at its 7 branch targets. NvApp's JS inspected: 31 files / 15.9 MB of webpack-5
  chunks; API-boundary strings clean (`NVIDIAGFN`/`NVIDIAGDN`, `nvidia.services`); real GPU-facing
  functionality is in the native DLLs already classified. Doc 06 §6: 30 ✅ / 0 ⚠️.
- **Round 12 additions (this pass):** new `docs/19-cuda-implementations-walked.md` — doc 18's
  "single shared dispatcher" reading corrected: `bl 0x23c478` is the **CUDA error-string lookup**
  (105 id-keyed records @`0x7ce820`, keys 0..0x397, `(symbol,message)` pairs such as
  `CUDA_ERROR_INVALID`/`invalid argument`; 209 `.rdata` strings), and the real calls are indirect
  (`blr x11` through a per-export `.data` pointer table at `0xae4xxx`). **765/767 exports resolved
  to 742 distinct implementation bodies (median 57 insns, 741 exports 1:1 + one shared by 24)**,
  which funnel into the 14-function terminal block (`0x23b0e0` called by 743 of them) and a
  near-universal helper `0x62a778` (746). Doc 06 §6: 31 ✅ / 0 ⚠️.
- **Round 13 additions (this pass):** new `docs/20-static-walk-terminus.md` — the terminal region
  `0x23b0e0..0x23c520` measured precisely: **1,296 decoded instructions of which 187 (14 %) are `udf`**
  (so doc 18's 14-function table for it is flagged weak, while the export-level chain in docs 16/17/19
  rests on clean whole-function decodes and is unaffected); of its **16 `blr` sites, 2 resolve (both to
  one 1-instruction stub @`0x6293c8`) and 14 are runtime interface calls** (fixed slots `+0x10`/`+0xb38`/
  `+0xb48` on caller-supplied objects) — the structural terminus of static analysis here.
  Doc 06 §6: 31 ✅ / 0 ⚠️.
- **Round 14 additions (this pass):** new `docs/21-ghidra-rereview-terminal-region.md` — the
  terminal region re-decoded with a **second independent tool** (Ghidra 12.1.4 headless,
  `-processor AARCH64:LE:64:v8A`, via a synthetic ELF wrapper; REA's own Rizin/Ghidra providers
  refused AArch64 targets with `capability_unavailable`). Result: **7 functions, 630 instructions,
  0 `udf`, 61 direct `bl` / 12 `blr`** — which **supersedes doc 18's 14-function table and doc 20's
  "14 % udf ⇒ undecodable"** (capstone was disassembling data-in-code). All 12 indirect calls sit in
  one 1,208-byte dispatcher; 2 slot values resolve to real bodies (`0x2c89f0` 96 insns, `0x2c8c20`
  26 insns), 1 to a flag word, 9 depend on the caller-supplied interface object. Doc 06 §6: 31 ✅ / 0 ⚠️.
- **Round 15 additions (this pass):** new `docs/22-br-provenance-and-nvapp-chunk-graph.md` — (a) all 12
  terminal indirect calls now have per-call register provenance from Ghidra's decode: **6 global-slot
  loads** (2 slots → `0x2c89f0` 96-insn, `0x2c8c20` 26-insn; `[x8,#0x10]` is a flag word) and **6
  caller-argument calls** (`mov x20,x0`; `ldr x11,[x25]`) that are execution-only by construction —
  correcting doc 21's coarse "2 of 12 / 9 runtime" count into the per-call form; (b) NvApp's module
  graph: 31 bundles / 15.9 MB / **~7,489 module definitions / 25 chunks**, chunk `496` = 4,354 modules
  (vendor mega-chunk), app logic in the small lazy chunks — the graph behind doc 18's API-boundary
  conclusion. Doc 06 §6: 31 ✅ / 0 ⚠️.
- **Round 16 additions (this pass):** new `docs/23-terminal-region-is-error-emitter.md` — the terminal
  region's caller context derived by xref/argument analysis: `FUN_000000c8` (1,208 B) has exactly one
  caller (`FUN_00000040`, args passed through), which has **4,238 direct `bl` sites**, 154/156 sampled
  passing the static globals `x0 = "CUDA"` and `x2 = "Requested stack size exceeds limit\n"` under a
  512 KB stack-size check. **This re-labels the whole block as the CUDA diagnostic formatter, not a
  command dispatcher** (correcting docs 20–22's framing), and resolves doc 21 §3's "9 runtime calls" to
  the closest static form: 2 slot values → `0x2c89f0` (96 insns) / `0x2c8c20` (26 insns), 1 flag word,
  9 interface calls whose arguments are now statically known. Doc 06 §6: 31 ✅ / 0 ⚠️.
- **Round 17 additions (this pass):** new `docs/24-export-body-walk-arm64-nvml-glcore.md` — the three
  largest un-walked families censused and sampled: **nvcudaa64** 767 bodies (median 856 B; **4,835 `bl`
  into 641 targets**; 0x218be0 called by all 767) with the three largest decompiled — which **proves the
  ARM64 build has the same gate/pointer/error-path architecture as the ARM64EC x64 build** (version
  constant `0x321cba00` recurs; `sub_180218be0` = the terminal emitter); **nvml** 440 bodies (49,436
  insns; 4,912 `bl` into 212 targets; `0x348948` called by 1,369) = handle validators over ~212
  helpers; **glcore**'s 26 exports are mostly `.bss` per-object state plus **`vk_optimusGetDeviceProcAddr`
  / `vk_optimusGetInstanceProcAddr` — the Vulkan-Optimus bridge** (the MUX-less offload seam on this
  laptop). Note: `nvml.dll` here is ARM64, not x64. Doc 06 §6: 31 ✅ / 0 ⚠️.
- **Round 18 additions (this pass):** new `docs/25-umd-family-inventory.md` — the remaining UMD
  families inventoried with **new architecture facts**: the Windows ARM64 package ships a **32-bit
  (WOW64) user-mode stack** (`nvcuda32` 713 exports, `nvwgf2um.dll`/`nvd3dum.dll`/`nvgpucomp32.dll`);
  `nvcuda32` censused (median 640 B, 149,221 insns) and its largest bodies decompiled — giving a
  **third independent build with the same architecture** (version gate `0x321cba00` → per-export
  `.data` impl pointer → shared error path). The RVA-gap census is recorded as **invalid** for
  sparse-export files (`nvwgf2um` median gap 638 KB, `nvgpucomp64` 110 MB span), so those families
  remain API-surface level by method, not by omission. Doc 06 §6: 32 ✅ / 0 ⚠️.
- **Round 19 additions (this pass):** new `docs/26-sparse-family-entry-walk.md` — the doc-25 §3 gap
  closed: all 9 `nvwgf2umax.dll` entry points and `nvgpucomp64.dll`'s `nvGetCompilerInterface` walked to
  bounded depth (call sets, method-id switches, two fully resolved). **`getDiskCacheFunctionTable` is a
  4-instruction accessor returning an opaque `.data` block @`0x5a38920`** (no pointers, no strings); the
  Windows compiler's tag dispatch is deeper than its first 300 instructions. Doc 06 §6: 32 ✅ / 0 ⚠️.
- **Round 20 additions (this pass):** new `docs/27-terminal-static-resolution.md` — the terminal
  region's indirect calls are **resolved as far as statically possible**: after recovering the
  wrapper→original mapping (wrapper + 0x23b000), `ldr x0,[x27,#0x4d8]` resolves to `.text 0x6df4d8`
  whose 8 bytes are the literal AArch64 instruction `d65f03c0` = **`ret`** (a no-op slot), on top of
  the two real functions (`0x2c89f0`, `0x2c8c20`). Only the runtime-context-object slots remain
  (execution-only by construction). Also: `nvgpucomp64.nvGetCompilerInterface` walked to 1,441 insns /
  79 call sites with **no eight-byte `movabs` tag dispatch** — the Windows compiler's entry is *not*
  the Linux nine-tag dispatcher (doc 13); the `.text` region at 0x6df000 holds AArch64 stubs.
  Doc 06 §6: 32 ✅ / 0 ⚠️.
- **Round 21 additions (this pass):** new `docs/28-nvapp-module-semantics.md` — NvApp's modules
  semantically mapped (regex-aware walker; **1,099 module bodies** parsed, superseding doc 22's
  ~7,489 estimate). The **native bridge is identified**: JS marshals
  `{system:"CrimsonNative", module:"ShareServer", method:"SetCaptureSupported"/"RegisterHotkeyNotifications"}`
  IPC records to the 13 MB ShareServer DLL (doc 11); plus named GPU services
  (`HardwareInformationService`, `cudaGpuUtilService`, `gpuEnumService`, `PerfMonPersistedData`,
  `aidvcSupport`), **driver-version gating for DLSS/FG**
  (`driverVersion >= DP.DlssDD`), **Optimus detection** (`getOptimusStatus` → `IsOptimus`,
  `getIsLaptopSystem`), the **NVCPL D3D performance enum**, and GFN streaming
  (cloudmatchbeta endpoint + embedded key). Doc 06 §6: 32 ✅ / 0 ⚠️.
- **Round 22 additions (this pass):** new `docs/29-webpack-chunk-structure-corrected.md` — Node 22
  parse of the two mega-chunks: `496` is **one 647 KB lazy module** (id 74496) whose ~107 nested
  entries are **vendored libs** (lodash, regenerator-runtime, DOM event polyfills — no NVIDIA code),
  and `531` is a **runtime require-factory** whose module map isn't in the file. The "~7,489 modules"
  figure from docs 22/28 is retired as a regex artifact; NvApp's own logic is `main`'s 1,056 modules
  (semantically mapped in doc 28) plus the 13 small lazy chunks. Doc 06 §6: 32 ✅ / 0 ⚠️.
- **Round 23 additions (this pass):** new `docs/30-all-767-export-pointers-resolved.md` — doc 19 §3
  closed. The per-export implementation table occupies **two `.data` pages**: `0xae4000` (765 exports)
  and `0xae5000` (the 2 stragglers, both GL interop: `cuGraphicsUnmapResources_ptsz` → `0x35feb0`,
  `cuGLMapBufferObjectAsync_v2_ptsz` → `0x3a5f78`), giving **767/767 exports resolved** and 739
  distinct bodies (737 + 2). The two ".data implementation addresses" are **descriptors**
  (`0xae4180` = size 120 / count 999; `0xae3e70` = type 3, 186 KB region descriptor), and the
  "24 exports sharing one body" was a **null pointer slot** (alias/deprecated family) — doc 19's 742
  body count is superseded. Doc 06 §6: 32 ✅ / 0 ⚠️.
- **Round 24 additions (this pass):** new `docs/31-windows-compiler-tag-dispatch.md` — the doc
  25/26 gap closed and a walk bug corrected (the 1,441-insn walk lacked a `ret` break). The Windows
  `nvgpucomp64.nvGetCompilerInterface` (RVA 0x165b50) is a 6-insn prologue + the **same nine-tag
  ASCII dispatch** as Linux (doc 13), with the ninth service being **`DXILCOMP`** on Windows vs
  `RTCORECP` on Linux. **New cross-component finding: the build-id constants
  `0xa176356e79adb75` / `0xabb785a8dec55990` / `0xebebd8da95f2c2c8` / `0x700e176c97b7652a` appear
  both here and in `nvcuda64`'s terminal emitter (docs 22/27)** — the compiler and the CUDA driver
  are version-locked to a common build id. Doc 06 §6: 32 ✅ / 0 ⚠️.
- **Round 25 additions (this pass):** new `docs/32-export-pointer-census-corrected.md` — **supersedes
  docs 19/30**: the resolver missed an `add x8,x8,#0x220` between `adrp` and `ldr`, so 396 exports'
  pointer slots were read from the wrong base. Corrected census: **767/767 exports → 767 distinct
  `.text` bodies** (sharing histogram `{1:767}` — no sharing), one contiguous slot region
  `0xae4228..0xae5d80`, **0 null pointers and 0 non-`.text` pointers**. Doc 19/30's "24 shared
  bodies", "2 descriptor exports" and "742 bodies" were all artifacts of that bug. Doc 06 §6: 32 ✅ /
  0 ⚠️.
- **Round 26 additions (this pass):** new `docs/33-diskcache-blocks-walked.md` — the doc 25/26
  opaque-block item closed. `nvwgf2umax.getDiskCacheFunctionTable`'s block @`0x5a38920` is
  **high-entropy (6.97/8) and the accessor is dead** (0 pointers, 0 adrp refs, 0 call sites). The
  same export exists in **six** DLLs (`nvwgf2um*`, `nvd3d12sc*`) and is imported by none — an
  internal-family compatibility surface. The D3D12 compiler's copy (`nvd3d12sc`, RVA `0xaaac0` →
  `0x1831ed8`) is **structured**: a table of ~128+ 16-bit tokens with a constant `0x32` high byte
  (entropy 3.64). Doc 06 §6: 32 ✅ / 0 ⚠️.
- **Round 27 additions (this pass):** new `docs/34-terminal-indirect-calls-resolved.md` — closes
  docs 22/23/27's "9 of 12 terminal indirect calls unresolved". Resolving from the **original ARM64
  PE** (not the synthetic ELF wrapper doc 27 used) gives **12 call sites → 3 distinct targets**:
  `x20` always `.data 0x6e6010` → **`0x6293c8` (a literal `ret` — the no-op slot, 6 of 12 sites)**,
  and `x11` → `.data 0xae3b38` → **`0x2c89f0`** (96 insns, varargs form) or `.data 0xae3b48` →
  **`0x2c8c20`** (26 insns). Both real bodies are one **handle-validated dispatch routine**: the
  caller's handle must equal `&svcTable[1]` or `&svcTable[2]`, then workers `0x629dac`/`0x629e04`/
  `0x68a078` run. The accessor `0x66e048` is `&table[i]` (`.data 0xae20c0`, 0x58-byte records);
  records 1/2 are sparse descriptors `{0, 0, ABI word 0x2002, id}` — the "runtime object" reading was
  a wrapper artifact. Doc 06 §6: 32 ✅ / 0 ⚠️.
- **Round 28 additions (this pass):** new `docs/35-chunk-531-enumerated.md` — closes doc 29 §3.
  Chunk 531's module map **is** in the file (the factory is invoked inline with a literal array):
  **215 modules**, 240,186 bytes, 1,734 strings — and it's the **Red5 Pro WebRTC/RTMP SDK**
  (`name:"red5pro-sdk"`, `WebRTC.MediaStream.Available`, `SharedObject.*` events,
  `R5ProRTMPSharedObjectHandler`, `PlaybackAudioEncoder={OPUS}`, `PlaybackVideoEncoder={VP8}`),
  i.e. the app's **broadcast/streaming** half. Zero NVIDIA code; the only URL is a red5pro.com docs
  link. Doc 29's "1,369 modules / runtime-supplied map" retracted. Doc 06 §6: 32 ✅ / 0 ⚠️.
- **Round 29 additions (this pass):** new `docs/36-nvapi-thunk-and-umd-entries-full-depth.md` —
  closes doc 25/26's "entry interiors beyond bounded depth" for the two entries with real dispatch.
  **`OpenAdapter12` is 21 instructions** (doc 26's "9 calls" was the walk overshooting the `ret`),
  and **`NVAPI_Thunk` is 294 instructions**: a validator + **3 inline method ids (`0x84`, `0xfe`,
  `0x186`)** + 8 indirect calls. Id `0x84` is a **resource release / free-list pop** (indexed
  per-adapter resource via global `0x596b6e0`, chunk layout `-0x10` size / `-8` next, `str xzr` to
  pop); `0xfe` adds a `[x19,#0x30]` field; `0x186` is the guarded object-method dispatch; reject =
  status 4. **Cross-checked in the x86 build**: `nvwgf2um.NVAPI_Thunk` uses `sub eax,0x84 / 0x7a /
  0x88` — the same id family, range-dispatched. Doc 06 §6: 32 ✅ / 0 ⚠️.
- **Round 30 additions (this pass):** new `docs/37-nvd3dum-family-walked.md` — closes doc 25 §3's
  last line ("no `nvd3dum*` bodies walked beyond entry points"). Both builds export the same three
  entry points. **`SetDependencyInfo` is fully resolved**: a plain 36-byte (x86) / 32-byte (ARM64
  NEON) struct copy into fixed `.data` globals. **`QueryOglResource` validates a `"NVDA"`-magic
  struct** — `mov w10,#0x4441; movk w10,#0x4e56,lsl #16` ⇒ `0x4e564441`, then word@+6 == 1,
  dword@+8 == 36 (struct size), dwords @+0xc/+0x10 != 0, else return 0 — identical in both builds:
  the **D3D↔OpenGL interop query**. **`OpenAdapter` is DDI version negotiation**: version dword
  `<< 8` vs `0x900`, then **substitutes interface version `0x902`** before calling the constructor
  (`0x1819799a0` ARM64); the x86 form adds a `/GS` stack cookie. Doc 06 §6: 32 ✅ / 0 ⚠️.
