# The terminal region's 12 indirect calls — resolved from the original image

Date: 2026-12-10. Closes the docs 22/23/27 open item "9 of 12 terminal indirect calls unresolved
(execution-only, args derived)".

## 1. Why they looked unresolved

Doc 27's Ghidra re-review ran on a **synthetic ELF wrapper** of the extracted region. In that
mapping the `blr` operands looked like runtime-object reads. Resolving from the **original ARM64
PE in place** shows both registers come from static `.data` slots — no execution, no runtime object.

## 2. All 12 sites → 3 distinct targets

Each `blr x20` / `blr x11` is preceded by an `ldr` from a fixed `.data` slot. Following
`adrp`+`add`+`ldr` chains in the original image:

| `blr` site | register | pointer slot | target | body |
|---|---|---|---|---|
| `0x23b3f8`, `0x23b424`, `0x23b4a8`, `0x23b4d8`, `0x23b544`, `0x23b5ec` | `x20` | `.data 0x6e6010` | **`0x6293c8`** | 1 instruction: `ret` |
| `0x23b410`, `0x23b4c4` | `x11` | `.data 0xae3b38` | **`0x2c89f0`** | 96 instructions |
| `0x23b42c`, `0x23b4e0`, `0x23b558`, `0x23b5fc` | `x11` | `.data 0xae3b48` | **`0x2c8c20`** | 26 instructions |

So: **12 call sites, 3 targets.** `x20` is a single global pointer at `.data 0x6e6010`; `x11` picks
between two slots (`0xae3b38`, `0xae3b48`) — the same slot families the export gates use.

- `0x6293c8` is a literal `ret` — doc 27's "one slot to a literal `ret`" was one of the three real
  targets, and it is **the no-op / not-implemented slot** used by 6 of the 12 sites.
- The other two are the same API in two calling forms (below).

## 3. What the two real bodies do: handle-validated service dispatch

`0x2c8c20` (26 insns), verbatim:

```asm
sub  sp, #0x10; stp x19, x30, [sp]
mov  x19, x0                  ; save the caller's service handle
mov  w0, #1 ; bl #0x66e048    ; -> &svcTable[1]
cmp  x19, x0 ; b.eq .ok       ; handle must match a registered service
mov  w0, #2 ; bl #0x66e048    ; -> &svcTable[2]
cmp  x19, x0 ; b.ne .done     ; reject otherwise
.ok: mov w0, #1 ; bl #0x66e048
     mov  w8, #-0xc
     cmp  x19, x0
     cinc w0, w8, eq
     bl   #0x629dac           ; worker
     sub  x8, x0, #1 ; cmn x8, #3 ; b.hi .done
     bl   #0x629e04           ; second worker (only on 4 accepted results)
.done: mov x0, x19 ; bl #0x68a078 ; ret
```

`0x2c89f0` (96 insns) is the **varargs form** of the same routine (`sub x4,x4,#0x10;
stp x2,x3,[x4]` — the AAPCS64 varargs prologue, `stp x2,x3,[sp,#0x40]`), followed by the identical
`{1,2}` handle check and worker calls.

So the terminal region's indirect calls are a **service-handle validation API**: the caller's handle
must equal the address of one of two registered service descriptors; then the worker runs. The
varargs/non-varargs pair matches the two error-emitter call shapes (formatted message vs. plain
status).

## 4. The service table (`0x66e048`)

The shared helper is 6 instructions:

```asm
adrp x8, #0xae2000
add  x8, x8, #0xc0        ; x8 = .data 0xae20c0
ubfx x9, x0, #0, #0x20    ; index = low 32 bits of w0
mov  x10, #0x58           ; record size 88 bytes
madd x0, x9, x10, x8      ; return &table[i]
ret
```

Records at `.data 0xae20c0`, 88 bytes each. The two validated handles are **sparse descriptors**:

```
record[1] (RVA 0xae2118): +0x00 0   +0x08 0   +0x10 0x0000200200000000   +0x18 0x1   rest 0
record[2] (RVA 0xae2170): +0x00 0   +0x08 0   +0x10 0x0000200200000000   +0x18 0x2   rest 0
```

i.e. `{reserved, reserved, ABI/version word 0x2002, id}` — the record's *address* is the handle
identity, and `0x2002` is the descriptor ABI version. No function pointers, so the "runtime object"
interpretation in docs 22/23 was a wrapper-mapping artifact.

## 5. Limits

- Only the terminal region's own `blr` sites were resolved; the callees' internals (`0x629dac`,
  `0x629e04`, `0x68a078`) were not walked.
- `0x629e04` is reached only for 4 of the worker's return values; that mapping is inferred from
  `sub x8,x0,#1; cmn x8,#3` (unsigned ≤ 3), not from a decoded table.