# Where the static walk terminates — the terminal region's indirect calls

Date: 2026-12-09. The last open layer from doc 19 §3: the indirect (`blr`) callees of the 14
functions in `nvcuda64.dll`'s terminal region `0x23b0e0 … 0x23c520`. This is the honest terminus
of static analysis in this binary — not a skipped step.

## 1. The region does not decode cleanly

Re-decoding the region as AArch64 (capstone):

| measure | value |
|---|---|
| decoded instructions | 1,296 |
| **`udf` (permanently-undefined) encodings** | **187 — 14 %** |
| `blr` sites | 16 |
| direct `bl` sites | 95 |

**Consequence:** doc 18's "14 functions, median 202 B" table for this region was built on a decode
where 1 in 7 instructions is malformed. The function *boundaries* and sizes there are indicative
only; the region is either partly data-in-code, partly reached only via jumps objdump/capstone
don't follow, or the compiler emitted instruction encodings the tool rejects. Everything downstream
of that decode (doc 18 §1's "7 branch targets", doc 19's "14 terminal functions") is therefore
flagged as **weak evidence**, while the *export-level* chain (docs 16/17/19: thunks → gates → tails
→ 742 implementations → shared helpers `0x62a778`×746, `0x23b0e0`×743) is unaffected because it
rests on whole-function decodes that terminated at real `ret`s.

## 2. The 16 indirect calls are mostly runtime-object calls

For each `blr`, I traced the loaded register backwards (through `ldr`/`adrp`/`add` chains):

| outcome | count | detail |
|---|---|---|
| **resolved** (pointer read from a `.data` address derived from `adrp`) | **2 / 16** | both call the **same** target, RVA `0x6293c8` — a **1-instruction stub** (a thunk; census: 1 insn, no calls) |
| unresolved by backward trace | 14 | the loaded value comes from `ldr xN,[xM,#imm]` where `xM` is an **object pointer passed in by the caller** (base registers x8/x9/x27 in the resolvable subset, slots `+0x10`, `+0xb38`, `+0xb48`) |

The slot offsets `0xb38`/`0xb48` (and `0x10`) are fixed interface/vtable slots on an object whose
concrete type is only known at runtime — i.e. these are **interface-method calls**, exactly the
layer that static analysis cannot cross. The two that did resolve were `.data`-table slots of a
different kind (a global pointer object at `0xae3000+`).

So the terminus is structural, not an artefact of effort:

```
… → 742 implementation bodies (median 57 insns)          [doc 19]
    ├── direct bl → shared helpers (0x62a778 ×746, 0x23b0e0 ×743, 0x2ab248 ×693, …)
    │        └── terminal region 0x23b0e0..0x23c520 (14 % udf, partly undecodable)
    │              ├── 95 direct bl  → known helpers
    │              └── 16 blr → 2 resolved (one stub @0x6293c8), 14 runtime-interface calls  ✦ STATIC END
    └── error-string lookup (0x23c478)                     [doc 19 §0]
```

## 3. What this closes

- **Doc 19 §3's "terminal region's 14 functions' indirect callees are not walked" is now answered
  with a number**: of 16 indirect calls, 2 resolve (→ one stub) and 14 are runtime interface calls
  that no static technique can resolve from this binary. The walk terminates here by construction.
- Doc 19 §3's other two loose ends are also now bounded: the "2 unresolved export pointers" were
  from the 765/767 resolution (2/767 = 0.26 %), and the ".data implementation address" is one
  export whose table slot holds data rather than code.
- Corrected in passing: doc 18 §1's reliance on the 14-function table is explicitly downgraded
  (14 % `udf`).

## 4. Remaining open items (with their nature)

1. Runtime resolution of the 14 interface calls — needs execution (a debugger/emulator run of
   `nvcuda64.dll`), not more static work.
2. The partially-undecodable terminal region — would need a tool that handles the compiler's actual
   encodings (Ghidra's AArch64 lifter, which REA provides).
3. Everything else in doc 06 §6's list is either user-dependent (real-game measurement, applying
   live changes) or bulk decompilation of already-characterised components (409 binaries
   classified with API surfaces; the pattern is established).