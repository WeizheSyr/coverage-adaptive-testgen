# User requirement: branch problem-size reduction

The user explicitly requests measuring branches before/after code elimination,
and accepts modest token saving if branch problem-size reduction is adequate.
Branch reduction becomes a separate primary effectiveness objective; token usage
and cost remain reported efficiency outcomes, not the sole acceptance veto.
Preserve original V2–V7 thresholds/failed decisions; supplementary branch results
are retrospective, never a relabelled prospective success.

Before V8 paid generation: define original branch exposure before/after source
plus target-anchor union, distinguish synthetic/rendered branches from original
alternatives, verify requested branch targets retained, preserve original-SUT
coverage/validity. Do not count fewer requestedtargets as branch elimination.
Choose prospective threshold only after metricdefinition; no threshold yet set.
V8 config remains dry_run_only and paidlaunch isheld whileprotocolisrevised.
Benchmarkagent owns definition/probe; codeagent updatesguardedprotocol.
Frozen b24c7e9 verification continues independently, no API launched.
