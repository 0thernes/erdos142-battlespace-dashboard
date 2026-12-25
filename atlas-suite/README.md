# ISR Battlespace Atlas

Current comparisons and public-source monitoring, with historical editions clearly separated.

Read the [maintained public view](https://0thernes.github.io/erdos-142-atlas/atlas-suite/isr.html), the [four-atlas hub](https://0thernes.github.io/erdos-142-atlas/atlas-suite/), and the [single source ledger and build tools](https://github.com/0thernes/erdos-142-atlas/tree/main/atlas-suite). The role-specific HTML in this directory is generated from that shared public-source snapshot; no private research records or full local index are included.

Catalogue pin: [`0252d21c8a4dc44298e489a7945e2aa716ed4b7d`](https://github.com/teorth/optimizationproblems/commit/0252d21c8a4dc44298e489a7945e2aa716ed4b7d), checked 2026-12-25T09:23:15+00:00. All three numerical leads are merged starred catalogue entries, not three independently verified or exact constants.

- **4a** (lower): 2.230432363468* [Don2026-4a-var]; [pinned table](https://github.com/teorth/optimizationproblems/blob/0252d21c8a4dc44298e489a7945e2aa716ed4b7d/constants/4a.md). Source-based finite variance checks, conditional on construction/assembly input. Starred, not a complete unconditional Lean record.
- **4b** (lower): 0.758076596813* [Don2026-4b-allN]; [pinned table](https://github.com/teorth/optimizationproblems/blob/0252d21c8a4dc44298e489a7945e2aa716ed4b7d/constants/4b.md). Computational all-N candidate with written transfer. Finite Lean evidence is narrower and uses a distinct exact input variant.
- **4c** (upper): 2.505331884734* [Don2026-4c4]; [pinned table](https://github.com/teorth/optimizationproblems/blob/0252d21c8a4dc44298e489a7945e2aa716ed4b7d/constants/4c.md). Two-regime geometric/transfer study; starred. Separate end-to-end Mathlib coefficient ≈2.505332611 is weaker.

Updates should use the shared ledger rather than copy values into more repositories. Preserve historical releases and separate publication status, computational evidence, formal scope, and exact determination.
