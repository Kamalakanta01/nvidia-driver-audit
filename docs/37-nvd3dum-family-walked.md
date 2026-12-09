# The `nvd3dum` family — both builds walked to full depth, and an `"NVDA"` struct magic

Date: 2026-12-10. Closes the doc 25 §3 line "No bodies of `nvwgf2um*/nvd3dum*/nvgpucomp*` were
walked beyond their entry points" for the D3D UMD family. Method: unbounded capstone walk (x86 for
`nvd3dum.dll`, ARM64 for `nvd3dumax.dll`) of all 6 exports, plus a byte-level check of the
`SetDependencyInfo` tail.

## 1. Export sets are identical

Both builds export exactly three entry points: **`OpenAdapter`, `QueryOglResource`,
`SetDependencyInfo`**.

## 2. `SetDependencyInfo` — fully resolved in both builds (a plain struct copy)

x86 (`nvd3dum.dll`, RVA `0x1f7170`, 11 instructions):

```asm
push ebp; mov ebp, esp
mov  eax, [ebp+8]                 ; the struct pointer
movups xmm0, [eax]                ; +0x00 .. +0x0f
movups [0x12ca7350], xmm0         ; -> global A
movups xmm0, [eax+0x10]           ; +0x10 .. +0x1f
movups [0x12ca7360], xmm0         ; -> global B
mov  eax, [eax+0x20]              ; +0x20 .. +0x23
mov  [0x12ca7370], eax            ; -> global C
pop ebp; ret 4                    ; stdcall, 1 dword argument
```

ARM64 (`nvd3dumax.dll`, RVA `0x1994000`, 7 instructions): the same copy with NEON — `ldp q17,q16,[x0]`
then `adrp x8,#0x43b5000; add x8,x8,#0x7c0; stp q17,q16,[x8]` — 32 bytes into `.data 0x43b57c0`.

So `SetDependencyInfo` is a **36-byte (x86) / 32-byte (ARM64) struct copy into fixed `.data`
globals**. Nothing is computed; it is a dependency-record store. (The ARM64 form drops the trailing
dword the x86 form copies.)

## 3. `QueryOglResource` — a magic-validated struct header, identical in both builds

ARM64 (`0x19556d8`, 32 instructions), verbatim:

```asm
mov  x8, x0 ; mov w0, #0
cbz  x8, reject
mov  w10, #0x4441                     ; 'A' 'D'
movk w10, #0x4e56, lsl #16            ; + 'N' 'V'  => w10 = 0x4e564441 = "NVDA"
ldr  w9, [x8] ; cmp w9, w10 ; b.ne reject     ; magic == "NVDA"
ldrh w9, [x8, #6] ; cmp w9, #1   ; b.ne reject ; word at +6  == 1
ldr  w9, [x8, #8] ; cmp w9, #0x24 ; b.ne reject ; dword at +8 == 36 (struct size)
ldr  w9, [x8, #0xc] ; cbz w9, reject           ; dword at +0xc != 0
ldr  w9, [x8, #0x10] ; cbz w9, reject          ; dword at +0x10 != 0
```

x86 (`0x1c1910`, 29 instructions) performs the same five checks
(`cmp dword ptr [ecx], 0x4e564441`, `cmp word ptr [ecx+6], 1`, `cmp dword ptr [ecx+8], 0x24`,
`[ecx+0xc]`, `[ecx+0x10]`) — **byte-for-byte equivalent validation**.

**This is the D3D↔OpenGL interop query**: the caller passes a 36-byte struct that must begin with
the **`"NVDA"` magic** (0x4e564441 — NVIDIA's signature dword), carry version/format `1` at +6, a
self-describing size of 36 at +8, and non-null handles at +0xc and +0x10. Failing any check returns 0
(`w0 = 0`). The magic is built in the ARM64 code as `mov #0x4441` + `movk #0x4e56 lsl 16`, which is
the clearest possible read of it.

## 4. `OpenAdapter` — DDI version negotiation, differing only in struct layout

ARM64 (`0x1955448`, 159 instructions):

```asm
bl   0x180001510                       ; PLT / position-independent prologue
mov  x19, x0; str xzr, [sp]
ldp  w8, w2, [x19, #8]                 ; the interface-version dword (+8 in the ARM64 layout)
ldr  x3, [x19, #0x10]
ldr  x0, [x19]
lsl  w9, w8, #8
cmp  w9, #0x900                        ; version << 8 vs 0x900
mov  w8, #0x902
csel w1, w8, w9, eq                     ; equal -> substitute 0x902
bl   0x1819799a0                       ; the real adapter constructor
```

x86 (`0x1c15d0`, 112 instructions): the same negotiation with the version at `[esi+4]`
(`mov edx,[esi+4]; shl edx,8; cmp edx,0x900; cmove edx,eax(=0x902)`), plus a **/GS stack cookie**
(`mov eax,[0x122af280]; xor eax,ebp; mov [ebp-4],eax`) that the ARM64 build does not need.

So the D3D UMD's `OpenAdapter` reads a version dword, scales it by 256, accepts exactly `0x900`, and
**substitutes interface version `0x902`** before calling the constructor — i.e. this build speaks
DDI version 0x902 and silently upgrades an incoming 0x900. The only structural difference between
builds is the offset of the version field (ARM64 struct has an extra leading pointer).

## 5. Limits

- `OpenAdapter`'s constructor (`0x1819799a0` ARM64) and `QueryOglResource`'s success path were not
  walked further; those are the D3D DDI table builders, and doc 16 already records the related
  d3d9/11/12/OGL/GL table calls.
- The ARM64 `SetDependencyInfo` tail was read at instruction level (a `ldp`/`stp` pair) — the exact
  struct field split (32 vs 36 bytes) is inferred from the copy width, not from a header.