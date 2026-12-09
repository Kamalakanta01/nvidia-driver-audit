#!/usr/bin/env python3
"""Reproduce the libnvidia-gpucomp.so compiler-interface walk (docs 12/13).

    nvGetCompilerInterface(tag, out) dispatches over nine 8-byte ASCII service tags and hands
    back a function table; each table is an array of .text pointers living in .data.

Usage: python3 gpucomp_interface.py /path/to/libnvidia-gpucomp.so.620.85.02
Requires: objdump, nm (binutils).
"""
import re, struct, subprocess, sys

TAGS = {
    0x4F434741534D434C: "OCGASMCL",
    0x4C4C564D41504953: "LLVMAPIS",
    0x4E56564D434F4D50: "NVVMCOMP",
    0x4946494E414C495A: "IFINALIZ",
    0x474C535049525643: "GLSPIRVC",
    0x484F535454494C45: "HOSTTILE",
    0x4C49424E56564D43: "LIBNVVMC",
    0x4E475055434E544C: "NGPUCNTL",
    0x5254434F52454350: "RTCORECP",
}


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout


def dis(path, start, stop):
    rows = []
    for line in sh(["objdump", "-d", f"--start-address={start:#x}",
                    f"--stop-address={stop:#x}", path]).splitlines():
        m = re.match(r"\s*([0-9a-f]+):\t[0-9a-f ]+\t(\S+)\s*(.*)", line)
        if m:
            rows.append((int(m.group(1), 16), m.group(2), m.group(3)))
    return rows


def sections(path):
    """name -> (vma, size, file_offset)"""
    out = {}
    for line in sh(["objdump", "-h", path]).splitlines():
        m = re.match(r"\s*(\d+)\s+(\S+)\s+([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)",
                     line)
        if m:
            out[m.group(2)] = (int(m.group(4), 16),   # VMA
                               int(m.group(3), 16),   # size
                               int(m.group(6), 16))   # file offset
    return out


def main(path):
    secs = sections(path)
    text_lo, text_sz, _ = secs[".text"]
    data_lo, data_sz, data_fo = secs[".data"]
    raw = open(path, "rb").read()

    nsym = sh(["nm", "-D", "--defined-only", path])
    ep = next((int(l.split()[0], 16) for l in nsym.splitlines()
               if l.endswith(" nvGetCompilerInterface")), None)
    print(f"nvGetCompilerInterface @ {ep:#x}" if ep is not None else "entry export not found")
    if ep is None:
        return

    tags_seen, tables = [], {}
    for pc, mn, op in dis(path, ep, ep + 0x300):
        if mn == "movabs":
            v = int(re.search(r"\$0x([0-9a-f]+)", op).group(1), 16)
            if v in TAGS:
                tags_seen.append(TAGS[v])
        if mn == "lea" and "#" in op:
            t = int(re.search(r"#\s*([0-9a-f]+)", op).group(1), 16)
            tables[t] = tables.get(t, 0) + 1
    print(f"service tags compared ({len(tags_seen)}): {tags_seen}")
    print(f"function tables handed out: {len(tables)}")

    for a in sorted(tables):
        if not (data_lo <= a < data_lo + data_sz):
            print(f"  {a:#x} (not in .data; skipped)")
            continue
        o = data_fo + (a - data_lo)
        ptrs = []
        for i in range(20):
            v = struct.unpack("<Q", raw[o + i * 8:o + i * 8 + 8])[0]
            if text_lo <= v < text_lo + text_sz:
                ptrs.append(v)
            else:
                break
        print(f"  table {a:#x}: {len(ptrs)} .text entries "
              f"({', '.join(hex(v) for v in ptrs[:4])})")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else
         "extracted/linux-620.85.02/libnvidia-gpucomp.so.620.85.02")