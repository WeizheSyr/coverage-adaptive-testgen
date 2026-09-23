"""Filesystem-confined source lookup and deterministic extractive summaries."""

from __future__ import annotations

import ast
import builtins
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
    assignment_evidence: list[dict[str, object]] = field(default_factory=list)
    assignment_unresolved: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        if not self.assignment_evidence and not self.assignment_unresolved:
            result.pop("assignment_evidence")
            result.pop("assignment_unresolved")
        return result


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
            separators=(",", ":"),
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
        if "." not in symbol and "@" not in symbol:
            bindings, _ = self._bindings(path)
            if symbol in bindings and bindings[symbol] is None:
                raise LookupError(f"Unresolved mutated/deleted/dynamic binding: {symbol}")
        node: ast.AST
        direct = [n for n in tree.body if symbol in self._assigned(n)] if "." not in symbol and "@" not in symbol else []
        try:
            if direct:
                if isinstance(direct[-1], (ast.AugAssign, ast.Delete)):
                    raise LookupError("Augmented module binding requires unresolved prior state")
                node = direct[-1]
            else:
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
            node = assignments[-1]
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
        record = DependencyRecord(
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

        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            record.assignment_evidence, record.assignment_unresolved = self._assignment_evidence(tree, node, source)
        return record

    @staticmethod
    def _assigned(node: ast.AST) -> set[str]:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return {node.name}
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            return {n.id for target in targets for n in ast.walk(target)
                    if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        if isinstance(node, ast.Delete):
            return {n.id for target in node.targets for n in ast.walk(target) if isinstance(n, ast.Name)}
        return set()

    @classmethod
    def _possible_writes(cls, node: ast.AST) -> set[str]:
        writes = cls._assigned(node)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return writes
        for child in ast.iter_child_nodes(node):
            writes.update(cls._possible_writes(child))
        if isinstance(node, (ast.Subscript, ast.Attribute)) and isinstance(node.ctx, (ast.Store, ast.Del)):
            base = node.value
            while isinstance(base, (ast.Subscript, ast.Attribute)):
                base = base.value
            if isinstance(base, ast.Name):
                writes.add(base.id)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            function = node.value.func
            if isinstance(function, ast.Attribute) and isinstance(function.value, ast.Name):
                writes.add(function.value.id)
        return writes

    def _module_name(self, path: Path) -> str:
        parts = list(path.relative_to(self.root).with_suffix("").parts)
        if parts and parts[0] == "src":
            parts.pop(0)
        if parts and parts[-1] == "__init__":
            parts.pop()
        return ".".join(parts)

    def _import_module(self, path: Path, node: ast.ImportFrom) -> str:
        if not node.level:
            return node.module or ""
        package = self._module_name(path).split(".")
        if path.name != "__init__.py":
            package = package[:-1]
        if node.level > len(package):
            raise LookupError("Relative import escapes package")
        return ".".join([*package[:len(package) - node.level + 1], *([node.module] if node.module else [])])

    def _bindings(self, path: Path, stack: tuple[Path, ...] = ()) -> tuple[dict[str, tuple[str, str] | None], list[str]]:
        if path in stack:
            raise LookupError("Wildcard import cycle")
        tree = ast.parse(path.read_text())
        bindings: dict[str, tuple[str, str] | None] = {}
        uncertainty: list[str] = []
        own = str(path.relative_to(self.root))
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and any(
                isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                and n.func.id in {"exec", "eval", "globals", "locals"} for n in ast.walk(node)
            ):
                bindings = {name: None for name in bindings}
                uncertainty.append("Dynamic module namespace unsupported")
                continue
            if isinstance(node, ast.ImportFrom):
                module = self._import_module(path, node)
                for alias in node.names:
                    if alias.name != "*":
                        bindings[alias.asname or alias.name] = (module, alias.name)
                    else:
                        try:
                            exports = self._exports(self._path(module), (*stack, path))
                            bindings.update(exports)
                        except (OSError, ValueError, SyntaxError, LookupError) as error:
                            # An unknown wildcard can shadow every earlier binding.
                            bindings = {name: None for name in bindings}
                            uncertainty.append(f"{module}: {error}")
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    bindings[alias.asname or alias.name.split(".")[0]] = (alias.name if alias.asname else alias.name.split(".")[0], "")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Assign, ast.AnnAssign)):
                assigned = self._assigned(node)
                for name in assigned:
                    bindings[name] = (own, name)
                for name in self._possible_writes(node) - assigned:
                    bindings[name] = None
            else:
                for name in self._possible_writes(node):
                    bindings[name] = None
        return bindings, uncertainty

    def _exports(self, path: Path, stack: tuple[Path, ...]) -> dict[str, tuple[str, str] | None]:
        bindings, uncertainty = self._bindings(path, stack)
        if uncertainty:
            raise LookupError("Unresolved transitive wildcard: " + "; ".join(uncertainty))
        tree = ast.parse(path.read_text())
        export_names: list[str] | None = None
        for node in tree.body:
            if "__all__" in self._assigned(node):
                try:
                    value = ast.literal_eval(node.value) if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None else None
                except (ValueError, TypeError):
                    value = None
                if not isinstance(value, (list, tuple)) or not all(isinstance(n, str) for n in value):
                    raise LookupError("Dynamic __all__ unsupported")
                export_names = list(value)
            elif "__all__" in self._possible_writes(node):
                raise LookupError("Mutated/dynamic __all__ unsupported")
        selected = export_names if export_names is not None else [n for n in bindings if not n.startswith("_")]
        own = str(path.relative_to(self.root))
        # Imported bindings are re-exports. Deliberately report unresolved until
        # their module/attribute semantics have a separate verified resolver.
        exports: dict[str, tuple[str, str] | None] = {}
        for name in selected:
            binding = bindings.get(name)
            exports[name] = binding if binding is not None and binding[0] == own else None
        return exports

    def _assignment_evidence(self, tree: ast.Module, root: ast.stmt, source: str) -> tuple[list[dict[str, object]], list[str]]:
        chosen: dict[int, ast.stmt] = {}
        unresolved: set[str] = set()
        size = 0
        def visit(node: ast.stmt) -> None:
            nonlocal size
            if node.lineno in chosen:
                return
            excerpt = ast.get_source_segment(source, node) or ""
            if len(chosen) >= 32 or size + len(excerpt.encode()) > 32768:
                unresolved.add("assignment evidence limit reached")
                return
            chosen[node.lineno] = node
            size += len(excerpt.encode())
            for ref in ast.walk(node):
                if not isinstance(ref, ast.Name) or not isinstance(ref.ctx, ast.Load):
                    continue
                earlier = [n for n in tree.body if n.lineno < node.lineno and ref.id in self._possible_writes(n)]
                imports = [n for n in tree.body if n.lineno < node.lineno and isinstance(n, (ast.Import, ast.ImportFrom))
                           and any((a.asname or (a.name.split(".")[0] if isinstance(n, ast.Import) else a.name)) == ref.id for a in n.names)]
                possible = sorted([*earlier, *imports], key=lambda n: n.lineno)
                if possible and isinstance(possible[-1], (ast.Assign, ast.AnnAssign, ast.Import, ast.ImportFrom)):
                    visit(possible[-1])
                elif possible or ref.id not in vars(builtins):
                    unresolved.add(ref.id)
        visit(root)
        return ([{"start_line": n.lineno, "end_line": n.end_lineno,
                  "kind": type(n).__name__, "source": ast.get_source_segment(source, n) or ""}
                 for _, n in sorted(chosen.items())], sorted(unresolved))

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
            bindings, uncertainty = self._bindings(path)
            shadowed: set[str] = set()
            header_nodes: set[int] = set()
            local_imports: set[str] = set()
            if isinstance(target, (ast.FunctionDef, ast.AsyncFunctionDef)):
                header_nodes = {id(n) for header in [target.args, *target.decorator_list, *([target.returns] if target.returns else [])] for n in ast.walk(header)}
                shadowed.update(n.arg for n in ast.walk(target.args) if isinstance(n, ast.arg))
                def scope_nodes(node: ast.AST):
                    yield node
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                        return
                    for child in ast.iter_child_nodes(node):
                        yield from scope_nodes(child)
                scope = [n for statement in target.body for n in scope_nodes(statement)]
                shadowed.update(n.id for n in scope if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))
                shadowed.update(n.name for n in scope if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)))
                for n in scope:
                    if isinstance(n, (ast.Import, ast.ImportFrom)):
                        aliases = {a.asname or a.name.split(".")[0] for a in n.names}
                        shadowed.update(aliases)
                        local_imports.update(aliases)
                shadowed.difference_update(name for n in scope if isinstance(n, ast.Global) for name in n.names)
            missing: set[tuple[str, str]] = set()
            for ref in ast.walk(target):
                name = None
                suffix = ""
                if isinstance(ref, ast.Name) and isinstance(ref.ctx, ast.Load):
                    name = ref.id
                elif isinstance(ref, ast.Attribute):
                    chain = [ref.attr]
                    base = ref.value
                    while isinstance(base, ast.Attribute):
                        chain.insert(0, base.attr)
                        base = base.value
                    if isinstance(base, ast.Name):
                        name, suffix = base.id, ".".join(chain)
                if name is None or name == getattr(target, "name", None):
                    continue
                if name in shadowed and id(ref) not in header_nodes:
                    if name in local_imports:
                        missing.add((name, "Function-local import resolution unsupported"))
                    continue
                binding = bindings.get(name)
                if binding is not None:
                    module, symbol = binding
                    if symbol:
                        requests.add((module, symbol))
                    elif suffix:
                        requests.add((module, suffix))
                elif name in bindings or (uncertainty and name not in vars(builtins)):
                    missing.add((name, "Unresolved static binding/re-export" + (": " + "; ".join(uncertainty) if uncertainty else "")))
            bundle.missing.extend({"module": module_path, "symbol": name, "reason": reason} for name, reason in sorted(missing))
        for module, symbol in sorted(requests):
            try:
                bundle.records.append(self.lookup(module, symbol))
            except (OSError, ValueError, SyntaxError, LookupError) as error:
                bundle.missing.append({"module": module, "symbol": symbol, "reason": str(error)})
        return bundle
