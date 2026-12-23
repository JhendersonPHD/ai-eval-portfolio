# WT4 CUA-RULER-BENCH MERGE PREP — read-only diff inventory + integration plan

**Wave:** et6_l7_repo_hygiene_and_tests w436 (2026-12-23)
**Scope:** inventory the `t3/0bf4a590` worktree (`~/.t3/worktrees/l5-ops/t3-0bf4a590-ef4e08cd456356ec`) against `l4-saas` main, and plan a conflict-free integration. **READ-ONLY**: zero `git merge`/`cherry-pick`/`push` executed; the only writes are this memo + wave JSON + report. `$0.00` spend.

## 1. Topology & measurements (all read-only, verified 2026-12-23)

| fact | value |
|---|---|
| branch | `t3/0bf4a590` @ `1f909e18d` ("W337 (wt4_cua_grounding_v2): grounding AB + fixture-label vocabulary + wave-JSON parity"), HEAD detached at `origin/t3/0bf4a590` |
| main | `l4-saas` @ `c896efa66` at inventory time; w435 = `b30d6e149`; sibling lanes landed 4 commits mid-wave (HEAD `843de56e2` at plan-commit time) |
| merge-base | `57604c4d7` ("l2-glassthorn wave 2: offload 4 cold output dirs to the vault") |
| branch-only commits | **352** (full wt4 CUA lineage, waves 16-40 + W327-W337; includes `9f996deef` merge of l4-saas waves 17-24) |
| branch-side diff vs MB | **383 files, +337,228 / −6,025** |
| `git merge-tree --write-tree HEAD t3/0bf4a590` | **rc=1** (conflicts), **12 conflicted paths** (§3); tree `12afff73a` on `c896efa66`, RE-RUN after sibling drift on `843de56e2`: tree `b571a6b63`, **SAME 12 paths** (conflict set stable); object-DB write only — no worktree/index touched |
| dispatch note | the task names "W327-W329"; the branch has advanced to **W337**. The slice below is the full W327-W337 cua-ruler-bench run (12 commits) — W327-W329 are its first three. |

Histogram of the 383 branch-side files: `state/reports` 182 (telemetry json/jsonl/md), `ops/computer_use` 154, `l3-portfolio/oss-tools` 34 (all cua-ruler-bench), `l3-jobhunt/sandbox_ats` 6, `state/continuous-24x7` 3, `ops/dashboard` 2, misc 2.

## 2. Slice inventory — W327-W337 (5f7f319b6..1f909e18d, 12 commits)

All twelve touch `l3-portfolio/oss-tools/cua-ruler-bench/` (the dispatch-named package) plus lane records:

| commit | wave | content |
|---|---|---|
| `05f37fff1` | W327 | failbench miss taxonomy (orphan/near_miss/far_miss/oob, bias census) + zero-CDN interactive bbox overlay; 21 pins → 72 green |
| `5c7d0d982` | W328 | Playwright viewport coordinate-offset calibration harness (`viewport_calib.py`), 6 configs × 7 probes, drift artifact byte-identical; 25 pins → 97 |
| `c6103c3e7` | W329 | failure-census fixture (14 trials, every failbench row at tol 10) + docs deepening (TUTORIAL §10-12); 9 pins → 106 |
| `2b6d1778e` | W330 | offset device-space fixture + inverse-correction laws (`client = device/dpr − scroll`); 11 pins → 117 |
| `c083e0b5e` | W331 | grounding AB benchmark + fixture-label vocabulary (ops/computer_use side) |
| `0b6c802b8` | W332 | clean wheel build + CLI exit-code parity vs README/TUTORIAL (installed-wheel rc contract); 11 pins → 128 |
| `98230e5ad` | W332-fix | pointer/checkpoint fix |
| `b364cc82d` | W333 | DPR 1x-vs-2x interactive bbox-offset diff viewer (`dpr_diff.py`), zero-CDN overlay panel; 10 pins → 138 |
| `cf8db2fbb` | W334 | overlay census-total JS quoting fix + failure-census artifact restore; cli_parity SRC pins → 139 |
| `1b83f1005` | W335 | scroll + sticky-header offset fixtures (`scroll_sticky.py`), iframe composed-offset; 10 pins → 149 |
| `6058a5b17` | W336 | responsive DPR 1x/1.5x/2x/3x regression matrix (`dpr_matrix.py`, 48-cell) + zero-CDN summary; 10 pins → 159 |
| `1f909e18d` | W337 | grounding AB + fixture-label vocabulary + wave-JSON parity (lane records) |

Package growth on the slice: **72 → 159 pins** (test files 3 → 8+). Main's independent package evolution since MB: `03311c345` w571 SHIP (51-pin suite), `16a61f897` w575 (TUTORIAL + H3-PROMO-STORYBOARD), `c808ab3c5` w578 (docs/CI.md), `ed5c2eda6` w638 (storyboard negative-token negation + SFW air-gap law). Both sides added the package from zero at MB → the shared files are **add/add**.

Diffstats since MB: cua-ruler-bench — branch 34 files **+7,051/−0** (pure addition), main 14 files +1,639/−0. `ops/computer_use` — branch 154 files +53,347/−140, main 159 files +57,445/−140 (parallel lineage growth; only 2 files conflict).

## 3. Conflict table — the 12 merge-tree paths and resolution strategy

| # | path | type | strategy |
|---|---|---|---|
| 1 | `l3-portfolio/ai-eval-portfolio` | submodule gitlink | MB `be0bab13` → branch `60f43bcf` / main `884b06eb`; **neither submodule checkout has the other's object** (`cat-file` fails both directions). Fetch both gitlinks into one checkout, decide ancestry, content-merge the submodule additions (branch: W327-W337 grounding fixtures; main: sub4-6 lineage), pin the merged commit. |
| 2 | `cua-ruler-bench/README.md` | add/add | **Branch side as base** (159-pin superset, W332/W335 doc-parity already applied); re-apply main's w638 storyboard/air-gap wording if present; fix pin-count claims (§6 risk 2). |
| 3 | `cua-ruler-bench/TUTORIAL.md` | add/add | Hardest union: branch added §10-12 (failbench census / interactive overlay / viewport calibration) + W332 parity fixes; main's w575 wrote an independent 10-section walkthrough. Manual union, reconcile section numbering, keep every law; verify with pytest + doc-parity grep. |
| 4 | `cua-ruler-bench/docs/H3-PROMO-STORYBOARD.md` | add/add | Keep **main's w638 negation law** (negative-token line negated, SFW air-gap) as the governing text; take branch shot content where main has no counterpart. |
| 5 | `cua_ruler_bench/__init__.py` | add/add | Branch side (alpha-sorted `__all__` exports the full 8-module surface: failbench, overlay, viewport_calib, dpr_diff, scroll_sticky, dpr_matrix, cli_parity wiring); re-add any main-only export. |
| 6 | `cua_ruler_bench/fixtures.py` | add/add | Branch side (W329 `_load` refactor + `load_failure_fixture`, W330 offset fixture, W335 sticky fixture, W336 dpr fixture); re-add main's demo-session loader path if divergent. |
| 7 | `ops/computer_use/tests/test_cua_wave77_eval_metric_schema_and_monotonicity_pins.py` | add/add | Diff both sides; keep the superset (lineage copies likely near-identical); re-run. |
| 8 | `ops/computer_use/tests/test_cua_wave78_grounding_sample_dedup_pins.py` | add/add | Same as #7. |
| 9 | `state/continuous-24x7/consumed_ids.jsonl` | add/add | Append-only ledger → **line union**, dedupe by id, keep the latest stamp per id. |
| 10 | `state/continuous-24x7/queues/wt4_cua_grounding_v2.json` | add/add | Lane ledger: branch side is the live wt4 record (W327-W337); diff main's copy for appended entries and carry them over before re-stamping. |
| 11 | `state/continuous-24x7/waves/wt4_cua_grounding_v2.json` | add/add | Same as #10 (branch = authoritative wt4 wave ledger through W337). |
| 12 | `state/reports/CONTINUOUS-CUA-GROUNDING.md` | add/add | Chronological section union (branch W327-W337 sections appended after main's); wt3 wave-32 precedent `22e19c75a` shows the union pattern already worked once on this lineage. |

**Clean auto-merge surface (371 files, no action):** all `state/reports/cua-rung-telemetry-*` + `CUA-WAVE*-TELEMETRY-*` artifacts (main already carries 110 cua-rung files; branch adds the rest), ~152 `ops/computer_use` modules+pins, `l3-jobhunt/sandbox_ats` (6), `ops/dashboard` (2), the remaining single-side cua-ruler-bench files (`failbench.py`, `overlay.py`, `viewport_calib.py`, `dpr_diff.py`, `scroll_sticky.py`, `dpr_matrix.py`, their fixtures+tests, main-only `docs/CI.md`, `LICENSE`, `pyproject.toml`, `cli.py`, `model.py`, `report.py`, base test).

## 4. Recommended integration (w602, owner-gated merge commit; 0 pushes)

1. **Pre-checks:** load average below the pin gate (w435-era gate was load-blocked at 50.97); fetch submodule gitlinks `60f43bcf` + `884b06eb`; decide the stranded WT file (§6 risk 4).
2. `git merge --no-ff t3/0bf4a590` on `l4-saas` (main worktree; **no push**).
3. Resolve the 12 paths per §3; `git add` each; pin the merged submodule commit last.
4. **Verify:** `pytest l3-portfolio/oss-tools/cua-ruler-bench/tests/ -q` (expect **159 green**; main's 51-pin base test must be absorbed, not lost) + `pytest ops/computer_use/tests/test_cua_wave77* ops/computer_use/tests/test_cua_wave78*` + `precommit_secret_gate.py --files <resolved>` + `ruff --select F821,E741` on merged modules + doc-parity grep (README/TUTORIAL pin counts).
5. ONE merge commit; wave JSON + report record; no push.

**Alternatives considered.** (B) Cherry-pick the 12-commit slice: rejected — same 5 package conflicts anyway, and it leaves the 352-commit lineage divergence (telemetry, wave77/78 pins, module state) unresolved for a later wave. (C) Path-limited checkout (no merge commit): only if the owner prefers a squash; loses per-wave history.

## 5. Why the slice matters (live search context, 2026-12-23)

- arXiv 2607.28367 "How Benchmarks Mis-Score Computer-Use Agents: A Measurement-Model Study" — four-stage measurement pipeline (task construction / trajectory observation / scoring / reporting); the cua-ruler-bench measurement-laws structure (per-law schemas, rc contracts, zero-CDN artifacts) maps 1:1 onto its scoring-stage critique. https://arxiv.org/html/2607.28367v1
- Snorkel AI Cua-Bench (25 tasks, EDA-grounded, full trajectory observation): external validation that trajectory-level observation is the field's scoring frontier. https://www.snorkel.ai/ai-cua-bench
- vals.ai CUA Work leaderboard (Sepie CUA 0.766, Claude Opus 4.5 0.765, Gemini 3.1 Pro 0.724): the model band the ruler-bench grounding laws should stay calibrated against. https://vals.ai/cua-work

## 6. Risks

1. **Submodule ancestry unknown until fetch** — `60f43bcf` vs `884b06eb` may have diverged (both sides added content); the merge wave must content-merge inside the submodule, not just pick a side.
2. **Stale doc numbers post-merge** — main-only `docs/CI.md` + README/TUTORIAL claims ("crb 51/51 pytest", "BLOCK rc=2 9920/3613 B", w578 fixtures) go stale once the 159-pin package lands; one parity pass required (queued w603).
3. **Load-blocked pins** — the W100 re-pin gate was load-blocked (load 50.97); check before pytest in the merge wave.
4. **Stranded WT file** — `ops/computer_use/tests/test_cua_wave169_rfc8785_cs33_cs34_config_sha_pins.py` is **untracked** on the worktree → the merge will NOT carry it; the wt4/l5-ops lane must commit or discard (owner_gated w436). Plus 6 modified files (l2 tag-gate log, 2 lane logs, governance approvals ×2, submodule `m`) — dirty-worktree note only; main's merge is unaffected.
5. **consumed_ids double-consume** — line union must dedupe by id; both sides consumed overlapping id ranges through different lane records.

## 7. Guard ledger (this wave)

0 writes to ZWork/Probate/koopa-backup; 0 repo copies/clones/archives/worktrees added; 0 `git push`/`reset --hard`/`add -A`/`stash`/`checkout --`/`restore`; merge-tree = object-DB only; 0 external jobs (10/10 cap LOCKED, 0 submissions); 0 CAPTCHA bypasses; 0 heavy media in `/dev/shm`; 0 VexPivot `:4430` builds; 0 raw LAN IPs / plaintext secrets in committed files; `$0.00` spend.
