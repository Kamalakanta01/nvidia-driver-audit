# `nvwgf2umax`'s `NVAPI_Thunk` and `OpenAdapter12` — walked past doc 26's bound

Date: 2026-12-10. Closes the doc 25/26 item "entry interiors beyond bounded depth (120–300
instructions)" for the two entry points with real dispatch behind them. Method: unbounded capstone
walk (no instruction cap) from each entry, then context dumps of the dispatch arms, then a cross-check
against the x86 build's copy of the same export.

## 1. `OpenAdapter12` — doc 26's 120-instruction bound was already the whole function

| export | doc 26 bound | true body size |
|---|---|---|
| `OpenAdapter12` (RVA `0xbf6d20`) | 120 insns, 9 calls | **21 instructions**, ends at `0xbf6d70`, **1 call** (`bl 0x8834e8`) |
| `NVAPI_Thunk` (RVA `0x68c7b8`) | 120 insns | **294 instructions**, ends at `0x68cc4c` |

So the bound truncated `NVAPI_Thunk` by more than half and the "9 calls into 8 targets" for
`OpenAdapter12` in doc 26 was the walk running past the end into the next function — the real body
is 21 instructions with a single call.

## 2. `NVAPI_Thunk`'s dispatch — 3 inline method ids, 8 indirect calls

The body gates on `x0` (`cbnz x0, #0x68cc28` → `bl` at `0x68cc34` with `ldr x8,[x0,#8]`, i.e. an
object-vtable path when a context is passed) and then switches on `w1`:

```asm
0x68c7dc: cmp w1, #0x84 ; b.eq 0x68caa0
0x68c7e4: cmp w1, #0xfe ; b.eq 0x68ca1c
0x68c7ec: cmp w1, #0x186; b.ne 0x68c9f0      ; reject
0x68c7f4: cmp x19, #0
0x68c7f8: ccmp x21, #0x10, #0, ne           ; two-structure guard (x19 and x21)
0x68c7fc: b.ne 0x68c9f0
0x68c800: ldr w8, [x19]                     ; object version/id at +0
0x68c804: cbz w8, 0x68c9f0                  ; must be non-null
0x68c808: ldr x8, [x19, #8]                 ; object pointer at +8
0x68c80c: cbz x8, 0x68c9f0                  ; must be non-null
```

Only **three** method ids are dispatched inline: **`0x84`, `0xfe`, `0x186`**. The other 8 `blr`
sites (`0x68c844/860/974/ca48/ca74/ca90/cacc` — all `blr x9` loaded from object internals, plus
`0x68cc34` = `blr x8` from `x0+8`) are deeper paths reached inside those arms, so the thunk itself
is a **validator + small inline dispatch**, not the full NVAPI marshaller.

### What the two resolved arms do

Both arms share a `0x596b6e0` global index and a per-adapter table at `[x18,#0x58]`, and both walk
an arena free-list chunk:

```asm
; id 0x84 → 0x68caa0        adrp x8,#0x5964000 ; ldr w9,[x8,#0x6e0]     ; global slot index
        ldr x8, [x18, #0x58]               ; per-adapter pointer table
        ldr x8, [x8, w9, uxtw #3]          ; table[index], 8-byte stride
        add x20, x8, #0, lsl #12           ; page-frame number -> virtual page
        ldr x10, [x20, #0x18]              ; free-list head
        cbz x10, 0x68cad4
        ldur x9,  [x10, #-8]               ; next pointer  -> a malloc-style chunk
        ldur w8,  [x10, #-0x10]            ; chunk size
        sub  x0,  x10, w8, uxtw
        blr  x9                            ; deallocator
        str  xzr, [x20, #0x18]             ; pop the free list
```

So id `0x84` is a **resource release / free-list pop** (it retrieves an indexed per-adapter resource,
drains its free list through the chunk at `-0x10`/`-8`, and clears the head). Id `0xfe` is the same
pattern with an extra `ldr x8,[x19,#0x30]` (a second object field), and id `0x186` is the
**guarded object-method dispatch** above (version at `+0`, pointer at `+8`, same `0x596b6e0` index).

The reject arm (`0x68c9f0`) calls `0x58c4b0` (an error/log helper) and `0x567218` with `w4 = 4` —
i.e. a status-4 error return.

### Cross-check in the x86 build

`nvwgf2um.dll`'s `NVAPI_Thunk` (RVA `0x2535a0`) validates the same first id and uses range
subtraction instead of compares:

```asm
mov eax, [rbp+0x10]     ; the method id argument
sub eax, 0x84
sub eax, 0x7a
sub eax, 0x88           ; three range bases, 0x7a / 0x84 / 0x88
```

So the x86 thunk recognizes the same id family (base ids `0x7a`/`0x84`/`0x88`) and the remaining
ids are dispatched by range/table — consistent with the ARM64 build dispatching only the three
heaviest ids inline and forwarding the rest indirectly.

## 3. Limits

- The three ids' NVAPI *names* were not resolved — the ids are read from the thunk's own `w1`
  switch and the x86 range bases, and no local `nvapi.h` was available to name them. Functional
  roles above are decoded from the arms' instructions.
- The 8 indirect `blr` targets inside the arms were not followed one level further (doc 26 §2
  already records the d3d9/d3d11/d3d12/OGL/GL table calls behind them).
- `nvgpucomp64`'s tag dispatch (doc 26 §3) is closed separately in doc 31.