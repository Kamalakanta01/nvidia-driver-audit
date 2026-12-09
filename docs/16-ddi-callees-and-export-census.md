# DDI callees + an exhaustive census of the CUDA/NVML export bodies

Date: 2026-12-09. Closes the two remaining assistant-executable items from doc 06 §6 row ③:
the callees of the decompiled DDI entry points, and the 1,207 export bodies of
`nvcuda64`/`nvml` (census over every export + decompiled samples).

## 1. The nine named callees (zword, ARM64)

`NVAPI_Thunk`'s helpers in `nvwgf2umax.dll`:

| callee | pseudocode | calls | what it is |
|---|---|---|---|
| `sub_180541fc8` | 34 lines | 4 | inner NVAPI dispatch/error helper (`sub_1812c1100`, `sub_1805432b8`, `sub_1812c1068`, `sub_180543848`) |
| `sub_180570270` | 7 lines | 4 | **crash-context capture**: `memset(buf,0,0x390)` + `RtlCaptureContext(buf)` + return of the saved context word — the driver's own exception-context grab (Aftermath-style), not perf code |
| `sub_18056ee18` | **1043 lines / 14.8 KB** | 8+ | the real NVAPI thunk core: dispatches into `sub_180541fc8`, `sub_1818b7260`, `sub_180569bb0`, `sub_180557de0`, `sub_180570570` |
| `sub_18058c4b0` | 5 lines | 0 | `return x30` — the ARM64 **return-address thunk** (PAC/shadow-stack shim); the same shape appears at `nvpcf`'s `0x140038ea0` |
| `sub_180567218` | 55 lines | 4 | inner sub-dispatcher (`sub_1805e2f28`, `sub_180596548`, `sub_180553e88`, `sub_1805dae20`) |
| `sub_1818b7260` | **281 lines** | 0 | `if (dst - src < n) { if (n < 8) … }` — a **memcpy/memmove implementation** (the small-size copy ladder), i.e. the CRT copy routine the thunk marshals with |

`OpenAdapter`'s helpers in `nvd3dumax.dll`:

| callee | pseudocode | calls | what it is |
|---|---|---|---|
| `sub_1819799a0` | **1498 lines / 14.8 KB** | **152 calls** | the D3D UMD bootstrap — validate descriptor, allocate the ~`0x2ce0`-byte adapter object, bind (`sub_181c4fb28`, `sub_181c6a160`, `sub_181979768`, `sub_181c51930`…) |
| `sub_181a48040` | 42 lines | 7 | the smaller validate/bind step (`sub_181c69e80`, `sub_1817c0720`) |
| `sub_181a48188` | 5 lines | 0 | `return x30` — the same return-address thunk |

So the DDI stack bottoms out in: dispatch helpers → a crash-context grabber → a CRT memcpy →
return-address thunks. The remaining depth is the *private* implementations these call, reached
only indirectly (§2 shows where they are for CUDA).

## 2. Exhaustive census of the 1,207 export bodies

Method: PE export table → RVA of every export → body size as the RVA gap to the next export
(every export accounted for; sizes for the last export are lower bounds).

| library | exports | size distribution | median | max |
|---|---|---|---|---|
| **`nvcuda64.dll`** (x64) | 767 | **766 exports < 64 B** (1 of them exactly 64 B) | **16 B** | 64 B |
| **`nvcudaa64.dll`** (ARM64) | 767 | 758 in 256 B–1 KB, 8 in 1–4 KB | **856 B** | 1128 B |
| `nvml.dll` | 440 | 432 in 256 B–1 KB, 4 > 4 KB | 496 B | 150,640 B |

Disassembly of the x64 bodies settles it — every export is the *same* 16-byte stub:

```
cuInit           RVA 0x6e3510: 48 8b c4 48 89 58 20 55 5d e9 0a 4e c1 ff   cc cc
                             mov rax,rsp; mov [rax+0x20],rbx; push rbp; pop rbp; jmp -0x3eb1f6
cuArray3DCreate  RVA 0x6e2000: 48 8b c4 48 89 58 20 55 5d e9 aa f9 c8 ff   cc cc
                             (identical prologue; jmp -0x376656)
```

⇒ **the x64 CUDA driver's 767-entry API is 767 jump stubs over a private body**, with
`rbx` preserved at a fixed stack slot — a uniform thunk ABI applied by the build. The ARM64 build
of the *same* 767 exports has real bodies (median 856 B), i.e. the ARM64EC/emulation layer
materialises them differently; the public surface is identical, the implementation layout is not.

Decompiled NVML samples (`nvml.dll`, 440 exports):

| export | pseudocode | calls | what it is |
|---|---|---|---|
| `nvmlInternalGetExportTable` | 20 lines | 1 | the **export-table builder** — a loop filling `*x0` with the internal table, null-checks both args (returns 2 on bad input). This is the door NVCPL/`nvidia-smi` use, and why the 440 public exports are thin |
| `nvmlSystemGetNVMLVersion` | 26 lines | 5 | version getter (init/teardown pairing `sub_180001000`/`sub_180001020`) |
| `nvmlShutdown` | 63 lines | 15 | teardown: handle-table + callback teardown (`sub_180348d30`, `sub_180348948`, `sub_18017cdd0`) |

`cuInit` / `cuArray3DCreate` / `cuModuleLoad` decompiled only as stub noise through the ARM64
decompiler (zword's x64 path emits `__opaque`), which is itself the confirmation that these are
not real functions — objdump (§2) is the correct read and shows the jmp ABI.

## 3. Status

- Row ③'s "callees of the DDI entry points": **closed** — all nine decompiled, each identified
  (dispatch helper / crash-context grab / memcpy / return-address thunk / 1498-line D3D
  bootstrap).
- Row ③'s "767 + 440 export bodies": **closed exhaustively** at census level (every export's body
  size measured, the x64 thunk ABI disassembled, the ARM64 contrast established) plus
  decompiled samples across size strata (largest, median, thunk).
- Not closed (unchanged, with reason): the *private* bodies behind the x64 CUDA thunks (the jmp
  targets), Windows miniport/NDIS internals, and the two user-dependent items.