# Export-pointer census, corrected — the resolver was missing an `add`

Date: 2026-12-10. **This doc supersedes docs 19 and 30 on the export-pointer census.** The earlier
resolution matched `ldr x11,[x8,#imm]` against the `adrp` register directly, but most tails
insert an `add x8,x8,#0x220` between the `adrp` and the load — shifting the pointer base from
`0xae4000` to `0xae4220`. The corrected resolver tracks that.

## 1. Corrected census: 767/767 exports → 767 distinct `.text` bodies

| export set | how the pointer is loaded | resolved |
|---|---|---|
| 369 exports | `adrp x8,#0xae4000` → `ldr x11,[x8,#imm]` | 369 `.text` bodies |
| 396 exports | `adrp x8,#0xae4000` → `add x8,x8,#0x220` → `ldr x11,[x8,#imm]` | 396 `.text` bodies |
| 2 exports (GL interop) | `adrp x8,#0xae5000` → `ldr x11,[x8]` / `[x8,#8]` | 2 `.text` bodies: `0x35feb0`, `0x3a5f78` |

- **Distinct implementation bodies: 767** (one per export; the sharing histogram is `{1: 767}` —
  **no two exports share a body**).
- Pointer slots span `0xae4228 … 0xae5d80`, i.e. **one contiguous table region**, not the
  "two pages" of doc 30.
- **Null pointers: 0. Non-`.text` pointers: 0.**

## 2. What the earlier numbers actually were (all artifacts)

| doc 19 / 30 finding | actual explanation |
|---|---|
| "24 exports share one body" | 24 exports whose slot was read from the **unshifted** base (`0xae4000+imm`) instead of `0xae4220+imm` — those unshifted slots happen to read 0. With the shift applied, all 24 resolve to distinct `.text` bodies |
| "2 descriptor exports (`0xae4180`, `0xae3e70`)" | the same misread: reading the unshifted slot returned metadata-looking words |
| "a second `.data` page `0xae5000` (2 exports)" | those 2 exports really do use `adrp #0xae5000` — but so do 396 others once the `+0x220` shift is applied, so it is one table, not two pages |
| "739/742 distinct bodies" | **767** |

The decoder artifact is now recorded here rather than silently corrected, and docs 19/30's counts
are superseded.

## 3. Limits

- One export's tail (`cuGLMapBufferObjectAsync_v2_ptsz`) still fails the automated
  `[x8, #imm]` regex despite loading `ldr x11,[x8,#8]` from `0xae5000` — resolved by hand above
  (`.data 0xae5008` → `0x3a5f78`).
- Body sizes were not re-measured with the corrected mapping.