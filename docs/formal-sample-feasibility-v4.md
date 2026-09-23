# Formal-sample feasibility after v4 development

Status: **source-only proposal**, not a launched formal experiment, confirmed result, or final method lock. No API, imports, tests, coverage probes or SUT execution were performed. V4 development outcomes were not read or used for selection.

A deterministic **24-module / 12-project sample is feasible**, with 12 modules from CM and 12 from PY. A balanced suite-by-complexity factorial sample is **not feasible** under the existing frozen complexity rule: after project exclusions, PY has no complex modules. Do not change thresholds or substitute projects after observing algorithm outcomes to manufacture a balanced table.

## Population and rule

Starting point: `artifacts/benchmarks/cm-py-environment-verified-v1.json`, 509 manifest rows across 24 projects. Exclude all modules in the three development projects (`codetiming`, `flutils`, `python-string-utils`) and three preselected held-out projects (`ansible`, `black`, `PySnooper`). This leaves **198 rows across 18 projects: CM 165 and PY 33**. Suites can share projects; selected projects must be distinct across suite assignments.

Before computing the sample, `artifacts/formal-sample-feasibility-v4/protocol.json` recorded the rule:

1. Rank project names by SHA256 of `saner-formal-feasibility-v4:` plus the identifier, with lexical tie breaking.
2. Assign PY first: first six ranked projects with at least two distinct PY source files. Assign CM next: first six ranked remaining projects with at least two CM files.
3. Within a project and assigned suite, hash-rank target IDs. Select the first complex and first noncomplex module if both exist; otherwise the first two modules. Noncomplex includes `no_callable`, which remains separately labelled and is never filtered out.
4. Complexity is unchanged from the frozen manifest: any manifested method with decision complexity ≥10 or source span ≥50 lines makes the module complex; modules with methods below both thresholds are ordinary; no methods means `no_callable`.
5. Hash mismatch or AST parsing failure is a feasibility blocker, not grounds for outcome-driven replacement. Yield, async, decorators, module size, absence of callables, anticipated fallback and elimination gain are not eligibility filters.

The fixed seed was a transparent deterministic ordering choice made during this feasibility work, not random sampling or preregistration before all earlier development. No ranking was rerolled. Project membership requirements introduce a declared source-structure sampling restriction, especially for PY projects represented by only one module.

## Selected inventory

| Suite | Project | Modules and source strata |
|---|---|---|
| PY | sty | `sty.rendertype` (ordinary); `sty.register` (ordinary) |
| PY | httpie | `httpie.cli.dicts` (ordinary); `httpie.plugins.builtin` (ordinary) |
| PY | youtube-dl | `youtube_dl.extractor.ufctv` (no_callable); `youtube_dl.extractor.tvland` (no_callable) |
| PY | cookiecutter | `cookiecutter.log` (ordinary); `cookiecutter.exceptions` (ordinary) |
| PY | pytutils | `pytutils.rand` (ordinary); `pytutils.debug` (ordinary) |
| PY | py-backwards | `py_backwards.transformers.class_without_bases` (ordinary); `py_backwards.transformers.formatted_values` (ordinary) |
| CM | docstring_parser | `docstring_parser.numpydoc` (complex); `docstring_parser.common` (ordinary) |
| CM | tqdm | `tqdm.contrib.logging` (complex); `tqdm._tqdm_pandas` (ordinary) |
| CM | pyMonet | `pymonet.monad_try` (ordinary); `pymonet.utils` (ordinary) |
| CM | typesystem | `typesystem.tokenize.positional_validation` (ordinary); `typesystem.json_schema` (complex) |
| CM | thonny | `thonny.jedi_utils` (ordinary); `thonny.roughparse` (complex) |
| CM | tornado | `tornado.log` (complex); `tornado.util` (ordinary) |

Selected strata: **5 complex, 17 ordinary, 2 no_callable**. All five complex modules belong to CM. The complete remaining population contains CM: 66 complex, 98 ordinary, 1 no_callable; PY: 0 complex, 22 ordinary, 11 no_callable. Thus suite and complexity cannot be fully crossed in this restricted benchmark population. Report suite and available complexity strata descriptively; do not claim an independently identified suite-by-complexity interaction.

Both selected youtube-dl modules have no manifested callables. Keep them in the matrix and report any no-opportunity/full-context behavior explicitly. Three selected modules have AST yield nodes (`httpie.cli.dicts`, `docstring_parser.numpydoc`, `tqdm.contrib.logging`); they remain selected despite potential conservative fallbacks. Actual fallback depends on the active context and algorithm. Source structure alone does not establish runtime coverage or an opportunity for source deletion.

## Evidence and remaining gates

`artifacts/formal-sample-feasibility-v4/selection.json` preserves every one of the 509 rows, exclusion flag, source path/SHA256, frozen stratum, AST feature counts, project rankings and selected 24 rows. It records hashes for the manifest, protocol and inspection script. All 509 sources matched their hashes and parsed successfully; there were no quota or source failures. `inspect_sources.py` is stdlib-only and refuses to overwrite `selection.json`; reproducing requires a new artifact destination or an isolated copy containing the protocol and script with the corresponding repository root adjustment.

AST features were read from the pinned original sources, not reduced views. They count syntax, not covered or executed statements. The frozen method inventory supplies the historical complexity definition; it was not recomputed with a different complexity library.

Historical environment verification predates the canonical-source-v2 correction.
Root subsequently completed a new preflight under frozen20bbfb6: **all24 selected
modules passed**, with48 original-SUT Bubblewrap executions (empty plus hand-authored
import-only). Every pair preserves exact canonical universe, no empty hits,
measurement schema and original-source hashes. Evidence and reproducible script:
`artifacts/formal-canonical-preflight-v4/results.json` and `run.py`. This verifies
execution readiness for that runtime, not generated-test quality or efficiency.
No sample member was replaced and no API calls were made. Formal generation has
not launched; its complete matrix and budget remain to be frozen.

All24 canonical universes are nonempty (minimum3targets). Eight modules have no
branch targets. Their branch rates must remain structural NA, with the16 eligible
modules and project counts explicit; they remain in line-coverage and input/cost
analyses. Do not impute branch coverage as zero or100%, and do not silently replace
these modules to make a uniformly branch-positive sample.

The final experiment still needs a frozen method, repeats/budgets, complete expected matrix, prospective acceptance and analysis rules, and campaign headroom accounting. For illustration only, 24 modules × 4 arms × 3 repeats = 288 runs; per-run USD0.25 reservations imply USD72 maximum, whereas five repeats imply 480 runs/USD120. Neither amount is allocated here. Existing cumulative authorization is USD200 and all earlier spending/reservations count against it; use the canonical ledger rather than treating the nominal ceiling as remaining funds.

This sample preserves source-only structure and project separation. It does not promise an efficiency benefit or replace failed development gates.
