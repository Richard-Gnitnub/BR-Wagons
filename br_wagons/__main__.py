"""Command-line entry points used by PyCharm, CI and the terminal."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

from engineering.adapters.verification import runtime_status
from engineering.regression.selection import select

from .checks import check_component, check_model
from .integrity import checkout_identity, git, read_json, write_report
from .storage import restore_wagon


def _selection_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--base")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--event", choices=("range", "push", "pr"), default="range")
    parser.add_argument("--pr-head")
    parser.add_argument("--default-ref")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--commit")
    parser.add_argument("--tree")
    modes = parser.add_subparsers(dest="mode", required=True)
    for name in ("doctor", "list", "infrastructure", "selector-tests", "mutations", "quality"):
        modes.add_parser(name)
    affected = modes.add_parser("affected")
    _selection_options(affected)
    affected.add_argument("--report", type=Path)
    restore = modes.add_parser("restore-original")
    restore.add_argument("--model", required=True)
    restore.add_argument("--path", required=True)
    restore.add_argument("--output", type=Path, required=True)
    regression = modes.add_parser("regression")
    targets = regression.add_mutually_exclusive_group(required=True)
    targets.add_argument("--model")
    targets.add_argument("--affected", action="store_true")
    targets.add_argument("--all", action="store_true")
    _selection_options(regression)
    regression.add_argument("--report", type=Path)
    for name in ("native", "manufacture", "traceability", "baseline", "release", "component"):
        mode = modes.add_parser(name)
        mode.add_argument("--component" if name == "component" else "--model", required=True)
        mode.add_argument("--report", type=Path)
    return parser


def _affected(args: argparse.Namespace) -> dict[str, Any]:
    default_ref = args.default_ref
    if default_ref is None and args.base is None and args.event == "range":
        default_ref = "origin/main"
    return cast("dict[str, Any]", select(
        args.repo, base=args.base, head=args.head, event=args.event, proposed_head=args.pr_head,
        default_ref=default_ref,
    ).as_dict())


def _validation(command: str, repo: Path) -> int:
    commands: dict[str, list[tuple[str, ...]]] = {
        "infrastructure": [("pytest", "tests/infrastructure")],
        "selector-tests": [("pytest", "tests/selection")],
        "mutations": [("pytest", "tests/integration")],
        "quality": [
            ("ruff", "check", "."),
            ("mypy",),
            ("coverage", "run", "-m", "pytest"),
            ("coverage", "xml"),
            ("coverage", "report"),
        ],
    }
    for arguments in commands[command]:
        result = subprocess.run([sys.executable, "-m", *arguments], cwd=repo)
        if result.returncode:
            return result.returncode
    return 0


def _output(data: dict[str, Any], report: Path | None) -> int:
    if report is not None:
        write_report(report, data)
    print(json.dumps(data, indent=2, sort_keys=True, allow_nan=False))
    return 0 if data.get("status", "PASS") == "PASS" else 1


def _doctor() -> dict[str, Any]:
    environment_ok = sys.version_info[:3] == (3, 12, 3) and sys.base_prefix != sys.prefix
    runtime = cast("dict[str, Any]", runtime_status())
    return {
        "status": "PASS" if environment_ok and runtime["status"] == "PASS" else "BLOCKED",
        "primary_python": {"version": sys.version, "executable": sys.executable, "virtualenv": environment_ok},
        "freecad": runtime,
    }


def _run(args: argparse.Namespace) -> int:
    if args.mode == "doctor":
        return _output(_doctor(), None)
    if args.mode in {"infrastructure", "selector-tests", "mutations", "quality"}:
        return _validation(args.mode, args.repo)
    if args.mode == "list":
        return _output({**read_json(args.repo / "registry/models.json"),
                        **read_json(args.repo / "registry/dependencies.json")}, None)
    if args.mode == "affected":
        return _output(_affected(args), args.report)
    if args.mode == "restore-original":
        return _output(restore_wagon(args.repo, args.model, args.path, args.output), None)

    if args.report is not None and args.report.exists():
        raise ValueError("Choose a fresh report path")
    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
    identity = checkout_identity(args.repo, args.commit, args.tree)
    policy = (args.policy or args.repo).resolve()
    if args.mode == "release":
        policy_identity = checkout_identity(policy) if (policy / ".git").exists() else {}
        if not policy_identity.get("clean") or policy_identity["commit"] != git(policy, "rev-parse", "origin/main"):
            return _output(
                {"schema": 1, **identity, "status": "BLOCKED", "model": args.model,
                 "reason": "Release verification needs a clean origin/main policy checkout"},
                args.report,
            )
    if args.mode == "component":
        return _output(check_component(args.repo, args.component, identity), args.report)
    if args.mode != "regression" or args.model:
        return _output(check_model(args.repo, policy, args.model, args.mode, identity, args.report), args.report)
    plan = _affected(args) if args.affected else None
    if plan is not None and (plan["head"] != identity["commit"] or plan["tree"] != identity["tree"]):
        raise ValueError("Selection does not describe the checkout being verified")
    registry = read_json(args.repo / "registry/dependencies.json")
    components = plan["components"] if plan else registry["components"]
    component_reports = {item: check_component(args.repo, item, identity) for item in sorted(components)}
    selected = plan["models"] if plan else read_json(args.repo / "registry/models.json")["models"]
    reports = {model: check_model(args.repo, policy, model, "regression", identity, None)
               for model in sorted(selected)}
    infrastructure = plan is not None and plan["infrastructure"]
    infrastructure_passed = not infrastructure or (
        _validation("infrastructure", args.repo) == 0 and _validation("selector-tests", args.repo) == 0
    )
    checks = [*reports.values(), *component_reports.values()]
    passed = identity["clean"] and bool(checks or plan is not None) and infrastructure_passed
    passed = passed and all(row["status"] == "PASS" for row in checks)
    return _output(
        {"status": "PASS" if passed else "FAIL", **identity, "selection": plan, "models": reports,
         "components": component_reports, "infrastructure": "PASS" if infrastructure_passed and infrastructure
         else "FAIL" if infrastructure else "NOT APPLICABLE"},
        args.report,
    )


def main() -> int:
    args = _parser().parse_args()
    args.repo = args.repo.resolve()
    os.environ.setdefault("GIT_NO_REPLACE_OBJECTS", "1")
    try:
        return _run(args)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        print(f"Verification failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
