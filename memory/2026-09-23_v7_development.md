# V7 development freeze and prospective pilot

Runtime adca60159f4ee09ad493f8dac06b46e248d7fc25; protocol commit723a95b.
Changes: criterion-edge optional evidence and common original-coordinate anchors;
chronology-only audit correction. No original SUT changes. All90 testedsource/test
hashes equal clean frozenworktree;428tests,no skips,Ruff,mypy pass.

V6 final failed: input1.2163158, source8.2814%; corrected416contexts/784requests.
Same-state originalhead deletion adaptive6.575%,controlledlegacy11.368%.
Preserved originalreport and finalstrictbundle/decision. EightVaultnotes installed
withcurrent-base and38evidence hashes checked; receipt artifacts/v6-final-vault-stage.

V7 historical-state replay source9.8806%/fullpayload1.7561% isoffline only.
Residual legacy often omitsreturns/rejection/effects; do notcopy blindly tofitgates.
120runprospective development keeps six exposedmodules, fourarms,fiverepeats,
unchanged10%source/input<1/coverage−5pp gates. No replacements orinterimselection.

Preflight artifacts/module-elimination-v7-preflight/frozen-v1 passes12executions/
24initialpayloads, equalV6; noAPI/ledgerwrites. Ledger snapshotactualUSD.995201775,
reserved.0519785,2442calls,remaining7558calls and90.68693Mtokens;120run caps
USD30/3360calls/30Mtokens fit. Canonicalmaincampaign only, concurrency1.

Next: rootlaunchreceipt andlivebatch frozenadca601; all120 thenofflineanalysis,
independentaudit, source+anchor unionexposure/decomposition. Freshvalidation60
andformal480 remainunlaunched; cannotseal before newmethod validation.

Launched afterindependentreview; session34751. No duplicate/resumefrommain.

Finaltools prepared withoutinterimoutcomeinspection: final-audit-tools-v2.json
addsindependent exactanchor/unionchecks andstrictreportbuilder; v1hashreceipt
preserved. Anchorchecks syntheticselftest/compilepass. Strictprep notexecuted.

# Current V7 scheduling: user-requested concurrency4

After user asked parallel cases, original serialprocess31569 exited130 cleanly
at verifiedzero pendingAPI point.12completedresults preserved;1activecheckpoint
resumed;107unstarted. Sameadca601 runtime/120IDs/output/model/canonicalledger.
Singleparallel CLI session15335; old34751 terminal. Watchers47738/16271 remain.
Fourcase offlineBubblewrapsmoke passed3normal1timeout+2stable replays, private/tmp,
canonicaluniverse andsourceunchanged. artifacts/concurrency-smoke-root-v1/proof.json.
Transition artifacts/v7-concurrency-transition; amendment
 docs/module-elimination-v7-concurrency-amendment.md (d58b9ce).
Disclosemixedschedule, resumedwalltime; no uniform-walltime efficacyclaim.
Do not launchduplicatebatch. Finalall120 analysis/gates unchanged.

# V7 current launcher: concurrency4 with FIFO TPM admission

Weightedlimiter starved49,574tokenrequest while116smallerrequests passed; noAPIpending.
Scheduling-only fix external scripts/run-fair-batch.py f6c0f09,6tests/Ruff/independent
reviewpassed. Frozen generatoradca601 unchanged; launcherhash separatelyrequired.
StoppedoldPID16010 atzeroAPIpending/40completed/4active,oldsession15335exit130.
All40resultshashes preserved,locksreleased,>60seccooldown. SAME120IDs/output/ledger
resumed viaexplicitFIFOlauncher session16209. Watchers47738/16271 remainactive.
Receipts artifacts/v7-fifo-transition; docs/module-elimination-v7-fifo-amendment.md.
Mixedserial/weighted/FIFOschedule mustbedisclosed; rawwait/restartwallretained.
No walltimeefficacyclaim, no gate/sample changes. No more than onebatchlauncher.
