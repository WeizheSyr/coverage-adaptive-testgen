# Prompt-only ablation60 completed

Generation94835 and automaticanalysis80922 both exited0. All60 newresults
(6modules x5repeats x2arms),452actualrequests,317sentcontexts and36unsentcontexts.
Frozen analyzer reports noissues; independentraw audit pending at note creation.
Report: artifacts/reports/code-elimination-ablation-v1/ablation.json
SHA256 ce59bffab1d660a615d585ef71b307b9879fcd3a2ba8745e2219fb4f0130763f.

Reconstruct vs prompt_only: line91.8172043 vs91.0349912%; branch86.2627790
vs87.0474910%; differences+0.7822131/-0.7847120percentagepoints.
Input489761vs627912 (-22.00165%), output74059vs63197 (+17.18752%),
total563820vs691109 (-18.41808%), calls248vs204 (+21.56863%),
knownUSD.059480785vs.06310018 (-5.73595%); zero unknownusagebounds.
Postgain6modulemacro originalbranch exposure reduction fullmodule69.37575%,
fullmodule+support69.33142%, focusedcallable16.84220%; prompt_only0%.
Do not mix fullmodule and focusedcallable denominators or call this complete
payload elimination (dependency scope differs).

Interpretation: token saving at mixed coverage effects, not coverage dominance
or request savings. Black improves materially; validation and PySnooper decline.
This isolates the entire source-reconstruction intervention including module-to-
callable focusing, not within-callable elimination alone. Existing nativeCoverUp
advantages must not all be attributed to deletion. Same-runtime Full thirdarm
remains needed to separate focusing and within-callable pruning.

Freshvalidation/formal still guarded, not launched. Preserve fullraw60 and no
rerun-until-favorable. Next independent audit, complete report, decide method
lock before single freshvalidation30 launch.

## Independent audit closed

Audit passed:60valid nonempty,30pairs,452rawproviderusage joins,317actual
contexts x4exposureviews recomputed,584hashboundfiles. Noissues orunknownusage.
Artifact artifacts/code-elimination-ablation-v1-independent-audit/audit.json.
Results documented in docs/code-elimination-ablation-v1-results.md.
