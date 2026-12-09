# gpucomp service tables + NvApp asset inspection

Date: 2026-12-09. Two items from doc 06 §6's open list, plus one correction this pass forced.
Method: `objdump`/`nm` on `libnvidia-gpucomp.so.620.85.02`, `objdump -s` on its `.data` tables, and a
full filesystem/strings pass over the extracted `NvApp/` + `NvApp.MessageBus/` trees.

## 1. nvGetCompilerInterface — the nine tags resolve to six function tables (two-level dispatch)

`.text` spans `0x3c2ff0 … 0x5010fe1` (~77 MB). The tables it hands out live in `.data`
(`0x79fa7c0+`) and are 13–16-entry arrays of `.text` pointers:

| table | entries | first functions | cluster |
|---|---|---|---|
| `0x79fa7d0` | 16 | `0x512fa0 0x512fc0 0x515c70 …` | `0x512xxx–0x516xxx` |
| `0x79fa7e0` | 15 | `0x515c70 0x515bc0 0x515bd0 …` | `0x515xxx` (shares cluster with `0x79fa7d0`) |
| `0x79fa860` | 13 | `0x557aa0 0x5576a0 0x557f10 …` | `0x55xxxx` (shares with `0x79fa8a0`) |
| `0x79fa8a0` | 13 | `0x55a190 0x55a2d0 0x55d510 …` | `0x55xxxx` |
| `0x79fa920` | 16 | `0x1669470 0x1669570 0x1669ac0 …` | `0x166xxxx` |
| `0x79fab00` | 14 | `0x36a74e0 0x366f400 0x366f430 …` | `0x366xxxx` |

Nine tags are compared (doc 12 §2) and the dispatch is **two-level**: after a tag matches, a second
64-bit value is compared before a table is returned, e.g. (from `0x513748`, `0x513790`):

```asm
; tag "OCGASMCL" →  movabs $0xa176356e79adb75,%rax ; second-level id
;                     movabs $0xabb785a8dec55990,%rax ; alternative id → table 0x79fab00
; tag "NVVMCOMP" →  movabs $0xebebd8da95f2c2c8,%rax
;                     movabs $0x700e176c97b7652a,%rax ; → handler at 0x5138a0
```

So a compiler **variant/version** is selected alongside the service. Handler→table mapping
confirmed from the `lea rip-relative` bodies: **`GLSPIRVC` → `0x79fa8a0`** (13 entries), plus
`0x79fab00`, `0x79fa7e0`, `0x79fa920`, `0x79fa860`, `0x79fa7d0` for the remaining services; the
unknown-tag path returns 1. Cluster sharing (`GLSPIRVC`+`HOSTTILE` both in `0x55xxxx`;
`LIBNVVMC`+one more in `0x515xxx`) matches the doc-12/10 conclusion that the GL front end and
Tile-IR host path are the same code base, separate from NVVM.

Not decompiled function-by-function: the ~13–16 bodies behind each table (the ~5 GB remainder).
Established here: the interface's *shape*, the exact tag set, the table contents/sizes, the two-level
selection, and the callers (glcore + eglcore, doc 12 §2) — and the Windows counterpart export set
(`NvCli*`, doc 10).

## 2. Correction: the KMD's special ioctl codes do **not** appear in the user-mode DDIs

A scan of all 152 `Display.Driver` binaries for the KMD dispatcher's three special codes
(`0x4a6e`, `0x90de`, `0xa0de`, doc 01/04) as **instruction immediates** (`mov r32,imm32`,
`cmp eax,imm32`, `cmp r32,imm32`, `push imm32`):

| code | binaries containing it as an operand | which |
|---|---|---|
| `0x4a6e` | 2 | `nvoptix64.dll`, `nvoptixa.dll` (almost certainly coincidental) |
| `0x90de` | **0** | — |
| `0xa0de` | 3 | `nvgpucomp32/64.dll`, `nvtileirasa64.dll` (compiler-internal constant, not an ioctl) |

The raw 4-byte patterns *do* occur in 32 binaries (counts of 1–23), but never in a consistent
operand encoding — i.e. **no evidence the GL/CUDA/NVAPI user-mode stack issues the KMD's special
ioctls**; those codes are reached by other clients (or internal paths). Doc 04's table therefore
stays a *KMD-side* map, and the user-mode↔KMD link remains the documented
`NV_ESC_*`/RM-control path (open-source `nv_ioctl_numbers.h`), not these constants.

## 3. NvApp assets — inspected, not just inventoried

`NvApp/` + `NvApp.MessageBus/`: **597 files, 534,731,259 B (511 MB)**. The mass is the bundled
Chromium/CEF runtime and its dependency stack, not driver code:

| type | files | | largest | size |
|---|---|---|---|---|
| 58 `.pak` + 89 `.json` + 86 `.png` + 64 `.txt` + 63 `.html` + 52 `.svg` + 33 `.webp` + 31 `.js` + 30 `.htm` + 8 `.woff2` | 514 | | `NvApp/CEF/libcef.dll` | 209,836,656 |
| 50 `.dll`, 7 `.exe` | 57 | | `dxcompiler.dll` | 20,050,544 |
| | | | Overlay `ShareServer.dll` | 13,101,168 |
| | | | `icudtl.dat` | 10,468,208 |

`libcef.dll` + `dxcompiler.dll` + `d3dcompiler_47.dll` + `libcrypto-3-arm64.dll` + `libGLESv2.dll`
account for ~250 MB of the 511 MB; the overlay plugins (`ShareServer`, `NvCamera`) and
`MessageBus.dll` (`NvApp.MessageBus`, 7.5 MB) are the GPU-facing parts.

Text content scan (all `.json/.js/.txt/.conf/.html`):

- URLs are **license/legal/identity**, not endpoints: `opensource.org` ×151, `spdx.org` ×120,
  `fsf.org` ×119, `jamsadr.com` ×150 (binding-arbitration clause), NVIDIA privacy-policy /
  privacy-center ×119,`g-assist` ×31. No telemetry endpoints (contrast `NvTelemetry.json`, doc 11 §3).
- **`password`/`accessToken` appear as field names** (46/44 occurrences, all inside minified JS —
  normal for a Chromium app shell), **and one live-looking shipped token**:
  `NvApp/www/assets/config/config.json` contains `"accessToken": "<86-char base64 value>"`.
  Same class of artefact as the NvTelemetry token (doc 11 §3): a build-time token shipped in the
  package. Value truncated here; reproducible with the grep recorded in §3's command.

Consequences: (a) NvApp is a Chromium app whose GPU relevance is the overlay/ShareServer plugins and
its bundled GLES/DX compilers — no driver logic; (b) the two shipped tokens (NvTelemetry +
NvApp config) are the complete story of "credentials in the package", both Windows-side; nothing
comparable exists in the Linux `.run` (its closed components are libraries, not this app shell).

## 4. Limits

- Six of the tables' 82 function pointers are enumerated; the bodies behind them are not
  decompiled (see §1). Two-level dispatch IDs are recorded as observed immediates; their *meaning*
  (version? ABI revision?) is inferred, not proven.
- The ioctl-constant scan is exhaustive over the 152 `Display.Driver` binaries but only for the
  three KMD codes; other user→kernel codes were not scanned (they are in the open-source headers).