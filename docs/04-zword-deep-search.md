# zword deep search — GSP RPC surface and perf controls

Date: 2026-12-09. Tool: zword MCP (import root `/home/kamal/Projects/Tools/zword-samples`,
both targets hardlinked there so no duplicate bytes). Cross-checked against the earlier
REA/Ghidra results in docs 01–02.

## Method notes

- `import_artifact` reports kind/arch/entry. Windows PE: `aarch64`, entry `0x146358e00`,
  image base `0x140000000`. Linux RM: `x86_64` ELF relocatable.
- zword **lays out relocatable ELF objects** (layout v2): synthetic addresses from `0x10000`,
  168,739 relocations applied, 20,562 symbols (15,197 function symbols) moved to the layout.
  So Linux RM addresses below are zword-layout addresses, stable per file, not link-time VAs.
  Import stubs live at `.plt.got 0x422000`, extern cells at `0x425000`.
- Both indexes are `state=incomplete` (indirect calls, unreached bytes). Absence of a hit is
  not proof of absence — consistent with REA's partial results.

## 1. The GSP RPC function table (new, definitive)

`nvlddmkm.sys` contains one contiguous table of 281 string pointers at **`0x14126fa30`
(`.data`, ends `0x1412702f8`)**. Structure:

| index range | meaning |
|---|---|
| 0 – 232 | RPC **functions**, in protocol-enum order |
| 233 | `NUM_FUNCTIONS` |
| 234 – 279 | RPC **events** |
| 280 | `NUM_EVENTS` (end of table, `0x1412702f8` is one past it) |

Full dump: [`gsp-rpc-table.txt`](gsp-rpc-table.txt). Landmark entries:

| idx | name | note |
|---|---|---|
| 0 | `NOP` | |
| 51 | `GET_STATIC_INFO` | |
| 60 | `GET_ENGINE_UTILIZATION` | frametime/engine utilisation |
| 65 | `GET_GSP_STATIC_INFO` | |
| 72 | `GSP_SET_SYSTEM_INFO` | |
| 73 | `SET_REGISTRY` | host→GSP registry push |
| 74 | `GSP_INIT_POST_OBJGPU` | |
| **76** | **`GSP_RM_CONTROL`** | the generic RM ctrl RPC (all `NV2080_CTRL_*`) |
| 103 | `GSP_RM_ALLOC` | |
| 39 | `PERF_GET_PSTATE_INFO` | |
| 40 | `PERF_GET_PERFMON_SAMPLE` | |
| 41 | `PERF_GET_VIRTUAL_PSTATE_INFO` | |
| 42 | `PERF_GET_LEVEL_INFO` | |
| 92 | `CTRL_PERF_BOOST` | |
| 93 | `CTRL_PERF_VPSTATES_GET_CONTROL` | |
| 151/152 | `CTRL_PERF_RATED_TDP_GET_STATUS` / `_SET_CONTROL` | |
| 172 | `CTRL_PERF_LIMITS_SET_STATUS_V2` | |
| 248 | `PERF_GPU_BOOST_SYNC_LIMITS_CALLBACK` (event) | |
| 249 | `PERF_BRIDGELESS_INFO_UPDATE` (event) | |

So `GSP_RM_CONTROL` = **RPC function 76**. Every RM control command is that one RPC with a
32-bit ctrl ID and a parameter buffer.

Linux RM carries the same vocabulary as **assert-message symbol names**, which gives us the
C identifiers behind the strings (zword `find_string`, substring):

- `rpcWriteCommonHeader(pGpu, pRpc, NV_VGPU_MSG_FUNCTION_GSP_RM_CONTROL, rpc_params_size)`
- `rpcWriteCommonHeader(pGpu, pRpc, NV_VGPU_MSG_FUNCTION_GSP_RM_ALLOC, sizeof(rpc_gsp_rm_alloc_v03_00))`
- `_kgspRpcDrainEvents(pGpu, pKernelGsp, NV_VGPU_MSG_FUNCTION_NUM_FUNCTIONS, 0, KGSP_RPC_EVENT_HANDLER_CONTEXT_INTERRUPT, NULL, NULL)`
- `"NVRM: GSP_RM_CONTROL request reassembly failed: controlCmd=0x%08x sequence=%u bufSize=0x%x\n"`

⇒ the protocol is `NV_VGPU_MSG_FUNCTION_*` and is shared verbatim between the Windows KMD and
the Linux RM core. `GSP_RM_ALLOC` is v03_00 on Linux.

The Linux blob also contains the bare strings `CTRL_PERF_BOOST` and
`PERF_GPU_BOOST_SYNC_LIMITS_CALLBACK` — the same names as table indices 92 and 248 — so the
perf-related names in that table are a shared vocabulary, not a Windows-only naming.

## 2. Perf/power CTRL IDs observed in the Linux RM (decompiled)

`GSP_RM_CONTROL` carries a ctrl ID in its parameter block. Observed in code:

| ctrl ID | caller (zword symbol) | meaning | evidence |
|---|---|---|---|
| `0x2080205b` | `kperfPerfSetPowerstate_KERNEL` | `NV2080_CTRL_CMD_PERF_SET_POWERSTATE` | **confirmed**: same name in RM assert strings |
| `0x20802096` | `subdeviceCtrlCmdPerfGetGpumonPerfmonUtilSamplesV2_KERNEL` | `NV2080_CTRL_CMD_PERF_GET_GPUMON_PERFMON_UTIL_SAMPLES_V2` | **confirmed**: `pRmApi->Control(..., NV2080_CTRL_CMD_PERF_GET_GPUMON_PERFMON_UTIL_SAMPLES_V2, ...)` assert |
| `0x20800a9a` | `kperfBoostSet_IMPL` | perf boost | inferred (bare `CTRL_PERF_BOOST` string exists in both blobs; table idx 92) |
| `0x20800a7f` | `kperfDoSyncGpuBoostLimits_IMPL` | boost-limit sync | inferred (function name + `PERF_GPU_BOOST_SYNC_LIMITS_CALLBACK` string) |
| `0x20802092` | `subdeviceCtrlCmdPerfSetAuxPowerState_KERNEL` | set aux power state | inferred (function name; `NV2080_CTRL_PERF_AUX_POWER_STATE_COUNT` assert exists) |

Decompiled bodies (both are thin RPC shims — confirms doc 02):

```
kperfPerfSetPowerstate_KERNEL(...):          // zword 0x317420
  if (*pstate > 1) return 0x1f;
  if (!gpuIsGpuFullPower_IMPL(rdi)) { nvDbg_Printf(src/kernel/gpu/perf/kern_perf_pwr.c ...); return 0x11; }
  r = <vtable+0x3d30>(pGpu, ..., 0x2080205b, args, 4);
  if (r) nvDbg_Printf(..., 0x14a, ...);
  _kperfSendPostPowerStateCallback(pGpu);
  gpuNotifySubDeviceEvent_IMPL(pGpu, 0x76, &payload, 8, 0, 0);
  return r;

kperfBoostSet_IMPL(...):                    // zword 0x316010
  args = {requested, flags};
  return <vtable+0x3d30>(pGpu, ..., 0x20800a9a, &args, 8);
```

Symbol surface (zword `find_function` contains): **548 `kgsp*`**, 13 `kperf*`. No `kclk*`
symbols exist — clock programming is not a host kernel module on this path; it is GSP/Pmu
(`subdeviceCtrlCmdClkPmumonClkDomainsGetSamples` only *reads* clock samples).

Notable `kgsp*` symbols proving per-arch firmware boot support in the same blob:
`__kgspGetBinArchiveGspRmBoot_{TU102,GA100,GA102,GH100,GB100,GB10B,GB202,GB20B,GR100}`,
`__kgspGetBinArchiveConcatenatedFMC_{...}`, plus container/verify helpers
(`__kgspFwContainerGetSection`, `__kgspFwContainerVerifyVersion`).
⇒ GB10B (the RTX Spark silicon family) is handled by this same Linux RM core.

## 3. Windows registry knobs that steer GSP and perf

`find_string` reports the code that reads each key. Two loaders recovered:

**GSP tuning block** — `sub_140192348`; reads via `sub_140151f18(ctx, "Key", &field)`:

| key | default |
|---|---|
| `RmGspWprEndMargin` | 0 |
| `RmGspFirmwareHeapSizeMB` | 0 |
| `RmGspStallDetection` | 1 |
| `RmGspPeriodicHealthcheck` | 0 |
| `RmGspGpuContainmentCheck` | 1 |
| `RmGspHangDebugDump` | 1 |
| `RmGspTimeoutClassification` | 0 |
| `RmGspRpcTimeoutGpuResetThreshold` | 3 |
| `RMGspStateMonitor` | 1 |
| `RmEnableVgpuGspSingleVmMode` | |
| `RmVgpuGspSingleVmHeapAdjustmentMB` | |
| `RmGspPreserveUnloadLogs`, `RmGspLogging`, `RmGspPagingConfig`, `RmGspRmHeartbeatTimeout` | |

(Values are the fallback the loader writes when the key is absent; the dependent `if`
in the decompilation is the "read succeeded" branch.)

**Clock/pstate block** — `sub_140801e50` (359 pseudocode lines) reads:
`RmForceEnablePcieGenSwitching`, `PerfLevelSrc`, `PStatesSLI`, `AllowMaxPerf`,
`DisableOverclockedPstates`, `RmOverrideSupportChipsetAspm`, `VarBusLinkWidth`,
`MinPstateForHDVideo`, `MinPstateForSDVideo`, `RMForcePstate`,
`RMEnableOverclockingAllPstates`, `RMResetPerfMonD4`, `RMForcePerfLevelOnD3Cold`,
`DCPerfLimitSLI`, `DCPerfLimitNonSLI`, `RM554484`, `RMWarBug988798`,
`RMDisableGpuStateLoadBoost`.

These are ordinary RM registry keys, so on Linux they are reachable through
`NVreg_RegistryDwords="RMForcePstate=…;AllowMaxPerf=…"` (doc 03, Tier 1). They are
undocumented and per-key; change one at a time.

## 4. Driver entry and GSP dispatch re-confirmed by zword

- `sub_146358e00` = entry, `NTSTATUS(PDRIVER_OBJECT, PUNICODE_STRING)` → `sub_14635c450`,
  `sub_146358070` (DriverEntry).
- `sub_141b05bb0` = universal MajorFunction handler, identical control flow to the REA read:
  `if (ctxt == NULL) bugcheck; ioctl = obj[0x12];`
  `0xa033 → 0xc0000002`, `0x4a6e → sub_141b051d0`, `0x90de → table g_141563e98`,
  `0xa0de → sub_141a78160`, default → table `g_141563db8`.
- Disassembly confirms the table math: `adrp x9,#0x141529000; add x10,x9,#0x740;
  mov x9,#0xa678; movk x9,#3,lsl#16` ⇒ `0x141563db8`; loads are `ldr x8,[x9,x8,lsl#3]`
  (8-byte stride, index = IRP stack location byte 0 = MajorFunction), and the `0x90de`
  branch adds `0xe0` ⇒ `0x141563e98`.
  **But `0x141563db8` lies past `.data`'s `SizeOfRawData` (RVA 0x1563db8, raw covers only
  to 0x1505e00), i.e. in the zero-filled tail — the table is built at runtime and cannot be
  dumped from the file.** That also explains why the bytes at that file offset look like
  unrelated RVAs: they are the next section's data. See corrected note in doc 01.

### Exhaustive negative search (why no writer was found)

Every static encoding of the address was searched over the 20 MB of executable sections
(plus whole-file data scans); all negative:

| search | hits |
|---|---|
| `adrp` to page `0x141563000` (direct form) | **0** across `.text/_DDTEXT/_KTEXT/PAGE_*/INIT` |
| `movz #0xa678` + `movk #3,lsl#16` (the `anchor+0x3a678` form) | 2 — both **in the dispatcher itself** (0x141b05c0c, 0x141b05c80) |
| `movz/movk` pairs forming any `0x3a000..0x3afff` | ~1,000, none equal `0x3a678`/`0x3a758` besides the dispatcher |
| u32/u64 data equal to the table address (image-base-relative, `.data`-relative, `.rdata`-relative, anchor-relative) | 0 |
| 28-run template of relocated function pointers bounded by non-pointers | 2 candidates — both interleaved vtables in `.rdata` (0x10f1038, 0x10f1548), not dispatch tables |

Conclusion: the table at `0x141563db8` (and the `0x90de` table at `0x141563e98`) is filled
at runtime with pointers that no static code in this image materializes. Resolving it needs
a live dump (`/proc/kcore`-style) or emulation, not more static work.

What *was* found positively: DriverEntry wires its real per-object dispatch hooks from
file-backed in-image functions — e.g. `adrp x8,#0x141b06000; str x8,[x20+0x4d8]` and
`adrp x8,#0x141b07000; str x8,[x20+0x5b8]` — so the legacy per-MajorFunction path via the
BSS table is only reached from `sub_141b05bb0`'s default branch.
- No PDB resolved: header names `nvlddmkm.pdb`, GUID `3BDAF612-EBC3-46A8-9B36-1698ED0B2319`,
  not present locally, so Windows symbols remain `sub_*`.

## Limits

- RPC index numbering is taken from the Windows table order; the Linux `NV_VGPU_MSG_FUNCTION_*`
  identifiers are only partially embedded (asserts), so individual Linux indices are not
  cross-checked one by one.
- `search_constants` only indexed the ctrl-ID table in `.rodata` (`5b 20 80 20` at file offset
  12,985,552), not every immediate; ctrl IDs listed above come from decompiled call sites.
- The `sub_140151f18` default extraction is pattern-based; keys whose defaults are computed
  (not literal) are left blank.
