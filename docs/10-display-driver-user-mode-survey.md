# Display.Driver user-mode survey — 208 binaries, classified and API-mapped

Date: 2026-12-09. Method: one-pass extraction of `Display.Driver/*` from installer A
(`7z x`, 272 entries / 4.15 GB / 16 s), then for every binary: sha256, size, and a `strings` marker
sweep; plus PE export-table parsing (pefile) for the 25 highest-impact components. Full data:
**`10-display-driver-inventory.tsv`** (name, size, sha256 prefix, markers). This closes doc 06 §6's
"~200 Display.Driver binaries never inspected" row at classification + API-surface level.

## 1. What the 208 binaries are (marker families)

| marker | meaning | count |
|---|---|---|
| `NVAPI` | mentions the NVAPI string surface | 80 |
| `PTX` | references PTX (CUDA IR) | 72 |
| `VK` | Vulkan | 50 |
| `D3D12` | Direct3D 12 | 43 |
| `GSP` | speaks the GSP/RM vocabulary (host↔firmware RPC) | 35 |
| `AUD` | audio-related strings | 33 |
| `DISP` | display-related strings | 30 |
| `OPTIX` | OptiX / ray-tracing | 29 |
| `NVENC` | video encode API | 27 |
| `MFT` | Media Foundation Transform | 22 |
| `NGX` | DLSS/NGX | 21 |
| `CONT` | container/plugin framework | 17 |
| `CAM` | NvCamera | 12 |
| `GLENV` | carries `__GL_*` env knobs | 4 |
| `PHYSX` | PhysX | 9 |
| (none) | loaders, resource blobs, shell extensions, message bus, telemetry stubs | 44 |

The 44 unmarked ones are all identifiable by name/role (see the TSV): `NvMessageBus.dll`,
`nvMeTelemetryDLL.dll`, `dbInstaller.exe`, `libcuda_loader.so`, `libnvidia-ml_loader.so`,
`nv3dappshext*.dll`, `nvcubins.bin` (74 MB CUDA binary blob), `nvdrsdb.bin`, `nvdxgdmal*.dll`,
`nvcudla.dll`, `nvlicensings*.dll`, `nvmemmapstorage*.dll`, `ReShadeFXC*.exe`, `nvdispco64.exe`.

**New component identities the survey surfaced** (none were in the docs before):

- `libnvd3d12scax.so` — **498,597,080 B**, the single largest artefact in the package: D3D12 shader
  cache/compiler with GSP+NVAPI+D3D12+VK+OptiX+CAM+PTX+DISP markers.
- `libnvidia-gpucomp.so` — 120,881,480 B: the **Windows package does ship the shader compiler**
  (previously assumed Linux-only), alongside `nvgpucomp32/64/a64.dll` (93–116 MB each).
- `libnvidia-tileiras.so` — 102,070,640 B + `nvtileirasa64.dll` 75 MB: the **Tile IR assembler**
  (Turing-and-later shader IR front end), confirming the compile chain in doc 05 §5 ends in a
  vendor-specific IR, not straight PTX/SPIR-V.
- `nvdxdlkernels*.dll` — 174 MB + 105 MB: precompiled DirectX ray-tracing kernel blobs (GSP+NGX+PTX).

## 2. API surface of the high-impact components (PE export tables)

| component | exports | notable entry points |
|---|---|---|
| `nvapi64.dll` / `nvapi64_impl.dll` / `nvapia64_impl.dll` / `nvapi.dll` | **2** | `nvapi_QueryInterface`, `nvapi_Direct_GetMethod` — **the entire NVAPI surface is reached through the query interface** (all functions are undocumented IDs, no named exports) |
| `nvldumd.dll` / `nvldumdax.dll` (loader) | 11 | `NVAPI_Thunk`, `NVDEV_Thunk`, `NVAPI_DirectMethods`, `GetNvCameraUsageMode` |
| `nvwgf2um.dll` (OpenGL UMD x64) | 10 | `NVAPI_Thunk`, `NVDEV_Thunk` (thin thunk layer) |
| `nvwgf2umax.dll` (OpenGL UMD ARM64) | 9 | same thunk set |
| `nvd3dum.dll` / `nvd3dumax.dll` (D3D9/11 UMD) | 3 | `OpenAdapter`, `QueryOglResource`, `SetDependencyInfo` |
| `nvogla64.dll` (OpenGL ICD ARM64) | 33 | `DrvCreateContext`, `DrvCopyContext`, … (classic ICD `Drv*` surface — *exports*, unlike Linux where Mesa's GLX is an internal ABI) |
| `nvcuda64.dll` / `nvcudaa64.dll` (CUDA driver) | **767** | `cuArray3DCreate…` (full driver API) |
| `nvml.dll` / `nvml_arm64ec.dll` (NVML — what `nvidia-smi` uses) | **440** | `nvmlComputeInstanceGetInfo_v2`, … |
| `vulkan-1-a64.dll` (Vulkan ICD) | **265** | `vkAllocateCommandBuffers`… |
| `nvoptix64.dll` (OptiX) | 2 | `optixQueryFunctionTable`, `rtGetSymbolTable` (OptiX 7 = function table) |
| `nvencodeapi64.dll` (NVENC) | 2 | `NvEncodeAPICreateInstance`, `NvEncodeAPIGetMaxSupportedVersion` |
| `nvd3d12sc.dll` / `nvd3d12scax.dll` (D3D12 shader compiler) | 5 / 4 | `D3D12OpenCompilerDDI`, `D3D12SC_GetFunctionTable` |
| `nvvma64.dll` (video memory allocator + JIT) | 24 | **`NvCliCompileBitcode`, `NvCliCompileProgram`, `NvCliCompileLogFree`** — the runtime compile/JIT entry points that the shader-cache discussion (doc 05 §6, doc 03 Tier-0) ultimately lands in |
| `nvdirectsrax.dll` (DLSS/NGX impl) | 48 | `NGX_SNIPPETS_GetRequiredDriverSupport`, `NVSDK_NGX_D3D11_CreateFeature` |
| `nvptxjitcompilera64.dll` (PTX JIT/linker) | 27 | `__cuda_CallJitEntryPoint`, `nvLinkerAddCubin`, `nvLinkerAddFatbin` |

Consequences for the docs:

1. **The 2-export NVAPI shape confirms doc 01/04's dispatch architecture from a second, independent
   angle**: the user-mode "API" is a query interface, and the real work is behind
   `nvapi64_impl.dll`/`nvldumd.dll` thunks into the same ioctl path we mapped
   (`nvldumd.dll` is exactly the thunk layer to `nvlddmkm.sys`).
2. **`NvCliCompileBitcode`/`NvCliCompileProgram` are the concrete compile entry points** behind the
   disk-cache and stutter findings (doc 05 §6): the cache stores the output of these, which is why
   a driver upgrade ("cached binaries are driver-version specific") invalidates everything.
3. The Windows build ships the same compiler/IR stack as Linux (`gpucomp`, `tileiras`) — so doc 02's
   note that the compile chain is vendor-proprietary now has Windows-side evidence, not just the
   Linux `libnvidia-gpucomp.so` survey.

## 3. Limits

- 208/208 binaries are classified and 25 are API-mapped; that is the whole population of
  `Display.Driver`. What is **not** done is decompiling their internals (~4 GB of closed code) — the
  classification + export surface is the useful abstraction for this audit, and full decompilation
  would add nothing to the user's perf goal (doc 06 §6 keeps this row open, with reason).
- The `NvTelemetry` component's other 8 files (API/Bridge ×32/64/ARM64, json, nvi) remain
  strings-unswept; the two sampled files contained only code-signing URLs (doc 08 §1).