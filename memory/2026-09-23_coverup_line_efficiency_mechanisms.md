# Why V8 uses fewer total tokens with better line coverage than local CoverUp

Read-only mechanism audit of CLOSED V8/native30, prompted by user. No V9 outcomes
inspected, no new API calls, no significance/causal-effect estimate or figure bundle.
Root independently recomputed native tool responses, first adaptive admission
coverage/outcomes, fixed module coverage/cost, and common Full control coverage.

## Verified all-case and per-module observations

Native818requests include493 responses containing get_info (60.27%; one unknown
response retained in denominator). Black119/140(85%), Ansible94/140(67.14%),
codetiming70/140, flutils82/132, PySnooper59/126, validation69/140. These counts
are provider requests returning tool calls, not merely free local function runs.
Actual native llm loop feeds tool output/history into additional model requests.
All fiveBlack andfiveAnsible native runs exhaustbudget inPASS1; none reacheslater
passes. Black/Ansible incompleteproviderresponses0. Native errorfeedback repeatedly
shows Black lam_sub child assertion(all5), tuple rootnode.used_names failure(4/5),
and Ansible missing_identifier(all5) after early reservedmethod checks.

Same five repeats per module, all endpoints valid for rows below:
module | adaptive line | native line | adaptive calls | native calls | known input A/N
Black parse |64.3137%|34.7059%|33|140|71892/527178
Ansible jsonrpc |94.1463%|66.5854%|41|140|48086/187872
codetiming timers |100%|90.9524%|11|140|8043/95037
Ansible adaptive has unknown input upper5421; codetiming native upper5859.
Black alone contributes455286/705907=64.4966% of the WHOLE BATCH known input gap;
its own known input reduction is86.36295%, a different denominator.

Every first adaptive candidate in all5Black+all5Ansible repetitions uses the full
original module verbatim, round0/session0, first model request. All ten raw candidate
suites contain failures: Black5assertion; Ansible3runtime+2assertion. Admission uses
passing_test_subset_v1, executes selected passing tests afresh, then verifies the
whole accepted suite with stable new/nonregressing original-SUT coverage. All10
admitted suite replays are passed. No failing test itself counts as accepted.
Ansible firstcovered lines [73,76,75,73,72]=369, final[77,78,77,76,78]=386; 95.60%
of final summed coverage present after firstmodelcall. Mean firstline90.00% already
exceeds native final66.5854%. Black first[59,49,52,82,72]=314, final[59,49,66,82,72]=328;
95.73% present after firstcall. Mean firstline61.5686% exceeds native final34.7059%.
This is pooled across the five equal-universe repetitions, not ten independentprojects.

Black branch deletion0%; its17actualpostgain contexts include1unchanged and16each
removing only1of31originalstatementheads (source+anchors). Strong Black coverage
advantage exists BEFORE elimination. Later context focus/reset may reduce waste but
this audit does not isolate their effects. Same V8 common-engine Full control on
Black averages56.6667%line (5/5valid), already above native34.7059%; Adaptive64.3137%.
This supports a substantial shared-system component, not a causal7.65pp estimate.

## Interpretation and limits

Best supported explanation: upfront broad/prefetched context avoids many model
information-query rounds; local passing-test subset admission preserves useful
coverage from mixed-success outputs; remaining-target focus/reset and stagnation
stopping bound later spending. Full system benefits are not all code-elimination
benefits. Average input/request globally is actually larger forAdaptive. Stop counts
14targets_complete/14stagnation/1prompt_rejected/1format_limit showfewrequests isnot
always fastercompletion. NativebetteronPySnooper/validation and3nativeflutilsinvalids
remainincluded/NA. Fixedsix conservative lineadvantage+8.09pp staysdevelopment evidence.

Next formal interpretation must separate common generation/admission workflow,
context elimination, and total-system comparison. Existing Full/CFG/legacy/adaptive
common-harness arms can assess elimination while holding common admission fixed;
separate prospective ablations would be needed to assign individual contributions
to prefetch, salvage, reset and focus. Do not retrofit these causal claims intoV8.

Evidence: artifacts/reports/coverup-matched-v8/comparison.json and canonical comparison
manifest; artifacts/api-calls/*.json response.output and sharedledger exactnativeIDs;
artifacts/reports/module-elimination-dev-v8-corrected/sent-contexts/audit.json;
branch-actual/decomposition.json; originaladaptive results/checkpoints. Examples:
Black43fbb33cb5f8719bda85e1c9 firstrequesta2c6c97cd3ae4009ac6a1475629269fb;
Ansible d27e79ed0801f2fe26e04762 firstrequest06c5d84d13254ab58a78cf7e5ca128bf.
Frozenb772 generation engine.py:655–718 contains stable admission andfocus/reset.
