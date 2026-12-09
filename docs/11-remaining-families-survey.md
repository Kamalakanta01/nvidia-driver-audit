# Remaining installer-A families — full sweep (841 files, everything outside Display.Driver)

Date: 2026-12-09. Method identical to doc 10, applied to the rest of installer A: one `7z x` pass
(`-x'!Display.Driver/*'`, 841 files / 978 MB / 10 s, tree at `REA/temp_work/aa`), then for every
binary: sha256 + size + 20-family strings sweep (`11-remaining-inventory.tsv`), PE header + export
table for all 196 PE files, and targeted strings for the drivers/telemetry components.
This closes the "~1,000 non-Display.Driver entries only extension-categorised" gap from doc 06 §6.

## 1. Population and classification

| family | files | what the sweep shows |
|---|---|---|
| `NvApp` (+ `NvApp.MessageBus`) | 590 + 7 | the Chromium-Embedded-Framework app shell: `libcrypto-3-arm64.dll` (**5,895 exports** — bundled OpenSSL), `libGLESv2.dll` (1,789), `libcef.dll` (216), `libEGL.dll` (113); 74 binaries carry `NVAPP`-related markers |
| `NVI2` | 60 | the installer engine (Wix `burn.pdb` path present), `NVPrxy32/64` |
| `PhysX` | 57 | legacy runtime (55 `PHYSX` markers; ships its own `cudart*_65.dll` with 216 exports each) |
| `FrameViewSDK` | 41 | **`FrameViewKMD.sys`** (KMDF) + `PresentMon_arm64.exe` + `TestSystemDataCollectors_arm64.exe` + a data-collector plugin (89–90 exports) — a full performance-monitoring toolchain shipped with the driver |
| `ShadowPlay` | 17 | 24 `SHADOW` markers across the recording stack |
| `NvCpl` | 11 | **`nvcpl.dll`, 383 exports** — the profile/power UI API: 38 `NvCplApi*Profile*`, `NvCplGetPowerMizerMenuItem(2)`, `NvCplGetThermalSettings`, `NvCplIsExternalPowerConnectorAttached`, `NvCplPerformDpLinkTraining` |
| `NvContainer` | 9 | container framework files (message bus) |
| `NvVAD` | 9 | **3 WaveRT audio kernel drivers** (x86/amd64/arm64) |
| `NvTelemetry` | 9 | telemetry component (see §2) |
| `NvBackend` | 9 | `NvBackendAPI64.dll` (164 exports) |
| `HDAudio` | 7 | HD-audio miniport `nvhda64a.sys` |
| `NVPCF` | 4 | `nvpcf.sys` already surveyed in doc 08 |
| `MSVCRT` | 4 | bundled runtime |

Full per-file identity (name, size, sha256 prefix, markers) is in
**`11-remaining-inventory.tsv`** — 202 binaries, 22 of them unmarked (installer/utility payloads).

## 2. NvVAD — the three audio drivers, identified

PE headers parsed (full parse — `fast_load` reports zeros for these):

| file | arch | entry RVA | base | timestamp | note |
|---|---|---|---|---|---|
| `NvVAD/nvvad32v.sys` | x86 | `0xa000` | `0x400000` | 2026-03-27 | subsystem 1 |
| `NvVAD/nvvad64v.sys` | x64 | `0xc000` | `0x140000000` | 2026-03-27 | DDK 6.1 |
| `NvVAD/nvvad64a.sys` | ARM64 | `0xe000` | `0x140000000` | 2026-03-27 | DDK 6.2 |
| `HDAudio/nvhda64a.sys` | ARM64 | `0x14810` | `0x140000000` | 2025-07-03 | PORTCLS miniport (doc 01) |
| `FrameViewSDK/bin/FrameViewKMD.sys` | ARM64 | `0x1560` | `0x140000000` | 2024-09-17 | KMDF (`FxStubBindClasses`, `__KMDF_CLASS_BIND_*` sections) |
| `NVPCF/nvpcf.sys` | ARM64 | `0x38f60` | `0x140000000` | 2026-08-30 | matches zword's entry (doc 08) |

All three NvVAD drivers leak the same build path — `C:\tmp\workspace\Nvidia_NVVAD_Driver_Build_withARMSupport_withAPO_Qemu\sw\gcomp\dev\src\NvVADWaveRT\_out\{x86,amd64,arm64}_release\` — i.e. **NvVAD is NVIDIA's WaveRT audio driver for virtual-GPU/APO/QEMU scenarios** (an x86 + x64 + ARM64 triple shipped in the *Notebook* package is consistent with GB10 hosting Windows guests on ARM64). `FrameViewKMD.sys` leaks `E:\p4\3846\sw\devrel\Playpen\yyao\VRBench\VR-FCAT\VROverlay\EnableVROverlay\FrameViewKMD\ARM64\Release\` — the VR-FCAT frame-capture overlay driver.

## 3. NvTelemetry — the one genuinely privacy-relevant finding of this audit

`NvTelemetry.json` (shipped, 634 B) is the component's runtime config and **does** name an endpoint:

```json
"openTracingConfig": { "accessToken": "<base64 token shipped in the file>",
                       "urlHost": "https://prod.otel.kaizen.nvidia.com/api/v2/reports",
                       "componentName": "NvTelemetry" }
```

plus `workingDirectory: <ProgramData>/NVIDIA Corporation/NvTelemetry`, `logFilePath: …NvTelemetry.log`
(25 MB cap), `productName: "NvApp"`, `productVersion: "11.0.9.588"`.
The manifest `NvTelemetry.nvi` says: `version="19.8.6.0"`, `timestamp="2026-08-10T22:02:57"`,
`disposition="demand"` (installed on demand, not by default), `hidden="true"`, requires
`NvContainer.LocalSystem`.

**Corrected claim:** doc 08 §1's "no telemetry endpoints" was verified only for the DLLs' strings
(which indeed contain nothing but DigiCert code-signing URLs — re-confirmed here for all 7 telemetry
DLLs). The endpoint lives in the JSON, not the binary. So the accurate statement is:
*the telemetry component reports to `prod.otel.kaizen.nvidia.com` via OTLP, is demand-installed, and
carries a shipped access token.* This is Windows-side only — irrelevant to the user's Linux laptop,
but relevant to anyone running the Spark/Windows driver.

## 4. Build-path leakage across the whole package — 314 unique internal PDB paths

Systematic `strings`/`\.pdb$` sweep over every extracted PE (both doc 10's tree and this one):

| root | paths | examples |
|---|---|---|
| `C:\dvs\p4\build\sw\dev\rel\…` (NVIDIA internal Perforce) | 215 | `sw/rel/gpu_drv/**r620/r621_44**/drivers/display/lddm/nvlddmkm/_out/winnext_aarch64_release/nvlddmkm.pdb`; `sw/devrel/libdev/NGX/snippets/rel_310_5|rel_tot/…`; `sw/devrel/Playpen/**`; `sw/gcomp/dev\|rel` |
| `C:\tmp\workspace\…` (build workers) | 37 | the three NvVAD paths above; `NvAppP1/qemu_NvAppWinNightly/_out/stage` |
| `C:\BuildAgent\work\<hash>\sw\…` (CI) | ~20 | PhysX device libs, GF client |
| third-party | rest | `C:\agent\_work\36\s\wix\build\ship\x86\burn.pdb` (Wix installer), Ghidra-visible `sw/rel/gpgpu` |

Two audit consequences:

1. **Independent confirmation of the KMD's provenance:** `nvlddmkm.sys` leaks
   `sw\rel\gpu_drv\r620\r621_44\drivers\display\lddm\nvlddmkm\_out\winnext_aarch64_release\nvlddmkm.pdb`
   — the *same* `r620/r621_44` branch that the GB10 GSP firmware's own symbols name
   (`gpu_drv_r620_r621_44_drivers_resman_build_gsp…`, doc 06 §5). Two independent artefacts now
   agree on the branch, and "winnext" confirms the Windows-on-ARM build.
2. **Full source-tree map of the package:** the leaked paths enumerate NVIDIA's internal layout
   (`sw/dev/gpu_drv`, `sw/devrel/libdev`, `sw/devrel/Playpen`, `sw/gcomp`, `sw/rel/gfclient`,
   `sw/rel/gpgpu`, `installer2.0/Build/Extensions/Out`) — useful orientation for any future work, and
   the list is preserved verbatim at `/tmp/opencode/pdbs.txt` (314 lines) for reference.

## 5. What this leaves open

- 590 `NvApp` + 60 `NVI2` + 57 `PhysX` entries are hashed and classified but are UI/installer/legacy
  payloads — per-file *inspection* of their assets (PNG/JSON/JS/HTML) adds nothing to a driver audit;
  they are inventoried in the TSV so nothing is unaccounted for.
- No decompilation of these components' internals (same judgement as doc 10: classification +
  API surface is the useful abstraction; ~1 GB of further closed code would not change the goal).
- NvTelemetry's 7 DLLs and 2 config files are now strings-swept; the component's *behaviour*
  (what events it actually sends) is not observable from the package alone.