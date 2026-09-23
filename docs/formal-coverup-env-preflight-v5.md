# Native CoverUp auxiliary environment preflight

The exact eight auxiliary modules have a preserved native import-only preflight. Two earlier attempts do **not** establish dependency readiness: the agent attempt stopped at Bubblewrap NETLINK_ROUTE permission failure; the root attempt using canonical Runner stopped before SUT import because its newer worker imports `slipcover.config`, unavailable in historical native SlipCover1.0.16. Neither failure proves missing SUT dependencies. Both artifacts and the old script are retained.

The corrected script `artifacts/formal-coverup-env-preflight-v5/check-native.py` uses CoverUp's actual `sandbox_command` and native SlipCover1.0.16 `-m pytest` path, without the canonical worker. It preserves the historical pin and isolates shared canonical final measurement as a separate stage.

## Safe root-side continuation

From the repository root:

```bash
PYTHONPATH=artifacts/worktrees/elimination-dev-v5/src /root/miniconda3/envs/adaptive-testgen/bin/python artifacts/formal-coverup-env-preflight-v5/check-native.py --output artifacts/formal-coverup-env-preflight-v5/results-root-native.json
```

The script refuses overwriting output or fixture directories. It uses fail-closed Bubblewrap through the existing native CoverUp sandbox and only hand-authored import fixtures. Each successful import must resolve exactly to the original benchmark file mounted read-only at its absolute path and match the source SHA. A passing installed package cannot substitute for the selected benchmark source. Fixture/coverage/stdout artifacts remain under this preflight directory. There are no generated tests, CoverUp generation, API calls, model clients or environment writes. Interpreter metadata collection imports only standard-library metadata utilities, not SUTs.

Original files: `check.py`, `attempt-agent.json`, `results-root.json`; corrected native attempt: `check-native.py` and `results-root-native.json` when run. Complete native package metadata remains in `attempt-agent.json`; all common SUT metadata is in `common-environment-metadata.json`.

## Completed native import outcome

`results-root-native.json` now records **7/8 passing exact source imports** in the unchanged native interpreter. All passed modules resolved to the benchmark file and matched its SHA. Only `py_backwards.transformers.formatted_values` failed, with `ModuleNotFoundError: No module named 'typed_ast'` while importing `py_backwards.transformers.dict_unpacking` through the package initializer. This is a confirmed dependency gap; no module was removed.

Passing modules: docstring_parser.numpydoc, pytutils.rand, sty.register, thonny.jedi_utils, tornado.util, typesystem.tokenize.positional_validation, youtube_dl.extractor.ufctv. This covers imports only: thonny's success does not establish that later function paths requiring Jedi/Parso execute successfully.

## Exact modules and common interpreters

All common interpreter paths have prefix `/root/miniconda3/envs/` and suffix `/bin/python`.

| Exact auxiliary module | Existing common environment |
|---|---|
| docstring_parser.numpydoc | adaptive-sut-docstring-parser-full-v1 |
| py_backwards.transformers.formatted_values | adaptive-sut-py-backwards-full-v2 |
| pytutils.rand | adaptive-sut-pytutils-full-v1 |
| sty.register | adaptive-sut-sty-full-v1 |
| thonny.jedi_utils | adaptive-sut-thonny-full-v1 |
| tornado.util | adaptive-sut-tornado-full-v1 |
| typesystem.tokenize.positional_validation | adaptive-sut-typesystem-full-v1 |
| youtube_dl.extractor.ufctv | adaptive-sut-youtube-dl-full-v1 |

The common environment manifest is `artifacts/benchmarks/cm-py-environment-verified-v1.json`; its checksum and the native config checksum are preserved in the attempt. Complete installed distribution versions and Python versions are recorded for native and all eight common interpreters.

## Minimal prospective Conda plan

Native execution confirms the immediate minimal repair: create a separately named Conda clone/reconstruction of the locked CoverUp environment and add **typed-ast==1.5.5**, matching the verified common py-backwards interpreter. Preserve native SlipCover1.0.16/pytest8.3.3 and the existing native environment unchanged. Then repeat the exact eight native import checks under the clone, record Conda/pip locks and a clean reconstruction proof, and only then update prospective configurations if accepted.

Jedi/Parso are absent from the native environment, while common thonny pins `jedi==0.17.2` and `parso==0.7.1`. The actual thonny module import nevertheless passes, so these are **conditional function-path dependencies**, not confirmed import blockers. Do not add them merely to explain a nonexistent import failure. If the selected testing scope reaches those paths, a separately recorded dependency-completeness decision can add the verified pins; arbitrary latest releases are not justified by the older parser API.

The smallest confirmed import-ready candidate therefore needs one added distribution, typed-ast. Use per-project native clones only if dependency conflicts or later verified project requirements make a shared auxiliary clone unsuitable. No installation is performed in this task; common SUT environments and benchmark files remain unchanged.

Native metadata reports CoverUp0.6.1, SlipCover1.0.16 and pytest8.3.3; common environments report SlipCover1.1.0 and pytest8.4.2. Therefore simply replacing native Python with a common SUT interpreter is not a verified solution: it can remove the historical algorithm/runtime dependency set. Conversely, native import success alone does not establish generation acceptance behavior or shared final coverage equivalence. Keep upstream acceptance and final shared measurement separate.

No environment provisioning is performed by this preflight, and no missing import is grounds to delete a selected module or modify benchmark source.

## Selected-module runtime closure review (supersedes import-only provisioning)

The final requirement file is `artifacts/formal-coverup-env-preflight-v5/missing-runtime-requirements.txt`: **nine missing distributions**, all exact versions from existing verified common SUT environments. This is the eight selected modules' runtime scope, not a claim that every optional feature of eight complete applications is installed. The earlier one-package suggestion addressed imports only and is insufficient for actual deferred function calls.

| Project / selected module | Decision and evidence |
|---|---|
| py-backwards / formatted_values | Package initializer imports all transformers; typed_ast is the observed blocker. `setup.py` declares typed-ast, autopep8, colorama, py-backwards-astunparse. Compiler uses `astunparse` and autopep8; messages use colorama. Include all four core dependencies and their active closure: pycodestyle, toml, six. The distribution is **py-backwards-astunparse**, not astor. |
| thonny / jedi_utils | Deferred functions explicitly import Jedi, jedi.parser_utils and Parso. Include jedi0.17.2 and parso0.7.1 despite successful module import. Whole-IDE requirements (pylint, mypy, serial, docutils, asttokens, Send2Trash) are not required by the selected helper's import/call surface and are excluded. |
| docstring_parser / numpydoc | Local common helpers and standard library; no declared external runtime requirement. No addition. |
| pytutils / rand | Selected source uses only standard-library random. Broad package requirements such as tldextract/cachetools/colorlog are absent even from the verified target-scoped common environment and are not selected rand dependencies. Do not claim package-wide completeness. |
| sty / register | Local primitive/rendertype helpers; setup install_requires is empty. Build-time toml is not a new runtime reason (already included transitively for autopep8). |
| typesystem / positional_validation | Local base/fields/schemas/token helpers; install_requires empty. Optional Jinja2/PyYAML already exist natively; unrelated test/docs tools excluded. |
| tornado / util | Standard library and local optional speedup fallback; no additional required Python distribution. |
| youtube-dl / ufctv | Local imggaming/common extractor path and standard library; no external mandatory setup requirement. Common pycryptodome is optional broader downloader capability and is not added merely because it appears in the common inventory. |

Pinned additions: typed-ast1.5.5, autopep8 1.7.0, colorama0.4.6, py-backwards-astunparse1.5.0.post3, pycodestyle2.15.0, toml0.10.2, six1.16.0, jedi0.17.2, parso0.7.1. Native inventory contains none of these names. Native wheel0.47.0 satisfies astunparse's existing `wheel>=0.23,<1`; its six constraint is `>=1.6.1,<2`. autopep8 requires pycodestyle>=2.9.1 and toml. Jedi requires parso>=0.7,<0.8. No selected dependency needs replacing a native CoverUp/OpenAI/LiteLLM/pytest/SlipCover package.

No active dependency-specifier conflict was identified. The selected union uses py-backwards' verified six1.16.0; thonny's unrelated full-IDE closure uses six1.17.0 but Jedi/Parso impose no six requirement. This is not a per-project-clone conflict for the selected scope. A fresh native clone may install this complete missing-only file with `--no-deps`, followed by `pip check`, exact native imports and focused hand-authored deferred-function checks. `pip check` alone cannot prove source-only SUT readiness because these SUT projects are not installed distributions. Preserve native core package versions and record the new lock. Do not infer general baseline equivalence from the import check.

## Root closure: isolated clone

Root created `adaptive-coverup-formal-v5` by Conda-cloning the historical native
environment and installed only the nine pinned missing runtime dependencies.
All 61 original package versions remain unchanged; `pip check` passes.
`results-clone.json` and `check-clone.py` preserve eight passing native import
checks plus explicit Jedi/Parso import availability. The historical environment
remains untouched. Real upstream fake-broker integration also passed all four
tests (7.10 s) under frozen evaluator `470e09b`; no API calls. See
`env-locks/coverup-formal-v5/` and
`artifacts/verification/formal-coverup-clone-integration.json`.
This establishes the declared selected-module dependency scope, not arbitrary
IDE/application behavior or equivalence of native and canonical coverage.
