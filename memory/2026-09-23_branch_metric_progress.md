# Branch metric implementation and current evidence

Conservative originalbranch exposure metric implemented in evaluation/branch_size.py,
with source-only/source+anchor counts, originaldecision/outgoingalternative counts,
requestedcriterionretention andambiguity disclosures. Integrated into decomposition
contextrows and4weighting module summaries; counterfactual summaries also group by
original_strategy, so sameadaptive-state comparisons do notmixothertrajectories.
Documentation docs/branch-problem-size.md. Focused tests19pass,Ruff/mypy pass. Reviewfound UTF8byte-vs-tokenizercharacter
column issue, nowfixedwithnonASCII/decoratorregressions; metricreadyforfrozenreport.

Independent initialprobe79adaptivepostgainstates: V7 andV8 both633→593original
alternatives (40removed;macro3.87597%); controlledlegacy633→565(macro8.7034%).
All241requestedbranchidentities retained,5branchfreecontextsNA. Preliminary artifact
artifacts/branch-elimination-definition-v1/probe.json, notyet integratedfinalreport.
V8source14% doesnotprovebranchreduction; emptyIfrepair deletesordinaryheads only.
Postdominance-only guardrelaxation artifactprototype changed0/79renderedviews;
notadopted. Nextprobe branchreductionpercriteriongroup withinfixedcallbudget.

Optional userquestion asked10%/20%/nohardbranchthreshold; pendinganswer. No numeric
threshold frozen or V8API started. Existing config dry_run_onlytrue.
Frozen b24c7e9 checks nowcover457distinct passingtests:454full +3fixture reruns;
firstfailures retained. See artifacts/verification/v8/compact/verification.json.
