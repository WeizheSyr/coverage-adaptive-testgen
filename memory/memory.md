# V6 descriptive elimination accounting (development still running)

Added scripts/decompose-elimination-tokens.py: original full R, full AST-rendered
F, selected E; split signed token reduction into formatting and pruning/guard
rewriting. Actual E must equal saved sent source and full payload hash. Only
exact_unique requests enter weights; ambiguous links counted separately.
Seven focused tests and Ruff pass. Historical counterfactual and actual smoke
outputs preserved in artifacts/v6-decomposition-offline; not V6 live outcomes.
No runtime/gate/sample/budget changes. V6 batch74389 and watcher46070 remain
active; latest observed23/120 completed, fresh checkpoints. Follow final gate.

# Formal V6 preparation (development still running)

Guarded configs/formal-candidate-v6 preserves exact24/8sample+masterorder,
456newengineIDs/24unchangednativeIDs; noformalAPI/seal. Frozen8f8 preflight
artifacts/formal-preflight-v6/frozen-v1/preflight-index.json passes32cells/56exec;
formal-capacity-v6 passes96/96 initialpayloads equalV5final. Formalprotocol/
analysisv6 drafts prepared, unchangedstatisticalcontract.
Sealer now --method-commit fullSHA plushashedmethodproof/design/all60results/
exactanalysisgateIDs+provenance.18focusedtests+independentreviewpass; actual
oldV5results relabelledV6 rejected. Futuredecisionrequiresnewfields in
docs/formal-sealing.md. Underlying paidruntime8f8 unchanged.

# V6 live development handoff

Frozen8f8f0a414efac0f02f94f7eb85b155af86517de6 cleanworktree
artifacts/worktrees/elimination-dev-v6;387tests/0skips,Ruff,mypy46srcfiles passed,
source/testhashes matchedfreeze. Final6canonicalcells/24initialpayloadpreflight
passed.120paiddevelopment runs NOW ACTIVE concurrency1, mainabsolutecampaign.
Output artifacts/module-elimination-dev-v6; launchreceipt/log inartifacts/v6-launch.
Automatic offlinewatcher analyze_when_done.py waitsall120 then writes
artifacts/reports/module-elimination-dev-v6/{analysis.json,gate-audit.json}.
Do notduplicate/resume frommain; sessions74389batch,46070watcher ifstilllive.
Codeagent waitsfinalgate forindependentaudit; paperagent waitsforstrictbundle.
Prospective newvalidation60 onpypara/isort/dataclasses-json preparedNOTlaunched;
6empty/importexec/12payloadchecks pass, nohistoric88run exposure. Config
configs/module-elimination-validation-v6.json staysdry_run_only pendingroot
completed-development decision. Formal480stillunsealed.

# Historical: V6 prelaunch implementation

V6commonpassing-testadmission and criterion/AST genuine-deletion reconstruction
implemented;387tests/no skips,Ruff,mypy46srcfiles pass with source/testhashes
unchanged. Positivebranchdestinationfallback fixedandtested. Prospective120run
6moduledevelopment protocol/configwritten; noAPIstarted. Freeze+finalpreflight
needed beforepaidlaunch. Evidence artifacts/verification/v6/final-checks.json.
OriginalV5failedheldout remainsunchanged below.

# Latest decision: V5 held-out failed

60/60 heldout complete; input gate passes but coverage and actual code-elimination
gates fail. No original statement deletion in heldout adaptive sentcontexts;
source reduction1.6055% is format-only. Adaptive/legacyinputratio1.133945.
Do not seal formal protocol. Continue general method diagnosis/improvement;
this heldout now becomes development evidence for any subsequent tuning.
See memory/2026-09-23_code_elimination_v2.md and final heldout gate report.

# Latest active work

2026-09-23: Code elimination v2 goal active after v0.1.0 release. Read
2026-09-23_code_elimination_v2.md, task_plan.md, docs/sent-context-audit.md and
docs/legacy-comparison-audit.md. User specifically prioritizes legacy code
elimination. V2 completed36runs: adaptive actualinput +11.46% versusfull;
no live efficiency improvement established. Canonical compiler-flag coverage fix
and bounded output dependencies/no-expansion source selection verified at4bc4196:
241tests passed,7optional skips. All36v2runs/109acceptedprefixes canonically
remeasured; full/adaptiveboth100%modulemacroline/branch. V2inputinefficiencyremains.
V3 design docs/module-elimination-v3-protocol.md declares60developmentruns, USD15
summed ceilings under the same cumulativeUSD200ledger; completed60fromcleanfreeze
artifacts/worktrees/elimination-dev-v3 into artifacts/module-elimination-dev-v3.
Neverresumeusingmaineditablecode. Canonicalcampaignabsolute mainconfigrequired.
V3adaptive59vsfull64requests,knownpooledinput+3.585%(oneunknownusageeach).
Ownpostgain sent-source tokens -13.66%; noend-to-endefficiencyclaim. See
artifacts/reports/module-elimination-dev-v3; gatebounds[1.016340,1.045634]confirm
inputgatefailure. V4compact original-orderfragmentrendering frozen20bbfb6,
243tests/7optionalskips,60paidrunscompleteconcurrency1 inartifacts/module-elimination-dev-v4.
V4sourcegatepasses19.06%ownpostgain; primaryinputgatefailsbounds[1.012663,1.026557].
Coveragepasses(+.256pp line,+.205pp branch); legacysecondaryfavorable.
Read docs/module-elimination-v4-decision.md. V5commonstaticwildcard/assignment
evidencefix frozen91845ac (280tests passed/7optional skips) and60paidrunscomplete
in artifacts/module-elimination-dev-v5. Independent227request audit passes;
primaryinputbounds[.857538,.867098], coverage-0.0501pp/-0.1073pp, source13.5039%
context-weighted(14.8335%request-weighted);9/9shorterviewsdeleteoriginalheads.
Strictbundle artifacts/reports/module-elimination-dev-v5-strict is reproducible. UsefrozenPYTHONPATHandmainabsolute
campaign. All108initialpromptcapacitychecks passed; addedcontextcostiscommon
auxiliaryevidence, notelimination. Retaineddependency/historypruningrejectedoffline.
Heldout60generationlaunchedfrozen91845ac under protocol1ea7f02; samepreselected
3modules/fourarms/5repeats/thresholds. See docs/module-elimination-heldout-v5-protocol.md
and artifacts/heldout-v5-launch/receipt.json. Automatic offlineanalysiswillfollow
batchcompletion using91845frozenPYTHONPATH; watcherloganalysis-watch.log.
Formal480draftnotlaunched. Finaltooling4b67097 passes353tests/3skips;
finalpreflight-v5-r3 all56exec andformal-capacity-v5-final96payloads pass.
CorrectedThonnycommon/nativeclones keeporiginalSUTunchanged; configs/formal-candidate-v5-r2.
Sealingutilityverified butnotinvoked untilall60heldout results+decision. V4samecanonicalcampaign;neverresumefrommainmutablecode.
Historical509module denominator verification below predates canonical-source-v2;
do not assume it establishes the corrected universe for formal experiments.

# Current status

2026-09-23: M0–M6 redevelopment implemented and verified. Read `2026-09-23_release.md` and `docs/IMPLEMENTATION_STATUS.md` first. Source runtime freeze a506148 passes159 tests, Ruff/mypy in independent Conda reconstruction. All24 benchmark environments rebuilt;509module imports/coverage universes match.

72primary +16extension real tasks have uniformly remeasured results, including providerrefusals andzeroaccepted suites. Report: `docs/reports/2026-09-23--redevelopment-pilot--r01--round-review.md`. Knowncampaigncost$0.087807955 with$0.019273125 retainedreservations,0pending, against$200authorizedceiling. Canonicalcampaign `configs/campaign.json`; nevercopy it to a differentworktree withoutpassing mainabsolute path.

HistoricalCoverUp nativealgorithm adapter, LLMLingua2, Pynguin diagnostics and controlledhistory calibrated/verified. Preserve allrawfailures and distinctgeneration/evaluationfreezes. Artifact1294-filechecksumindex `docs/release-evidence.json`. Original repositories/paper unchanged. Obsidian synchronized.

Fullformal12216-run/$244.32 proposal is draft-only and NOTrun; mainpaperresults andmethodsuperiority are NOTestablished. Next work is formalprotocol/budget/modelrejection/fallback decisions, not repeatingdevelopmentsetup. Read operations before resuming; oldruns require their frozenworktrees/source/env. LinuxCondalocks andexplicitBubblewrap required.
