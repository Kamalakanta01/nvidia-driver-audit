# NvApp module semantics — 1,099 modules mapped, native bridges identified

Date: 2026-12-10. Closes the doc 06 §6 item "NvApp's ~7,489 modules are structurally graphed but
semantically unanalysed".

## 1. Method and corrected counts

A regex-literal-aware brace walker over the webpack chunk payloads
(the plain walker mis-balances on `/\{\{/` regex literals and truncates the big chunks):

- **1,099 module bodies parsed** (main runtime: **1,056**; `840`: 16; `137/185/248/281/48/531/540/832/834/851/common`: 2 each; `polyfills`: 4).
  This supersedes doc 22's regex estimate (610 for main; ~7,489 total) — the real parsed count is
  1,099, with the vendor mega-chunks (`496`, `531`) still collapsing under the walker (see §3).

Per-module tags from string-literal content:

| tag | modules |
|---|---|
| `native/ipc` | 186 |
| `fs/config` | 148 |
| `net/telemetry` | 83 |
| `cache/shader` | 55 |
| `gpu/driver` | 51 |
| **gpu/driver AND native/ipc** | **40** (the bridge modules) |

## 2. The semantic map — what the app actually is

Recovered from module strings (webpack preserves strings; the module *names* are minified, so these
are the identifiers the code itself uses):

**The native bridge (JS → the DLLs in doc 10/11).** IPC records are marshalled as
`{system:"CrimsonNative", module:<DLL>, method:<name>, persistent}` and sent as
`QUERY_IPC_EXTENSION_MESSAGE`:

```js
QUERY_IPC_EXTENSION_MESSAGE", system:"CrimsonNative", module:"ShareServer",
  method:"SetCaptureSupported", persistent:!1
QUERY_IPC_EXTENSION_MESSAGE", system:"CrimsonNative", module:"ShareServer",
  method:"RegisterHotkeyNotifications", persistent:!0
```

i.e. `NvApp/CEF/plugins/NVIDIA Overlay/ShareServer.dll` (13 MB, doc 11) is invoked by message
name from JS — capture support, hotkey and general notifications. App-level router:
`["SystemInfo","MessageBusRouter","DriverUpdateRecommendation","NVAccount"]`.

**GPU services (named, from strings):** `HardwareInformationService`
("failed to get quadro system flag", "hardware info refreshed on focus"),
`cudaGpuUtilService`, `gpuEnumService`, `multiGpuUtil…`, `PerfMonPersistedData`,
`isArchN1x`, `FEATURE_SUPPORT_ERROR_MINIMUM_DRIVER_VERSION_NOT_MET`, `aidvcSupport`,
`globalRTXhdrSupport`, `getGenericInfo returned empty installed driver version`.

**Driver-version gating** — the feature switches are literal version comparisons:

```js
this.isDlssSupportedDD = w.driverVersion >= y.DP.DlssDD;
this.isFgxSupportedDD  = w.driverVersion >= y.DP.FgxDD;
// "Your NVIDIA driver version {...} is up to date."
```

**Optimus detection** (directly relevant to the user's MUX-less laptop):

```js
getOptimusStatus(oe) { return this.getGpuInfo(oe).pipe(X => X.IsOptimus); }
getIsLaptopSystem() { return this.getGenericInfo(false).pipe(oe => _.KP.include(...)); }
```

**NVCPL performance-mode enum** (matching `nvcpl.dll`'s 383 exports, doc 10):
`NVCPLAPI_VALUE_D3D_PERFORMANCE_HIQUAL=0`, `..._QUAL=1`, …

**GFN / streaming (the other half of the app):** `NV-Client-Streamer`,
`https://prod.cloudmatchbeta.nvidiagrid.net/` with an embedded key
`PDiAhv2kJTFeQ7WOPqiQ2tRZ7lGhR2X11dXvM4TZSxg`, `gfn/settingsService`,
`SessionCleanup` / `StreamerClientSetupDuration` telemetry events, `RISE Registration`,
`Instant Replay is already enabled.`, `mapAppLaunchModeToString`.

## 3. Limits

- Vendor mega-chunks `496` (4,354 modules) and `531` (1,369) still collapse under the walker —
  their structure needs a real JS parse (Node 22 is available on this box; a parser-based pass
  would split them, which is a follow-up, not a blocker for the semantic map above).
- Module *names* are minified, so roles are derived from strings and known-symbol names
  (`HardwareInformationService`, `getOptimusStatus`, `NVCPLAPI_VALUE_*`), not from identifiers.
- The JS→DLL bridge is identified by message *names*; the DLL-side implementations are the
  doc 10/11/26 entry points.