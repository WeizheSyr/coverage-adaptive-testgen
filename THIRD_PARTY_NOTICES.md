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
