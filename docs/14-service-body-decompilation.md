# Decompiled service bodies — NvCli* exports and gpucomp's GLSPIRVC table

Date: 2026-12-09. Closes the "table bodies not decompiled" tail of doc 06 §6's compiler row.
Windows side: all nine `NvCli*` exports of `nvvma64.dll` (65,814,760 B, ARM64) decompiled with zword.
Linux side: all 13 slots of gpucomp's GLSPIRVC table (`0x79fa8a0`) decompiled with objdump
(function extents, call sets, referenced strings).

## 1. Windows `nvvma64.dll` — the compile API's nine entry points

Common prologue seen in the three real compile paths (`sub_180001000`/`sub_180001020` = init/teardown,
`sub_1800a31e8` + `sub_1800a3240` = the shared compile core):

| export | pseudocode | calls | role from the code |
|---|---|---|---|
| `NvCliCompileBitcode` | 419 lines / 14.5 KB | 57 | full pipeline: struct params, shares core `sub_1800a31e8`/`sub_1800a3240` + `sub_181937f20` (the big back-end, 290 MB deep) |
| `NvCliCompileSource` | 598 lines / 14.7 KB | 89 | widest path — source text in, same core |
| `NvCliCompileProgram` | 115 lines / 5.2 KB | 16 | compile-from-existing-program (smallest real path) |
| `NvCliLinkBitcode` | 241 lines / 11.1 KB | 32 | linker; shares `sub_1803e59e8` with `NvCliQueryBinaryType` |
| `NvCliQueryBinaryType` | 87 lines / 3.4 KB | 13 | classifies a produced binary |
| `NvCliCompileLogFree` | 4 lines | 1 | thin wrapper → `sub_1800a3fd8` |
| `NvCliCompiledProgramFree` | 4 lines | 1 | same wrapper → `sub_1800a3fd8` (zword prints the previous export's name in its header — a naming artefact of the stripped import; the call set is identical) |
| `NvCliFreeBuffer` | 12 lines | 2 | null-guard, deref, `sub_1800aa430` free |
| `NvCliGetBufferData` | 12 lines | 0 | pure accessor: `return x0->field_0; if (x1) *x1 = x0->field_8;` |

So the whole user-facing compile surface is **three compile paths + one linker + one query + three
tiny resource helpers**, all funnelling into two shared core functions. This is the Windows spelling
of the same shape as the Linux tag tables (doc 12/13): compile → link → query → free.

## 2. gpucomp — the GLSPIRVC table's 13 slots

Per-slot function extents, call sets and string references (x86-64, `objdump`):

| slot | addr | insns | #calls | notes |
|---|---|---|---|---|
| 1 | `0x55a190` | 51 | 1 | tiny wrapper (consts `0x1000`, `-89`) |
| 2 | `0x55a2d0` | 136 | 6 | |
| 3 | `0x55d510` | 167 | 10 | includes `0xd4ad0`, `0xcd470` — crosses clusters |
| 4 | `0x55aa90` | 71 | 4 | |
| 5 | `0x55ac20` | 236 | 21 | |
| 6 | `0x55b770` | 129 | 21 | same call set as slot 5 (`0x5e0ef0`, `0x1240570`, `0x502e30`, …) |
| 7 | `0x55ac10` | — | — | **not a function**: bytes are `c3 66 2e 0f 1f 84 00 …` = `ret` + 11-byte NOP + 5-byte NOP, i.e. the inter-function padding gap. Table slot is 12 functions + 1 gap pointer (or the table is shorter than 13 and I read into adjacent data — recorded, not resolved) |
| 8 | `0x55bd90` | 305 | 25 | **the pass driver** |
| 9 | `0x55b030` | 22 | 1 | |
| 10 | `0x55b090` | 36 | 2 | → `0x4ad80`, `0x480ebe0` |
| 11 | `0x55b0a0` | 33 | 2 | same pair |
| 12 | `0x55b0b0` | 30 | 2 | same pair |

**The strings referenced from this whole `0x55xxxx` cluster are exactly five:**

```
GLV Run NVVM SOLID Passes
GLV Run Post-Lower Passes
GLV StdLib Linking
__CUDA_ARCH
__CUDA_FTZ
```

i.e. this table is the **GL (→Vulkan/SPIR-V) compiler pipeline**: a stage driver that runs
"NVVM SOLID" passes, then post-lowering passes, then links a standard library, with CUDA
predefined macros injected (`__CUDA_ARCH`, `__CUDA_FTZ`). Slots 10–12 are near-identical small
functions sharing a pair of call targets — the per-stage wrappers around the same helper.

**Cross-checks that did *not* match, and are recorded as negatives:** none of the 13 bodies
references the SPIR-V magic number `0x07230203` as an immediate, and none contains an inline
`spv`/`SPIRV` string — the magic is presumably in data tables rather than in these wrappers.

## 3. What this closes, and the honest remainder

- Closed by this pass: the nine `NvCli*` export bodies (Windows) and the GLSPIRVC table's 12 real
  function bodies + the 7th-slot anomaly (Linux) — including the internal pass pipeline names.
- Still open, stated plainly: the bodies behind the **other five** gpucomp tables (doc 13 §1:
  15 + 13 + 16 + 14 entries at `0x79fa7d0`, `0x79fa7e0`, `0x79fa860`, `0x79fa920`, `0x79fab00`,
  in clusters `0x512xxx`, `0x515xxx`, `0x55xxxx`, `0x166xxxx`, `0x366xxxx`) — ~65 further functions,
  same method, not yet run; and the ~5 GB of remaining closed code across the 409 classified
  binaries. With this method (objdump extent + call-set + string-refs) the per-table cost is
  seconds; the constraint is reviewer value, not tooling.