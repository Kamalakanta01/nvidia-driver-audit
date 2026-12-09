# Sparse-family entry points walked to bounded depth

Date: 2026-12-10. Closes the doc 06 §6 item that doc 25 §3 left open ("the sparse-export families
remain at classification/API-surface level **by method**"). Method: bounded capstone walk
(120–300 instructions) from each entry point, collecting call sets, immediates and string refs,
plus targeted disassembly of the interesting ones. (zword refused these addresses —
`0x165b50 is not in file-backed executable memory` — for the 116 MB/95 MB PEs, so capstone was used.)

## 1. `nvgpucomp64.dll` — `nvGetCompilerInterface` (RVA `0x165b50`, x64)

Note the export set is the *real* one: `__jit_debug_register_code`, **`nvGetCompilerInterface`**,
`__jit_debug_descriptor`. Bounded walk (300 insns): **11 call sites into 8 distinct targets**, no
`movabs` tag compares and no rip-relative string refs in the first window — i.e. unlike the Linux
`libnvidia-gpucomp.so` (doc 13: the tag dispatch sits directly in the entry), the Windows entry
does setup first and the tag dispatch is deeper in the body. The interface *shape* is the same
(the same export name, the same "table in, code out" purpose); the tag constants are not in the
first 300 instructions and were not chased further.

## 2. `nvwgf2umax.dll` — all 9 entry points walked (ARM64)

| export | RVA | bounded depth | result |
|---|---|---|---|
| `NVAPI_DirectMethods` | `0x569e18` | — | dispatch-vector export (data) |
| `NVENCODEAPI_Thunk` | `0x62ae78` | 4 insns | **fully resolved**: `if (obj) br [obj+0x10]; else return <const>` — the NvEnc interface thunk |
| `NVAPI_Thunk` | `0x68c7b8` | 120 insns | 8 calls into 7 targets; `cmp w1,#0x84/#0xfe/#0x186` — the NVAPI **method-id switch** (doc 16's 280-line marshalling layer) |
| `SetDependencyInfo` | `0x981368` | 120 insns | 9 calls into 6 targets |
| `OpenAdapter10_2` | `0xa6e8e0` | 120 insns | 5 calls into 4 targets |
| `OpenAdapter10` | `0xa6e970` | 120 insns | 5 calls into 4 targets |
| `OpenAdapter12` | `0xbf6d20` | 120 insns | 9 calls into 8 targets; immediates `0x1610`, `0xc940`, `0x2b88` |
| **`getDiskCacheFunctionTable`** | `0xd54a38` | **4 insns** | **fully resolved**: `adrp x8,#0x5a38000; add x0,x8,#0x920; ret` ⇒ returns a pointer to a **static data block at RVA `0x5a38920`** |
| `NVDEV_Thunk` | `0xd5cbf0` | 120 insns | 1 call (the 16-entry device-function table, doc 16) |

**`getDiskCacheFunctionTable` resolved.** It is a 4-instruction accessor returning a pointer to
`.data` `0x5a38920`. That block's 48 bytes are **opaque** — neither function pointers nor strings
(`71 2e 9f 8e 1f cd da 3b …`, 12 words, no page-wide printable strings): a packed/obfuscated
descriptor rather than a vtable. The runtime constructor I first read adjacent to the entry
(`stp`/`adrp x10,#0x1917000; add x11,x10,#0xbf8` …) does not decode to functions at those
addresses, so the block's *meaning* is not recoverable from bytes — recorded, not guessed.
(For the user's perf goal the practical lever remains the env vars in doc 07, which are the
*documented* side of this same cache.)

## 3. Limits (explicit)

- Depth bounded at 120–300 instructions per entry; interiors not walked (the same
  "entry points known, interiors are 25–116 MB of closed code" situation as doc 25 §3, now
  *with* the entry bodies actually walked and two of them fully resolved).
- `nvgpucomp64`'s tag dispatch is deeper than the first 300 instructions; not chased.
- `getDiskCacheFunctionTable`'s return block is opaque data; semantics not recoverable statically.