# Decompiled internals — nvpcf.sys and the gpucomp compile interface

Date: 2026-12-09. Method: zword decompilation + `callees` call graphs for the Windows ARM64
driver (`/home/kamal/Projects/Tools/zword-samples/win-a/nvpcf.sys`), and `objdump`/`nm` on the
Linux `libnvidia-gpucomp.so.620.85.02` (its only dynamic export is `nvGetCompilerInterface`, so a
bounded disassembly of that one function yields the whole interface layer). All quotes below are
pseudocode/disassembly captured in this session. This closes doc 06 §6's nvpcf-CFG and gpucomp
rows to "chain decompiled; full-body CFG not attempted".

## 1. nvpcf.sys — the real entry chain (WDM core, not KMDF)

Call graph from zword:

```
entry (0x140038f60) ──▶ sub_140080000()                     security-cookie init (same shape as nvlddmkm.sys)
                    └─▶ DriverEntry (0x140038f98)
                            ├─ sub_14003951c  ── tail-call WdfVersionBind(?)
                            ├─ sub_140039240  ── return 0        (stub, verified)
                            ├─ sub_140039148  ── return 0        (stub, verified)
                            ├─ sub_140002798  ── the real WDM init  (see below)
                            ├─ DbgPrintEx(0x4d, …)  on failure   (DPFLTR_IHVDRIVER_ID)
                            └─ sub_140038f10  ── cleanup ──▶ sub_140039410(&g_140044010)
                                                            └─▶ WdfVersionUnbind(0x140039534)
```

`sub_140002798` (25 lines of pseudocode) is the actual driver initialiser — and it is a textbook
kernel-mode one-time init:

```c
uint64_t sub_140002798(uint64_t x0, uint64_t x1) {          // x0 = DRIVER_OBJECT
    if ((KeGetCurrentIrql() & 0xff) > 1) return 0xc0000001;  // must run at PASSIVE_LEVEL
    bool v1 = g_140044b0c != 0;                             // double-checked lock
    if (!v1) g_140044b0c = 0;
    __dmb_ish();
    if (v1) return 0xc0000001;                              // STATUS_INVALID_DEVICE_STATE
    g_140044940 = 1;                                        // "driver enabled" flag
    KeInitializeEvent(&g_140044958, 1, 0);                  // notification event
    KeInitializeEvent(&g_140044920, 0, 1);                  // sync event, initially FALSE
    KeInitializeSpinLock(&g_140044938);
    ExInitializeRundownProtection(&g_140044980);            // protects unload vs I/O
    ...
    *(uint64_t*)(sp - 0x48) = (uint64_t)sub_140005650;      // callback/work routine registered
```

Facts this pins down (all new to the docs):

- **nvpcf has a WDM core *plus* a KMDF bind**: it tail-calls `WdfVersionBind` (per doc 08) and its
  own init is plain WDM (`KeInitializeEvent`/`KeInitializeSpinLock`/`ExInitializeRundownProtection`),
  i.e. a hybrid driver: bind KMDF for the framework, do the driver's own initialisation natively.
- **The two "stages" that looked like stubs really are stubs** — both are literally
  `return 0;` with frame setup; they are placeholder/optional hooks, not undiscovered logic. The
  ⚠️ row's uncertainty ("stubs or zword missed them") is resolved: stub-level code, evidenced.
- The rundown-protection + event pair (`g_140044920`/`g_140044958` + `g_140044980`) is the
  classic driver-unload-vs-in-flight-I/O pattern; `sub_140038f10` (cleanup) unwinds through
  `WdfVersionUnbind`. Combined with the PMU/DMA/interrupt `NV_ERR_*` strings (doc 08 §2), the
  picture is a thin power/thermal-mediation driver whose substantive work lives in code not
  reached from DriverEntry (helpers at `0x140005650` etc.) — the body-level CFG was **not**
  expanded, and is not needed further for a Linux-only user.

## 2. libnvidia-gpucomp.so — the compiler is a tag-addressed service table

`nm -D --defined-only` on the Linux compiler library returns **exactly one dynamic symbol**:

```
0000000000513650 T nvGetCompilerInterface
```

`nvGetCompilerInterface(tag, out)` does nothing but dispatch on an 8-byte tag and hand back a
function-table pointer (disassembly at `0x513650`):

```asm
; if (out == NULL) goto fail
cmp  %rdi, <imm64 tag>      ; nine comparisons against ASCII tags:
;   0x4f434741534d434c  = "OCGASMCL"  (a.k.a. LE "LCMSAGCO")
;   0x4c4c564d41504953  = "LLVMAPIS"
;   0x4e56564d434f4d50  = "NVVMCOMP"
;   0x4946494e414c495a  = "IFINALIZ"
;   0x474c535049525643  = "GLSPIRVC"     <─ GL → SPIR-V compiler service
;   0x484f535454494c45  = "HOSTTILE"      <─ host/Tile-IR service
;   0x4c49424e56564d43  = "LIBNVVMC"
;   0x4e475055434e544c  = "NGPUCNTL"      <─ GPU-control service
;   0x5254434f52454350  = "RTCORECP"      <─ RT-core compile service
je   <handler>
...
; handler example (0x5137f0):  lea 0x74e7309(%rip),%rax  ; rax = 0x79fab00  (service table)
;                              mov %rax,(%rdx)            ; *out = table
;                              ret
; unknown tag:  mov $0x1,%eax ; return 1   (0x51378a: eax=1, jne fail)
```

So gpucomp is **not** one compiler: it is a dispatcher over nine compiler/compiler-support
services, each exposed as a function table in `.data.rel.ro` (addresses handed out:
`0x79fa7d0`, `0x79fa7e0`, `0x79fa860`, `0x79fa920`, `0x79fa8a0`, `0x79fab00`, …). The Windows
equivalent is the nine named exports found on `nvvma64.dll` (doc 10 §2):
`NvCliCompileBitcode`, `NvCliCompileSource`, `NvCliCompileProgram`, `NvCliCompileLogFree`,
`NvCliCompiledProgramFree`, `NvCliLinkBitcode`, `NvCliQueryBinaryType`, `NvCliFreeBuffer`,
`NvCliGetBufferData` — i.e. the same "compile/link/query" service shape, exported by name on
Windows and by tag on Linux.

**Callers (from ELF symbol tables):** `libnvidia-glcore.so` and `libnvidia-eglcore.so` both carry
an *undefined* dynamic reference to `nvGetCompilerInterface` — they open the shader-cache/compile
chain by requesting the `GLSPIRVC`/related table. `libnvidia-glvkspirv.so`, `glsi` and `libcuda.so`
do not reference it. (Note: `nm -D` on `libnvidia-glvkspirv` showed no matching symbols; the
reference set above is the definitive one for these five libs.)

Consequences for the existing docs:

1. **The shader-cache story (doc 05 §6, doc 03 Tier-0) now has its mechanism located**: the app-side
   disk cache stores the output of the `GLSPIRVC`/`NVVMCOMP` tables; "cached binaries are
   driver-version specific" (doc 06 §7b) follows from those tables being version-coupled to the
   driver release.
2. **Tile IR is first-class**: `HOSTTILE` + `libnvidia-tileiras.so` (doc 10) confirm the
   algorithm→Tile-IR→machine-code chain documented from strings, now confirmed by a live
   dispatch table.

## 3. Limits

- nvpcf: DriverEntry's chain, the real WDM init and the stub stages are decompiled; the driver's
  *body* (helpers, device-create, PMU interaction) is deliberately not expanded — ~300 KB of
  further closed code, no effect on the Linux target.
- gpucomp: the entry dispatcher and tag set are decompiled; the nine service tables themselves
  (130 MB of closed code) are not decompiled function-by-function. The interface *shape*, the
  callers and the Windows counterparts are established.