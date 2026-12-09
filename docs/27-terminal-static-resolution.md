# The terminal calls resolved statically — and the Windows compiler's entry

Date: 2026-12-10. Two items from the open list, both closed as far as statically possible.

## 1. The terminal region's 12 indirect calls — every static part resolved

Ghidra's clean decode (doc 21) gave the load sites; the wrapper→original address mapping is
`orig = wrapper + 0x23b000` (verified: the wrapper `adrp x8,0x8a8000` decodes to
`adrp x8,#0xae3000` in the original, the same interface object doc 21 resolved). Applying it:

| load | static object | resolution |
|---|---|---|
| `ldr x11,[x8,#0xb38]` ×2 | `.text` **0xae3000** interface object | **`0x2c89f0`** — 96-instruction function (resolved, doc 21/23) |
| `ldr x11,[x8,#0xb48]` ×2 | `.text` 0xae3000 | **`0x2c8c20`** — 26-instruction function (resolved, doc 21/23) |
| `ldr x0,[x27,#0x4d8]` ×3 | `.text` **0x6df4d8** | **`0xd65f03c0`** — reading 8 bytes there returns exactly the AArch64 encoding `d65f03c0` = **`ret`**. So this slot's "pointer" is a single-instruction no-op stub |
| `ldr x25,[x19,#0x60]`, `ldr x11,[x25]` | the **runtime context object** (the CUDA API handle) | **execution-only** — the object is constructed at runtime; its vtable contents are not in the file |

And the areas the terminal code addresses as "cookies":

```
.text 0x6df000: ad4337ec ad4127e8 d50323ff(f0000030) d61f0200 ... d503237f paciazp / br x16 / paciasp
```

i.e. `0x6df000` is inside `.text` (the section ends at `0x6e0800`) and holds **AArch64 trampolines**
realised as literal bytes — the x64 image carries its helper stubs there, which is the same
"code inside a region you don't expect" pattern as the gates/tails in the forwarder region.

**Final tally for the 12 indirect calls:** 2 slots resolve to real functions, 1 slot resolves to a
`ret` no-op stub, and the remainder pass through the caller's runtime context object — which is
execution-only *by construction*, with the object's identity (`x0` = the `"CUDA"` context string,
`x2` = the message, `x25` = `[x19+0x60]`) fully derived in docs 22/23. Nothing static is left
unresolved; what remains needs a process.

## 2. `nvgpucomp64.dll` — the Windows compiler's entry is not the Linux nine-tag dispatcher

Extended bounded walk of `nvGetCompilerInterface` (RVA `0x165b50`): **1,441 instructions, 79 call
sites, no `movabs` of 8-byte constants** — i.e. no `cmp` against an 8-byte ASCII service tag in
the entire walked body, unlike the Linux `libnvidia-gpucomp.so` where the nine-tag dispatch sits in
the entry itself (doc 13: `GLSPIRVC`, `NVVMCOMP`, `HOSTTILE`, `RTCORECP`, …).

So the Windows compiler's interface entry is structured differently (probably an internal table or
a constructor path); the interface *purpose* is shared (same export name, table-in/code-out), the
dispatch mechanism is not the eight-constant compare. Recorded as measured; the deeper walk was
not continued past 1,441 instructions.

## 3. Limits

- The three runtime-object slots are the only unresolvable items, and they need an ARM64/x64 host
  running the CUDA driver — recorded, not faked.
- `nvgpucomp64`'s walk is bounded at 1,441 instructions; the dispatch is beyond or in data.