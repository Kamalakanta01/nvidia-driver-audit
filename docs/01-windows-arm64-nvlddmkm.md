# Windows ARM64 621.47 — `Display.Driver/nvlddmkm.sys` (RTX Spark / GB10)

sha256 `7f35667f2d453a92e57f77cce893a9a223f100cd69564ba7b581124d5a301da3`, ARM64 PE (machine 0xaa64),
103 MB, 33 sections (notable: `.text` 14.5 MB, `PAGErGEN` 71.7 MB, `INIT`), imports ntoskrnl.exe×327,
HAL.dll×13, NETIO.SYS, ksecdd.sys; exports `nvDumpConfig`, `wPreRelocCRCCopy`.
Ghidra: 53,022 procedures, 10,402 strings.

## Entry / dispatch chain (observed via Ghidra decompilation)

- PE entry: `0x146358e00` (section INIT) = `entry` → thin thunk → `FUN_146358070(DriverObject, RegistryPath)` = real DriverEntry (3,452 bytes).
- DriverEntry installs: `DriverUnload = FUN_141b07b70` (obj+0x68); **all MajorFunction[1..27] (obj+0x78…0x148)
  = `FUN_141b05bb0`** — one universal IRP handler.
- `FUN_141b05bb0` (292 bytes) reads the IOCTL code and special-cases `0x4a6e`, `0x90de`
  (table `DAT_141563e98`), `0xa0de` (→ `FUN_141a78160`), else dispatches via per-MajorFunction
  table `DAT_141563db8`. `0xa033` → 0xC0000002. Uses `_guard_check_icall` (CFG).
- Companion driver `HDAudio/nvhda64a.sys` (ARM64, 426 procs): entry `0x140014810` calls
  `PORTCLS.SYS::PcInitializeAdapterDriver` — it's the PORTCLS HD-audio miniport.

## GSP / host↔firmware interface (string evidence, addresses in .rdata)

- Firmware blobs referenced: `gsp_ga10x.bin`, `gsp_log_ga10x.bin`, `gsp_tu10x.bin`, `gsp_log_tu10x.bin` (0x140f2cc00…).
- Named GSP RPC functions: `GET_GSP_STATIC_INFO`, `GSP_SET_SYSTEM_INFO`, `GSP_INIT_POST_OBJGPU`,
  **`GSP_RM_CONTROL`**, **`GSP_RM_ALLOC`** (0x140f59768…).
- RPC diagnostics: "NVRM: GPU%d GSP RPC buffer contains function %d (%s)…", "Slow RPC response from GSP!",
  `GSP_RPC_HISTORY`, `GSP_RPC_TIMEOUT`, `GSP_RPC_PERF`, registry keys `RmGspRpcTimeoutGpuResetThreshold`,
  `RmPmuRpcProfiling`, `RmPmuSuperSurfaceRPC`.
- vGPU strings present (`VGPU[%u] …`, `reserveGspHeapFb`) — notebook package carries vGPU support.

## Other package components (from 7z listing)

Display.Driver: OEM INFs (`nv_*_woaig.inf`), WSL user-mode `.so`s (`libnvwgf2umax.so`, `libcuda.so.1.1`, …),
Vulkan JSONs (`nv-vk-a64*.json`), `ngx-builtins` DLSS, NvCamera/NVCPL/NVWMI/NvContainer. Plus HDAudio,
NVPCF (`nvpcf.sys`), NvVAD, FrameViewSDK, PhysX, ShadowPlay, Overlay, App/NvApp.
The container/NVCPF half of this stack is now surveyed: see `08-windows-side-components.md` —
`NVDisplay.Container.exe`/`NVCPL.Container.exe` are plugin hosts on a cross-session message bus
(`NVIDIA.Display.Driver`), and `nvpcf.sys` is an ARM64 WDF driver ("NVIDIA Platform Controllers and
Framework", component version 616.79) that shares the KMD's RM diagnostic string family.
The whole user-mode half is classified in `10-display-driver-user-mode-survey.md` — including
independent confirmation of this doc's dispatch model: `nvapi64.dll` exports exactly
`nvapi_QueryInterface` + `nvapi_Direct_GetMethod`, and `nvldumd.dll` exposes the `NVAPI_Thunk`/
`NVDEV_Thunk` layer into this driver.

## Notes / limits

- Stripped: no symbol names except exports; handler names are `FUN_*` — structure recovered from
  entry-point analysis and strings, not symbols.
- `DAT_141563db8` (the per-MajorFunction handler table used by `FUN_141b05bb0`) sits in the
  **zero-filled tail of `.data`** (RVA 0x1563db8, beyond `SizeOfRawData`), so it is
  **initialized at runtime and cannot be dumped from the file**. Statically reading that RVA
  returns bytes of a neighbouring section, not the table. Mapping it requires finding the
  initializer writes (or a live dump). zword `xrefs` on the address finds no reference
  (the address is formed by `adrp`+`add`). Disassembly of the dispatcher confirms the table
  base arithmetic (`0x141529000 + 0x3a678 = 0x141563db8`, 8-byte stride, plus `0xe0` for the
  `0x90de` table `DAT_141563e98`).
- Still inferred: which handler inside that table serves IRP_MJ_DEVICE_CONTROL (index 14)
  for the main `/dev/nvidia`-equivalent device node.
