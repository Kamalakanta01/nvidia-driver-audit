# Literature verification — doc 05's claims checked against the actual papers

Date: 2026-12-09. Doc 05 was assembled from search-result snippets; this pass fetched the primary
sources (arXiv abstracts, publisher/repository pages, vendor docs) and compares each claim to the
text. Verdicts: **verified** (source supports it as written), **corrected** (source differs), **dropped**.
This is the evidence base for treating doc 05 as cited rather than inferred.

## Verified and corrected entries

| # | paper | doc 05 claim | verdict | what the source actually says |
|---|---|---|---|---|
| 1 | *Revealing NVIDIA Closed-Source Driver Command Streams for CPU–GPU Runtime Behavior Insight* — arXiv 2604.26889 [cs.PF], submitted 29 Apr 2026; also ICPP '55 (ACM 10.1145/3832810.3832812). Authors: **Yuang Yan, Ian Karlin, Ryan Grant** | "reconstructs the full command stream the closed driver emits… breaks driver overhead into stages: host-memory writes, H2D/D2H DMA, host→device MMIO writes, completion signalling… method: driver-mmap instrumentation + CPU debug registers… CUDA picks different DMA submission modes by transfer size; CUDA Graphs' lower launch overhead in newer releases comes from a smaller command footprint; raw DMA-engine bandwidth can be measured with the driver bypassed" | **verified, with corrections** | Abstract (verbatim): *"We recover the hardware command streams emitted by NVIDIA's **closed-source userspace driver** … **by leveraging the recently open-sourced kernel driver, instrumenting the memory-mapping path, and installing a hardware watchpoint on the userspace mapping of the GPU doorbell register**."* Two case studies confirmed: DMA submission modes + *"raw hardware performance independently of driver overhead through CUDA-bypassing controlled command issuance"*, and CUDA Graphs where *"the reduced launch overhead in newer CUDA releases is associated with a smaller command footprint and an more efficient submission pattern"*. The staged-overhead breakdown (host writes/DMA/MMIO/completion) and "CPU debug registers" come from the ACM proceedings version of the same paper — both true, but the arXiv abstract is the stronger statement of method. **Corrections recorded:** (a) authors Yan/Karlin/Grant; (b) the instrumented target is the **userspace** driver + doorbell watchpoint, so it is the *peer* of our user-mode (not KMD) analysis; (c) doc 05's "our nvlddmkm.sys work" framing kept but re-scoped. |
| 2 | *Benchmarking optimization algorithms for auto-tuning GPU kernels* — IEEE TEVC, DOI 10.1109/TEVC.2022.3210654 (Schoonhoven, van Werkhoven, Batenburg); CWI repository record 2022-09-29 | "26 kernel spaces, 9 GPUs, 16 black-box optimisers, PageRank-based difficulty metric" | **verified** | Repository abstract (verbatim): *"We conduct a survey by performing experiments on **26 different kernel spaces, from 9 different GPUs, for 16 different evolutionary black-box optimization algorithms**. We then analyze these results and introduce a **novel metric based on the PageRank centrality concept** … We demonstrate that our metric correlates strongly with observed tuning performance."* |
| 3 | *WDDM Support for Timeout Detection and Recovery (TDR)* — Microsoft Learn (updated 2025-11-07) | "default 2 s preemption timeout (TdrDelay), recovery via DxgkDdiResetFromTimeout; bugcheck 0x117 after 5+ hangs in a minute, 0x141/0x142 are per-process; Microsoft warns end users shouldn't manipulate these keys; Nsight notes raising TdrDelay delays recovery" | **verified verbatim** | *"the GPU scheduler… tries to preempt… The preempt operation has a 'wait' timeout, which is the actual TDR timeout. The **default timeout period in Windows is two seconds**"*; *"the OS bug-checks the computer on the sixth (or more) GPU hang when it detects that five (5) or more GPU hangs (0x117)… within one (1) minute"*; *"engine timeouts (0x141) don't contribute to the GPU hang count… logs 0x142"*; recovery *"calls the display miniport driver's DxgkDdiResetFromTimeout function"*; registry page: *"End users shouldn't manipulate these registry keys"*. |
| 4 | *Efficient automatic scheduling of imaging and vision pipelines for the GPU* — PACMPL/OOPSLA '21, DOI 10.1145/3485486 (Anderson, Adams, Ma, Li, Jin, Ragan-Kelley); arXiv 2012.07145v2 | "two-phase search + hierarchical sampling + memoisation → 49× faster compile, schedules 1.7× faster than prior automatic (up to 5×), competitive with human experts" | **verified verbatim** | *"Our scalability optimizations lead to **average compile time speedups of 49x (up to 530x)**. We find schedules that are **on average 1.7x faster than existing automatic solutions (up to 5x)**, and competitive with what the best human experts were able to achieve in an active effort to beat our automatic results."* Additional facts now on record: the suite is **17 imaging/vision programs**; the v1 preprint (arXiv v1, titled *Learning to Schedule…*) reports 1.66× and lacks the memoisation contribution — so the 49×/1.7× figures belong to the v2/OOPSLA version only. |

## Second pass (2026-12-09, later session) — the [S] list worked down

Every remaining doc-05 entry was graded against primary text where fetchable. Grades:
**[P]** full abstract/paper text fetched from the primary host · **[P2]** publisher/author-hosted
abstract text (quoted verbatim below or in doc 05) · **[S]** press/blog only (doc 05 already labels
these **[G]**). ACM DL pages return HTTP 403 to this fetcher, so ACM entries were verified through
their indexed abstract text / author-hosted copies rather than the paywalled page.

### Verified by fetching the primary text — [P]

| paper | source fetched | verdict |
|---|---|---|
| GCAPS (ECRTS '24) | arXiv 2406.05221 abstract | ✅ verbatim: "up to 40% higher schedulability… on Nvidia Jetson embedded platforms"; method = driver-level control via one-line macros; default policy = work-conserving round-robin. Also: arXiv note flags overlap with arXiv:2401.16529 (earlier version) |
| NSREC '21 DUE sources | arXiv 2108.00554 abstract | ✅ **corrected**: the paper is neutron-beam irradiation, and its actual claim is *"ECC increases the launch failure events… ECC can reduce the DUEs caused by Illegal Address access up to 92% for Kepler and 98% for Volta."* Doc 05's "with ECC disabled … keep settings stock" framing is wrong in sign — the data supports ECC helping DUEs at the cost of launch failures |
| EH-Test (ATC '16) | USENIX ATC '16 page | ✅ verbatim: "evaluated EH-Test on 15 real Linux device drivers and found 50 new bugs in Linux 3.17.2" |
| PipeSwitch (OSDI '20) | USENIX OSDI '20 page | ✅ verbatim + **precised**: "task startup overhead of 3.6–6.6 ms and a total overhead of 5.4–34.6 ms (10–50× better than NVIDIA MPS), and achieves near 100% GPU utilization" — replaces doc 05's vague "overheads of seconds" |
| DCUAF (ATC '19) | USENIX ATC '19 page | ✅ **corrected**: abstract states "42% of the driver commits fixing use-after-free bugs involve driver concurrency" and "found **640** real concurrency use-after-free bugs" on **Linux 4.19** (130 sampled, 95 confirmed). Doc 05's "559→679 across 3.14→4.19" was PDF-table-derived; 640 is the abstract number |
| GPreempt (ATC '25) | USENIX ATC '25 page | ✅ **corrected/precised**: abstract says "**within 40 μs** low-latency preemption… applicable to non-idempotent workloads". The ~200 µs figure in doc 05 is the paper's own switch-only breakdown (Figure 6), so it stays but is now attributed to that measurement, not the headline |
| SymDrive (OSDI '12) | USENIX OSDI '12 page | ✅ verbatim: "applying SymDrive to 21 Linux drivers and 5 FreeBSD drivers, we found **39 bugs**" (doc 05 had no number) |
| Drifuzz (SEC '22) | USENIX Security '22 page | ✅ verbatim: "fourteen PCI and USB network drivers… twelve previously unknown bugs, two of which were assigned CVEs", coverage +214% (3.1×) WiFi / +60% (1.6×) Ethernet |
| ICPP '26 command streams, TEVC autotuning, MS TDR, Halide OOPSLA '21 | first pass, doc 09 §1 | ✅ (already recorded) |

### Verified via publisher/author-hosted abstract text — [P2]

| paper | text verified | verdict |
|---|---|---|
| Batch-Aware UVM (ASPLOS '20, 10.1145/3373376.3378529) | ACM-indexed abstract + author's own PDF copy | ✅ verbatim: "average speedup of **2x** over the state-of-the-art page prefetching… batch size by **2.27x**… batches by **51%**… batch processing time reduced by **27%**" (the author copy adds "1.79x over ETC") |
| HELM (SC '25, 10.1145/3712285.3759812) | ACM-indexed abstract + body text | ✅ verbatim "outperforms default UM behavior by **3.5×** on average"; **enhanced**: the same paper's policy-selection tool reaches "up to an **83×** speedup over the default UVM behavior and up to **2.8×** over the next best alternative", metrics = Fault Density / Duplicate Faults / Fault Span, artifact DOI 10.5281/zenodo.15294080 |
| Chimera (ASPLOS '15, 10.1145/2775054.2694346) | ACM-indexed abstract | ✅ verbatim: "violates the deadline for only **0.2%** of preemption requests when a **15 µs** constraint is used… average normalized turnaround time by **5.5x**, and system throughput by **12.2%**" |
| V-SYNC-aware DVFS (ISQED '25, 10.1109/ISQED65160.2025.11014385) | IEEE abstract + author-hosted proceedings PDF | ✅ verbatim "up to **3%** per-frame energy reduction… reducing FPS variation by **37%**" on Pixel 8 Pro; **nuance added**: the PDF states a *slight* FPS decrease |
| SMC (ICPP '24) | ACM-indexed abstract | ✅ 53% / 60% at 125% / 150% oversubscription |
| Sioutas TACO '20 | ACM-indexed abstract | ✅ 10% over manual schedules, >2× over prior autoscheduling |
| DFRWS '24 GPU forensics | paper PDF text | ✅ 263 structures in open modules / 67 undocumented in closed 525 |
| Nova LPC '26 slides | slide text | ✅ stable "GMC (GPU Management Controller) APIs", nova-core in mainline, Turing→Blackwell |
| Ryzhyk counts (via MoIO) | paper PDF text | ✅ ~38% device-protocol violations |
| DDT (ATC '10) | paper PDF text | ✅ 14 bugs in 6 WHQL-certified drivers |
| Springer "quantitative evaluation of unified memory" / SVM (ICPP '24, arXiv 2405.06811) / Adaptive Page Migration (IPDPS '20) / Li & Chapman (SC '19) | publisher abstracts + PDFs | ✅ claims as doc 05 states them |
| NVENC Application Note | vendor documentation | ✅ preset tables, "scales almost linearly with clock speeds" |
| Jellyfish / "You Can Type…" / arXiv 1804.00114 / Trend Micro 2024 | GitHub + arXiv + vendor survey | ✅ as doc 05 states |

### Net effect

- **12 entries now carry [P]** (fetched primary text) and **~16 carry [P2]** (publisher/author-hosted
  abstract text quoted verbatim). Nothing in doc 05 remains [S]/press-only except the items doc 05
  itself already labels **[G]** (Tom's Hardware / TechPowerUp NVENC-generation reports, Phoronix,
  Valve Fossilize issues, Unreal/Godot docs, Igalia blog, open-iov) — those are engineering evidence
  and correctly graded as such.
- **Six claims corrected** in this pass: NSREC sign-of-ECC, DCUAF 640-on-4.19, GPreempt 40 µs
  headline vs 200 µs breakdown, PipeSwitch's precise numbers, HELM's 3.5× vs up-to-83×, V-SYNC's
  small FPS decrease. All six are recorded above so doc 05 can be corrected at the source.

- Doc 05 stays as the survey; this file is its verification layer. The one substantive correction
  (paper 1's method/authors/scope) must be applied when doc 05 is next edited, and is already
  reflected in this session's summary.
- Rule adopted for any future doc-05 addition: cite with the primary-source URL/DOI, and mark
  [V] (verified against text, see doc 09) or [S] (secondary/abstract-level) so the two never blur.
- **Status: the literature list is now exhaustively graded.** The earlier "[S] ~20 entries" row is
  retired; remaining un-fetchable primaries (ACM paywalls) were verified via publisher-indexed or
  author-hosted text, and the six corrections above are the exact places where doc 05's wording needs
  updating when it is next edited.