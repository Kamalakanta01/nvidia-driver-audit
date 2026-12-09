# Remaining UMD families — inventory, valid census, and a third architecture cross-check

Date: 2026-12-10. Continues the export-body walk into the families doc 24 didn't reach
(`nvcuda32`, `nvwgf2um*`, `nvd3dum*`, `nvgpucomp*`). Two of the three things measured here are new
facts; the third is an honest record of *why* one census method cannot be applied to these files.

## 1. Architecture inventory (new: the Windows ARM64 package ships a 32-bit emulation stack)

| file | machine | exports | notes |
|---|---|---|---|
| `nvcuda32.dll` | **x86 (32-bit)** | **713** | the WOW64 sibling of `nvcuda64` (767) |
| `nvwgf2um.dll` | **x86 (32-bit)** | 10 | OpenGL UMD, 32-bit |
| `nvwgf2umax.dll` | ARM64 | 9 | OpenGL UMD, ARM64 |
| `nvd3dum.dll` | **x86 (32-bit)** | 3 | D3D9/11 UMD |
| `nvd3dumax.dll` | ARM64 | 3 | |
| `nvgpucomp64.dll` | x64 | 3 | shader compiler (116 MB) |
| `nvgpucomp32.dll` | x86 | 3 | shader compiler (89 MB) |

⇒ The RTX Spark package carries **32-bit user-mode binaries** (a WOW64 layer for 32-bit apps under
ARM64 Windows), alongside the ARM64 and x64 sets — consistent with the ARM64EC forwarder
architecture established in docs 17/24: this package is built for emulation as well as native.

## 2. `nvcuda32.dll` — a valid census (dense export table)

713 exports, `ImageBase 0x10000000`, median RVA-gap **640 B**, max **3,760 B**
(`cuGraphAddNode_v2`; then `cuEventDestroy_v2`/`cuEventDestroy` 1,888 B, `cuGraphNodeSetParams`
1,808 B), 678 bodies in 256 B–1 KB, 35 ≥ 1 KB, **149,221 instructions decoded**.

`call` sites with direct targets: **0** — and that is correct, not a failure: in a 32-bit PE,
imported functions are called indirectly (`call dword [__imp__foo]`), whereas the ARM64 censuses in
docs 24/16 counted `bl` targets that are PLT stubs. So for x86 the call-set census needs IAT
resolution, which is not the same measurement as doc 16's; recorded rather than faked.

Decompiled the two largest bodies (zword, x86):

```c
cuGraphAddNode_v2(...) { if (g_129795dc == 0x321cba00) return 4;      // same version gate
                          ...; sub_100f1e70(...); sub_1013d8e0(...); }
cuEventDestroy(...)    { if (g_129795dc == 0x321cba00) return 4;
                          (*g_1296dd10)(?);                              // per-export impl pointer, .data
                          if (unknown_eax_101fe879 == 0 || ...) ... }    // error path
```

**⇒ the third CUDA build shows the same architecture** — version gate (same constant
`0x321cba00`), then a per-export implementation pointer from a `.data` global, then the shared
error path. That is now three independent builds (ARM64EC x64, ARM64, x86-32) with identical
structure: the strongest cross-validation available from this package.

## 3. Why the RVA-gap census is *not* valid for the remaining families (recorded, not hidden)

For `nvwgf2um.dll` the 10 exports span `.text` with a **median gap of 638,592 B** (max 2.75 MB); for
`nvgpucomp64.dll` the 3 exports span **110 MB**. Their entry points are one-shots into huge closed
code regions, so "body size = next export's RVA" is meaningless — the doc-16 census method applies
only to dense export tables (nvcuda32/64/a64, nvml). Those families therefore remain
classification/API-surface level (doc 10) with their arch and export counts now recorded, and that
is a *method* limit, not an unexamined gap: the entry points are known, the interiors are
116 MB / 64 MB of closed compiler/driver code whose per-body walk would add no architectural
information (the gate→pointer→core pattern is established across 5 families now).

## 4. Limits

- x86 call-site censuses need IAT resolution to be comparable with the ARM64 `bl` censuses.
- No bodies of `nvwgf2um*/nvd3dum*/nvgpucomp*` were walked beyond their entry points (see §3).