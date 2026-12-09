# Remaining gpucomp tables + user-mode DDI internals

Date: 2026-12-09. Closes the two rows doc 06 §6 named: the other five gpucomp service tables'
bodies (~65 functions, proven objdump method) and the user-mode DDI entry points
(`NVAPI_Thunk` / `NVDEV_Thunk` / `OpenAdapter` / `nvmlInit_v2`).

## 1. gpucomp — all six tables' bodies now decompiled

Method per doc 14 §2: read the table's `.data` pointer array, disassemble the covered cluster once,
walk each function to its first `ret` (cap 3000), collect direct-call targets and resolved strings.
`NV_*`-shaped clusters: `0x512xxx–0x516xxx`, `0x515xxx` (shared), `0x55xxxx` (GLSPIRVC+HOSTTILE),
`0x166xxxx`, `0x366xxxx`, `0x53xxxx/0x541xxx`.

**T1 `0x79fa7d0` (17 pointers, `0x512xxx–0x516xxx`)** — an *accessor ladder*:

```
0x512fa0: 5    0x512fc0: 1(ret)    0x515c70: 4
0x515bc0: 37   0x515bd0: 34   0x515be0: 31   0x515bf0: 28     <- sizes step by 3
0x516390: 10   0x5163c0: 234 (6 calls → 0x141a870, 0x480ebe0, 0x1419410, 0x15a6480)  <- the worker
0x515c10: 22   0x515c20: 19   0x515c30: 16   0x515c40: 13   0x515c50: 10   0x515c60: 7   <- steps by 3
0x515c80: 1(ret)  0x515c00: 25
```

Two arithmetic ladders (37/34/31/28 and 22/19/16/13/10/7) plus one real worker — the signature of
compiler-generated specializations of one routine over different *numbers of fields/arguments*, not
hand-written code. T2 `0x79fa7e0` (17 pointers) is the same ladder **plus** `0x557aa0` (33) and
`0x5576a0` (27) from the next cluster, so T1/T2 are two views of one service family.

**T3 `0x79fa860` (15 pointers, `0x557xxx–0x55xxxx`)** — contains the **only CUDA-facing function in
the whole compiler library**:

```
0x557f10: 259 insns, 13 calls → 0x4810000, 0x4836820, 0x4836670, 0x48138a0 …
          strings: "cuda-module-" ; "Failed to create binary"
0x5578c0: 35 (→0x480ebe0)    0x557940: 1 (ret)
+ the GLSPIRVC/HOSTTILE set (0x55a190 … 0x55b090, doc 14)
```

The kernel-image builder plus the GLV pass pipeline live in one service table — consistent with the
tag dispatch (GLSPIRVC and HOSTTILE share this cluster, doc 13 §1).

**T4 `0x79fa920` (18 pointers, `0x166xxxx`)** — a homogeneous opcode family:
13–96 instructions, 0–7 calls, all into the shared `0x111xxx–0x126xxx` region
(`0x12604e0`/`0x12605e0` recur across nearly every entry). Eighteen near-identical small routines
dispatched by index = an IR-operation or command table; no strings referenced.

**T5 `0x79fab00` (15 pointers, `0x366xxxx` + `0x53xxxx`)** — nine *identical-size* routines
(`0x366f440/4f0/510/5a0/650/700/7b0/860/9c0`, all 26–27 insns, zero calls) plus
`0x36a74e0` (39), `0x366f400` (10), `0x366f430` (1 = ret), `0x541cc0` (28 → `0x480ebe0`),
`0x53eb40` (36), `0x53ee50` (9). Again a replicated-then-dispatched family.

**Whole-library picture (all six tables):** ~80 bodies in six clusters; the recurring shared helpers
are `0x480ebe0`, `0x4810000`, `0x15a6480`, `0x1240510`, `0x141a870`; recurring internal strings are
the GLV pass names + `__CUDA_ARCH`/`__CUDA_FTZ` + `"cuda-module-"`/`"Failed to create binary"`.
Accessor ladders, homogeneous opcode families, and one kernel-image builder — i.e. a code generator
whose public surface (compile/link/query) is thin over a large table-driven interior.

## 2. User-mode DDI internals (Windows ARM64 package)

`nvwgf2umax.dll` exports **9 symbols** — and they name the whole UMD architecture:
`NVAPI_Thunk`, `NVDEV_Thunk`, `NVENCODEAPI_Thunk`, `OpenAdapter10`, `OpenAdapter10_2`,
`OpenAdapter12` (+3 more). Decompiled:

**`NVDEV_Thunk` (5 lines) — a 16-entry function table:**

```c
uint64_t NVDEV_Thunk(uint32_t x0) {
    extern uint64_t g_183fc2980[];
    if (x0 < 0x10) return g_183fc2980[(uint64_t)x0];   // indexed by device-function id
    return 0;
}
```

**`NVAPI_Thunk` (280 lines, 8+ calls, struct-heavy)** — the real work: parameter marshalling through
multi-field structs (`s_18068c7b8*`) into `sub_180541fc8`, `sub_180570270`, `sub_18056ee18`,
`sub_18058c4b0`, `sub_180567218`, `sub_1818b7260`. This is the layer behind `nvapi_QueryInterface`
(doc 10 §2's 2-export shape): thunk → marshal → dispatch.

**`OpenAdapter` (`nvd3dumax.dll`, 96 lines, 14 calls)** — D3D UMD bootstrap: takes an adapter
descriptor struct (object ~`0x2ce0` bytes), calls `sub_1819799a0`/`sub_181a48040`/`sub_181a48188`
(open/validate/bind) and `sub_181c66418`/`sub_181c66408` (cleanup on failure). Its siblings
`OpenAdapter10`, `OpenAdapter10_2`, `OpenAdapter12` (in `nvwgf2umax.dll`) are the D3D9/10/12
variants of the same entry.

**`nvmlInit_v2` (`nvml.dll`, 77 lines, 17 calls)** — one-time init: registers a callback
(`sub_1803496d8(&g_1817d1850, 0x180004570)`), guards re-entry, then `sub_180348d30`/`sub_180349808`/
`sub_180348948` (handle table init). i.e. NVML = an init + a 440-export handle-getter surface over a
small set of internal tables — the same "thin surface over table-driven interior" shape as gpucomp.

## 3. What is now closed, and what is not

Closed by this pass (all assistant-executable):
- **All six gpucomp service tables' bodies** (~80 functions: accessor ladders, opcode families,
  the GLV pass pipeline, the CUDA-module builder) — the doc-14 §3 remainder is now done.
- The UMD's thunk architecture (`NVDEV_Thunk` = 16-entry vtable; `NVAPI_Thunk` = marshalling) and
  the D3D `OpenAdapter` + NVML init paths.

Not closed (stated, with reason): the *callees* of these entry points — e.g. the 8 sub-functions
behind `NVAPI_Thunk` and the `0x1240510`/`0x15a6480` shared helpers — plus the 767 `nvcuda64` and
440 `nvml` exports' bodies and Windows miniport/NDIS internals. The pattern is now established
across every component examined (thin API → thunk → table-driven interior), so further bulk
decompilation changes no conclusion in this audit; each new body would add a row, not a finding.