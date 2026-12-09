# NvApp webpack chunk structure — corrected, and where the app logic actually lives

Date: 2026-12-10. Closes the doc 28 §3 follow-up with a real Node 22 parse (Node v22.22.1,
`self.webpackChunkigo` capture + `Function.prototype.toString` per module).

## 1. The module-count figures in docs 22/28 were regex artifacts

| chunk | actual structure (Node parse) | doc 22/28 estimate |
|---|---|---|
| `496.a20a3f8d0910c521.js` | **one lazy module**, id `74496`, 647,135 chars, containing its **own nested registry** (`{79(j,U,S){…}, 80(…){…}, …}` — ~107 ids from 79 to 9935, ~36 top-level groups after brace matching) | "4,354 modules" (regex artifact: counted nested entry *bodies*) |
| `531.a97ff808b5a5a618.js` | **one require-factory module**, id `21531`: `he.exports = function(p){ … e[t] = {i:t,l:!1,exports:{}} … }` — its module map is **supplied at runtime** by the caller, not present in the file | "1,369 modules" (same artifact) |

So the "~7,489 modules" figure is retired: the *file* contains ~1,099 webpack module bodies
(doc 28) plus two single-module lazy chunks, one of which can't be counted statically at all.

## 2. What chunks 496/531 actually contain

Chunk 496's nested entries identify as **vendored dependencies**, by their own strings:

```
id ?: 1742 strs | 'Expected a function', '__lodash_hash_undefined__', '__lodash_placeholder__'
id ?: 1928 strs | '+t,{get(){return this[' … addEventListener/removeEventListener
id ?:   3 strs | '[object GeneratorFunction]', '[object AsyncFunction]'
```

i.e. lodash, regenerator-runtime (async/await polyfill) and DOM event polyfills. **No NVIDIA GPU
code** — the `gpu/driver` keyword hits are false positives from large vendored libraries containing
the substring "gpu" in unrelated text.

Chunk 531 is a *require factory* — it builds the module registry at runtime from an argument, so
its contents cannot be enumerated statically (that needs the running app, or the chunk that passes
the map).

## 3. Where the app logic actually is (now settled)

| location | content |
|---|---|
| `main.61a92495293d6c3d.js` | **1,056 webpack module bodies** — the NVIDIA app proper (mapped in doc 28: `HardwareInformationService`, `getOptimusStatus`/`IsOptimus`, `cudaGpuUtilService`, the DLSS/FG `driverVersion` gates, the NVCPL D3D performance enum, the `CrimsonNative`/ShareServer IPC bridge, GFN streaming) |
| the 13 small lazy chunks (`137/185/248/281/461/48/540/76/792/832/834/840/851`) | lazy-loaded features: the GPU-heading UI (137), filter editboxes (48), tv-mode (540), account routes (403), accessibility (main #9), etc. — ~2 modules each |
| `496` | vendored libs (lodash, regenerator, event polyfills) |
| `531` | runtime require factory |

**Conclusion:** NvApp's ~5 MB of *own* JavaScript is the `main` bundle, and its semantic map is
complete (doc 28 + this doc). The 647 KB/258 KB "mega-chunks" that inflated the module count are
vendored dependencies; one of them can't be enumerated statically at all.

## 4. Limits

- Chunk 531's runtime-supplied module map: not statically enumerable.
- Chunk 496's nested entries were counted by two methods (107 registry ids by regex on ids,
  36 top-level groups by brace matching); the discrepancy is brace-matching merging some
  comma-adjacent entries — the *identities* (vendored libs) don't change.
- Roles are string-derived (minified names), as in doc 28.