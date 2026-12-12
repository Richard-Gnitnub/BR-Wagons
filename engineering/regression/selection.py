"""Select engineering jobs from committed Git trees and explicit revision dependencies."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import defaultdict, deque
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import cast

_MODEL_ID = re.compile(r"[A-Z][A-Z0-9_-]*")
_COMPONENT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*/R[0-9]{2,}")
_OID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
_CATEGORIES = {
    "underframes",
    "bogies",
    "wheelsets",
    "bearings",
    "couplings",
    "buffers",
    "brake_gear",
    "print_profiles",
}
_DOCUMENTS = {"README.md", "CHANGELOG.md", "PROJECT_STATE.md"}
_DOCUMENT_TYPES = {".md", ".rst", ".txt", ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".csv", ".json"}
_ROOT_INFRASTRUCTURE = {
    "AGENTS.md",
    ".gitignore",
    ".gitattributes",
    ".editorconfig",
    ".python-version",
    "pyproject.toml",
    "requirements.txt",
    "requirements-dev.txt",
    "requirements.lock",
    "uv.lock",
    "Makefile",
    "mypy.ini",
    "ruff.toml",
    "pytest.ini",
    "LICENSE",
    "LICENSE.md",
}
_FLEET_FILES = {
    "pyproject.toml",
    "requirements.txt",
    "requirements-dev.txt",
    "requirements.lock",
    "uv.lock",
    ".python-version",
}
_FLEET_DIRS = {
    "br_wagons",
    "engineering/adapters",
    "engineering/runtime",
    "engineering/schemas",
    "engineering/standards",
    "engineering/regression",
}
_INFRASTRUCTURE_DIRS = {
    ".github",
    ".run",
    "templates",
    "tests",
    "scripts",
    "integration",
    "engineering",
}
_SELECTION_POLICY = {
    "engineering/regression/selection.py",
    "engineering/regression/gate.py",
    "engineering/regression/ci.py",
}
_REGISTRIES = {"registry/models.json", "registry/dependencies.json"}


class SelectionError(ValueError):
    """Git history or ownership cannot substantiate a selective run."""


@dataclass(frozen=True, order=True)
class Change:
    status: str
    paths: tuple[str, ...]


@dataclass(frozen=True)
class Component:
    path: str
    status: str


@dataclass(frozen=True)
class Registry:
    models: dict[str, str]
    components: dict[str, Component]
    requires: dict[str, tuple[str, ...]]
    trees: dict[str, str]

    def owner(self, path: str) -> str | None:
        parts = path.split("/")
        if len(parts) >= 2 and parts[0] == "wagons" and parts[1] in self.models:
            return parts[1]
        if len(parts) >= 4 and parts[0] == "shared":
            component = "/".join(parts[2:4])
            if component in self.components and self.components[component].path == "/".join(parts[:4]):
                return component
        return None


@dataclass(frozen=True)
class Selection:
    event: str
    base: str | None
    head: str
    tree: str
    proposed_base: str | None
    proposed_head: str | None
    models: dict[str, list[str]]
    components: dict[str, list[str]]
    removed_models: list[str]
    removed_components: list[str]
    infrastructure: bool
    documentation: bool
    protected_paths: list[str]
    changes: list[Change]
    schema: int = 1

    def as_dict(self) -> dict[str, object]:
        output = asdict(self)
        output["changes"] = [
            {"status": change.status, "paths": list(change.paths)} for change in self.changes
        ]
        return output


@dataclass
class _Jobs:
    models: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    components: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    protected: set[str] = field(default_factory=set)
    changes: set[Change] = field(default_factory=set)
    removed_models: set[str] = field(default_factory=set)
    removed_components: set[str] = field(default_factory=set)
    infrastructure: bool = False
    documentation: bool = False


class _Git:
    def __init__(self, repo: Path | str) -> None:
        self.repo = repo

    def run(self, *arguments: str, input_data: bytes | None = None) -> bytes:
        try:
            result = subprocess.run(
                ["git", "--no-replace-objects", "-C", str(self.repo), *arguments],
                input=input_data,
                capture_output=True,
                check=False,
            )
        except OSError as exc:
            raise SelectionError(f"Git unavailable: {exc}") from exc
        if result.returncode:
            detail = result.stderr.decode("utf-8", errors="replace").strip()
            raise SelectionError(f"Git {arguments[0]} failed: {detail or result.returncode}")
        return result.stdout

    def commit(self, ref: str) -> str:
        return self.run("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").decode().strip()

    def merge_base(self, left: str, right: str) -> str:
        bases = self.run("merge-base", "--all", left, right).decode().splitlines()
        if len(bases) != 1:
            raise SelectionError("Could not establish a unique merge base")
        return bases[0]


def _object(value: object, field_name: str) -> dict[str, object]:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise SelectionError(f"{field_name} must be an object")
    return cast(dict[str, object], value)


def _no_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise SelectionError(f"Duplicate registry key: {key}")
        result[key] = value
    return result


def _json(git: _Git, commit: str, path: str) -> dict[str, object]:
    try:
        data = json.loads(git.run("show", f"{commit}:{path}"), object_pairs_hook=_no_duplicates)
    except (ValueError, UnicodeError) as exc:
        raise SelectionError(f"Invalid {path} at {commit}: {exc}") from exc
    return _object(data, path)


def _tree_entries(git: _Git, commit: str, *paths: str) -> list[tuple[str, str, str]]:
    entries = []
    data = git.run("ls-tree", "-rtz", "--full-tree", commit, "--", *paths)
    try:
        records = data.decode().split("\0")[:-1]
    except UnicodeDecodeError as exc:
        raise SelectionError("Engineering paths must use UTF-8") from exc
    for entry in records:
        metadata, path = entry.split("\t", 1)
        mode, _, oid = metadata.split(" ")
        entries.append((mode, oid, path))
    return entries


def _check_graph(requires: dict[str, tuple[str, ...]]) -> dict[str, set[str]]:
    reverse: dict[str, set[str]] = defaultdict(set)
    unvisited = {owner: len(edges) for owner, edges in requires.items()}
    for owner, edges in requires.items():
        for dependency in edges:
            reverse[dependency].add(owner)
    ready = deque(owner for owner, count in unvisited.items() if not count)
    while ready:
        owner = ready.popleft()
        for dependent in reverse[owner]:
            unvisited[dependent] -= 1
            if not unvisited[dependent]:
                ready.append(dependent)
    blocked = sorted(owner for owner, count in unvisited.items() if count)
    if blocked:
        raise SelectionError(f"Circular dependencies affect: {', '.join(blocked)}")
    return reverse


def _shared_container(path: str, mode: str) -> bool:
    parts = path.split("/")
    if path in {"shared", "wagons"}:
        return mode == "040000"
    if path in {"shared/README.md", "wagons/README.md", "shared/.gitkeep", "wagons/.gitkeep"}:
        return mode == "100644"
    if parts[0] != "shared" or len(parts) < 2 or parts[1] not in _CATEGORIES:
        return False
    if len(parts) == 3 and parts[2] in {"README.md", ".gitkeep"}:
        return mode == "100644"
    return len(parts) == 2 and mode == "040000"


def _read_registry(git: _Git, commit: str) -> Registry:
    entries = _tree_entries(git, commit, *sorted(_REGISTRIES))
    if {path for mode, _, path in entries if mode == "100644"} != _REGISTRIES:
        raise SelectionError(f"Registries must be regular JSON files at {commit}")
    model_data = _json(git, commit, "registry/models.json")
    dependency_data = _json(git, commit, "registry/dependencies.json")
    if set(model_data) != {"models"} or set(dependency_data) != {"components", "requires"}:
        raise SelectionError(
            "Registry fields must be models, components and requires in their designated files"
        )

    models: dict[str, str] = {}
    for model, record in _object(model_data["models"], "models").items():
        model_path = f"wagons/{model}"
        if not _MODEL_ID.fullmatch(model) or _object(record, model) != {"path": model_path}:
            raise SelectionError(f"Invalid model owner or path: {model}")
        models[model] = model_path

    components: dict[str, Component] = {}
    family_categories: dict[str, str] = {}
    for revision, record in _object(dependency_data["components"], "components").items():
        fields = _object(record, revision)
        path = fields.get("path")
        status = fields.get("status")
        if (
            not _COMPONENT_ID.fullmatch(revision)
            or set(fields) != {"path", "status"}
            or not isinstance(path, str)
            or not isinstance(status, str)
            or status not in {"candidate", "approved"}
        ):
            raise SelectionError(f"Invalid component owner, path or status: {revision}")
        parts = path.split("/")
        if (
            len(parts) != 4
            or parts[0] != "shared"
            or parts[1] not in _CATEGORIES
            or "/".join(parts[2:]) != revision
        ):
            raise SelectionError(f"Invalid component path: {path}")
        category = family_categories.setdefault(parts[2], parts[1])
        if category != parts[1]:
            raise SelectionError(f"Component family has ambiguous ownership: {parts[2]}")
        components[revision] = Component(path, status)

    records = _object(dependency_data["requires"], "requires")
    if set(records) != set(models) | set(components):
        raise SelectionError("Every registered wagon and component must have exactly one dependency list")
    requires: dict[str, tuple[str, ...]] = {}
    for owner, edges in records.items():
        if not isinstance(edges, list) or any(
            not isinstance(edge, str) or edge not in components for edge in edges
        ):
            raise SelectionError(f"Invalid or unpinned dependency for {owner}")
        if len(set(edges)) != len(edges):
            raise SelectionError(f"Duplicate dependencies for {owner}")
        requires[owner] = tuple(sorted(edges))
    _check_graph(requires)
    for owner, component in components.items():
        if component.status == "approved" and any(
            components[dependency].status != "approved" for dependency in requires[owner]
        ):
            raise SelectionError(f"Approved component depends on a candidate revision: {owner}")

    trees: dict[str, str] = {}
    registry = Registry(models, components, requires, trees)
    roots = {*models.values(), *(component.path for component in components.values())}
    prefixes = {path.rsplit("/", 1)[0] for path in roots}
    for mode, oid, path in _tree_entries(git, commit, "wagons", "shared"):
        if path in roots and mode == "040000":
            trees[path] = oid
        elif registry.owner(path) is not None and mode in {"040000", "100644", "100755"}:
            continue
        elif path in prefixes and mode == "040000":
            continue
        elif not _shared_container(path, mode):
            raise SelectionError(f"Unknown or unsupported engineering path at {commit}: {path}")
    if roots != set(trees):
        raise SelectionError(f"Missing registered directories at {commit}: {sorted(roots - set(trees))}")
    return registry


def _approved_unchanged(before: Registry, after: Registry) -> None:
    for owner, component in before.components.items():
        if component.status != "approved":
            continue
        if (
            after.components.get(owner) != component
            or before.requires[owner] != after.requires.get(owner)
            or before.trees[component.path] != after.trees.get(component.path)
        ):
            raise SelectionError(f"Approved component revision is immutable: {owner}")


def _changes(git: _Git, before: str, after: str) -> list[Change]:
    data = git.run(
        "diff",
        "--name-status",
        "-z",
        "--no-ext-diff",
        "--no-textconv",
        "--no-relative",
        "--find-renames=50%",
        "-l0",
        before,
        after,
        "--",
    )
    try:
        tokens = deque(data.decode().split("\0")[:-1])
    except UnicodeDecodeError as exc:
        raise SelectionError("Changed Git paths must use UTF-8") from exc
    changes: list[Change] = []
    while tokens:
        status = tokens.popleft()
        if status in {"A", "M", "D", "T"}:
            width = 1
        elif re.fullmatch(r"[RC][0-9]{1,3}", status):
            width = 2
        else:
            raise SelectionError(f"Unsupported Git change status: {status!r}")
        if len(tokens) < width:
            raise SelectionError("Incomplete Git change record")
        paths = tuple(tokens.popleft() for _ in range(width))
        if any(not path or path.startswith("/") or ".." in path.split("/") for path in paths):
            raise SelectionError("Invalid changed Git path")
        changes.append(Change(status, paths))
    return changes


def _under(path: str, directories: set[str]) -> bool:
    return any(path.startswith(f"{directory}/") for directory in directories)


def _documentation(path: str) -> bool:
    return Path(path).suffix.lower() in _DOCUMENT_TYPES or Path(path).name == ".gitkeep"


def _classify(jobs: _Jobs, path: str, registry: Registry, reason: str) -> None:
    owner = registry.owner(path)
    if owner is not None and owner in registry.models:
        relative = path.removeprefix(f"{registry.models[owner]}/")
        if (
            relative == "AGENTS.md"
            or relative == "model.json"
            or _under(relative, {"requirements", "baselines", "tests"})
        ):
            jobs.protected.add(path)
        if relative in _DOCUMENTS or (_under(relative, {"docs", "research"}) and _documentation(path)):
            jobs.documentation = True
        else:
            jobs.models[owner].add(reason)
        return
    if owner is not None and owner in registry.components:
        jobs.protected.add(path)
        jobs.components[owner].add(reason)
        return

    if (
        path in _REGISTRIES
        or path in _ROOT_INFRASTRUCTURE
        or _under(path, _INFRASTRUCTURE_DIRS | {"br_wagons"})
    ):
        if (
            _under(path, {"integration", "engineering/standards"})
            and _documentation(path)
            and not path.endswith(".json")
        ):
            jobs.documentation = True
        else:
            jobs.infrastructure = True
        if path in _REGISTRIES | _ROOT_INFRASTRUCTURE or _under(
            path, {".github", "engineering", "tests", "br_wagons", "scripts"}
        ):
            jobs.protected.add(path)
        if path in _FLEET_FILES or (
            _under(path, _FLEET_DIRS)
            and path not in _SELECTION_POLICY
            and Path(path).suffix not in {".md", ".rst"}
            and Path(path).name != ".gitkeep"
        ):
            for model in registry.models:
                jobs.models[model].add(reason)
            for component in registry.components:
                jobs.components[component].add(reason)
        return
    if (
        path in _DOCUMENTS
        or (path.startswith("docs/") and _documentation(path))
        or (path.startswith(".agents/skills/") and path.endswith(".md"))
        or _shared_container(path, "100644")
    ):
        jobs.documentation = True
        return
    raise SelectionError(f"No engineering ownership rule for changed path: {path}")


def _expand(jobs: _Jobs, roots: dict[str, set[str]], registry: Registry, scope: str) -> None:
    reverse = _check_graph(registry.requires)
    for component in sorted(set(roots) & set(registry.components)):
        pending = deque(reverse[component])
        visited: set[str] = set()
        while pending:
            dependent = pending.popleft()
            if dependent in visited:
                continue
            visited.add(dependent)
            reason = f"{scope}: depends on {component}"
            if dependent in registry.models:
                jobs.models[dependent].add(reason)
            else:
                jobs.components[dependent].add(reason)
            pending.extend(reverse[dependent])


def _scope(jobs: _Jobs, before: Registry, after: Registry, changes: list[Change], scope: str) -> None:
    scoped = _Jobs()
    _approved_unchanged(before, after)
    for change in changes:
        old, *other = change.paths
        reason = f"{scope}: {change.status} {' to '.join(change.paths)}"
        if change.status != "A":
            _classify(scoped, old, before, reason)
        if change.status != "D":
            _classify(scoped, other[0] if other else old, after, reason)

    for owner in after.requires:
        if before.requires.get(owner) != after.requires[owner]:
            reasons = scoped.models if owner in after.models else scoped.components
            reasons[owner].add(f"{scope}: ownership or dependency declaration changed")
    for owner, component in after.components.items():
        if before.components.get(owner) != component:
            scoped.components[owner].add(f"{scope}: component registration changed")
    scoped.removed_models = set(before.models) - set(after.models)
    scoped.removed_components = set(before.components) - set(after.components)
    for retired in scoped.removed_components:
        scoped.components[retired].add(f"{scope}: component retired")

    roots = scoped.components.copy()
    _expand(scoped, roots, before, scope)
    _expand(scoped, roots, after, scope)
    for destination, source in ((jobs.models, scoped.models), (jobs.components, scoped.components)):
        for owner, owner_reasons in source.items():
            destination[owner].update(owner_reasons)
    jobs.removed_models.update(scoped.removed_models)
    jobs.removed_components.update(scoped.removed_components)
    jobs.changes.update(changes)
    jobs.protected.update(scoped.protected)
    jobs.infrastructure |= scoped.infrastructure or bool(scoped.removed_models or scoped.removed_components)
    jobs.documentation |= scoped.documentation


def _plan_range(
    git: _Git,
    event: str,
    base: str | None,
    head: str,
    proposed_head: str | None,
    default_ref: str | None,
) -> tuple[str | None, str | None, str | None]:
    if git.run("rev-parse", "--is-shallow-repository").strip() == b"true":
        raise SelectionError("Complete Git history is required for range selection")
    if event == "pr":
        if not base or not proposed_head:
            raise SelectionError("PR selection requires the trusted base and proposed head")
        base_sha = git.commit(base)
        proposed_sha = git.commit(proposed_head)
        _, *parents = git.run("rev-list", "--parents", "-n", "1", head).decode().split()
        if parents != [base_sha, proposed_sha]:
            raise SelectionError("Merge candidate does not match the trusted base and proposed head")
        return base_sha, git.merge_base(base_sha, proposed_sha), proposed_sha

    if proposed_head is not None:
        raise SelectionError("A proposed head is only supported for PR selection")
    if event == "push":
        if base is None:
            raise SelectionError("Push selection requires the event before commit")
        if _OID.fullmatch(base) and set(base) == {"0"}:
            return (git.merge_base(git.commit(default_ref), head) if default_ref else None), None, None
        base_sha = git.commit(base)
        if git.merge_base(base_sha, head) != base_sha:
            raise SelectionError("Push before commit is not an ancestor of the tested commit")
        return base_sha, None, None
    if base:
        return git.commit(base), None, None
    if default_ref:
        return git.merge_base(git.commit(default_ref), head), None, None
    raise SelectionError("Range selection requires a comparison base or default ref")


def select(
    repo: Path | str,
    *,
    base: str | None = None,
    head: str = "HEAD",
    event: str = "range",
    proposed_head: str | None = None,
    model: str | None = None,
    component: str | None = None,
    default_ref: str | None = None,
) -> Selection:
    """Select jobs from a committed candidate and, where applicable, trusted Git history."""
    git = _Git(repo)
    head_sha = git.commit(head)
    tree = git.run("rev-parse", "--verify", f"{head_sha}^{{tree}}").decode().strip()
    final = _read_registry(git, head_sha)
    jobs = _Jobs()
    base_sha = proposed_base = proposed_sha = None

    if (model is not None and event != "model") or (component is not None and event != "component"):
        raise SelectionError("Dispatch target does not match selection event")
    if event in {"pr", "push", "range"}:
        base_sha, proposed_base, proposed_sha = _plan_range(
            git, event, base, head_sha, proposed_head, default_ref
        )
        trusted = _read_registry(git, base_sha) if base_sha is not None else Registry({}, {}, {}, {})
        if base_sha is None:
            empty_tree = git.run("hash-object", "-t", "tree", "--stdin", input_data=b"").decode().strip()
            _scope(jobs, trusted, final, _changes(git, empty_tree, head_sha), "initial push")
        else:
            _scope(
                jobs,
                trusted,
                final,
                _changes(git, base_sha, head_sha),
                "merge candidate" if event == "pr" else "commit range",
            )
        if proposed_sha is not None and proposed_base is not None:
            fork = trusted if proposed_base == base_sha else _read_registry(git, proposed_base)
            proposed = _read_registry(git, proposed_sha)
            _scope(jobs, fork, proposed, _changes(git, proposed_base, proposed_sha), "proposed branch")
    elif event == "all":
        for owner in final.models:
            jobs.models[owner].add("manual full-fleet request")
        for owner in final.components:
            jobs.components[owner].add("manual full-fleet request")
        jobs.infrastructure = True
    elif event == "model":
        if model is None or model not in final.models:
            raise SelectionError(f"Unknown selected wagon: {model}")
        jobs.models[model].add("manual wagon request")
    elif event == "component":
        if component is None or component not in final.components:
            raise SelectionError(f"Unknown selected component revision: {component}")
        jobs.components[component].add("manual component request")
        _expand(jobs, jobs.components.copy(), final, "manual component request")
    else:
        raise SelectionError(f"Unknown selection event: {event}")

    removed_models = (jobs.removed_models | jobs.models.keys()) - final.models.keys()
    removed_components = (jobs.removed_components | jobs.components.keys()) - final.components.keys()
    return Selection(
        event,
        base_sha,
        head_sha,
        tree,
        proposed_base,
        proposed_sha,
        {owner: sorted(jobs.models[owner]) for owner in sorted(jobs.models.keys() & final.models.keys())},
        {
            owner: sorted(jobs.components[owner])
            for owner in sorted(jobs.components.keys() & final.components.keys())
        },
        sorted(removed_models),
        sorted(removed_components),
        jobs.infrastructure or bool(removed_models or removed_components),
        jobs.documentation,
        sorted(jobs.protected),
        sorted(jobs.changes),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument(
        "--event", choices=["range", "push", "pr", "model", "component", "all"], default="range"
    )
    parser.add_argument("--base")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--proposed-head")
    parser.add_argument("--default-ref")
    parser.add_argument("--model")
    parser.add_argument("--component")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = select(
            args.repo,
            base=args.base,
            head=args.head,
            event=args.event,
            proposed_head=args.proposed_head,
            model=args.model,
            component=args.component,
            default_ref=args.default_ref,
        )
    except (SelectionError, UnicodeError) as exc:
        parser.exit(1, f"Selection failed: {exc}\n")
    output = json.dumps(result.as_dict(), indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(output, end="")
    else:
        args.output.write_text(output, encoding="utf-8")


if __name__ == "__main__":
    main()
