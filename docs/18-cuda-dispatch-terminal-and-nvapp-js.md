# The CUDA forwarder chain walked to its terminal dispatcher + NvApp's JS

Date: 2026-12-09. Closes doc 17 §3's "shared tails not walked" and the NvApp JS item. All
addresses are in `nvcuda64.dll` (Windows ARM64 package, x64 EC build).

## 1. The complete four-level forwarder chain

Walked end-to-end this pass (AArch64 via capstone; x64 via objdump):

```
level 1  .hexpthk @ 0x6e2000   767 × 16-byte x64 stubs
         mov rax,rsp; mov [rax+0x20],rbx; push rbp; pop rbp; jmp rel32   [doc 16/17]

level 2  .text @ 0x2f7bb0..0x3a9bf0   767 × ~13-insn AArch64 GATES (one per export)
         prologue → adrp/ldr a fixed .data word → cmp against an export-specific
         constant (cuInit's = 0x321cba00) → b.ne to the continuation [doc 17]

level 3  767 × ~18-insn AArch64 TAILS (one per export, all distinct)
         EVERY one of the 767 tails is ret-terminated and ends in exactly one
         bl to the SAME address: 0x23c478   [this pass, census 767/767]

level 4  RVA 0x23c478 — ONE shared 45-instruction dispatcher, binary-search:
            cmp w1, #0x258            ; special-case command id 600
            b.eq 0x23c520
            sub w8, w1, #3 ; cmp w8,#1 ; b.ls 0x23c520      ; ids 3-4 special
            adrp x10,#0x7ce000 ; add x12,x10,#0x820          ; table = RVA 0x7ce820
            mov w8,#0x69            ; 105 records
            mov x11,#0x18           ; 24 bytes per record
            ... lsr/umaddl (index arithmetic) ; ldr w7,[x10] ; cmp w1,w7 ; b.hs/b.ls
            → 1 bl call (0x23b0e0), 7 distinct branch targets spanning
              0x23b0e0 .. 0x23c520 (~5 KB of terminal handler code)
```

The table at `0x7ce820` holds 105 records of 24 B with **distinct keys spanning 0…0x397**; each
record's payload words are *pairs* of addresses pointing into `.rdata` (e.g. words 2/4 =
`0x807cc618`/`0x807cc628` = RVAs `0x7cc618`/`0x7cc628` — i.e. per-id data structures, not code).
So the id-keyed table selects a data record; the executable handling happens in the dispatcher's
~5 KB of branch-target code (the 7 distinct targets), reached per id.

**What this closes:** the "shared tails" are walked — they are 767 tiny trampolines converging on
exactly one dispatcher, i.e. the whole 767-export surface funnels into a 105-entry id table and
~5 KB of handler code. That is the same shape as the KMD's GSP path (doc 04: 281-name table →
`GSP_RM_CONTROL` → ctrl IDs): a thin, id-keyed front end over a small dispatcher, on both host
architectures.

**What remains open (stated):** the bodies behind the dispatcher's 7 branch targets
(`0x23b0e0`…`0x23c520`, ~5 KB) — the actual CUDA command implementations — and the per-id `.rdata`
records at `0x7cc6xx`. The chain to them is now fully mapped and each is a short walk away.

## 2. NvApp's minified JS — what is verifiable

Inventory: **31 `.js` files, 15,865,699 bytes** (the largest: `osc/main.61a92495293d6c3d.js`
7,043,228; `www/main.4110f620ac1963df.js` 5,181,745; plus numbered webpack chunks
`www/427.*.js` 746 KB, `osc/496.*.js` 665 KB, …). The main bundles start with
`(self.webpackChunkigo=self.webpackChunkigo||[]).push([[792],{60025:(tt,W,i)=>{"use strict";i.d(W,{…`
— a **webpack 5 bundle** with numeric chunk/module ids and `import` maps (`i(94485)`), i.e. ~800
code-split modules, minified.

Semantics are then only analysable at the API boundary, and that boundary is thin:

- NVIDIA identifiers in the bundle: `NVIDIAGFN`, `NVIDIAGDN` (internal feature/app names) and the
  dotted names `nvidia.com`, `nvidia.services`.
- No endpoints, no credentials, no IPC names beyond the licensed ones; the app's real GPU-facing
  functionality lives in the native DLLs already classified in doc 10/11 (`ShareServer.dll`,
  `NvCamera.dll`, `MessageBus.dll`, `libcef`).

Honest conclusion: full "semantics" of 15.9 MB of minified webpack output would mean reconstructing
~800 modules' logic — the artifacts that matter for a driver audit (the API surface, the endpoints,
the native bridges) are the ones above, and they are all clean. Recorded as inspected at
inventory + API-surface level, not reconstructed semantically.

## 3. Limits

- Dispatcher's 7 handler bodies (~5 KB) and the 105 `.rdata` records: mapped, not walked.
- JS: inventory + bundler + API-boundary strings; module-level semantics not reconstructed (and not
  meaningful at minified-string level).