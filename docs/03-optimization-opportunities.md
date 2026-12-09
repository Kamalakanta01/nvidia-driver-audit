# Where to optimize — the actual PC

Target machine (verified live 2026-12-09, doc 06 §3): HP Pavilion Gaming 15-ec2xxx, Ryzen 5 5600H, **GTX 1650
Max-Q (TU117M, 4 GB, Volta-generation NVENC — see below)**, MUX-less Optimus (Vega iGPU drives the panel),
Ubuntu 26.04.1, **kernel 7.0.0-48-generic**, **nvidia-open 595.112.07**, 8 GB RAM (6.6 GiB usable), zram swap,
**Wayland** (X11 no longer in use). Already tuned there: kdump off, `vm.page-cluster=0`, gamemode ini,
governor=performance. `nvidia-settings` on the box is stale (510.47) — use `nvidia-smi`/NVML only.

Architecture constraint (observed, see 02): on Turing, clocks/power/scheduling run in **GSP firmware**;
host driver code steers it via RPC (`GSP_RM_CONTROL`, `NV2080_CTRL_CMD_PERF_SET_POWERSTATE` → GSP).
So expect biggest gains from settings/cache/app behavior, then kernel-module tweaks; GSP itself is not modifiable.

## Tier 0 — no code, apply first (ranked by expected effect on this box)

1. **Shader disk cache** (biggest documented win; `libnvidia-gpucomp` compile storms peg all cores,
   default cache ~1 GB gets pruned → recompiles every launch). Set system-wide (`/etc/environment`):
   ```
   __GL_SHADER_DISK_CACHE=1
   __GL_SHADER_DISK_CACHE_PATH=/home/kamal/.cache/nvidia
   __GL_SHADER_DISK_CACHE_SIZE=10737418240
   __GL_SHADER_DISK_CACHE_SKIP_CLEANUP=1
   ```
   (Evidence: multiple 2024–2026 reports; vars confirmed present in `libnvidia-glcore.so` and
   `html/openglenvvariables.html`.)
2. **Clocks/power via NVML** (works on Turing despite man page): `nvidia-smi -pm 1` (persistence —
   **measured Disabled, so this is an unclaimed win**), `nvidia-smi -lgc min,max` (lock clocks; avoids
   downclock spikes). **`-pl` does nothing here**: measured Current = Requested = Default = Max =
   50.00 W, so there is no power-limit headroom to claim on this card. `nvidia-smi -ac` N/A on Turing.
2b. **New (verified this audit, doc 07 — these exist in the 620 binaries but in *none* of NVIDIA's
    docs)**: `__GL_FORCE_DIRECT=1` (force direct rendering — the cache and fast paths are disabled for
    indirect), `__GL_CONSTANT_FRAME_RATE_HINT`, `__GL_FLUSH_CONTROL`, `__GL_SHADER_DISK_CACHE_APP_NAME`,
    `__GL_SHADER_DISK_CACHE_FORMAT_COMPATIBILITY`, `__NV_PRIME_RENDER_OFFLOAD_PROVIDER` (pins which
    NVIDIA GPU is used for offload — relevant with the Vega iGPU also present), `__VK_ENABLE_DEVICE_GROUPS`,
    `__GL_APPLICATION_PROFILE`, `__GL_SINGLE_THREADED`. Undocumented = undocumented: set one at a time
    and revert if behaviour changes.
   Two more from round 2 of the survey (doc 07): `__EGL_EXTERNAL_PLATFORM_CONFIG_DIRS` /
   `__EGL_EXTERNAL_PLATFORM_CONFIG_FILENAMES` in `libEGL_nvidia.so` — pick which EGL platform/device a
   Wayland/GBM app binds to, the EGL-side counterpart of offload selection. Verified knob-free:
   `libcuda.so`, `libnvidia-gpucomp`, `nvvm`, `ptxjitcompiler`, `ml`, `rtcore`, `cfg`, `fbc`, `present`,
   `optical-flow` — so Tier 0 is the *complete* env knob surface, not a sample.
3. **Reduce sync/latency overhead** per game: `__GL_SYNC_TO_VBLANK=0` / `__GL_VRR_ALLOWED=1` (if VRR panel),
   `__NV_DISABLE_EXPLICIT_SYNC=1`, `__GL_THREADED_OPTIMIZATIONS=1`.
4. **App-side**: Vulkan pipeline cache + `fossilize_replay` priming; `VK_EXT_shader_object` to move
   compiles off the draw path (NVIDIA ignores `VK_PIPELINE_CREATE_DISABLE_OPTIMIZATION`); fewer pipeline
   variants; DXVK/VKD3D cache paths set explicitly; on Optimus always launch with
   `__NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia`.
5. **Memory pressure** (8 GB box, 6.6 usable): the gpu-tune kdump reclaim is the big one (done);
   keep zram swap; avoid Chrome + game + compile storm simultaneously; watch `nvidia-smi` memory.

## Tier 1 — open kernel module (legal to modify; use 595.112.07 sources to match the running driver)

**Build verified on this box (doc 06 §7c):** the matching tag `595.112.07` of
`github.com/NVIDIA/open-gpu-kernel-modules` is cloned at `tools/src-595.112.07/` and `make modules`
succeeds against the installed kernel headers — all five `.ko` (`nvidia.ko` 36.8 MB,
`nvidia-uvm.ko` 57.2 MB, `nvidia-drm.ko` 5.6 MB, `nvidia-modeset.ko` 3.7 MB, `nvidia-peermem.ko` 0.4 MB)
with `vermagic=7.0.0-48-generic version=595.112.07`, matching the installed modules. Note the tag
builds the RM core from `src/` too (3,284 files / 1.97M SLOC) — the "closed core" framing in Tier 2
only applies to the 620 `.run` package. Build caveat: the path must be space-free (the NVIDIA kbuild
splits the source path in CFLAGS).

- Rebuild `nvidia-open` via DKMS with `-O3`/LTO (Kbuild flags) — safe baseline, now proven to compile.
- Module params to test one at a time (`/etc/modprobe.d/nvidia.conf`, see `nv-reg.h:1060-1114`):
  `options nvidia NVreg_InitializeSystemMemoryAllocations=0` (skip sysmem zeroing),
  `NVreg_EnableMSI=1`, `NVreg_EnablePCIeGen3=1`, `NVreg_EnablePCIERelaxedOrderingMode=1`,
  `NVreg_MemoryPoolSize=…`; UVM knobs `uvm_perf_thrashing_*`, `uvm_channel_num_gpfifo_entries`,
  `uvm_page_table_location` for compute workloads.
- `NVreg_RegistryDwords="Key=Val;…"` reaches into the RM registry (keys visible as strings in
  the tag's sources, e.g. `RmCeEnableAutoConfig`, `RmCeUseGen4Mapping`) — undocumented, test singly.
- Hot paths to profile with `perf` before editing: UVM fault replay (`uvm_gpu_replayable_faults.c`),
  push (`uvm_push.c`/`uvm_channel.c`), mmap (`nv-mmap.c`), shrinker (`nv-vm.c`) — all in the cloned
  `src/`+`kernel-open/` tree now on disk.
- Display path (DRM/nvkms) is irrelevant here — the panel is on Vega; the 1650 only does render-offload.

## Tier 2 — closed components: optimize around them, don't patch them

`libnvidia-gpucomp`/`glvkspirv`/`nv-kernel.o_binary`/`gsp_tu10x.bin` stay binary. Levers: the env vars above,
API-usage patterns (pipeline caches, shader objects), and profiling to find host-side overheads.
Cleanroom note: any reimplementation must be written only from specs like these docs — no copied code.

## Tier 3 — fully open alternative

Mesa **NVK + Zink** supports Turing (conformant Vulkan 1.4; OpenGL 4.6 via Zink since Mesa 25.1) and is
100% modifiable, but 2026 benchmarks: still ~50–90% of proprietary in most titles, no CUDA, no DLSS on
Turing (no tensor cores anyway). Choose for openness, not speed.

## Windows/RTX Spark side

All closed; optimization there is NVCPL/NVAPP settings only. Understanding artifacts: see
`01-windows-arm64-nvlddmkm.md` (entry/dispatch/GSP-RPC surface).

## Risks / limits

- RegistryDwords keys are undocumented internals — wrong values can hang the GPU; change one at a time, keep a revert.
- 1650 Max-Q thermal limits cap clock gains; measure with `nvidia-smi -q -d CLOCK,POWER,TEMPERATURE` under load.
- Ghidra sessions are ephemeral (re-import on reopen); evidence cited here is in `docs/` + REA ledger.
