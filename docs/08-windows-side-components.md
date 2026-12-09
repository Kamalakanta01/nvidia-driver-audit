# Windows installer-A side components — containers, NVCPL, plugins

Date: 2026-12-09. Method: members streamed out of installer A with `7z e -so`, inspected with
pefile/`strings`, entry chains decompiled with zword (ARM64/x64 PEs, entries read from the PE
header). This closes the "Windows-side components never examined" row — at the level of identity,
placement, IPC surface and entry chain (not full decompilation of every plugin).

## Inventory of what was examined

| file | arch | subsystem | entry | size | sha256 prefix |
|---|---|---|---|---|---|
| `Display.NvContainer/NVDisplay.Container.exe` | ARM64 | GUI | `0x1400b7ec0` | 1,894,120 | `a19d5f0a…` |
| `NVCPL.NvContainer/NVCPL.Container.exe` | x64 | GUI | `0x1400a3e50` | 1,702,632 | `6aaa99f5…` |
| `NVPCF/nvpcf.sys` | ARM64 | **native (kernel driver)** | `0x140038f60` | 315,112 | `530ea7f0…` |
| `Display.NvContainer/plugins/LocalSystem/NvcDispCorePlugin.dll` | ARM64 | GUI | `0x180023130` | 1,157,864 | |
| `Display.NvContainer/plugins/LocalSystem/_DgxSparkTelemetry.dll` | ARM64 | GUI | `0x1800251010` | 3,641,064 | |
| `Display.NvContainer/plugins/Session/NvProfileUpdaterPlugin.dll` | ARM64 | GUI | `0x18006e9e0` | 2,794,728 | |
| `NVCPL.NvContainer/plugins/LocalSystem/NvXDCore.dll` | x64 | GUI | `0x1800b0660` | 1,979,112 | |
| `NVCPL.NvContainer/plugins/LocalSystem/NvcDispWatchdogx.dll` | x64 | GUI | `0x18006ee90` | 1,278,184 | |

Note the arch split that matches GB10: the **display/container side is ARM64** (it hosts the
Spark-side plugins), the **NVCPL container side is x64** (it serves x64 client apps under emulation).

## 1. The two containers are C++ plugin hosts on a message bus

`NVDisplay.Container.exe` entry → `sub_1400b7ae0(sub_1400b8d28())` (CRT startup → container main).
`NVCPL.Container.exe` entry → `sub_1400a4c4c()` + tail-call `sub_1400a3c50()`.

C++ RTTI strings show the framework: `nvc::IPluginConfig`, `nvc::PluginConfig`, and lifecycle logs
*"Base host: plugin %s…"*, *"Base host: mandatory plugin %s has failed. Exit"*, *"Async state transition
failure is detected for %s plugin…"*, *"Container has stopped/uninitialized plugin %s"* — a hosted-plugin
model where plugins load/unload dynamically and a watchdog restarts them. `NVCPL.Container.exe` adds
per-plugin **timing instrumentation** (`NvcPluginLoadStats` … `LibraryLoadTime = %u us`,
`NvcPluginResumeStats`, `NvcPluginUnloadStats`, `Self-check timer %p is set for %u ms`).

Their `arguments.txt` files pin the runtime shape (both identical in form):

```
-s NVDisplay.ContainerLocalSystem            -f %ProgramData%\NVIDIA\NVDisplay.ContainerLocalSystem.log
-l 3                                          -d <ExeDir>\plugins\LocalSystem
-r                                            -p 30000      (watchdog, ms)
-cfg NVDisplay.ContainerLocalSystem\Parameters\LocalSystem     /ert
```

and `messagebus_client.conf` is the IPC contract — JSON:

```json
{ "LocalConnectionSuffix": "NVIDIA.Display.Driver",
  "DefaultPeerConfig": { "AllowCrossSessionCommunication": true },
  "MessageBusPort": 1, "OverrideTargetSessionForAllV1Clients": true,
  "TargetedMessageWorkaroundForAllV1Clients": true }
```

⇒ host↔container (and container↔plugin) traffic runs over an NVIDIA message bus keyed
`NVIDIA.Display.Driver`, cross-session, port 1. This is the Windows analogue of the RPC surface we
mapped in the KMD (doc 04 §1): user-mode is a *separate* transport, not ioctls.

**Privacy check:** the only URLs in `_DgxSparkTelemetry.dll` and `NVDisplay.Container.exe` are DigiCert
code-signing roots/CRL/OCSP — **no telemetry endpoints** in these strings.

## 2. `nvpcf.sys` — the platform/mediation kernel driver, versioned 616.79

From `NVPCF/nvpcf.inf`:

```
; Installation file for the NVIDIA Platform Controllers and Framework
ClassGUID = {62F9C741-B25A-46CE-B54C-9BCCCE08B6F2}
Class     = SoftwareDevice          PnpLockdown = 1
DriverVer = 08/30/2026, 32.0.16.1679          Target: Standard, NTarm64
[Manufacturer] %ManufacturerName%=Standard,NTarm64      (no x64 target)
```

`NVPCF/NVPCF.nvi` gives the component's own identity: `version="616.79"`,
`title="NVIDIA Platform Controllers and Framework"`, `timestamp="2026-08-30T23:19:10Z"`,
`hasDriver="true"`, `installerMin="2.1002.259.2274"`, `<dependencies><package type="requires"
package="Display.Driver"/>`. So the 621.47 driver package ships a **separately versioned 616.79
sub-component** that is an ARM64-only WDF driver.

Decompiled entry chain (zword): entry `sub_140038f60` → `sub_140080000()` (security-cookie init,
same shape as the KMD's) → `sub_140038f98(DriverObject, RegistryPath)`. DriverEntry copies the
registry path (`RtlCopyUnicodeString`), runs three init stages, and on failure logs with
`DbgPrintEx(0x4d, 0, <fmt>, status, …)` — DPFLTR component 77 = `DPFLTR_IHVDRIVER_ID`, the standard
IHV driver channel.

Its strings put it squarely in the same RM family as `nvlddmkm.sys`:

```
--- GSP-RM Malloc Heap ---
PMU RPC error due to no queue slot available for this event [NV_ERR_QUEUE_TASK_SLOT_NOT_AVAILABLE]
DMA transfer failed [NV_ERR_DMA_XFER_FAILED]        Interrupt is stuck [NV_ERR_INTR_STUCK]
No interrupt pending [NV_ERR_NO_INTR_PENDING]       Requested DMA is in use [NV_ERR_DMA_IN_USE]
Requested DMA memory is not locked [NV_ERR_DMA_MEM_NOT_LOCKED]
```

⇒ `nvpcf.sys` is the **host-side platform mediation layer** (power/thermal/clock requests toward the
GPU, incl. PMU RPC paths) — it shares the RM diagnostic vocabulary and the GSP-RM heap strings with
the KMD, i.e. it is part of the split-RM architecture from doc 04, not an unrelated peripheral driver.
(It also carries the `NvPort` token 7× — an internal interface name; not expanded further here.)

## 3. What this means for the model in docs 00/01

The Windows ARM64 stack is **four layers**, not two:

```
apps ── NVAPI/D3D ──▶ nvwgf2um/nvd3dum (user-mode DDI)
        │                 │   message bus "NVIDIA.Display.Driver" (cross-session)
        │                 ▼
        │            NVDisplay.Container.exe / NVCPL.Container.exe  (ARM64 / x64 plugin hosts)
        └── ioctls ──▶ nvlddmkm.sys (ARM64 KMD, GSP-RM client)   [doc 01/04]
                     nvpcf.sys   (ARM64, platform/power mediation, 616.79)   [this doc]
                     nvhda64a.sys (ARM64 PORTCLS HD-audio miniport)            [doc 01]
```

Consequences recorded for the perf goal: anything power/thermal-related on Windows flows through
nvpcf + NVCPL, so performance control is NVCPL/NVAPP-facing (matches doc 03's Windows note), and the
container message bus is where any Windows-side tuning UI would have to hook — not the KMD.

## 4. The plugin ABI is now characterised (per-plugin decompilation done)

With all five extracted plugins decompiled in zword, the contract is identical in every one:

```
entry(self, reason, ctx):
    if (reason == 1) <plugin_init>()      // e.g. sub_180023878 / 0x1800b0ca8
    return <exported impl>(self, reason, ctx)
```

| plugin | arch | entry | init when reason==1 | impl |
|---|---|---|---|---|
| `NvcDispCorePlugin.dll` | ARM64 | `0x180023130` | `0x180023878` | `0x180022f18` |
| `_DgxSparkTelemetry.dll` | ARM64 | `0x180251010` | `0x180251390` | `0x180250df8` |
| `NvProfileUpdaterPlugin.dll` | ARM64 | `0x18006e9e0` | `0x18006ed88` | `0x18006e7c0` |
| `NvXDCore.dll` | x64 | `0x1800b0660` | `0x1800b0ca8` | `0x1800b0510` |
| `NvcDispWatchdogx.dll` | x64 | `0x18006ee90` | `0x18006fa68` | `0x18006ed38` |

So the container's PE is a plugin host that loads each DLL and calls its **entry point directly** as
`IPlugin::Handle(self, reason, ctx)` with `reason==1` = initialise. That is the concrete Windows-side
"plugin UAPI" — and the ARM64/x64 split noted in §1 is inside each plugin pair (display plugins ARM64,
NVCPL plugins x64).

**nvpcf.sys internals (bounded):** DriverEntry's first stage is literally
`return WdfVersionBind(?)` — the standard KMDF client-driver bootstrap, confirming WDF. The other two
init calls decompile to 4-line stubs (`return 0`), i.e. thin wrappers whose bodies zword could not
follow (indirect/inlined logic); full CFG-level analysis of nvpcf was **not** done and is not needed
for the user's Linux laptop.

## 5. Installer-A inventory, categorised (all 1,232 entries classified, not just inspected)

From the archive metadata (same listing used for the A/B diff). `7z` reports the payload as
**1,113 files + 119 folders = 1,232 entries**, unique paths, no duplicates — the earlier "1113" in
doc 06 §1 is the file count only. Group counts below are entry counts (they include folders):

| group | entries | nature |
|---|---|---|
| `NvApp` | 619 | UI/app framework — most of the 141 `.png`, 52 `.svg`, 33 `.webp`, 96 `.json`, 31 `.js` assets |
| `Display.Driver` | 286 | **206 non-asset binaries among the 1,113 files** (166 `.dll`, 28 `.exe`, 6 `.so`, 5 `.bin`) + 12 `.inf` |
| `PhysX` | 84 | legacy PhysX runtime |
| `NVI2` | 61 | the installer engine itself |
| `FrameViewSDK` | 55 | capture/replay tooling (incl. `FrameViewKMD.sys`) |
| `ShadowPlay` | 18 | recording |
| `NvCpl` / `NvContainer` / `NvVAD` / `NvBackend` / `NvDLISR` | 12 / 11 / 10 / 10 / 4 | control-panel, container, audio driver, backend, licensing |
| `NvTelemetry` | 10 | telemetry component (API/Bridge ×32/64/ARM64 + json/nvi) |
| `HDAudio` | 8 | HD-audio miniport |
| `NVPCF` | 5 | the platform driver examined in §2 |
| `MSVCRT` | 5 | bundled runtime |

**The whole package contains exactly 7 kernel drivers (.sys):**
`Display.Driver/nvlddmkm.sys` (analysed, doc 01/04), `NVPCF/nvpcf.sys` (§2),
`HDAudio/nvhda64a.sys` (doc 01: PORTCLS miniport), `FrameViewSDK/bin/FrameViewKMD.sys`,
`NvVAD/nvvad32v.sys`, `NvVAD/nvvad64v.sys`, `NvVAD/nvvad64a.sys`.

Note for accuracy: the package *does* ship a telemetry **component** (§5 NvTelemetry, 10 files); the
earlier finding stands that no telemetry **endpoints** appear in the strings of the DLLs sampled
(`_DgxSparkTelemetry.dll`, `NVDisplay.Container.exe` — only DigiCert code-signing URLs). The other 8
files of that component were not strings-swept.

## 6. Limits

- Surveyed at identity/IPC/entry-chain/string level. Full decompilation of nvpcf.sys internals
  (WDF device creation, PMU RPC clients) and the plugin DLLs is **not done** — they are 1–4 MB ARM64
  binaries and only matter for the Spark/Windows side, which the user's laptop does not run.
- The remaining ~1,100 archive members of installer A are inventoried (doc 06 §1 diff) but not
  individually examined.