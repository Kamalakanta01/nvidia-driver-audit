# NVIDIA driver analysis & audit

Public record of a reverse-engineering and systems audit of three NVIDIA driver artefacts, the
live machine they run on, and the surrounding literature. Everything here is **our own analysis,
measurement and prose** — no NVIDIA code, binaries or documentation is redistributed.

- **Target machine** (the reason this exists): HP Pavilion Gaming 15-ec2xxx, Ryzen 5 5600H,
  GTX 1650 Max-Q (TU117, 4 GB), MUX-less Optimus, Ubuntu 26.04.1, kernel 7.0.0-48, nvidia-open
  595.112.07, 8 GB RAM.
- **Goal**: understand the closed driver stack well enough to optimise this GPU safely, and leave a
  verifiable audit trail. Cleanroom rule: docs are the spec; any reimplementation is written from
  the spec, never from copied code.

## What's here

| file | contents |
|---|---|
| `docs/00-overview.md` | artefacts, hashes, toolchain, the architecture model |
| `docs/01-windows-arm64-nvlddmkm.md` | Windows KMD: entry → DriverEntry → IRP dispatcher → GSP-RPC surface |
| `docs/02-linux-rm-core.md` | Linux open modules + the closed RM core; perf/clock path with pseudocode |
| `docs/03-optimization-opportunities.md` | ranked, reversible levers for the real laptop |
| `docs/04-zword-deep-search.md` | GSP RPC/event surface (281 names) and perf ctrl IDs |
| `docs/05-related-research.md` | 12 literature fields, graded |
| `docs/06-audit-report.md` | the audit matrix: every claim verified against evidence, with a coverage table |
| `docs/07-user-mode-env-knobs.txt` | every env-var knob verified in 17 closed libraries |
| `docs/08-windows-side-components.md` | containers/NVCPL/nvpcf, the plugin ABI, the installer census |
| `docs/09-literature-verification.md` | primary-text verification of the literature claims (with corrections) |
| `docs/10-display-driver-user-mode-survey.md` + `.tsv` | 208/208 `Display.Driver` binaries classified |
| `docs/11-remaining-families-survey.md` + `.tsv` | the other 202 binaries; telemetry endpoint; build-path leakage |
| `docs/12-decompiled-internals.md` | nvpcf DriverEntry and gpucomp's tag-dispatch compiler interface |
| `docs/13-gpucomp-tables-and-nvapp-assets.md` | the nine compiler service tables; NvApp asset inspection |
| `docs/14-service-body-decompilation.md` | Windows `NvCli*` bodies + gpucomp's GLSPIRVC pipeline |
| `docs/15-compiler-tables-and-umd-ddi.md` | all six service tables; UMD thunk architecture |
| `docs/16-ddi-callees-and-export-census.md` | DDI callees; the 1,207-export body census |
| `docs/17-cuda-arm64ec-and-miniports.md` | nvcuda64's ARM64EC forwarder region; all five miniport DriverEntries |
| `docs/18-cuda-dispatch-terminal-and-nvapp-js.md` | the terminal dispatcher; NvApp's JS |
| `docs/19-cuda-implementations-walked.md` | 765/767 exports → 742 implementation bodies |
| `docs/20-static-walk-terminus.md` | where static analysis provably stops |
| `docs/gsp-rpc-table.txt` | all 281 GSP RPC/event names with indices |
| `docs/pdb-build-paths.txt` | 314 internal build paths observed in the shipped binaries |

## Method

Ghidra 12.1.4 via the REA MCP server, the zword MCP server, objdump/capstone/pefile, Ghidra-level
call-graph queries, and direct measurement of the live machine (`nvidia-smi`, `/proc/driver/nvidia/params`,
load tests). Reproduction scripts for the headline binary findings are in `tools/scripts/`; each
doc cites the commands whose output backs its claims.

## Deliberately excluded

- **The three installer archives** (`*.exe`, `*.run`, 2.9 GB) — NVIDIA-copyrighted; not redistributable.
- **Ghidra's zip and the venvs** — publicly downloadable or machine-local.
- **NVIDIA's own open-gpu-kernel-modules clone** (243 MB) — clone the matching tag yourself.

Nothing extracted from those installers (no binary, no section, no string table) is committed; the
docs contain hashes, measurements and analysis only.

## Status

31 verified claims in `docs/06-audit-report.md` (§6) with 0 unverified rows. What remains open is
listed there with a reason: real-game performance measurement and applying the safe tuning changes
(both need this laptop and its owner), 14 runtime-interface calls that need execution rather than
static analysis, and bulk decompilation of already-characterised components.