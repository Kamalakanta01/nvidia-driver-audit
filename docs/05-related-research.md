# Related research — what the literature says about this driver stack and your laptop

Researched 2026-12-09. Goal: find peer-reviewed / engineering evidence that either explains the
artefacts analysed in docs 01–04 or gives actionable levers for the target machine
(HP Pavilion 15-ec2xxx, GTX 1650 Max-Q TU117M 4 GB, MUX-less Optimus, nvidia-open **595.112.07**,
verified live — doc 06 §3). Additions from the audit sweep are marked in §4/§9.

Marked **[P]** peer-reviewed, **[G]** engineering/grey literature (blogs, issue trackers, vendor docs).
Numbers quoted are the papers' own reported results.

## 1. The closed NVIDIA stack: command submission and GSP

**Revealing NVIDIA Closed-Source Driver Command Streams for CPU–GPU Runtime Behavior Insight** —
ICPP 2026, ACM 10.1145/3832810.3832812 (arXiv 2604.26889; code `github.com/labcaesar/opengpu-driver-dev`). **[P]**
This is the closest paper to our binary analysis: it instruments the *same* submission path our
`nvlddmkm.sys` work maps (pushbuffer/GPFIFO, DMA engines), reconstructing the full command stream the
closed driver emits, and breaks driver overhead into stages: host-memory writes, H2D/D2H DMA,
host→device MMIO writes, completion signalling. Findings: CUDA picks different DMA submission modes by
transfer size; CUDA Graphs' lower launch overhead in newer releases comes from a *smaller command
footprint*; raw DMA-engine bandwidth can be measured with the driver bypassed, so driver overhead can
be isolated. Method: driver-mmap instrumentation + CPU debug registers.
**For your box:** the paper's headline is that at small batch/frame sizes the cost is dominated by the
submission path, not the silicon — the same conclusion as our RPC-shim finding (docs 02/04).
Practical forms of this: fewer, larger submissions (CUDA graphs for compute apps; Vulkan
`VK_EXT_shader_object`/pipeline prebuild for games).

**Boot, Bootstrap and Bridge (NVIDIA GSP background)** — **[G/P]** `linux-firmware` commit f4a3c72e (2023):
"the GSP is a RISC-V coprocessor... the proprietary driver's Resource Manager is split between a host
CPU portion (CPU-RM) and the GSP portion (GSP-RM)"; 62 MB of blobs, no stable ABI. NVIDIA README
ch.43/44 states the purpose plainly: *"Offloading tasks which were traditionally performed by the
driver on the CPU can improve performance due to lower latency access to GPU hardware internals."*
Post-2025 write-ups (`hansarnold.uk`, open-iov.org) describe the handshake we saw in code:
WPR2 carve → FWSEC verify → Booter → RISC-V start → RPC server. **This validates docs 04's
architecture model with an independent, non-binary source.**

**Blueprint, Bootstrap, and Bridge: A Security Look at NVIDIA GPU Confidential Computing** —
MLSys 2026. **[P]** GSP = the GPU's control plane, RMAPI over RPC + CPU–GSP DMA, FSP-validated signed
images. Useful as a *protocol-level* description of the RPC channel our 281-entry table (docs 04)
names (`GSP_RM_CONTROL` = function 76).

**Challenges in Firmware Re-Hosting, Emulation, and Analysis** — ACM CSUR 54(1) 2020, Wright et al. **[P]**
Covers exactly the problem we hit with the runtime-initialised dispatch table: re-hosting emulation
is standard practice, but *verification of the emulation itself* has no benchmarks.

## 2. Memory (the binding constraint on a 4 GB Max-Q card)

**A quantitative evaluation of unified memory in GPUs** — J. Supercomputing 76, 2020 (Yu et al.). **[P]**
Page faults are the bottleneck; eviction policies (Random, CAR, CLOCK-Pro) barely beat LRU; proposes
prefetch/pre-eviction + memory-aware throttling.

**Batch-Aware Unified Memory Management in GPUs for Irregular Workloads** — ASPLOS 2020
(10.1145/3373376.3378529). **[P]** NVIDIA's UVM batches faults (up to 256) — *large-scale serialisation*;
bigger batches + off-critical-path eviction → avg **2× speedup** over state-of-the-art prefetching,
27% lower batch processing time.

**Shared Virtual Memory: Design and Performance Implications** — ICPP 2024 (arXiv 2405.06811). **[P]**
NVIDIA UVM migrates in ranges/VABlocks (2 MB) with Least-Recently-Faulted eviction; SVM migrates
whole ranges (4 KB–1 GB) — "equivalent to the most aggressive prefetching" and a source of thrashing.

**HELM: Characterizing Unified Memory Accesses** — SC '25 (10.1145/3712285.3759812). **[P]**
Access-pattern metrics from driver telemetry guide migration policy; **3.5× avg speedup** over default
oversubscription behaviour. Also documents the exact fault path (fault buffer → host interrupt →
batch of ≤256 → map/migrate/unmap) = the `nvidia-uvm.ko` path we mapped in doc 02.

**Compiler Assisted Hybrid Implicit/Explicit GPU Memory Management** — SC '19, Li & Chapman. **[P]**
Prefetching removes fault overhead; thrashes under oversubscription; pinning data on host helps
irregular patterns.

**Selective Memory Compression for GPU Memory Oversubscription (SMC/SLCP)** — ICPP '24. **[P]**
Compressing read-only pages: **+53% / +60%** at 125% / 150% oversubscription.

**For your box:** with 4 GB VRAM + 6.6 GiB usable RAM, UVM thrashing is the most likely *silent*
performance killer for large scenes/textures. Actionable: keep GPU working set < ~3.5 GB, prefer
explicit movement over implicit UM in apps that expose it, watch `nvidia-smi` memory + page-fault-ish
stall behaviour; kernel-side `uvm_perf_*` knobs (doc 02/03) are the tuning surface.

## 3. Scheduling and preemption

**Chimera: Collaborative Preemption for Multitasking on a Shared GPU** — ASPLOS '15. **[P]** SM
flushing + context switching + draining: 0.2% deadline misses at 15 µs preemption latency target.
**GCAPS: GPU Context-Aware Preemptive Priority-Based Scheduling** — ECRTS 2024 / arXiv 2406.05221. **[P]**
NVIDIA's TSG runlist is **round-robin with no user interface to set timeslices or priority** — this is
a documented dead end for tuning; GPU context switch costs 50–750 µs (register-file save + cache flush).
**GPreempt** — USENIX ATC '25: switch-based preemption, ~200 µs average. **PipeSwitch** — OSDI '20:
task-switch overheads of seconds in real serving stacks.
**For your box:** no safe knob here — games are single-context; the only real lever is not letting other
processes share the card (close Chrome/compositor load while gaming, use PRIME render-offload).

## 4. Optimisation mathematics / autotuning (applies to *your* code, not the driver)

**OpenTuner** — PACT '14; **CLTune** — MCSoC '15; **Kernel Tuning Toolkit benchmark set** — FGCS 2020;
**BAT 2.0: Towards a Benchmarking Suite for Kernel Tuners** — IPDPSW '23 + IEEE TEVC 2023
(Schoonhoven et al., 26 kernel spaces, 9 GPUs, 16 black-box optimisers, PageRank-based difficulty
metric). **[P]** Consistent finding: search spaces are discrete/non-convex; optimal parameters do **not**
transfer across architectures (58.5–99.9% of optimal when ported); dual annealing/ILS do well;
counter-intuitively CLTune's SA/PSO did not beat random search there.
**Accelerated Auto-Tuning of GPU Kernels for Tensor Computations** — ICS '24: order-of-magnitude
faster tuning in TVM for equal performance.
**Going green: optimising GPUs for energy efficiency through model-steered auto-tuning** — arXiv 2211.07260:
tuning for *energy* gave +50.9% efficiency at −27.5% speed on GEMM (A100) — i.e., the
efficiency/latency trade curve is kernel-specific, not universal.
**For your box:** irrelevant to gaming, but if you ever write image/video code, autotune per-device —
never trust transferred constants. Also explains why "one size fits all" GPU settings guides are junk.

## 5. Image processing / graphics pipelines (the gpucomp domain in doc 02)

**Halide (PLDI '13)** and **Automatically Scheduling Halide Image Processing Pipelines (SIGGRAPH '16,
10.1145/2897824.2925952)**: decouple algorithm from schedule; autoscheduler beats expert hand
schedules in seconds, no auto-tuning needed. **[P]**
**Efficient automatic scheduling of imaging and vision pipelines for the GPU** — OOPSLA '21
(10.1145/3485486): two-phase search + hierarchical sampling + memoisation → 49× faster compile,
schedules 1.7× faster than prior automatic (up to 5×), competitive with human experts. **[P]**
**Schedule Synthesis for Halide Pipelines on GPUs** — TACO 2020: +10% over manual schedules. **[P]**
**Guided Optimization / Roly-poly** — arXiv 2107.12567: novices with guidance reached 16.5 ms vs
82 ms manual vs 9.8 ms expert vs 12.7 ms autoscheduler. **[P]**
**RL schedule optimisation for Halide** — WSCAD '19. **[P]**
**For your box:** the NVIDIA `libnvidia-gpucomp` (130 MB) / `libnvidia-glvkspirv` stack that shows up in
our inventory (doc 02) is the same problem domain — translate IR → GPU machine code with schedule
choices. It is *why* the shader-disk-cache knob (doc 03 Tier 0) is the single biggest lever: the
compiler cost is real, per-device, and the literature shows it can't be precomputed portably.

## 6. Shader/pipeline compile cost and stutter (grey lit, but directly on your machine)

- **ValveSoftware/steam-for-linux#11392** (2024): "the nvidia driver is pruning the shader cache...
  making it useless for games with many gigabytes of shaders under the default settings, as cold cache
  effects will persist" — 90% of fossilize_playback shaders were already cached yet recompiled.
  **[G]** → `__GL_SHADER_DISK_CACHE_SKIP_CLEANUP=1` + larger `__GL_SHADER_DISK_CACHE_SIZE` (doc 03).
- **Fossilize#318** (2026, GTX 970): 10 s replay timeout kills workers → cache never completes; raising
  to 60 s made it finish and be reusable. **[G]** → if a game's "processing shaders" hangs, raise the
  timeout / precompile once, then it's reusable.
- **Fossilize#312**: pre-caching spiked to 22–23 GB RAM → kernel OOM on a 32 GB box. **[G]** → *relevant
  to your 8 GB machine*: don't precompile all pipelines of a huge game at once; prefer in-game warmup.
- **Unreal tech blog (Feb 2025)** "Game engines and shader stuttering": PSO precaching + priority boost
  for needed pipelines; consoles have no problem because they ship per-GPU compiled shaders. **[G]**
- **Godot 4.4 / Redot docs** "Reducing stutter from pipeline compilations": ubershaders/specialisation
  constants; precompile early on a scene that touches the features you need. **[G]**
- **Igalia v3dv pipeline-caching analysis** (2021): cold vs hot cache changed 2 fps → 8 fps in one
  app; pre-creating pipelines is best, disk cache second. **[G]**

## 7. Power / energy on a Max-Q laptop

- **Verified instruction-level energy consumption for NVIDIA GPUs** — CF '20 (Arafa et al.). **[P]**
  Software power estimates (NVML) verified against hardware measurement; per-instruction-category
  energy; useful methodology if you want to *trust* `nvidia-smi` power numbers.
- **Predicting Power Consumption of CUDA Kernels (program analysis + ML)** — TMPECS 2023
  (10.1145/3603533). **[P]** Per-kernel power models from static analysis + counters.
- **V-SYNC-aware GPU DVFS governor** — ISQED '25. **[P]** −3% energy/frame, **−37% FPS variation** by
  using vblank as the frequency deadline. For your box: *cap FPS at the panel refresh* — you get the
  same smoothness with less heat, which sustains clocks (RTSS `__GL_SYNC_TO_VBLANK`/`__GL_VRR_ALLOWED`).
- **Graphics-aware power governing (MobiSys '19)**, **Trident (TMC 2026)**, **Cooperative CPU-GPU DPM
  (UC Irvine thesis 2017)**, **Integrated CPU-GPU power management (DAC '14)**, **Phase-based low power
  (Electronics 2022)**. **[P]** All study *mobile* CPU+GPU co-management; the transferable lesson is
  that the GPU is rarely the only limiter — the CPU governor, display and copy path matter too.
- **GPU-Virt-Bench** — arXiv 2512.22125. **[P]** Formalises overhead metrics (launch latency, NVML
  polling overhead) — handy as a measurement checklist template.
- **Leveraging NVML GPM** — SCA/HPCAsiaWS '26. **[P]** Key caveat for anyone reading `nvidia-smi`:
  `GRAPHICS_UTIL` ≠ `SM_UTIL`, and both depend on instant clock; they give a post-processing model
  (ticks×freq) to interpret utilisation during DVFS. **Use this before believing any "GPU at 5%" claim.**

## 8. General driver knowledge (why this stuff is hard, and what breaks)

- **Ryzhyk et al.** (via MoIO/reference counts): ~38% of Linux driver bugs are **device-protocol
  violations**, 23% generic programming, 20% OS-protocol, 19% concurrency. **[P]**
- **EH-Test** (USENIX ATC '16): error-handling code is the bug magnet — 731 driver patches studied,
  ~41% touched error handling; found 50 real bugs in 15 drivers. **[P]**
- **SymDrive** (OSDI '12), **DDT** (USENIX ATC '10, closed-source binary drivers), **Drifuzz** (SEC '22,
  12 Linux driver bugs/2 CVEs), **DCUAF** (USENIX ATC '19, 559→679 concurrency UAF bugs across
  3.14→4.19). **[P]** The reason a "small tweak" to a kernel module is not small: most failure modes
  are rare-path and hardware-dependent — which is exactly why the doc-03 plan is knob-first
  (`NVreg_*`, modprobe params) and rebuild-second, and why every step must be reversible.

## What this changes for the plan in doc 03

1. **Do not spend effort on GPU scheduling/preemption or driver-code tuning** — GCAPS documents no user
   interface for timeslices/priority; the wins are elsewhere. (Removes a whole tier of tempting but
   pointless work.)
2. **Shader/pipeline compile cache is confirmed by three independent literatures** (Halide/autosched,
   Unreal/Godot/Valve issues, ICPP'26 submission cost) as the dominant first-run cost. Keep doc 03
   Tier-0 #1 as the top action.
3. **Add FPS cap at panel refresh** (evidence: V-SYNC-aware DVFS paper; reduces thermal throttling risk
   on a Max-Q card).
4. **Treat `nvidia-smi` utilisation with suspicion** (NVML GPM paper): validate with clocks+power
   counters under load before concluding anything.
5. **UVM is the second enemy after shader compile** on a 4 GB card — keep working sets well under VRAM
   capacity rather than relying on oversubscription (5 papers agree).

## 9. GPU security and forensics (why "any way possible" stops at the safe line)

- **Jellyfish** — WOOT '13 / GitHub `nwork/jellyfish` (2015): LD_PRELOAD + OpenCL GPU rootkit PoC.
  Its claims were checked by Intel/McAfee (PCWorld 2015): DMA snooping needs kernel privileges,
  "persistence" is data-in-VRAM + a host stub, not autonomous code execution, and orphaned GPU code
  trips TDR. **[P/G]**
- **"You Can Type, but You Can't Hide: A Stealthy GPU-based Keylogger"** (2013) and **Demon** keylogger
  PoC (Ars Technica 2015). **[P/G]**
- **A Survey of Techniques for Improving Security of GPUs** — arXiv 1804.00114; documents the in-kernel
  NVIDIA driver binary-patch attack that maps sensitive host memory into an unprivileged GPU app.
  **[P]**
- **A Survey of Cloud-Based GPU Threats** — Trend Micro 2024. **[P]**
- **Most relevant to us: "A step in a new direction: NVIDIA GPU kernel driver memory forensics"** —
  DFRWS / Forensic Science International 2024. Built **NVSYMSMAP**, parsed NVOC class definitions from
  *both* the open-source and the closed-source 525 driver, documenting **263 structures in the open
  modules and 67 undocumented structures only visible in the closed binary**. Method-level
  justification for the whole approach in docs 02/04 (analyse the closed core because the open one is
  incomplete), plus a reminder of what an attacker with the same tools can see. **[P]**

**Consequence for the plan:** any "optimisation" that needs a patched/pwned kernel module, an
LD_PRELOAD hack of the user-mode stack, or firmware patching crosses from tuning into the exact
threat area this literature describes — and would break signature/verification, driver/firmware
version cohesion (GSP requires matched sets), and the user's "without bricking" constraint.
Stick to documented knobs (NVML, module params, env vars, app settings).

## 10. Video encode/decode on this specific GPU (NVENC generation matters)

- **GTX 1650 (TU117) ships the Volta-generation NVENC, not the Turing one** — NVIDIA's own spec pages,
  2019; Tom's Hardware / TechPowerUp / dsogaming all confirmed it, including that TU116/TU106 re-SKUs
  of the "1650" name *do* have Turing encoders. Turing's encoder is **~15 % more efficient** and adds
  HEVC B-frames / anti-artifacting. **[G]**
- NVIDIA's **NVENC Application Note** gives the per-preset/rate-control throughput tables (P1…P7,
  CBR/VBR, LL/HQ) and states performance *scales almost linearly with GPU clocks* — so FPS-capping the
  game and locking clocks (doc 03) also stabilises encode throughput, and preset choice is a direct
  quality↔performance knob. **[G]**
- NVENC is a fixed-function block independent of the graphics/CUDA cores; recording while gaming costs
  memory bandwidth rather than SM time (TechPowerUp threads quantify the "small" 3D hit). **[G]**

**Consequence:** don't expect Turing-class streaming numbers from this laptop, and treat
preset/rate-control as the tuning surface; the graphics-side wins are unaffected.

## 11. GPU hangs and recovery (the "don't brick" boundary)

- **TDR (Windows)**: default **2 s** preemption timeout (`TdrDelay`), recovery via
  `DxgkDdiResetFromTimeout`; bugcheck `0x117 VIDEO_ENGINE_TIMEOUT_DETECTED` after 5+ hangs in a
  minute, `0x141` engine timeouts and `0x142` application-blocked are per-process, not system-killing.
  Microsoft explicitly warns: *"End users shouldn't manipulate these registry keys."* Nsight's own docs
  note that raising `TdrDelay` "can cause significant delays resetting the device" — i.e., debugging
  shortcuts *trade responsive recovery for launch latency*. **For the user's box (Linux), the analogue
  is `NvReg_RegistryDwords`-reachable timeouts and any module knob that lengthens fault handling — treat
  as debug-only, never as a performance lever.** **[G]**
- **AMD Radeon GPU Detective (GDC '24)** catalogs GPU-crash causes: app API misuse ≫ driver bug, infinite
  shader loops, oversized dispatch, page faults, use-after-evict. On Linux the equivalent triage path is
  `nvidia-smi -q` + `dmesg` (RM logs; `ResmanDebugLevel` is currently maxed, doc 06 §3) and
  `nvidia-bug-report.sh` (ships in the 620 `.run`). **[P/G]**
- **Experimental Findings on the Sources of Detected Unrecoverable Errors in GPUs** (NSREC '21): with ECC
  disabled (consumer cards), FIT-rate style analysis of silent-data-corruption — an argument for keeping
  memory/voltage settings stock. **[P]**

**Consequence:** every safe-tuning rule in doc 03 keeps recovery paths intact: no timeouts raised, no
firmware/ABI mixing, no null-driver stunts; a hang is recoverable, a mismatched GSP/RM set is not.

## 12. The upstream alternative: Nova (Rust), and a *stable* GSP ABI

- **Nova** (Red Hat/NVIDIA, Danilo Krummrich + John Hubbard, LPC 2026): `nova-core` + `nova-drm`, Rust,
  upstream, GSP-only, intended successor to Nouveau; **GSP boots and unloads cleanly on Turing through
  Blackwell** in mainline nova-core. Architecture split (core/DRM, GSP as HAL over IPC) is a third-party
  confirmation of the model in docs 02/04. **[P/G]**
- **The load-bearing new fact:** NVIDIA's GSP-RM team now provides **stable "GMC (GPU Management
  Controller) APIs"** per Nova feature, because Nova loads firmware from linux-firmware independently of
  the kernel, so the interface *must* stay stable. Nova restricts itself to GMC APIs rather than the
  older "RPC RM APIs" (temporarily using r570.144 during bring-up), and upcoming drivers (after r615)
  will have a stable GSP-RM ABI. **[P]**
- Kernel docs: `doc/gpu/nova/` in mainline; LWN analyses (990736, 1013279, 1079085) describe the
  version-generated-Rust-from-C-headers approach to the unstable firmware ABI. **[G]**

**Consequence for this machine (Turing GTX 1650):** the long-term fully-open path exists and covers
Turing; today Nova lacks vidmem allocation, channel management and GR contexts, so it cannot replace
nvidia-open yet — but GMC/stable-ABI work is the thing to watch, and it validates the doc-02 decision
to spec the host↔GSP interface rather than patch around it.