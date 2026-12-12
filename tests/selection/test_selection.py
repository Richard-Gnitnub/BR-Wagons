"""Regression fixtures use independent repositories with real commits and merge candidates."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

from engineering.regression.selection import Selection, SelectionError, select


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@dataclass
class Fleet:
    repo: Path
    models: dict[str, dict[str, str]]
    components: dict[str, dict[str, str]]
    requires: dict[str, list[str]]
    base: str = ""

    def put(self, relative: str, content: str = "content\n") -> None:
        file = self.repo / relative
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")

    def add_model(self, model: str) -> None:
        self.models[model] = {"path": f"wagons/{model}"}
        self.requires[model] = []
        self.put(f"wagons/{model}/sources/R01/Native/{model}.FCStd", model)

    def add_component(
        self, component: str, *, category: str = "underframes", status: str = "candidate"
    ) -> str:
        path = f"shared/{category}/{component}"
        self.components[component] = {"path": path, "status": status}
        self.requires[component] = []
        self.put(f"{path}/model.FCStd", component)
        return path

    def write_registry(self) -> None:
        self.put("registry/models.json", json.dumps({"models": self.models}))
        self.put(
            "registry/dependencies.json",
            json.dumps({"components": self.components, "requires": self.requires}),
        )

    def commit(self, message: str = "change", *, registry: bool = False) -> str:
        if registry:
            self.write_registry()
        git(self.repo, "add", "--all")
        git(self.repo, "commit", "-m", message)
        return git(self.repo, "rev-parse", "HEAD")

    def selection(self, *, event: str = "range") -> Selection:
        return select(self.repo, base=self.base, event=event)


@pytest.fixture
def fleet(tmp_path: Path) -> Fleet:
    git(tmp_path, "init", "-b", "main")
    git(tmp_path, "config", "user.name", "Fixture")
    git(tmp_path, "config", "user.email", "fixture@example.invalid")
    project = Fleet(tmp_path, {}, {}, {})
    for model in ("SPA", "VDA", "SKA"):
        project.add_model(model)
    project.add_component("SPA_Shildon/R01")
    project.add_component("Wheel_25/R01", category="wheelsets")
    project.requires["SPA"] = ["SPA_Shildon/R01"]
    project.requires["SKA"] = ["SPA_Shildon/R01"]
    project.requires["SPA_Shildon/R01"] = ["Wheel_25/R01"]
    project.put("wagons/SPA/requirements/requirements.json", "{}")
    project.put("wagons/SPA/docs/fit notes.md", "archived notes")
    project.put("wagons/SPA/README.md", "SPA")
    project.put("docs/setup.md", "Setup")
    project.put("README.md", "Fleet")
    project.base = project.commit("initial", registry=True)
    return project


def test_edit_one_wagon_excludes_every_other_model(fleet: Fleet) -> None:
    fleet.put("wagons/SPA/sources/R01/Native/SPA.FCStd", "revised")
    head = fleet.commit()
    plan = fleet.selection().as_dict()
    assert plan["models"] == {"SPA": ["commit range: M wagons/SPA/sources/R01/Native/SPA.FCStd"]}
    assert plan["components"] == {}
    assert plan["head"] == head
    assert plan["tree"] == git(fleet.repo, "rev-parse", "HEAD^{tree}")


def test_multiple_models_and_manufacturing_are_selected(fleet: Fleet) -> None:
    fleet.put("wagons/SKA/tests/test_geometry.py")
    fleet.put("wagons/VDA/sources/R01/Manufacture/Resin/a.stl")
    fleet.commit()
    plan = fleet.selection()
    assert list(plan.models) == ["SKA", "VDA"]
    assert plan.components == {}
    assert plan.protected_paths == ["wagons/SKA/tests/test_geometry.py"]


def test_new_wagon_is_selected(fleet: Fleet) -> None:
    fleet.add_model("BR_NEW")
    fleet.commit(registry=True)
    plan = fleet.selection()
    assert list(plan.models) == ["BR_NEW"]
    assert "commit range: ownership or dependency declaration changed" in plan.models["BR_NEW"]
    assert plan.infrastructure


def test_removed_model_forces_infrastructure_without_native_job(fleet: Fleet) -> None:
    shutil.rmtree(fleet.repo / "wagons/VDA")
    del fleet.models["VDA"], fleet.requires["VDA"]
    fleet.commit(registry=True)
    plan = fleet.selection()
    assert plan.models == {}
    assert plan.removed_models == ["VDA"]
    assert plan.infrastructure


def test_renamed_directory_validates_old_and_new_ownership(fleet: Fleet) -> None:
    (fleet.repo / "wagons/VDA").rename(fleet.repo / "wagons/VBA")
    fleet.models["VBA"] = {"path": "wagons/VBA"}
    fleet.requires["VBA"] = fleet.requires.pop("VDA")
    del fleet.models["VDA"]
    fleet.commit(registry=True)
    plan = fleet.selection()
    assert list(plan.models) == ["VBA"]
    assert plan.removed_models == ["VDA"]
    assert any(item.status == "R100" and len(item.paths) == 2 for item in plan.changes)


def test_deleted_requirements_cannot_disappear_as_documentation(fleet: Fleet) -> None:
    (fleet.repo / "wagons/SPA/requirements/requirements.json").unlink()
    fleet.commit()
    plan = fleet.selection()
    assert list(plan.models) == ["SPA"]
    assert plan.protected_paths == ["wagons/SPA/requirements/requirements.json"]


@pytest.mark.parametrize(
    ("part", "components", "models"),
    [
        ("shared/underframes/SPA_Shildon/R01/model.FCStd", ["SPA_Shildon/R01"], ["SKA", "SPA"]),
        ("shared/wheelsets/Wheel_25/R01/model.FCStd", ["SPA_Shildon/R01", "Wheel_25/R01"], ["SKA", "SPA"]),
    ],
)
def test_live_direct_and_transitive_dependencies(
    fleet: Fleet, part: str, components: list[str], models: list[str]
) -> None:
    fleet.put(part, "interface changed")
    fleet.commit()
    plan = fleet.selection()
    assert list(plan.components) == components
    assert list(plan.models) == models
    assert all(any("depends on " in reason for reason in plan.models[model]) for model in models)


def test_new_unused_component_does_not_migrate_models(fleet: Fleet) -> None:
    fleet.add_component("SPA_Shildon/R02")
    fleet.commit(registry=True)
    plan = fleet.selection()
    assert list(plan.components) == ["SPA_Shildon/R02"]
    assert plan.models == {}


def test_new_component_adoption_only_selects_adopter(fleet: Fleet) -> None:
    fleet.add_component("SPA_Shildon/R02")
    fleet.requires["SPA"] = ["SPA_Shildon/R02"]
    fleet.commit(registry=True)
    plan = fleet.selection()
    assert list(plan.components) == ["SPA_Shildon/R02"]
    assert list(plan.models) == ["SPA"]


def test_removing_current_dependencies_cannot_hide_a_shared_change(fleet: Fleet) -> None:
    fleet.put("shared/wheelsets/Wheel_25/R01/model.FCStd", "mutated shared part")
    fleet.requires["SPA_Shildon/R01"] = []
    fleet.commit(registry=True)
    plan = fleet.selection()
    assert list(plan.models) == ["SKA", "SPA"]
    assert "commit range: depends on Wheel_25/R01" in plan.models["SPA"]


def test_approved_component_cannot_be_mutated_or_reclassified(fleet: Fleet) -> None:
    fleet.components["Wheel_25/R01"]["status"] = "approved"
    fleet.base = fleet.commit(registry=True)
    fleet.put("shared/wheelsets/Wheel_25/R01/model.FCStd", "mutated approved source")
    fleet.components["Wheel_25/R01"]["status"] = "candidate"
    fleet.commit(registry=True)
    with pytest.raises(SelectionError, match="Approved component revision is immutable"):
        fleet.selection()


def test_documentation_needs_lightweight_checks_only(fleet: Fleet) -> None:
    fleet.put("docs/setup.md", "new instructions")
    fleet.put("wagons/SPA/docs/fit notes.md", "new notes")
    fleet.put("wagons/SPA/README.md", "new text")
    fleet.commit()
    plan = fleet.selection()
    assert plan.documentation
    assert not plan.infrastructure
    assert not plan.models
    assert not plan.components


def test_local_skill_markdown_uses_the_lightweight_gate(fleet: Fleet) -> None:
    fleet.put(".agents/skills/PROJECT_PROFILE.md", "Model entry points")
    fleet.put(".agents/skills/br-model-workflow/SKILL.md", "Model workflow")
    fleet.commit()
    plan = fleet.selection()
    assert plan.documentation
    assert not plan.infrastructure
    assert not plan.models
    assert not plan.components

    fleet.put(".agents/skills/br-model-workflow/build.py", "")
    fleet.commit()
    with pytest.raises(SelectionError, match="No engineering ownership rule"):
        fleet.selection()


def test_renaming_geometry_into_docs_still_tests_owner(fleet: Fleet) -> None:
    (fleet.repo / "wagons/SPA/sources/R01/Native/SPA.FCStd").rename(
        fleet.repo / "wagons/SPA/docs/geometry.md"
    )
    fleet.commit()
    plan = fleet.selection()
    assert list(plan.models) == ["SPA"]
    assert plan.documentation


@pytest.mark.parametrize(
    ("path", "full_fleet"),
    [
        (".github/workflows/wagon.yml", False),
        ("engineering/regression/selection.py", False),
        ("engineering/regression/gate.py", False),
        ("engineering/schemas/requirements.json", True),
        ("engineering/regression/runner.py", True),
        ("engineering/runtime/toolchains.json", True),
    ],
)
def test_infrastructure_scope_is_explicit(fleet: Fleet, path: str, full_fleet: bool) -> None:
    fleet.put(path)
    fleet.commit()
    plan = fleet.selection()
    assert plan.infrastructure
    assert list(plan.models) == (["SKA", "SPA", "VDA"] if full_fleet else [])
    assert plan.protected_paths == [path]


@pytest.mark.parametrize("invalid_dependency", ["SPA_Shildon", "SPA_Shildon/R99", "SKA"])
def test_unpinned_or_invalid_dependency_fails_closed(fleet: Fleet, invalid_dependency: str) -> None:
    fleet.requires["SPA"] = [invalid_dependency]
    fleet.commit(registry=True)
    with pytest.raises(SelectionError, match="Invalid or unpinned dependency"):
        fleet.selection()


def test_circular_dependencies_fail_closed(fleet: Fleet) -> None:
    fleet.requires["Wheel_25/R01"] = ["SPA_Shildon/R01"]
    fleet.commit(registry=True)
    with pytest.raises(SelectionError, match="Circular dependencies"):
        fleet.selection()


def test_duplicate_registry_key_fails_closed(fleet: Fleet) -> None:
    fleet.put("registry/models.json", '{"models": {}, "models": {}}')
    fleet.commit()
    with pytest.raises(SelectionError, match="Duplicate registry key"):
        fleet.selection()


def test_candidate_cannot_reassign_the_model_owner(fleet: Fleet) -> None:
    fleet.models["SPA"] = {"path": "docs"}
    fleet.put("wagons/SPA/sources/R01/Native/SPA.FCStd", "would be hidden")
    fleet.commit(registry=True)
    with pytest.raises(SelectionError, match="Invalid model owner or path"):
        fleet.selection()


def test_unknown_path_or_unregistered_model_fails_closed(fleet: Fleet) -> None:
    fleet.put("wagons/UNKNOWN/native.FCStd")
    fleet.commit()
    with pytest.raises(SelectionError, match="Unknown or unsupported engineering path"):
        fleet.selection()
    git(fleet.repo, "reset", "--hard", fleet.base)
    fleet.put("unclassified/new_file.py")
    fleet.commit()
    with pytest.raises(SelectionError, match="No engineering ownership rule"):
        fleet.selection()


def test_registries_are_read_from_commit_not_worktree(fleet: Fleet) -> None:
    fleet.put("wagons/SPA/sources/R01/Native/SPA.FCStd", "modified")
    fleet.commit()
    fleet.put("registry/models.json", "{}")
    fleet.put("registry/dependencies.json", "{}")
    assert list(fleet.selection().models) == ["SPA"]


def test_push_consumes_every_commit_since_event_before(fleet: Fleet) -> None:
    fleet.put("wagons/SPA/sources/R01/Native/SPA.FCStd", "first")
    fleet.commit()
    fleet.put("wagons/VDA/sources/R01/Native/VDA.FCStd", "second")
    head = fleet.commit()
    plan = fleet.selection(event="push")
    assert list(plan.models) == ["SPA", "VDA"]
    assert (plan.base, plan.head) == (fleet.base, head)


def test_missing_and_shallow_history_fail_closed(fleet: Fleet, tmp_path: Path) -> None:
    with pytest.raises(SelectionError, match="Git rev-parse failed"):
        select(fleet.repo, base="f" * 40, event="push")
    fleet.put("wagons/SPA/sources/R01/Native/SPA.FCStd", "following")
    fleet.commit()
    clone = tmp_path.parent / f"{tmp_path.name}-shallow"
    git(tmp_path, "clone", "--depth=1", fleet.repo.as_uri(), str(clone))
    with pytest.raises(SelectionError, match="Complete Git history"):
        select(clone, base=fleet.base, event="push")


def test_non_fast_forward_push_fails_closed(fleet: Fleet) -> None:
    git(fleet.repo, "switch", "-c", "topic")
    fleet.put("wagons/SPA/sources/R01/Native/SPA.FCStd", "topic")
    old = fleet.commit()
    git(fleet.repo, "switch", "main")
    fleet.put("wagons/VDA/sources/R01/Native/VDA.FCStd", "main")
    fleet.commit()
    with pytest.raises(SelectionError, match="not an ancestor"):
        select(fleet.repo, base=old, event="push")


def test_new_push_uses_default_ref_or_initial_tree(fleet: Fleet) -> None:
    git(fleet.repo, "switch", "-c", "topic")
    fleet.put("wagons/VDA/sources/R01/Native/VDA.FCStd", "topic")
    fleet.commit()
    plan = select(fleet.repo, base="0" * 40, default_ref="main", event="push")
    assert list(plan.models) == ["VDA"]
    assert plan.base == fleet.base
    initial = select(fleet.repo, base="0" * 40, event="push")
    assert list(initial.models) == ["SKA", "SPA", "VDA"]
    assert initial.base is None


def test_pr_binds_exact_merge_and_preserves_proposed_changes(fleet: Fleet) -> None:
    git(fleet.repo, "switch", "-c", "topic")
    fleet.put("wagons/SPA/sources/R01/Native/SPA.FCStd", "same eventual content")
    proposed = fleet.commit()
    git(fleet.repo, "switch", "main")
    fleet.put("wagons/SPA/sources/R01/Native/SPA.FCStd", "same eventual content")
    fleet.put("wagons/VDA/sources/R01/Native/VDA.FCStd", "base-only change")
    trusted = fleet.commit()
    git(fleet.repo, "merge", "--no-ff", "--no-edit", "topic")
    merge = git(fleet.repo, "rev-parse", "HEAD")

    plan = select(fleet.repo, event="pr", base=trusted, head=merge, proposed_head=proposed)
    assert (plan.proposed_base, plan.base, plan.proposed_head, plan.head) == (
        fleet.base,
        trusted,
        proposed,
        merge,
    )
    assert list(plan.models) == ["SPA"]
    assert plan.models["SPA"] == ["proposed branch: M wagons/SPA/sources/R01/Native/SPA.FCStd"]

    with pytest.raises(SelectionError, match="does not match"):
        select(fleet.repo, event="pr", base=fleet.base, head=merge, proposed_head=proposed)
    with pytest.raises(SelectionError, match="does not match"):
        select(fleet.repo, event="pr", base=trusted, head=proposed, proposed_head=proposed)


def test_manual_wagon_component_and_fleet(fleet: Fleet) -> None:
    assert list(select(fleet.repo, event="model", model="VDA").models) == ["VDA"]
    component_plan = select(fleet.repo, event="component", component="Wheel_25/R01")
    assert list(component_plan.models) == ["SKA", "SPA"]
    assert list(component_plan.components) == ["SPA_Shildon/R01", "Wheel_25/R01"]
    assert list(select(fleet.repo, event="all").models) == ["SKA", "SPA", "VDA"]
    with pytest.raises(SelectionError, match="Unknown selected wagon"):
        select(fleet.repo, event="model", model="DOES_NOT_EXIST")


def test_registry_symlink_cannot_supply_an_alternative_worktree_policy(fleet: Fleet) -> None:
    registry = fleet.repo / "registry/models.json"
    registry.unlink()
    registry.symlink_to('{"models": {}}')
    fleet.commit()
    with pytest.raises(SelectionError, match="Registries must be regular JSON files"):
        fleet.selection()
