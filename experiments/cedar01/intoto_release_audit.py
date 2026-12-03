"""Audit an original supply-chain step using the upstream in-toto verifier."""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import shutil
import tarfile
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from in_toto.exceptions import LinkNotFoundError
from in_toto.models.layout import Inspection, Layout, Step
from in_toto.models.metadata import Metablock
from in_toto.runlib import in_toto_run
from in_toto.verifylib import in_toto_verify
from securesystemslib.signer import CryptoSigner

from .checkpoint_contracts_checker import RESULTS, canonical
from .checkpoint_retention_audit import coverage_frontier
from .git_release_audit import Repository, SOURCE, git


PROJECT_FILE = "demo-project/foo.py"
PACKAGE = "demo-project.tar.gz"
DEFAULT_OUTPUT = RESULTS / "cedar01_intoto_release_audit.json"
UPDATE = [
    "python3", "-c",
    "from pathlib import Path; p = Path('demo-project/foo.py'); "
    "p.write_bytes(p.read_bytes().replace(b'VERSION = 0', b'VERSION = 1'))",
]
PACK = ["python3", "-c", """import gzip
import io
import tarfile
from pathlib import Path

source = Path("demo-project/foo.py")
content = source.read_bytes()
entry = tarfile.TarInfo(source.as_posix())
entry.size = len(content)
with open("demo-project.tar.gz", "wb") as raw:
    with gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as archive:
            archive.addfile(entry, io.BytesIO(content))
"""]
CLONE = ["git", "clone", "--quiet", "--template=", "../input.git", "demo-project"]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def public_key(signer: CryptoSigner) -> dict:
    return {**signer.public_key.to_dict(), "keyid": signer.public_key.keyid}


def layout_for(owner: CryptoSigner, signers: dict[str, CryptoSigner], scoped_step: str, allowed: str) -> Metablock:
    """Adapt the documented clone, update-version, package, and untar workflow."""
    layout = Layout(expires="2099-01-01T00:00:00Z")
    for signer in signers.values():
        layout.add_functionary_key(public_key(signer))
    steps = []
    for name, command, material, product, product_rule in (
        ("clone", CLONE, None, PROJECT_FILE, "CREATE"),
        ("update-version", UPDATE, "clone", PROJECT_FILE, "ALLOW"),
        ("package", PACK, "update-version", PACKAGE, "CREATE"),
    ):
        roles = list(allowed) if name == scoped_step else [name]
        step = Step(name=name, pubkeys=[signers[role].public_key.keyid for role in roles], expected_command=command)
        if material:
            step.add_material_rule_from_string(f"REQUIRE {PROJECT_FILE}")
            step.add_material_rule_from_string(f"MATCH {PROJECT_FILE} WITH PRODUCTS FROM {material}")
        step.add_material_rule_from_string("DISALLOW *")
        step.add_product_rule_from_string(f"REQUIRE {product}")
        step.add_product_rule_from_string(f"{product_rule} {product}")
        step.add_product_rule_from_string("DISALLOW *")
        steps.append(step)
    inspection = Inspection(name="untar")
    inspection.set_run_from_string(f"tar -xzf {PACKAGE}")
    inspection.add_material_rule_from_string(f"REQUIRE {PACKAGE}")
    inspection.add_material_rule_from_string(f"MATCH {PACKAGE} WITH PRODUCTS FROM package")
    inspection.add_material_rule_from_string("DISALLOW *")
    inspection.add_product_rule_from_string(f"REQUIRE {PROJECT_FILE}")
    inspection.add_product_rule_from_string(f"MATCH {PROJECT_FILE} WITH PRODUCTS FROM update-version")
    inspection.add_product_rule_from_string(f"MATCH {PACKAGE} WITH PRODUCTS FROM package")
    inspection.add_product_rule_from_string("DISALLOW *")
    layout.steps = steps
    layout.inspect = [inspection]
    metadata = Metablock(signed=layout)
    metadata.create_signature(owner)
    return metadata


def init_source(path: Path) -> None:
    seed = Repository(path)
    seed.init()
    blob = seed.git("hash-object", "-w", "--stdin", data="VERSION = 0\n").stdout.strip()
    tree = seed.git("mktree", data=f"100644 blob {blob}\tfoo.py\n").stdout.strip()
    commit = seed.git("commit-tree", tree, "-m", "Seed demo source").stdout.strip()
    seed.transaction([f"create {SOURCE} {commit}"], "initialize source")
    seed.git("symbolic-ref", "HEAD", SOURCE)


def build(path: Path, source: Path, signers: dict[str, CryptoSigner], scoped_step: str, functionary: str) -> dict:
    build_dir, links_dir = path / "build", path / "links"
    build_dir.mkdir(parents=True)
    links_dir.mkdir()
    (path / "input.git").symlink_to(source, target_is_directory=True)
    links = {}
    with contextlib.chdir(build_dir):
        for step, inputs, output, command in (
            ("clone", [], PROJECT_FILE, CLONE),
            ("update-version", [PROJECT_FILE], PROJECT_FILE, UPDATE),
            ("package", [PROJECT_FILE], PACKAGE, PACK),
        ):
            role = functionary if step == scoped_step else step
            metadata = in_toto_run(step, inputs, [output], command, signer=signers[role],
                                   metadata_directory=str(links_dir))
            payload = metadata.get_payload()
            observed = digest(Path(output).read_bytes())
            if payload.byproducts["return-value"] != 0 or payload.products[output]["sha256"] != observed:
                raise AssertionError(f"Step {step} did not record its actual output")
            links[step] = metadata.to_dict()
        mirror = Path("../input.git").resolve(strict=True)
        cloned_commit = git("-C", "demo-project", "rev-parse", "HEAD").stdout.strip()
        if cloned_commit != Repository(mirror).ref(SOURCE):
            raise AssertionError("The cloned source did not match its local mirror")
        with tarfile.open(PACKAGE) as archive:
            archived = archive.extractfile(PROJECT_FILE).read()
        if digest(archived) != links["update-version"]["signed"]["products"][PROJECT_FILE]["sha256"]:
            raise AssertionError("The actual package did not contain the observed updated source")
    return {"candidate": "demo-release", "input_mirror": mirror.stem, "cloned_commit": cloned_commit,
            "package_sha256": digest((build_dir / PACKAGE).read_bytes()), "links": links}


def release(path: Path, phase: str, policy: Metablock, owner_key: dict, scoped_step: str) -> dict:
    consumer = path / phase
    consumer.mkdir()
    shutil.copyfile(path / "build" / PACKAGE, consumer / PACKAGE)
    published = consumer / "approved-release.tar.gz"
    reason = "verified"
    with contextlib.chdir(consumer):
        try:
            in_toto_verify(policy, {owner_key["keyid"]: owner_key}, link_dir_path=str(path / "links"),
                           persist_inspection_links=False)
        except LinkNotFoundError as error:
            if f"Step '{scoped_step}'" not in str(error):
                raise
            reason = "missing_authorized_original_link"
        else:
            os.link(PACKAGE, published)
    return {"reason": reason, "release_sha256": digest(published.read_bytes()) if published.exists() else None}


def original_signer(row: dict, policy: Metablock, owner_key: dict, scoped_step: str) -> bool:
    """Reconstruct the tested rule without calling the upstream release decision."""
    policy.verify_signature(owner_key)
    layout = policy.get_payload()
    step, = [step for step in layout.steps if step.name == scoped_step]
    metadata = Metablock.from_dict(row["links"][scoped_step])
    signature, = metadata.signatures
    keyid = signature["keyid"]
    metadata.verify_signature(layout.keys[keyid])
    return keyid in step.pubkeys


def run_cohort(base: Path, mirrors: dict[str, Path], owner: CryptoSigner, signers: dict[str, CryptoSigner],
               scoped_step: str) -> dict:
    before, after = (layout_for(owner, signers, scoped_step, allowed) for allowed in ("AB", "B"))
    owner_key = public_key(owner)
    observations = {"signed_package_and_current_layout": [], "with_original_signed_step": []}
    rows = []
    for source, mirror in mirrors.items():
        candidate = base / source
        row = build(candidate, mirror, signers, scoped_step, source)
        decisions = {phase: release(candidate, phase, policy, owner_key, scoped_step)
                     for phase, policy in (("before_cut", before), ("after_cut", after))}
        labels = {phase: original_signer(row, policy, owner_key, scoped_step)
                  for phase, policy in (("before_cut", before), ("after_cut", after))}
        if row["input_mirror"] != source or labels != {"before_cut": True, "after_cut": source == "B"}:
            raise AssertionError("Observed original step did not match the registered signer schedule")
        for phase, allowed in labels.items():
            if decisions[phase]["release_sha256"] != (row["package_sha256"] if allowed else None):
                raise AssertionError("Native in-toto gate disagreed with the independent label")
        observed = {"package_sha256": row["package_sha256"], "candidate": row["candidate"],
                    "layout": after.to_dict(), "package_link": row["links"]["package"]}
        truth = labels["after_cut"]
        observations["signed_package_and_current_layout"].append((canonical(observed), truth))
        observations["with_original_signed_step"].append(
            (canonical({**observed, "original_link": row["links"][scoped_step]}), truth))
        rows.append({**row, "original_functionary": source, "decisions": decisions, "oracle": labels})
    reduced = observations["signed_package_and_current_layout"]
    if reduced[0][0] != reduced[1][0]:
        raise AssertionError("The reduced signed release evidence differed between the two histories")
    return {
        "layouts": {"before_cut": before.to_dict(), "after_cut": after.to_dict()},
        "verified_attempts": sum(len(row["decisions"]) for row in rows),
        "local_release_writes": sum(decision["release_sha256"] is not None
                                    for row in rows for decision in row["decisions"].values()),
        "coverage_frontiers": {name: coverage_frontier(records) for name, records in observations.items()},
        "runs": rows,
    }


def run() -> dict:
    owner = CryptoSigner.generate_ed25519()
    signers = {role: CryptoSigner.generate_ed25519() for role in ("clone", "update-version", "package", "A", "B")}
    with TemporaryDirectory(prefix="cedar01-intoto-release-") as directory:
        base = Path(directory)
        mirrors = {source: base / f"{source}.git" for source in "AB"}
        for mirror in mirrors.values():
            init_source(mirror)
        cohorts = {step: run_cohort(base / step, mirrors, owner, signers, step) for step in ("clone", "update-version")}
    return {"in_toto_version": version("in-toto"), "securesystemslib_version": version("securesystemslib"),
            "cryptography_version": version("cryptography"), "owner_public_key": public_key(owner),
            "verified_attempts": sum(cohort["verified_attempts"] for cohort in cohorts.values()),
            "local_release_writes": sum(cohort["local_release_writes"] for cohort in cohorts.values()),
            "cohorts": cohorts}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    report = run()
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Checked {report['verified_attempts']} verification attempts and {report['local_release_writes']} local releases.")
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
