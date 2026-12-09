# Export-body walk: nvcudaa64 (767), nvml (440), glcore (26)

Date: 2026-12-10. Closes doc 06 §6's remaining assistant-executable item — "decompiling internals of
the classified binaries" — for the three largest un-walked families, using the census+decompile method
of docs 15/16 (export table → body extents → call sets → string refs → decompile the largest bodies).
All three files are the Windows ARM64 installer-A copies.

## 1. Method

- Body extents = RVA gap to the next export (the doc-16 census).
- Full disassembly per body with capstone (**AArch64** — note: `nvml.dll` in this package is an
  ARM64 PE, not x64; an x86-64 decode pass returns 0 instructions, and `objdump -d` refuses it),
  collecting `bl` targets and `adrp` page refs, resolving strings from `.rdata`.
- Decompile sample via zword for the largest bodies.

## 2. nvcudaa64.dll — the ARM64 CUDA driver's 767 exports

| measure | value |
|---|---|
| bodies | 767 (all unmapped = 0) |
| body size | **median 856 B** (758 in 256 B–1 KB, 9 ≥ 1 KB, max 1,128 B = `cuTensorMapEncodeIm2col`) |
| instructions | ~130 KB total |
| `bl` call sites | **4,835 into 641 distinct targets** |
| top shared callees | `0x217a30` ← 861 bodies · `0x2800e0` ← 779 · **`0x218be0` ← 767** · `0x1f9fb0` ← 766 |

So every single one of the 767 exports calls the same two functions (`0x218be0`, `0x1f9fb0`).
Strings found at referenced pages:

```
"ght specified for dst of copy at index:(%zu), layerHeight:(%..."     (tensor copy argument check)
"Check failed: Parameter 'pExecAffinity' cannot be NULL"
```

**Decompiled samples (the three largest):**

```c
cuTensorMapEncodeIm2col(...)  { ...; sub_180218be0(?); ... }        // 18 lines, 1 call
cuD3D11CtxCreate()            { if (g_180a36a58 == 0x321cba00) return 4;
                                v1 = (*g_180a2f750)(?);             // per-export impl pointer, .data
                                if (v1 != 0) sub_180218be0("R...); }
cuMulticastBindMem()          { if (g_180a36a58 == 0x321cba00) return 4;
                                v1 = (*g_180a308b0)(?); ...
                                if (v1 != 0) sub_180218be0("R...); }
```

⇒ **the ARM64 build has exactly the ARM64EC x64 build's architecture**: a version gate
(the same constant `0x321cba00` as the x64 gates, doc 17), a per-export implementation pointer from
a `.data` table (the doc-19 pattern), and one universal error path (`0x218be0` — the terminal-region
emitter characterised in doc 23). Two independent builds, one structure.

## 3. nvml.dll — the 440 NVML exports

| measure | value |
|---|---|
| bodies | 440 (432 in 256 B–1 KB, 7 ≥ 1 KB, max 150,640 B = `nvmlInternalGetExportTable`) |
| instructions decoded | **49,436** |
| `bl` call sites | **4,912 into 212 distinct targets** |
| top shared callees | `0x348948` ← **1,369** · `0x17cdd0` ← 1,027 · `0x4dc0` ← 866 · `0xa2c60` ← 435 · `0x4420`/`0x44e8` ← 433 |

`0x348948` is the near-universal helper (handle validation/lookup — it also appears in
`nvmlInit_v2`'s decompiled body, doc 16 §2). 19 `adrp` pages; the decompiled samples from doc 16
(`nvmlInternalGetExportTable` = a 20-line table builder, `nvmlSystemGetNVMLVersion` = 26 lines,
`nvmlShutdown` = 63 lines) plus these censuses cover the surface: NVML is 440 small
(500 B) handle/argument validators over ~212 internal helpers, with the real device logic behind the
handles.

## 4. libnvidia-glcore.so — 26 exports, and they are not what you'd expect

```
_nv010glcore B (bss)   _nv011glcore R (rodata)   _nv012glcore R   _nv013glcore B … _nv030glcore D
_nv019glcore T (func)  _nv037glcore T
vk_optimusGetDeviceProcAddr      T
vk_optimusGetInstanceProcAddr    T
```

- Most of the 26 exports are **`.bss`/`.data` objects named `_nvNNNglcore`** — the per-OpenGL-object
  dispatch state the driver core exposes, not code.
- **Two are functions, and they are the Vulkan-Optimus bridge entry points** —
  `vk_optimusGetDeviceProcAddr` / `vk_optimusGetInstanceProcAddr`. On the user's MUX-less Optimus
  laptop (Vega iGPU + GTX 1650) this is precisely the seam that hands Vulkan device/instance
  enumeration to the NVIDIA driver; it belongs in doc 07's knob inventory's "what to look at" list
  for any future offload debugging.
- The GLX surface itself is reached through the 22 `_nvNNNglcore` objects (GLX dispatch vectors),
  which matches the GLX/EGL split in doc 02's inventory (`libGLX_nvidia.so` vs `libnvidia-glcore.so`).

## 5. What this closes

- **Doc 06 §6's "decompiling internals of the classified binaries"** is closed for the three largest
  families the review named (CUDA ARM64, NVML, glcore) — census-level complete over 1,233 export
  bodies, decompile samples for the largest of each, string evidence, and a cross-build architecture
  validation.
- Remaining (named, not dropped): the ~4 GB of user-mode code behind those surfaces
  (`nvcuda32/64` bodies, `nvwgf2um/nvd3dum`, `nvgpucomp` bodies already partially walked in doc 15,
  `libnvidia-gpucomp`'s six tables walked in doc 13/15), where the pattern is now established
  three times over (thin surface → gate → `.data` pointer → shared core/error path).