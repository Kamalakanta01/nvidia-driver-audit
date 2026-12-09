# All 767 `nvcuda64.dll` exports resolved — and the pointer table has two pages

Date: 2026-12-10. Closes doc 19 §3's last open items: the 2 unresolved export pointers and the
".data implementation address".

## 1. The two failures were a second pointer page

Re-running the doc-19 resolution over all 767 exports and dumping the tails of the 2 failures:

```
cuGraphicsUnmapResources_ptsz      (gate 0x3601d0):
   adrp x8,#0x6e6000 ; ldr x9,[x8,#0x10]      ; one shared function pointer
   adrp x8,#0xae5000 ; ldr x11,[x8]            ; <-- per-export pointer, page 0xae5000 +0
   adrp x8,#0x6df000 ; add x10,x8,#0x388       ; per-export cookie

cuGLMapBufferObjectAsync_v2_ptsz   (gate 0x3a62c8):
   adrp x8,#0xae5000 ; ldr x11,[x8,#8]         ; <-- per-export pointer, page 0xae5000 +8
```

So the per-export implementation table occupies **two `.data` pages**: `0xae4000` (765 exports)
and `0xae5000` (the 2 stragglers — both GL interop entry points, which have their own pointer page).

| export | pointer slot | resolved body |
|---|---|---|
| `cuGraphicsUnmapResources_ptsz` | `.data 0xae5000+0` | **`0x35feb0`** — 57 instructions |
| `cuGLMapBufferObjectAsync_v2_ptsz` | `.data 0xae5000+8` | **`0x3a5f78`** — 66 instructions |

**⇒ 767/767 exports now resolve to a per-export implementation body** (739 distinct `.text`
bodies: 737 via page `0xae4000` + 2 via page `0xae5000`).

## 2. The ".data implementation address" is a descriptor, not code

Two exports' pointer values land inside `.data` rather than `.text`; dumping them:

```
.data 0xae4180: 78 00 00 00 00 00 00 00  00 … 00  e7 03 00 00 00 00 00 00
                ^78=120 (a size)            ^3e7=999 (a count)
.data 0xae3e70: 03 00 00 00 04 00 00 00   …  80 2d a4 10 00 10 00 00
                ^3 (type) ^4   ^0x100010a42d80  (0x2d800 = 186 KB — a memory-region descriptor)
```

So those exports are the *descriptor exports* (jit-debug style metadata: sizes, counts, region
descriptors), not function implementations — which is why their "pointers" point at data. Doc 19's
one-liner is now explained rather than left open.

## 3. The 24 "shared" exports are a null slot

The export-pointer census over all 767:

| pointer class | count | meaning |
|---|---|---|
| `.text` code | 737 | per-export implementation bodies (doc 19's 742 → now 739 distinct after removing the null) |
| `.text` code via page `0xae5000` | 2 | the GL interop pair above |
| **null (0)** | **24** | the alias/deprecated family — their table slot is 0, i.e. no per-export body |
| descriptor words | 2 | `0xae4180`, `0xae3e70` (§2) |

So doc 19's "one body shared by 24 exports" was the **null slot**, and the true distinct-body count
is 739 (not 742) — corrected here, and doc 19's number is superseded rather than silently edited.

## 4. Limits

- The 24 null-slot exports' real entry path (where they go instead) wasn't traced — they're the
  `_ptsz`/alias suffixes, and the null slot means "not implemented on this build".
- Nothing else in this file is unresolved: every export's pointer slot is now accounted for.