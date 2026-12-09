# nvcuda64's ARM64EC forwarder region + the three miniport drivers' entry chains

Date: 2026-12-09. Two items from doc 06 §6 row ③/④, both closed with primary evidence.

## 1. The 767 x64 CUDA exports jump into embedded AArch64 code (ARM64EC forwarders)

Following the doc-16 §2 finding further: all 767 `nvcuda64.dll` exports are 16-byte x64 stubs
(`mov rax,rsp; mov [rax+0x20],rbx; push rbp; pop rbp; jmp rel32`, confirmed by objdump:
`6e3519: e9 0a 4e c1 ff  jmp 0x2f8328`) landing at **767 distinct targets** in a dedicated
`.text` region (`0x2f7bb0 … 0x3a9bf0`, 729 KB). Decoding that region as x86-64 yields ~12 %
malformed instructions at *every* alignment (tested +0/+1/+2/+3), and the region has **no
relocation entries** (13,584 `.reloc` entries exist; none in the thunk section, none in the target
region) — so the jump targets are not patched at load.

Decoding the same bytes as **AArch64** (capstone) resolves it completely:

```
cuInit (RVA 0x6e3510, x64 thunk)          cuInit's target (RVA 0x2f8328, AArch64):
  6e3510: 48 8b c4           mov rax,rsp    0x2f8328: str x19, [sp, #-0x10]!
  6e3513: 48 89 58 20        mov [rax+0x20],rbx
  6e3517: 55                 push rbp       0x2f832c: stp x29, x30, [sp, #-0x10]!
  6e3518: 5d                 pop rbp        0x2f8330: mov x29, sp
  6e3519: e9 0a 4e c1 ff     jmp 0x2f8328    0x2f8334: adrp x8, #0xafd000
  6e351e: cc                 int3           0x2f8338: ldr w9, [x8, #0x168]
                                            0x2f833c: mov w8, #0xba00
                                            0x2f8340: movk w8, #0x321c, lsl #16   <- 0x321cba00
                                            0x2f8344: cmp w8, w9
                                            0x2f8348: b.ne #0x2f835c
                                            0x2f834c: mov w0, #4                 <- early return
                                            0x2f8350: ldp x29, x30, [sp], #0x10
                                            0x2f8358: ret
```

**Census of all 767 target bodies, decoded as AArch64:**

| measure | value |
|---|---|
| bodies with a clean `ret`-terminated extent | **767 / 767** |
| instructions per body | **13 – 15** (median 13; every body in the same bucket) |
| shape | identical across the API: prologue → `adrp/ldr` a fixed `.data` address → compare against a per-export constant → early `mov w0,#4; ret` → continue at a shared tail |
| supporting sections | `.hexpthk` (the x64 thunk table at `0x6e2000`) and `.a64xrm` (ARM64 metadata) exist in this x64 PE |

Interpretation (marked as such): this is the **ARM64EC layout** — an x64 "container" DLL whose
public exports are x64 thunks into an embedded AArch64 implementation, with one gate function per
API performing a version/consistency check against a constant before entering the real path. It is
the same architectural direction as the Windows ARM64 package (doc 08: ARM64 display side, x64
NVCPL side) and GB10's ARM64 CPU: on Windows-on-ARM, NVIDIA's x64 CUDA surface forwards into ARM64
code rather than shipping a separate x64 implementation.

Consequence for the audit: the "private bodies behind the 767 thunks" are **not statically
unanalysable** (my earlier dead end was decoding them with the wrong ISA) — they are fully
decodable as AArch64, and the census above is exhaustive. What remains inside the region beyond
the gates (the ~689 KB after the 767 × ~52-byte gates) is the real AArch64 implementation, not yet
walked.

## 2. Miniport drivers — full entry chains (previously entry-level only)

All three decompiled via zword (ARM64, entries from doc 11 confirmed by PE parse):

| driver | DriverEntry | what it does |
|---|---|---|
| **`nvhda64a.sys`** (HD-audio) | `sub_140014810` (15 lines) | `sub_140021000()` init → CRT setup → **`PcInitializeAdapterDriver(DriverObject, RegistryPath, sub_140014000)`** (PORTCLS registration) → installs `MajorFunction[IRP_MJ_PNP] = sub_140014530` etc. — the classic PORTCLS miniport bootstrap (confirms doc 01's placement) |
| **`nvvad64a.sys`** (WaveRT audio) | `sub_14000e000` (7 lines) | `sub_14000e068()` + `PcInitializeAdapterDriver(…, 0x140008000)`, then chains `MajorFunction[IRP_MJ_DEVICE_CONTROL] = [IRP_MJ_CREATE] = [IRP_MJ_CLOSE] = sub_140008020` — a minimal audio miniport with one shared dispatch for all three |
| **`FrameViewKMD.sys`** (VR-FCAT overlay) | `sub_140001560` (5 lines) | security-cookie init `sub_140007000()` (same shape as `nvpcf`/`nvlddmkm`) → `sub_140001598(DriverObject, RegistryPath)` = the real DriverEntry (chained, not inlined) |

So the Windows-side driver set is: 1 display KMD (`nvlddmkm.sys`, doc 01/04), 1 platform driver
(`nvpcf.sys`, doc 08/12), 2 PORTCLS audio miniports (`nvhda64a.sys` here, `nvvad*.sys` ×3 for
vGPU/APO/QEMU, doc 11), and 1 capture-overlay KMD (`FrameViewKMD.sys`, doc 11) — all five entry
chains now decompiled.

## 3. Limits

- The AArch64 gates are censused exhaustively; the implementation bodies *inside* the ~689 KB
  remainder of that region are not walked (they are shared-tail code, reached from the gates).
- `nvcuda64.dll` is the x64 EC build; its ARM64 siblings (`nvcudaa64.dll`, doc 16 §2 census) are
  the direct-Arm64 distribution of the same API.