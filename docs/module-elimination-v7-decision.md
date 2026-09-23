# V7 decision: improve actual elimination before validation

V7 fails both unchanged engineering gates: full-input adaptive/full module-macro
ratio lies in [1.07662565,1.09497075], and own postgain context-instance source
saving is9.401937%, below10%. Do not launch fresh validation or seal formal480.
Coverage differences−3.47366line/−1.67563branch percentagepoints pass the fixed
−5pp primary macro tolerance; Black remains adverse at−15.88235/−8.38710pp.

All120 development IDs are retained. There are119valid results (118passed final
suites plus one valid empty suite) and one unstable CFG/Ansible final replay.
Its strict coverage isNA, never validzero or silently excluded. All60primary
adaptive/full endpoints are valid. Threeunknown APIusages keep their bounds.
Independent audit verifies791exact requests,453sentcontexts and unchangeduniverses.

Actual original-head deletion is weaker than controlled legacy: request-weighted
within module, then module-macro, adaptive5.74803% versuslegacy17.70892% on own
trajectories; on the same adaptive-sent states legacy14.62873% versusadaptive
5.74803%. Source+anchor exposure union restores no additional heads in this batch.
Source9.40194%=formatting5.36522pp+pruning/guard rewriting4.03671pp; completepayload
local saving1.52101% is not actual billed saving. Synthetic statements never count
as original retained/deleted heads. Historical paper values remain trend only.

Scheduling changed at the user's request from serial to4weighted workers, then
4FIFO workers after operational evidence of weighted-limiter starvation. The
clean generation package isadca60159f4ee09ad493f8dac06b46e248d7fc25; externalFIFO
launcher isf6c0f09 and separately hashed. Both transitions preserved completed
results and waited forzero pendingAPI calls. Report allphaseIDs; walltime includes
waiting and restart and doesnot establish method speedup. Futurevalidation needs
uniform prospective scheduling.

## Concrete next changes and checks

1. Fix criterion-preserving reconstruction: eight observed fallback states include
   empty If suites whose requested predicate was erased. Retain originalpredicate
   with explicitly synthetic omitted-branch marker; preserveselectedoracle and
   originalcoordinates. Demonstrate positive originalhead deletion andstrict
   sourcetoken saving, testline/branch/bothdirections/nesting/loops/multiline, and
   replay allfinalstates before another paidpilot. Do notremove outputs tofitgates.
2. Audit repairhistory separately: Blackadaptive179760versusfull114962 localhistory
   tokens andAnsible23766versus11491 warrant investigation. Preserveprior observed
   assertion/error evidence; the rejectedV5latest-pair-only proposal isnot evidence
   forblind historydropping. Any historysaving isauxiliary, notcodeelimination.
3. Freeze verified revisedcode andprospectiveprotocol withuniformFIFOconcurrency4
   before another developmentrun. Keep samegates/allfailures, thenfreshvalidation
   onlyafterpassing. No formalprotocolseal based ondevelopment alone.

Evidence: [independent audit](module-elimination-v7-audit.md),
[fixed gates](../artifacts/reports/module-elimination-dev-v7/gate-audit.json),
[strict report](../artifacts/reports/module-elimination-dev-v7-strict/analysis-report.md),
[structural review](../artifacts/module-elimination-v7-final-audit/review.md),
[actual request composition](../artifacts/module-elimination-v7-request-diagnostic/components.json),
[rebuild verification](../artifacts/reports/module-elimination-dev-v7-strict/rebuild-verification.json).
