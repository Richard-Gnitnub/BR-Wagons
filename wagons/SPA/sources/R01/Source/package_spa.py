"""Verify SPA release records and write the checksummed delivery ZIP."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def build(root, output):
    records = root/"records"
    native = root/"BR_SPA_R01.FCStd"
    master_hash = digest(native)
    passes = {}
    for name in ("native_presentation", "static_interfaces", "export_manifest", "step_stl_readback",
                 "3mf_readback", "slicer_readback", "running_native_datums", "native_verification"):
        report = json.loads((records/f"{name}.json").read_text())
        raw = report.get("status")
        checks = report.get("checks", [])
        if raw is not None:
            assert raw == "PASS", (name,raw)
        if isinstance(checks,list):
            assert not any(isinstance(x,dict) and x.get("status")=="FAIL" for x in checks),name
        if name not in ("native_presentation","native_verification"):
            assert (report.get("native_sha256") or report.get("master_sha256")) == master_hash,name
        passes[name]="PASS"

    expected = {"step":2, "stl":76, "3mf":6}
    counts = {ext:len(list((root/"exports").rglob(f"*.{ext}"))) for ext in expected}
    assert counts==expected,counts
    views = sorted((root/"views").glob("BR_SPA_R01_*.png"))
    assert len(views)==5,len(views)
    for view in views:
        assert view.read_bytes()[:8]==b"\x89PNG\r\n\x1a\n",view
    guide=root/"BR_SPA_R01_Assembly_Guide.pdf"
    assert guide.read_bytes().startswith(b"%PDF")
    assert (root/"references"/"SPA_SDA_Dimension_Drawing.pdf").is_file()
    render = json.loads((root/"views"/"render_manifest.json").read_text())
    assert master_hash in json.dumps(render), "render source audit lacks the delivered master hash"

    summary = dict(status="PASS", master_sha256=master_hash, export_counts=counts,
                   checks=passes, render_count=len(views), physical_trials="NOT RUN",
                   package_scope="Native content and reproducible digital checks")
    (records/"Release_Verification.json").write_text(json.dumps(summary,indent=2)+"\n")
    files=[p for p in root.rglob("*") if p.is_file() and p.name!="SHA256SUMS.txt" and
           p.suffix.casefold() not in (".pyc",".fcbak") and "__pycache__" not in p.parts]
    files.sort()
    hashes={p.relative_to(root).as_posix():digest(p) for p in files}
    inside=root/"SHA256SUMS.txt"
    inside.write_text("".join(f"{h}  {name}\n" for name,h in hashes.items()))
    output.parent.mkdir(exist_ok=True,parents=True)
    with ZipFile(output,"w",compression=ZIP_DEFLATED,compresslevel=7) as bundle:
        for p in files + [inside]:
            bundle.write(p,(Path(root.name)/p.relative_to(root)).as_posix())
    with ZipFile(output) as bundle:
        assert bundle.testzip() is None
        manifest_inside=bundle.read(f"{root.name}/SHA256SUMS.txt")
        assert manifest_inside==inside.read_bytes()
        for name,h in hashes.items():
            assert sha256(bundle.read(f"{root.name}/{name}")).hexdigest()==h,name
    out_hash=digest(output)
    sha_file=output.with_name(output.name+".sha256")
    sha_file.write_text(f"{out_hash}  {output.name}\n")
    print(json.dumps(dict(**summary,zip_members=len(files)+1,zip_sha256=out_hash,zip_bytes=output.stat().st_size),indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    build(args.root.resolve(),args.output.resolve())
