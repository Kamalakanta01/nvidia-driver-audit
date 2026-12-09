# The `getDiskCacheFunctionTable` blocks, walked — one opaque, one structured

Date: 2026-12-10. Closes the doc 26/25 open item "the opaque `.data` block at `0x5a38920`", plus the
follow-on question of where the disk-cache interface is actually used.

## 1. `nvwgf2umax.dll` — the GL side is dead code with a packed block

`getDiskCacheFunctionTable` (RVA `0xd54a38`) = 4 instructions (`adrp x8,#0x5a38000;
add x0,x8,#0x920; ret`) → pointer to `.data 0x5a38920`.

| check | result |
|---|---|
| block content, 256 B dumped | high-entropy words, no `.text` pointers, no strings |
| block entropy | **6.97 bits/byte** (code ≈ 5.5, random ≈ 7.5) → packed/compressed |
| bytes before the block | also high-entropy (`b85cb9e395799130…`) → it sits inside a larger packed region |
| `u64` pointers to the accessor anywhere in the image | **0** |
| `adrp` references to the accessor's page (`0xd54000`) | **0** |
| direct `bl` call sites to the accessor | **0** |

So in the ARM64 OpenGL UMD the disk-cache function table is **exported but never used** — an
ABI-compatibility surface for a code path this package doesn't run.

## 2. The same export exists in the D3D12 compiler — and there the block is structured

`nvd3d12sc.dll` (x64) exports its own `getDiskCacheFunctionTable` (RVA `0xaaac0`):
`mov eax, 0x11831ed8; ret` → block at RVA `0x1831ed8`.

| check | result |
|---|---|
| block entropy | **3.64 bits/byte** — structured, not packed |
| block bytes (first 128 B) | `b2 32 cd 32 d3 32 df 32 e7 32 ed 32 f3 32 0b 33 23 32 …` |
| interpretation | read as u16: `0x32b2, 0x32d3, 0x32e7, 0x32f3, 0x330b, 0x332d, 0x333f, …` — every value's high byte is the constant **`0x32`**, with varying low bytes |
| direct call sites in its own `.text` | 0 (so *this* build is also internally unreferenced) |

So the D3D12 compiler's copy of the table is a **structured array of ~128+ 16-bit tag values**
(`0x32‖token`), i.e. a dispatch/tag table rather than packed data — the same export name, different
encoding per component.

## 3. Where the family actually lives

`getDiskCacheFunctionTable` is exported by **six** DLLs in the package:
`nvwgf2um.dll`, `nvwgf2umax.dll`, `nvwgf2umaxec.dll`, `nvd3d12sc.dll`, `nvd3d12scax.dll`,
`nvd3d12scaxec.dll` — and imported by **none of them** (the import-name scan found the string only in
the exporters' own export tables). So it's an internal-to-family, export-declared interface whose
consumers are not in this package (most plausibly the *closed user-mode* layers that live outside
the driver package, e.g. the DX runtime/D3D12 layers, or an older component version).

**Consequence for the perf goal (doc 03 Tier 0):** the shader/pipeline disk cache the user tunes with
`__GL_SHADER_DISK_CACHE_*` (doc 07) is the *GL* side's cache; this export family is the same
mechanism's programmatic interface, shipped-but-unused in this build. The env-var levers remain the
supported path.

## 4. Limits

- `nvd3d12sc`'s tag table is read at byte level (256 B); the token set and its consumer weren't traced.
- No build in the package calls any of the six exports — that's a *measured* fact; the reason
  (compatibility, or an out-of-package consumer) is inference.