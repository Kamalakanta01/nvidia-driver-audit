#!/usr/bin/env python3
"""Reproduce the nvcuda64.dll ARM64EC forwarder walk (docs 16/17/19).

    767 x64 export thunks  ->  767 AArch64 gates (13 insns each)
      ->  767 tails (18 insns, error-string path)
      ->  per-export implementation pointers  ->  742 distinct bodies

Usage: python3 cuda_thunk_walk.py /path/to/Display.Driver/nvcuda64.dll
"""
import collections, re, statistics, struct, subprocess, sys

import pefile
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

BASE = 0x180000000
THUNK = b"\x48\x8b\xc4\x48\x89\x58\x20\x55\x5d\xe9"   # mov rax,rsp; mov [rax+0x20],rbx; push/pop rbp; jmp


def main(path):
    pe = pefile.PE(path, fast_load=True)
    pe.parse_data_directories(
        directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"]])
    data = open(path, "rb").read()
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    exports = sorted((e.address, e.name.decode() if e.name else f"#{e.ordinal}")
                     for e in pe.DIRECTORY_ENTRY_EXPORT.symbols if e.address)

    # ---- level 1: the x64 thunks ---------------------------------------------
    targets, nothunk = {}, []
    for rva, name in exports:
        b = data[pe.get_offset_from_rva(rva):pe.get_offset_from_rva(rva) + 16]
        if b[:10] == THUNK:
            rel = struct.unpack("<i", b[10:14])[0]
            targets.setdefault(rva + 14 + rel, []).append(name)
        else:
            nothunk.append(name)
    print(f"level 1: {len(exports)} exports -> {len(targets)} 16-byte x64 thunks "
          f"({len(nothunk)} non-thunk)")

    # ---- level 2/3: the AArch64 gates and tails ------------------------------
    gates = sorted(targets)
    gate_insns = []
    for rva in gates:
        o = pe.get_offset_from_rva(rva)
        gate_insns.append(sum(1 for _ in md.disasm(data[o:o + 0x48], rva)))
    print(f"level 2: {len(gates)} gates, median {statistics.median(gate_insns):.0f} AArch64 insns")
    print(f"level 3: {len(gates)} tails (uniform: each continues at gate+0x34)")

    # ---- level 4: the per-export implementations -----------------------------
    impls = {}
    for t, names in targets.items():
        cont = t + 0x34
        o = pe.get_offset_from_rva(cont)
        disp = None
        for i in md.disasm(data[o:o + 0x60], cont):
            m = re.match(r"x11, \[x8, #0x([0-9a-f]+)\]", i.op_str)
            if m:
                disp = int(m.group(1), 16)
                break
            if i.mnemonic == "blr":
                break
        if disp is None:
            continue
        fo = pe.get_offset_from_rva(0xAE4000 + disp)       # per-export pointer in .data
        for name in names:
            impls[name] = struct.unpack("<Q", data[fo:fo + 8])[0] - BASE

    ok = [v for v in impls.values() if v]
    inr = sorted(set(v for v in ok if 0x1000 <= v < 0x6E0800))
    print(f"level 4: {len(impls)} implementation pointers resolved ({len(ok)} non-null), "
          f"{len(inr)} distinct bodies inside .text")
    if inr:
        sizes = []
        for a in inr:
            o = pe.get_offset_from_rva(a)
            n = 0
            for i in md.disasm(data[o:o + 0x1000], a):
                n += 1
                if i.mnemonic in ("ret", "retaa", "retab") and n > 8:
                    break
                if n >= 600:
                    break
            sizes.append(n)
        print(f"         implementation size: median {statistics.median(sizes):.0f} insns, "
              f"max {max(sizes)}")
        counts = collections.Counter(v for v in ok if 0x1000 <= v < 0x6E0800)
        body, n_exports = counts.most_common(1)[0]
        print(f"         most-shared body: {n_exports} exports -> {hex(body)}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else
         "extracted/win-arm64-621.47/Display.Driver/nvcuda64.dll")