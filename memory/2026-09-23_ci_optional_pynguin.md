# CI optional Pynguin path permission fix

User supplied Actions2c43426 logs:413passed/8skipped/7errors. All7errors from
Path('/root/miniconda3/envs/adaptive-pynguin/bin/python').is_file raising
PermissionError under ordinary GitHub runner, before optional-environment skip.
Node20/defaultschannel/autoactivation messages were warnings, not this failure.

Changed tests/test_external_baselines.py only: discover default sibling Condaenv
from sys.prefix; catch filesystem OSError for availability. Missing/inaccessible
implicit optional env skips; explicit invalid PYNGUIN_PYTHON stillfails.
Four regressioncases missing/permission×implicit/explicit preservebothsemantics.
13tests in entirefile pass7.45sec, Ruffpass,diffcheckpass. Nonrootuid65534 reproduces
oldPermissionError and verifiesnewdefaultSkip/explicitFail; evidence
artifacts/ci-pynguin-path-fix/nonroot-proof.json. No experimentalruntimechange.

CurrentGitHubstatus cannotbe read with SSH-onlyauth; waitnewCIstatus, do notclaim
remotegreen fromlocalchecks. Avoidsmallfrequentdocumentationpushes; batchupdates.
