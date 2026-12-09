# Ghidra re-review of the terminal region (+ corrections to docs 18/19/20)

Date: 2026-12-09. The step doc 20 §4 named and never executed: re-decode
`nvcuda64.dll`'s terminal region (`0x23b0e0 … 0x23c520`, 5,184 B) with a *second, independent*
AArch64 disassembler and resolve its indirect calls.

## 1. Method — and why not through REA

REA was tried first and refused, three times:

| attempt | result |
|---|---|
| `execute_rizin_command` on the raw extract | `{"error":{"code":"capability_unavailable","message":"This analysis is unavailable for the current target…"}}` |
| `execute_rizin_command` on the full DLL with `e asm.arch=aarch64; pd 400 @ 0x23b0e0` | `capability_unavailable` |
| `execute_rizin_command` on a synthetic AArch64 ELF wrapper | `capability_unavailable` |
| `open_binary` (Ghidra) on the wrapper | **accepted** (`arm64`), but `binary_overview` / `analyze_function` / `inspect_native_instruction` all → `execution_failure` |

So the same engine was driven directly: the region was wrapped in a minimal ET_EXEC/AArch64 ELF
(`/tmp/opencode/cuda-terminal.a64.o`, verified `EM_AARCH64`) and run through the **local Ghidra 12.1.4
headless** (`analyzeHeadless -processor AARCH64:LE:64:v8A`) with a Java post-script that dumps the
instruction listing and the function table. Note for the record: REA's Python scripting is
unavailable in this build ("Ghidra was not started with PyGhidra"), hence Java.

## 2. Result — the region is clean code (7 functions, 0 udf)

```
BLOCK .shstrtab 00000040 0000147f exec=true
DUMPED 630 instructions from 00000040
FN_COUNT 7 UDF 0 BL 73
```

| Ghidra function | size | RVA in `nvcuda64.dll` | role from the code |
|---|---|---|---|
| `FUN_00000040` | 48 B | `0x23b0e0` | small wrapper (calls into `FUN_000000c8`) |
| `FUN_000000c8` | **1,208 B** | `0x23b168` | **the interface dispatcher** — contains all 12 indirect calls |
| `FUN_0000068c` | 392 B | `0x23b72c` | |
| `FUN_0000086c` | 356 B | `0x23b90c` | |
| `FUN_00000a2c` | 232 B | `0x23bacc` | |
| `FUN_00000b60` | 116 B | `0x23bc00` | |
| `FUN_000013d8` | 168 B | `0x23c078` | |

**630 instructions / 61 direct `bl` (into 25 distinct targets, only 3 internal) / 12 `blr`.**
The direct `bl` targets are the known shared helpers: `0x2ab248`, `0x2cbae8`, `0x629fbc`,
`0x62a174`, `0x62a2a8`, `0x62a5c0`, `0x62a5ec`, `0x62a778` — i.e. this region is a thin layer over
the same helper set the 742 implementation bodies use (doc 19 §2).

### The 12 indirect calls, all inside the 1,208-byte dispatcher

```
0x23b3f8  blr x20  <- ldr x20,[x8,#0x10]     0x23b4c4  blr x11 <- ldr x11,[x8,#0xb38]
0x23b410  blr x11  <- ldr x11,[x8,#0xb38]    0x23b4d8  blr x20 <- (from a call pair)
0x23b424  blr x20  <- (from a call pair)      0x23b4e0  blr x11 <- ldr x11,[x8,#0xb48]
0x23b42c  blr x11  <- ldr x11,[x8,#0xb48]    0x23b544/0x23b558  blr x20/x11 <- ldr x11,[x25]
0x23b4a8  blr x20  <- (from a call pair)      0x23b5ec/0x23b5fc  blr x20/x11 <- (register flow)
```

Static resolution of the slot values (three of the twelve):

| slot | value | resolved body |
|---|---|---|
| `[x8,#0x10]` | `0x3380000000` | **not a code pointer** — a flag/enum word (the neighbourhood of `0xae3000` is a mixed flags+methods structure: `0x900000034`, `0x800000009`, …) |
| `[x8,#0xb38]` | `0x2c89f0` | **yes — 96-instruction function** |
| `[x8,#0xb48]` | `0x2c8c20` | **yes — 26-instruction function** |

(`x8` for at least the `0xb38` group traces to `adrp x8,#0xae3000` — the global interface object at
`.data 0xae3000`, so those two are *statically* resolved from a global.)

The remaining nine call through registers loaded from the **caller-supplied** interface object
(`ldr x11,[x25]` etc.) — the concrete object type is only known at execution.

### Corrections to earlier docs (recorded, not silently edited)

- **doc 18 §1's "14 functions, median 202 B" table for this region is wrong.** Ghidra finds 7
  functions; capstone's `udf` came from disassembling data-in-code as instructions. The ~1,212 B
  entry in doc 18's table is this region's `FUN_000000c8` (Ghidra: 1,208 B) — close, but the
  boundary count differs.
- **doc 20 §1's "14 % udf ⇒ partly undecodable" is superseded:** the region is clean AArch64; the
  terminus is *only* the nine runtime-interface calls, not a decode failure.
- **doc 20 §2's "2 of 16 resolved" is superseded:** with Ghidra's decode there are **12** indirect
  calls (not 16) in one function, of which **2 slots resolve to real bodies** (`0x2c89f0`, 96 insns;
  `0x2c8c20`, 26 insns), 1 resolves to a flag word, and 9 depend on the caller's object.
- The doc-19 export-level chain is unaffected: it rests on whole-function decodes that terminated at
  real `ret`s, and Ghidra independently confirms the helper set (`0x62a778` etc.).

## 3. Limits

- Nine indirect calls need execution (a debugger/emulator run) — REA's Rizin/GDB paths were refused
  for AArch64 targets here (`capability_unavailable`), and no live process exists on a Linux x86 box.
- The dump was capped at 5,000 instructions and covers one 5 KB region; the same method generalises
  (wrap → `analyzeHeadless -processor AARCH64:LE:64:v8A` → post-script).