# NVIDIA driver artifacts — analysis overview

Date: 2026-12-06. Analyst: OpenCode + REA (Ghidra 12.1.4) + binutils + source reading.

## Artifacts under analysis

| # | File | sha256 (prefix) | What it is |
|---|------|-----------------|------------|
| 1 | `621.47-rtx-spark-notebook-win11-arm64-international-whql.exe` | `5e278067…` | Windows 11 ARM64 driver package, RTX Spark (GB10), 1113 files / 5.2 GB unpacked (7z SFX) |
| 2 | `621.47-rtx-spark-notebook-win11-arm64-international-nsd-whql.exe` | `b140a006…` | Re-linked redistribution: **different `nvlddmkm.sys` build** (`ebb4d9c1…`) + ~251 differing entries. Analysis in docs 01/04 covers the *international* installer (A) — see doc 06 §1 |
| 3 | `NVIDIA-Linux-x86_64-620.85.02.run` | `7e4d8a1e…` | Linux x86_64 driver for GTX 1650 (TU117, PCI 10de:1f82 confirmed in tree), **1232 archive entries**, 1.9 GB payload, shell `.run` |

Extraction trees were deleted during decluttering (regenerable from these files); members are now
streamed out on demand with `7z x -so <installer> | tar -x -f - <member>`. The two analysed binaries
persist as hardlinks in the zword import root (`/home/kamal/Projects/Tools/zword-samples/`).

## Toolchain installed (all under `tools/` unless noted)

- Ghidra 12.1.4 PUBLIC (`ghidra_12.1.4_PUBLIC_20260921.zip`, extracted). Real install lives at
  `/home/kamal/Projects/REA/temp_work/ghidra_12.1.4_PUBLIC` (REA's provider checks with lstat and
  rejects symlinks there); `tools/ghidra_12.1.4_PUBLIC` is a symlink to it.
  Wired via `GHIDRA_INSTALL_DIR` in `/home/kamal/.config/opencode/opencode.jsonc` (rea server env),
  plus `TMPDIR=tools/rea-tmp` there — Ghidra's runtime DB needs real disk; `/tmp` is a 3.4 GB tmpfs.
  After editing the env, the rea MCP server process was killed and OpenCode respawned it.
- `tools/pyenv` — venv with capstone 5.0.7, pyelftools, pefile.
- `/home/kamal/Projects/REA/temp_work/rea_env` — venv with pwntools (REA_PWNTOOLS_PYTHON path).
- Java: openjdk-21 (`JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64`).

## REA usage notes (observed)

- `open_binary({path})` runs full Ghidra headless auto-analysis, then `binary_overview`,
  `search_procedures({pattern})`, `search_strings({pattern, limit})`,
  `analyze_function({procedure: name-or-0xADDR})` (needs exact symbol name or address; stripped PEs
  only have `entry`), `close_binary({})`. Sessions are ephemeral; evidence stays in the REA ledger.
- Results so far: `nvlddmkm.sys` → 53,022 procs / 10,402 strings; `nv-kernel.o_binary` → 16,003 procs
  / 44,145 strings, with original `src/…​.c:line` debug paths intact.
- zword MCP (separate server, import root `/home/kamal/Projects/Tools/zword-samples`): the
  protocol-level results — full GSP RPC/event table and perf ctrl IDs — are in
  `04-zword-deep-search.md` (+ `gsp-rpc-table.txt`).

## Architecture model (observed across all three artifacts)

```
app ──API──▶ closed user-mode libs ──ioctl──▶ host kernel driver ──RPC──▶ GSP firmware ON the GPU
                (glvkspirv/gpucomp/          (nvlddmkm.sys ARM64  /      (gsp_ga10x.bin /
                 libcuda.so x64)               nv-kernel.o_binary x64)    gsp_tu10x.bin)
```

- On Turing+ and GB10, clocks, power, scheduling and much of "RM" run in GSP firmware; the host
  driver is largely a memory/IOCTL/RPC shim. Host-side knobs steer GSP; they don't decide directly.
- Windows ARM64 package: everything closed. Linux 620 package: kernel side is open source
  (`kernel-open/`: 449 `.c`/`.h` files / 249,785 SLOC — counts verified in doc 06 §2/§6) + two closed
  unstripped prebuilt blobs (`nv-kernel.o_binary`, `nv-modeset-kernel.o_binary`); user-mode closed.
- Verified later: the audit trail is `06-audit-report.md`; the closed user-mode env knobs are in
  `07-user-mode-env-knobs.txt`; perf levers for the real laptop are `03-optimization-opportunities.md`.
