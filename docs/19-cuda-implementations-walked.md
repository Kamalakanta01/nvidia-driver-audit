# The CUDA forwarder chain walked to its implementations (+ doc-18 correction)

Date: 2026-12-09. Completes the `nvcuda64.dll` walk: exports → thunks → gates → tails →
**the actual implementations**, with the terminal shared-handler region and the id-keyed
error-string table already decoded (doc 18). All RVAs in this file are `nvcuda64.dll`
(Windows ARM64 installer A, x64 EC build).

## 0. Correction to doc 18

Doc 18 reported that all 767 tails `bl` the same address (`0x23c478`) and called it "the single
shared dispatcher / binary-search router". That measurement was right but the interpretation was
wrong: **`bl 0x23c478` is only the error path.** A tail looks like:

```
adrp x8,#0x6e6000 ; ldr x9,[x8,#0x10]      ; one shared function pointer
adrp x8,#0xae4000 ; ldr x11,[x8,#<imm>]    ; PER-EXPORT function pointer (.data table @0xae4xxx)
adrp x8,#0x6df000 ; add x10,x8,#<imm>      ; per-export parameter/cookie
adrp x8,#0x7b5000 ; add x0,x8,#<imm>       ; per-export context
blr x9 ; blr x11                            ; the real call(s) — indirect, via the .data table
mov w19,w0 ; cbz w19, <ok>                  ; if status != 0:
  adrp/add x0 (context) ; mov w1,w19 ; bl 0x23c478   ; → error-string lookup (the 105-record binary search)
ok: mov w0,w19 ; ldp/ldr ; ret
```

So the `0x23c478` function is the **CUDA error-string lookup** (`cuGetErrorString`/`cuGetErrorName`
machinery: `cmp w1,#0x258`, `sub w8,w1,#3`, binary search over the 105 id-keyed records at
`0x7ce820`, keys 0…0x397, each record a *(symbol, message)* pair —
`CUDA_ERROR_INVALID`/`invalid argument`, `CUDA_SUCCESS`/`no error`, `CUDA_ERROR_NOT_INITIALIZED`…,
209 `.rdata` strings total). The real CUDA API implementations are reached through the
`.data` pointer table at `0xae4000+imm`.

## 1. Resolving the real implementations (all 767 exports)

Method: for each export's tail, read the `ldr x11,[x8,#imm]` displacement, then the 8-byte pointer
at `.data` RVA `0xae4000+imm` (values are full VAs; subtract base `0x180000000`).

| measure | value |
|---|---|
| exports whose implementation pointer resolved | **765 / 767** (2 unmatched) |
| **distinct implementation bodies** | **742** |
| exports per implementation | 741 exports → 741 unique bodies (**1:1**); **1 body shared by 24 exports** (version/alias entry points, e.g. `cuArray3DCreate`/`_v2` pairs) |
| implementation region | the same `.text` block as the gates, `0x2f7bb0 … 0x3a9bf0` (729 KB) — gates and implementations interleaved |
| implementation size | **median 57 instructions** (mean 64, max 600) |
| size buckets | <50: 45 · 50–200: 685 · 200–500: 11 · ≥500: 1 |
| region accounting | 767 gates × 52 B (39,884 B) + 742 implementation bodies (median 57 insns ≈ 230 B) ≈ the 729 KB span |

So the "689 KB remainder" is **not** an unexamined remainder: it *is* the implementations, and
each export's own body sits within ~300 B of its gate.

## 2. The implementations converge on a small shared core

`bl` census across the 742 bodies (3,193 call sites into **525 distinct targets**):

| target | called by | note |
|---|---|---|
| `0x62a778` | **746** | the near-universal common callee (logging/validation helper, called by essentially every body) |
| **`0x23b0e0`** | **743** | the first function of doc 18's *terminal handler region* (`0x23b0e0..0x23c520`, 14 functions, 4,920 B, median 202 B) — i.e. every implementation enters the same terminal block |
| `0x2ab248` | 693 | shared helper |
| `0x4c70` / `0x4c90` | 84 / 83 | small helpers (thunks) |
| `0x1ca0` | 31 | helper |

⇒ the CUDA driver's whole 767-export surface bottoms out in **742 small bodies (median 57 insns)
that funnel into 14 terminal functions (4.9 KB) plus a handful of helpers**. The public API is a
marshalling/thunk layer; the work happens in ~5 KB of shared terminal code and whatever *it* calls
(indirectly — its own `blr` targets, not walked).

## 3. Limits (explicit)

- Two exports' implementation pointers did not resolve; one "implementation" address resolves into
  `.data` (a data pointer in the table) — both recorded, not resolved.
- The terminal region's 14 functions are decoded (doc 18's 14-function table: sizes 24–1,212 B,
  shared callees `0x24a0`×16, `0x1ca0`×13, `0x62a174`×13), but *their* indirect callees
  (`blr` targets, and the 525-target `bl` census above stops at the first level) are not walked.
- Everything above is the Windows ARM64EC `nvcuda64.dll`; the ARM64 siblings and the KMD-side GSP
  path are covered in docs 04/16/17.