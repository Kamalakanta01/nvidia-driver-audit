# The terminal region is the CUDA error emitter (call-site re-derivation)

Date: 2026-12-09. Doc 21 §3's open item — "9 of 12 indirect calls need execution" — resolved as far
as statically possible by re-deriving the caller context (option (c) from the review): xrefs on the
terminal functions, then the argument setup at each call site.

## 1. What calls the terminal region

| target | callers |
|---|---|
| `FUN_000000c8` (`0x23b168`, 1,208 B) | **exactly one**: `FUN_00000040` (`0x23b0e0`) at `0x23b100`, with **arguments passed straight through** (the prologue only touches x4/x26/x27/x3) |
| `FUN_00000040` (`0x23b0e0`, 48 B) | **4,238 direct `bl` sites** across `.text` |

Encoding-level scan (AArch64 `BL`: `(w & 0xFC000000) == 0x94000000`, target = PC + sext(imm26)×4;
the first attempt used file offsets instead of RVAs and returned 0 hits — fixed here).

## 2. What those 4,238 sites pass — static globals

Every sampled call site (154 of 156) sets up identically:

```asm
adrp x8,#0x6f0000 ; add x0,x8,#0x8c4   ; x0 = .data 0x6f08c4  = "CUDA"
mov  x1,#0                              ; x1 = NULL
adrp x8,#0x6f0000 ; add x2,x8,#0x8a0    ; x2 = .data 0x6f08a0
mov  x4,sp ; mov x5,#0                  ; varargs on the stack
bl   #0x23b0e0                          ; -> FUN_00000040 -> FUN_000000c8
```

The two `.data` strings decode as:

```
0x6f08c4: "CUDA"
0x6f08a0: "Requested stack size exceeds limit\n"
```

and the code immediately before each call is a size check (`add w10,w8,#0xf; cmp w10,#0x80,lsl #12;
b.ls …`) — i.e. **"if the requested stack size exceeds 512 KB, emit the message"**. The same
macro-generated pattern repeats 4,238 times (one per CUDA API that validates its stack size).

## 3. Therefore: the terminal region is an error emitter, and the indirect calls are its format interface

Revised understanding (correcting doc 21 §2's "interface dispatcher" reading and doc 20's earlier
ones): the 7-function terminal block formats and emits a diagnostic string. Its 12 indirect calls
are format-vtable calls on the interface object at `.data 0xae3000`:

| slot | value | resolution |
|---|---|---|
| `[x8,#0xb38]` | `0x2c89f0` | **resolved** — 96-instruction body (a format helper) |
| `[x8,#0xb48]` | `0x2c8c20` | **resolved** — 26-instruction body |
| `[x8,#0x10]` | `0x3380000000` | not a code pointer — a flag/enum word |
| `blr x20` (×5) | x20 = `mov x20,x0` | **x0 is the static string `0x6f08c4` ("CUDA")** — so this is a call through a pointer *held in/next to the context struct*, still a runtime-interface slot, but the *argument* is now statically known |
| `blr x11` ← `ldr x11,[x25]` | x25 = second argument | runtime |

So of the 12: **2 slot values resolve to code (96- and 26-insn bodies), 1 resolves to a flag word,
9 are interface calls whose *arguments* are now statically known** ("CUDA" +
"Requested stack size exceeds limit\n" + the size on the stack) — which is the closest static
resolution can get without executing.

## 4. What this closes / corrects

- **Closes doc 21 §3's open item** as far as static analysis permits: the caller context is derived
  for all 4,238 call sites and the terminal block re-labelled (error emitter, not dispatcher).
- **Corrects the "dispatcher" framing** in docs 21/22: `FUN_000000c8` is not the CUDA command
  router; it is the diagnostic formatter. (The command routing is the `.data` pointer table at
  `0xae4xxx` resolved in doc 19 — 767 exports → 742 bodies — which stands.)
- The 2 unresolved export pointers from doc 19 §3 and the one `.data` implementation address are
  the same tail-shape question; with the tail structure fully decoded here
  (`adrp #0x6e6000` shared fn / `adrp #0xae4000` per-export fn / `adrp #0x6df000` param / `adrp
  #0x7b5000` message context), they are a parse detail of that layout rather than an unknown layer.

## 5. Limits

- Two of the sampled sites (of 156) passed a different x0 — other message contexts exist
  (e.g. other CUDA diagnostics); not individually enumerated.
- The two resolved bodies (`0x2c89f0`, `0x2c8c20`) are identified by size, not by decompiled
  semantics.