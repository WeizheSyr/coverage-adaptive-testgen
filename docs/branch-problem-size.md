# Original branch problem-size accounting

The unit is an original canonical coverage branch `(path, source, destination)`.
For each actually sent callable context, the before population is every original
branch whose source lies in that callable, regardless of whether it is covered.
For module contexts, use the complete original module. The original coverage
universe never changes because prompt text was shortened.

A decision site is a distinct `(path, source)` in this population. Its original
alternatives are all canonical branch tuples at that site; do not assume two
alternatives from an AST node kind. Show both site count and alternative count.

Count a decision as exposed after reduction if its original header or statement
region is represented by the view's original-source provenance. Count all of its
original alternatives as retained even when some destination statements disappear.
Thus `if x: pass` retains the original decision, and merging two predicates into
one guard retains both original decision identities. Synthetic nodes do not add
original decisions. Unmapped or ambiguous original sites receive no removal credit.

Report source-only exposure and the union with exact original target anchors.
Any exposed fragment of a multiline header conservatively restores its decision;
a body-only anchor does not restore its containing predicate. The source-plus-
anchor union is the primary context measure. This is a representation measure,
not proof of fewer semantically feasible paths or an executable replacement CFG.

Requested branch retention is a separate check. Require the requested original
source region and any positive destination coordinate to remain represented.
Nonpositive destinations are symbolic original exits; do not reinterpret their
absolute values as source lines. Preserving a symbolic exit identity does not
prove its output oracle is visible; report that evidence separately as unknown.
A partial predicate fragment can count toward exposed size without proving full
requested-criterion retention. Report these ambiguities rather than discarding rows.

For a before count B and after count A, reduction is `(B-A)/B`; zero-branch
contexts have an undefined rate, with their zero counts retained. Aggregate count
sums within modules before computing ratios. Show context-instance, unique-state,
active-request and history-occurrence weighting separately. Report module counts,
macro rates, pooled counts and exact removed quantities together; a small module's
large percentage is not a large total saving. Initial and incomplete postgain
contexts remain distinct.

Historical V2–V7 branch analyses are supplementary and retrospective. Their
original token/source/coverage gate decisions remain unchanged. The new V8
protocol treats branch problem-size reduction as a primary objective and complete
token/call/cost usage as secondary efficiency evidence. The user confirmed a prospective threshold of at least10%. For V8, aggregate
actually sent postgain contexts including rotations, sum counts within each
module, then use the fixedmodule macro. A module with no postgain branch
opportunity retains an NA observed rate and contributes0 to the decision;
structurally branch-free modules remain separately disclosed NA. No branch
measurement authorizes a paid launch by itself.

Implementation: `src/adaptive_testgen/evaluation/branch_size.py`. Integration:
`scripts/decompose-elimination-tokens.py`, whose context rows and module summaries
now include branch counts and requested-branch retention alongside token accounting.
