# Third-party provenance

CoverUp engineering reference: https://github.com/plasma-umass/coverup,
commit d9ca25b9282621d2779560f2be397ab0683a6733, Apache-2.0.
Architecture references include SlipCover measurement, asynchronous requests,
rate limiting, checkpointing and static get_info retrieval. This repository
currently contains independent implementations, not copied CoverUp source.
Any future source copying must record paths, modifications and retain its license.
The paper artifact uses a different CoverUp revision; the original baseline track
will pin that revision separately, not label this harness upstream CoverUp.

Runtime packages retain their own licenses: SlipCover (Apache-2.0), NetworkX
(BSD-3-Clause), LibCST (MIT), pytest (MIT), HTTPX (BSD-3-Clause), aiolimiter (MIT).
See the locked distributions' metadata for exact license texts.

Historical baseline track: CoverUp0.6.1 at
`130238ebedff38c7671a4a7d47fbea942f13b527`, as pinned by coverup-eval
`f3173196b90181974b0b684600ffde42ac36672c`. Preparation downloads the immutable
archive and preserves LICENSE/source receipts under ignored artifacts; the
installed upstream Python source is hash-verified before each adapted run.
`baselines/coverup*.py` supplies independent transport and sandbox hooks, not a
vendored rewrite of the native segment/prompt/acceptance algorithm. See
docs/coverup-adaptation.md for deviations and exact environment locks.
