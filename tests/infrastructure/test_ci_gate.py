from pathlib import Path
from subprocess import run

import pytest

from engineering.regression import gate

COMMIT = "a" * 40
TREE = "b" * 40
POLICY = "c" * 40


@pytest.fixture
def plan():
    return {
        "schema": 1,
        "event": "pr",
        "head": COMMIT,
        "tree": TREE,
        "infrastructure": False,
        "documentation": False,
        "models": {"SPA": ["changed native model"]},
        "components": {},
    }


@pytest.fixture
def completed(plan, tmp_path):
    for entry in gate.matrix(plan)["include"]:
        report = gate.lightweight_report(plan)
        if entry["kind"] == "model":
            report["model"] = entry["id"]
        receipt = gate.record(plan, entry["key"], report, "123", "2", POLICY)
        gate.write_json(tmp_path / f"wagon-2-{entry['key']}" / "gate-record.json", receipt)
    return tmp_path


def aggregate(plan, reports, *, selection_result="success", matrix_result="success"):
    return gate.aggregate(
        plan,
        reports,
        selection_result=selection_result,
        matrix_result=matrix_result,
        run_id="123",
        run_attempt="2",
        policy=POLICY,
    )


def report_path(plan, reports):
    entry = gate.matrix(plan)["include"][1]
    return reports / f"wagon-2-{entry['key']}" / "gate-record.json"


def test_matrix_only_selects_affected_model(plan):
    jobs = gate.matrix(plan)["include"]
    assert [(job["kind"], job["id"]) for job in jobs] == [
        ("lightweight", "selection"),
        ("model", "SPA"),
    ]


def test_matrix_includes_changed_component_and_selected_dependants(plan):
    plan["components"] = {"SPA_Shildon/R01": ["changed extant component revision"]}
    plan["models"]["SDA"] = ["uses SPA_Shildon/R01"]
    jobs = gate.matrix(plan)["include"]
    assert [(job["kind"], job["id"]) for job in jobs] == [
        ("lightweight", "selection"),
        ("component", "SPA_Shildon/R01"),
        ("model", "SDA"),
        ("model", "SPA"),
    ]


def test_documentation_only_never_produces_an_empty_matrix(plan):
    plan["models"] = {}
    plan["documentation"] = True
    assert gate.matrix(plan)["include"] == [
        {"kind": "lightweight", "id": "selection", "key": "lightweight", "runtime": "primary"}
    ]


def test_native_infrastructure_installs_runtime_for_control_fixtures(plan):
    plan["infrastructure"] = True
    plan["changes"] = [{"status": "M", "paths": ["engineering/adapters/verification.py"]}]
    assert gate.matrix(plan)["include"][0]["runtime"] == "native"


@pytest.mark.parametrize("matrix_result", ["failure", "cancelled", "skipped", ""])
def test_failed_cancelled_or_skipped_matrix_blocks_even_with_reports(plan, completed, matrix_result):
    outcome = aggregate(plan, completed, matrix_result=matrix_result)
    assert outcome["status"] == "FAIL"


def test_missing_selection_success_blocks_even_with_reports(plan, completed):
    assert aggregate(plan, completed, selection_result="failure")["status"] == "FAIL"


def test_missing_report_blocks_even_with_successful_jobs(plan, completed):
    report_path(plan, completed).unlink()
    assert aggregate(plan, completed)["status"] == "FAIL"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("commit", "d" * 40),
        ("tree", "d" * 40),
        ("model", "VDA"),
        ("status", "BLOCKED"),
        ("status", "NOT RUN"),
        ("status", "NOT APPLICABLE"),
        ("status", "FAIL"),
    ],
)
def test_invalid_model_evidence_blocks(plan, completed, field, value):
    path = report_path(plan, completed)
    receipt = gate.read_json(path)
    receipt["report"][field] = value
    gate.write_json(path, receipt)
    assert aggregate(plan, completed)["status"] == "FAIL"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("run_id", "124"),
        ("run_attempt", "1"),
        ("plan_sha256", "0" * 64),
        ("policy_commit", "0" * 40),
        ("reasons", ["changed reasons"]),
    ],
)
def test_stale_or_altered_receipt_blocks(plan, completed, field, value):
    path = report_path(plan, completed)
    receipt = gate.read_json(path)
    receipt[field] = value
    gate.write_json(path, receipt)
    assert aggregate(plan, completed)["status"] == "FAIL"


def test_requires_correct_reports_and_tracks_selection_reason(plan, completed):
    result = aggregate(plan, completed)
    assert result["status"] == "PASS"
    assert result["policy_commit"] == POLICY
    assert result["reports"][1]["reasons"] == ["changed native model"]


def test_unexpected_artifact_blocks(plan, completed):
    (completed / "wagon-2-old-model").mkdir()
    assert aggregate(plan, completed)["status"] == "FAIL"


@pytest.mark.parametrize("value", ["", "../SPA", "SPA\ninvalid"])
def test_invalid_model_identifier_is_rejected(plan, value):
    plan["models"] = {value: ["changed native model"]}
    with pytest.raises(gate.GateError, match="Invalid model ID"):
        gate.matrix(plan)


def git(repo: Path, *args: str) -> str:
    return run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repository(tmp_path):
    repo = tmp_path / "git"
    repo.mkdir()
    git(repo, "init")
    git(repo, "config", "user.name", "CI fixture")
    git(repo, "config", "user.email", "ci-fixture@example.invalid")
    return repo


def commit(repo):
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "Fixture")
    return git(repo, "rev-parse", "HEAD"), git(repo, "rev-parse", "HEAD^{tree}")


def test_snapshot_exports_exact_raw_blobs_as_data(repository, tmp_path):
    source = repository / "controlling-data.bin"
    source.write_bytes(b"\x00\x81test\r\n")
    source.chmod(0o755)
    (repository / ".gitattributes").write_text("*.bin export-ignore\n", encoding="utf-8")
    candidate, tree = commit(repository)
    source.write_bytes(b"uncommitted")
    exported = tmp_path / "snapshot"
    gate.snapshot(repository, candidate, exported, tree=tree)
    assert (exported / source.name).read_bytes() == b"\x00\x81test\r\n"
    assert not (exported / source.name).stat().st_mode & 0o111
    assert not (exported / ".git").exists()


def test_invalid_tree_stops_before_export(repository, tmp_path):
    (repository / "document.txt").write_text("text", encoding="utf-8")
    candidate, _ = commit(repository)
    with pytest.raises(gate.GateError, match="tree changed"):
        gate.snapshot(repository, candidate, tmp_path / "snapshot", tree=TREE)


def test_snapshot_rejects_nonregular_files(repository, tmp_path):
    (repository / "link").symlink_to("/tmp/elsewhere")
    candidate, tree = commit(repository)
    destination = tmp_path / "snapshot"
    with pytest.raises(gate.GateError, match="requires regular files"):
        gate.snapshot(repository, candidate, destination, tree=tree)
    assert not destination.exists()


def test_changed_documentation_requires_utf8(plan, tmp_path):
    plan["changes"] = [{"status": "M", "paths": ["docs/requirements.md"]}]
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "requirements.md").write_bytes(b"binary\x00data")
    with pytest.raises(gate.GateError, match="Unexpected binary data"):
        gate.check_documentation(tmp_path, plan)


@pytest.fixture
def fleet(repository, plan):
    files = [
        "registry/models.json",
        "registry/dependencies.json",
        "wagons/SPA/model.json",
        "wagons/SPA/sources/R01/Native/Model.FCStd",
        "wagons/SPA/sources/R02/Native/Model.FCStd",
        "wagons/SPA/docs/unchanged.md",
        "wagons/VDA/sources/R01/Native/Model.FCStd",
        "shared/underframes/SPA_Shildon/R01/component.json",
        "shared/underframes/SPA_Shildon/R02/component.json",
        "docs/change.md",
        "docs/photo.png",
        "engineering/adapters/verification.py",
    ]
    for relative in files:
        path = repository / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(relative, encoding="utf-8")
    plan["head"], plan["tree"] = commit(repository)
    return files


def scoped_snapshot(repository, plan, destination, kind):
    key = next(job["key"] for job in gate.matrix(plan)["include"] if job["kind"] == kind)
    files = gate.snapshot(repository, plan["head"], destination, tree=plan["tree"], plan=plan, key=key)
    assert {path.relative_to(destination).as_posix() for path in destination.rglob("*") if path.is_file()} == files.keys()
    assert gate.selected_objects(repository, plan, key) == sorted(set(files.values()))
    return set(files)


def test_model_snapshot_contains_only_owner_and_registry(repository, plan, tmp_path, fleet):
    files = scoped_snapshot(repository, plan, tmp_path / "snapshot", "model")
    assert files == {path for path in fleet if path.startswith(("registry/", "wagons/SPA/"))}


def test_component_snapshot_contains_only_exact_revision_and_registry(repository, plan, tmp_path, fleet):
    plan["components"] = {"SPA_Shildon/R01": ["manual component request"]}
    files = scoped_snapshot(repository, plan, tmp_path / "snapshot", "component")
    assert files == {
        path for path in fleet if path.startswith(("registry/", "shared/underframes/SPA_Shildon/R01/"))
    }


def test_lightweight_snapshot_only_includes_changed_text_documents(repository, plan, tmp_path, fleet):
    plan["documentation"] = True
    plan["changes"] = [
        {"status": "R", "paths": ["docs/old.md", "docs/change.md"]},
        {"status": "M", "paths": ["docs/photo.png"]},
    ]
    assert scoped_snapshot(repository, plan, tmp_path / "snapshot", "lightweight") == {"docs/change.md"}


def test_lightweight_native_fixture_uses_only_spa_reference_source(repository, plan, tmp_path, fleet):
    plan["changes"] = [{"status": "M", "paths": ["engineering/adapters/verification.py"]}]
    files = scoped_snapshot(repository, plan, tmp_path / "snapshot", "lightweight")
    assert files == {"wagons/SPA/sources/R01/Native/Model.FCStd"}


def test_lightweight_without_data_still_materialises_snapshot(repository, plan, tmp_path, fleet):
    assert not scoped_snapshot(repository, plan, tmp_path / "snapshot", "lightweight")


def test_scoped_inventory_rejects_nonregular_files_even_outside_worker_scope(repository, plan, fleet):
    (repository / "unrelated").symlink_to("/tmp/elsewhere")
    plan["head"], plan["tree"] = commit(repository)
    key = next(job["key"] for job in gate.matrix(plan)["include"] if job["kind"] == "model")
    with pytest.raises(gate.GateError, match="requires regular files"):
        gate.selected_objects(repository, plan, key)
