"""Filesystem-confined source lookup and deterministic extractive summaries."""

from __future__ import annotations

import ast
from dataclasses import asdict, dataclass, field
from hashlib import sha256
from pathlib import Path

from adaptive_testgen.analysis.source import select_target


@dataclass
class DependencyRecord:
    module: str
    symbol: str
    path: str
    source_hash: str
    source: str
    signature: str
    returns: list[str]
    raises: list[str]
    constants: list[str]
    state: list[str]
    start_line: int
    summary_kind: str = "extractive_ast"

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass
class DependencyBundle:
    records: list[DependencyRecord] = field(default_factory=list)
    missing: list[dict[str, str]] = field(default_factory=list)
    mode: str = "prefetch"

    @property
    def text(self) -> str:
        import json

        return json.dumps(
            {
                "summary_kind": "extractive_ast",
                "mode": self.mode,
                "records": [
                    {k: v for k, v in r.to_dict().items() if k != "source"} for r in self.records
                ],
                "missing": self.missing,
            },
            sort_keys=True,
        )


class StaticDependencyProvider:
    """No imports or code execution. Only project-local Python source is read."""

    def __init__(self, project_root: str | Path):
        self.root = Path(project_root).resolve(strict=True)

    def _path(self, module: str) -> Path:
        if module.endswith(".py") or "/" in module:
            candidates = [self.root / module]
        else:
            base = self.root.joinpath(*module.split("."))
            candidates = [base.with_suffix(".py"), base / "__init__.py"]
            source_base = self.root.joinpath("src", *module.split("."))
            candidates += [source_base.with_suffix(".py"), source_base / "__init__.py"]
        for candidate in candidates:
            candidate = candidate.resolve()
            if not candidate.is_relative_to(self.root):
                raise ValueError("Dependency path escapes project root")
            if candidate.is_file():
                return candidate
        raise FileNotFoundError(f"No project-local module: {module}")

    def lookup(self, module_path: str, symbol: str) -> DependencyRecord:
        path = self._path(module_path)
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        try:
            node = select_target(tree, symbol)
        except ValueError:
            assignments = [
                n
                for n in tree.body
                if isinstance(n, (ast.Assign, ast.AnnAssign))
                and any(
                    isinstance(x, ast.Name) and x.id == symbol and isinstance(x.ctx, ast.Store)
                    for x in ast.walk(n)
                )
            ]
            if not assignments:
                raise LookupError(f"Symbol not found: {module_path}:{symbol}") from None
            node = assignments[0]
        start = min(
            [getattr(node, "lineno", 1), *[d.lineno for d in getattr(node, "decorator_list", [])]]
        )
        excerpt = "\n".join(
            source.splitlines()[start - 1 : getattr(node, "end_lineno", len(source.splitlines()))]
        )
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            signature = f"{node.name}({ast.unparse(node.args)})"
            if node.returns:
                signature += " -> " + ast.unparse(node.returns)
        elif isinstance(node, ast.ClassDef):
            signature = "class " + node.name + "(" + ", ".join(map(ast.unparse, node.bases)) + ")"
        else:
            signature = symbol
        nodes = list(ast.walk(node))
        # Remove only actual AST docstring nodes. The same string may also be a
        # behavior-relevant constant elsewhere and must remain in that case.
        docstrings = {
            id(item.body[0].value)
            for item in nodes
            if isinstance(item, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and item.body and isinstance(item.body[0], ast.Expr)
            and isinstance(item.body[0].value, ast.Constant)
            and isinstance(item.body[0].value.value, str)
        }
        return DependencyRecord(
            module_path,
            symbol,
            str(path.relative_to(self.root)),
            sha256(source.encode()).hexdigest(),
            excerpt,
            signature,
            sorted(
                {
                    ast.unparse(n.value) if n.value else "None"
                    for n in nodes
                    if isinstance(n, ast.Return)
                }
            ),
            sorted(
                {
                    ast.unparse(n.exc) if n.exc else "reraise"
                    for n in nodes
                    if isinstance(n, ast.Raise)
                }
            ),
            sorted({ast.unparse(n) for n in nodes
                    if isinstance(n, ast.Constant) and id(n) not in docstrings}),
            sorted(
                {
                    ast.unparse(n)
                    for n in nodes
                    if isinstance(n, (ast.Attribute, ast.Subscript))
                    and isinstance(n.ctx, (ast.Store, ast.Del))
                }
            ),
            start,
        )

    def provide(
        self,
        module_path: str,
        qualname: str | None,
        mode: str = "prefetch",
        queries: tuple[tuple[str, str], ...] = (),
    ) -> DependencyBundle:
        if mode not in {"prefetch", "demand", "hybrid"}:
            raise ValueError(f"Unknown dependency mode: {mode}")
        bundle = DependencyBundle(mode=mode)
        requests = set(queries) if mode in {"demand", "hybrid"} else set()
        if mode in {"prefetch", "hybrid"}:
            path = self._path(module_path)
            tree = ast.parse(path.read_text(encoding="utf-8"))
            target = select_target(tree, qualname)
            local = {
                n.name
                for n in tree.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            }
            local.update(
                n.id
                for statement in tree.body
                if isinstance(statement, (ast.Assign, ast.AnnAssign))
                for n in ast.walk(statement)
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
            )
            imports: dict[str, tuple[str, str | None]] = {}
            current_parts = path.relative_to(self.root).with_suffix("").parts
            package = current_parts[:-1]
            for node in tree.body:
                if isinstance(node, ast.ImportFrom):
                    prefix = package[: len(package) - node.level + 1] if node.level else ()
                    module = ".".join((*prefix, *(node.module or "").split("."))).strip(".")
                    for alias in node.names:
                        imports[alias.asname or alias.name] = (module, alias.name)
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        imports[alias.asname or alias.name.split(".")[0]] = (
                            alias.name if alias.asname else alias.name.split(".")[0],
                            None,
                        )
            for ref in ast.walk(target):
                if isinstance(ref, ast.Name) and isinstance(ref.ctx, ast.Load):
                    if ref.id in local and ref.id != getattr(target, "name", qualname):
                        requests.add((module_path, ref.id))
                    elif ref.id in imports and imports[ref.id][1] is not None:
                        module, symbol = imports[ref.id]
                        requests.add((module, str(symbol)))
                elif isinstance(ref, ast.Attribute):
                    chain: list[str] = [ref.attr]
                    base = ref.value
                    while isinstance(base, ast.Attribute):
                        chain.insert(0, base.attr)
                        base = base.value
                    if isinstance(base, ast.Name) and base.id in imports:
                        module, symbol = imports[base.id]
                        if symbol is None:
                            requests.add((module, ".".join(chain)))
        for module, symbol in sorted(requests):
            try:
                bundle.records.append(self.lookup(module, symbol))
            except (OSError, ValueError, SyntaxError, LookupError) as error:
                bundle.missing.append({"module": module, "symbol": symbol, "reason": str(error)})
        return bundle
