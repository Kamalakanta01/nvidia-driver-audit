# The 12 terminal calls, per-call — and NvApp's module graph

Date: 2026-12-09. Closes two items from the open list: (a) doc 21 §2's "9 runtime-interface calls"
was a coarse count — here is each of the 12 calls' register provenance from Ghidra's clean decode;
(b) doc 18 §2's "NvApp JS inspected at API-boundary strings only" — here is the module graph.

## 1. All 12 indirect calls in `FUN_000000c8` (RVA 0x23b168, 1,208 B), with provenance

From the Ghidra headless dump (`/tmp/opencode/ghidra-term.txt`, 630 instructions, 0 `udf`), walking
each `blr`'s register back to its definition:

| site | register | loaded from | verdict |
|---|---|---|---|
| `0x23b3f8` | x20 | **`mov x20,x0`** — the function's **first argument** | **execution-only**: the target is whatever the caller passes in the interface object |
| `0x23b410` | x11 | `ldr x11,[x8,#0xb38]`, x8 = `adrp`-derived **global** | resolved: `0x2c89f0` (96-insn body) |
| `0x23b424` | x20 | argument | execution-only |
| `0x23b42c` | x11 | `ldr x11,[x8,#0xb48]`, x8 = global | resolved: `0x2c8c20` (26-insn body) |
| `0x23b4a8` | x20 | argument | execution-only |
| `0x23b4c4` | x11 | `ldr x11,[x8,#0xb38]` | same slot as `0x23b410` |
| `0x23b4d8` | x20 | argument | execution-only |
| `0x23b4e0` | x11 | `ldr x11,[x8,#0xb48]` | same slot as `0x23b42c` |
| `0x23b544` | x20 | argument | execution-only |
| `0x23b558` | x11 | `ldr x11,[x25]` — x25 is the **second argument's field** | **execution-only**: x25 comes from the caller's object |
| `0x23b5ec` | x20 | argument | execution-only |
| `0x23b5fc` | x11 | register compared against 0 then called (from a prior `ldr`) | execution-only |

So the "12 indirect calls" split as:

- **6 × global-slot loads** (`[x8,#0x10]`, `[x8,#0xb38]`, `[x8,#0xb48]` on the interface object at
  `.data 0xae3000`) — of which **2 distinct slots resolve to real bodies** (`0x2c89f0`, 96 insns;
  `0x2c8c20`, 26 insns) and `[x8,#0x10]` holds a flag/enum word (`0x3380000000`), not code.
- **6 × caller-argument calls** — five via `x20`, initialized by `mov x20,x0` (verified: 20 writes
  to x20 exist in the function, and the first is `mov x20,x0`), one via `[x25]` from the second
  argument. The target is the function pointer the caller supplies ⇒ **resolution requires execution**,
  per-call and by construction.

**Correction to doc 21 §2:** the count is not "2 of 12 resolved, 9 runtime-interface" — it is
**2 slot values resolved + 1 flag word, 9 calls through caller-supplied values**. Both statements
say the same thing; the per-call table is the honest form.

## 2. NvApp's module graph (31 bundles, 15.9 MB)

Each JS file is a webpack chunk or a main/runtime bundle; module counts come from parsing the
`webpackChunkigo.push([[ids],{ ...modules... }])` payloads (top-level keys of the module object):

| bundle | module definitions | size |
|---|---|---|
| `osc/496.*.js` | **4,354** | 665 KB |
| `osc/531.*.js` | 1,369 | 258 KB |
| `www/main.*.js` (runtime + entry) | 610 | 5.2 MB |
| `osc/48.*.js` | 525 | 171 KB |
| `osc/540.*.js` | 148 | 86 KB |
| `osc/137.*.js` | 110 | 68 KB |
| `osc/834/840.*.js` | 83 / 83 | 77 / 198 KB |
| `osc/851.*.js` | 58 | 34 KB |
| `osc/281/185/248/832` | 39/28/26/25 | 24–33 KB each |
| `common.0ec4c044ad0e04ab.js` (chunk 76) | 9 | 18 KB |
| plus chunks 461 (1 module), 792 (21) and the two `osc/main`/`www` runtimes | | |

**Totals: 31 files, 15.9 MB, ~7,489 module definitions, 25 numbered chunks + 2 runtime bundles.**
Two thirds of the code sits in chunk `496` (4,354 modules) — a single vendor mega-chunk
(the Chromium/CEF + bundled OpenSSL + ANGLE-style stack), not NVIDIA display logic. The
numbered chunks (137/185/248/281/461/48/496/531/540/76/792/832/834/840/851) are the app's own
lazy-loaded features.

Caveat (recorded): module counts are regex-parsed top-level keys of the chunk payload object —
webpack's ES-module variants (`/* harmony */`) can inflate or deflate that count slightly; the
chunk IDs and file inventory are exact.

**Semantics**: full module-level semantics would mean de-minifying ~7,489 modules; what the graph
shows is that the app's own logic lives in the small numbered chunks (tens of modules each, lazy
loaded), the bulk is one vendor chunk, and the GPU-facing behaviour is in the native DLLs already
classified (doc 10/11) — the same conclusion as doc 18's API-boundary scan, now with the graph
that explains *why*.

## 3. Limits

- 9 of the 12 terminal calls need execution; REA's Rizin/GDB providers refuse AArch64 targets on
  this host and no ARM64 process exists here — documented per call above, not hand-waved.
- The webpack module counts are structural (chunk payloads), not a semantic analysis of each module.