"""Build the Brisbane data of choicegraph from the public files, try them, and pack them for a release.

    uv run --project CHOICEGRAPH --extra aequilibrae --with access-parser==0.0.6 --with rdata==1.1.0 \\
        --with fastexcel==0.22.0 python brisbane/make.py CHOICEGRAPH OUT [--built]

CHOICEGRAPH is a clone of choicegraph at the commit that release.yaml names: the recipe is there, in examples/brisbane. OUT gets the
files of the release. `--built` packs what an earlier build left in the clone.

It stops when a public file is not the one that the recipe was made with (examples/brisbane/sources.csv), when the numbers of zones,
homes and people are not those of release.yaml, and when choicegraph can't run on the packed files, unpacked again in a fresh copy."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

import h5py
import numpy as np
import polars as pl
import yaml

HERE = Path(__file__).resolve().parent
LICENCES = HERE / "LICENCES.txt"
WRITTEN = 1_798_502_400  # what the packed files say, so that the same files pack the same
# Of project/inputs: what only the loop with the roads reads, which puts the riders on the lines too
ROADS = ("road_links.parquet", "road_turns.parquet", "other_traffic.omx", "transit_segments.parquet", "walk_links.parquet")
# The raw files that are passed on, by their name in sources.csv. Not the survey (its publisher keeps old releases), the areas (the
# file of a package under the GPL), and the ages and commutes (the publisher's page names no licence for these two)
PASSED_ON = ("timetable", "roads", "lights", "places", "residents", "census", "jobs", "tickets")


def say(text: str) -> None:
    print(f"{time.strftime('%H:%M:%S')}  {text}", flush=True)


def run(*words: object) -> None:
    say(" ".join(map(str, words)))
    # not in this folder's parent: a clone named choicegraph there would be taken for the package
    subprocess.run([sys.executable, *map(str, words)], check=True, cwd=HERE)


def sources(example: Path, copies: str, to: Path) -> dict[str, list[Path]]:
    """The public files, each the one that the recipe was made with."""
    sys.path.insert(0, str(example))
    import sources as listed

    if copies.endswith(".tar"):  # of an earlier release
        with tempfile.TemporaryFile() as whole:
            with urllib.request.urlopen(copies, timeout=60) as answer:
                shutil.copyfileobj(answer, whole)
            whole.seek(0)
            to.mkdir(parents=True, exist_ok=True)
            with tarfile.open(fileobj=whole) as tar:
                tar.extractall(to, filter="data")
        copies = ""
    files, others = listed.get(to, copies or None)
    if others:
        raise SystemExit(
            f"Not the files that the recipe was made with: {', '.join(others)}. No release is made of them"
        )
    return files


def build(example: Path) -> None:
    run(example / "build.py")
    run(example / "targets.py")
    run(example / "tasha/days.py")


def counted(example: Path, expects: dict[str, int]) -> None:
    rows = lambda name: pl.scan_parquet(example / f"project/inputs/{name}.parquet").select(pl.len()).collect().item()
    found = {"zones": rows("zones"), "homes": rows("households"), "people": rows("persons")}
    say(f"built: {found}")
    if found != expects:
        raise SystemExit(f"release.yaml expects {expects}")


def without_address(path: Path, folder: Path) -> Path:
    """The households of the survey without their small area (SA1): their zone is as near as anyone needs."""
    out = folder / "-".join(path.parts[-3:])
    pl.read_parquet(path).drop("home_sa1", strict=False).write_parquet(out)
    return out


def pack(out: Path, files: dict[str, Path]) -> None:
    """The files under their names, with one date and no owner."""

    def plain(about: tarfile.TarInfo) -> tarfile.TarInfo:
        about.uid = about.gid = 0
        about.uname = about.gname = ""
        about.mode, about.mtime = 0o644, WRITTEN
        return about

    files = {**files, "LICENCES.txt": LICENCES}
    with out.open("wb") as raw:
        if out.suffix == ".gz":
            with gzip.GzipFile("", "wb", 6, raw, mtime=0) as packed, tarfile.open(fileobj=packed, mode="w") as tar:
                for name in sorted(files):
                    tar.add(files[name], name, filter=plain)
        else:
            with tarfile.open(fileobj=raw, mode="w") as tar:
                for name in sorted(files):
                    tar.add(files[name], name, filter=plain)
    say(f"{out.name}: {len(files)} files, {out.stat().st_size / 1e6:,.1f} MB")


def pack_all(example: Path, raw: dict[str, list[Path]], out: Path) -> None:
    inputs = {
        p.name: p
        for p in (example / "project/inputs").iterdir()
        if p.suffix in (".parquet", ".csv", ".omx", ".geojson")
    }
    pack(out / "brisbane-run.tar.gz", {name: p for name, p in inputs.items() if name not in ROADS})
    pack(out / "brisbane-roads.tar.gz", {name: inputs[name] for name in ROADS})
    with tempfile.TemporaryDirectory() as name:
        answers = {}
        for folder in ("survey/inputs", "survey/calibrate", "survey/test", "tasha/inputs", "tasha/survey/inputs"):
            for path in (p for p in (example / folder).iterdir() if p.suffix in (".parquet", ".csv")):
                homes = path.name == "households.parquet"
                answers[f"{folder}/{path.name}"] = without_address(path, Path(name)) if homes else path
        for path in (example / "calibrated/calibrations").glob("*/*.csv"):
            answers[path.relative_to(example).as_posix()] = path
        pack(out / "brisbane-survey.tar.gz", answers)
    run(example / "small.py", out / "brisbane-small.tar.gz")
    pack(out / "brisbane-sources.tar", {p.name: p for what in PASSED_ON for p in raw[what]})
    shutil.copyfile(LICENCES, out / "LICENCES.txt")
    shutil.copyfile(example / "sources.csv", out / "sources.csv")


def tried(clone: Path, out: Path) -> None:
    """choicegraph runs on the packed files, in a copy of the example that has nothing else."""
    with tempfile.TemporaryDirectory() as name:
        copy = Path(name) / "brisbane"
        listed = subprocess.check_output(["git", "-C", clone, "ls-files", "examples/brisbane"], text=True).splitlines()
        for path in listed:
            to = copy / Path(path).relative_to("examples/brisbane")
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(clone / path, to)
        for archive, to in (("run", "project/inputs"), ("roads", "project/inputs"), ("survey", ".")):
            with tarfile.open(out / f"brisbane-{archive}.tar.gz") as tar:
                tar.extractall(copy / to, filter="data")
        for project in ("project", "survey", "calibrated", "tasha"):
            run("-m", "choicegraph", "check", copy / project)
        settings = copy / "calibrated/project.yaml"
        text, ten = settings.read_text(encoding="utf-8"), "max_iterations: 10\n"
        if ten not in text:
            raise SystemExit(f"{settings} no longer has 10 passes: say here how to run its loop only once")
        settings.write_text(text.replace(ten, "max_iterations: 1\n"), encoding="utf-8")
        run("-m", "choicegraph", "run", copy / "calibrated", "--sample", 5000, "--name", "try")


def compared(new: Path, address: str) -> None:
    """How far the small Brisbane is from an earlier one. Another machine may change the last digits; a new recipe changes more."""
    with tempfile.TemporaryDirectory() as name:
        old, now = Path(name) / "old", Path(name) / "new"
        with urllib.request.urlopen(address, timeout=60) as answer, tarfile.open(fileobj=answer, mode="r|gz") as tar:
            tar.extractall(old, filter="data")
        with tarfile.open(new) as tar:
            tar.extractall(now, filter="data")
        say(f"compared with {address}")
        for path in sorted({p.relative_to(top) for top in (old, now) for p in top.rglob("*") if p.is_file()}):
            a, b = old / path, now / path
            if not (a.exists() and b.exists()):
                print(f"  {path}: only in the {'new' if b.exists() else 'old'} one")
            elif a.read_bytes() == b.read_bytes():
                print(f"  {path}: the same")
            elif path.suffix == ".omx":
                print(f"  {path}: {tables_apart(a, b)}")
            elif path.suffix == ".csv":
                print(f"  {path}: {rows_apart(a, b)}")
            else:
                print(f"  {path}: another one, {a.stat().st_size:,} and {b.stat().st_size:,} bytes")


def rows_apart(a: Path, b: Path) -> str:
    old, new = (pl.read_csv(p, infer_schema_length=None) for p in (a, b))
    if old.schema != new.schema or len(old) != len(new):
        return f"other columns or rows: {old.shape} and {new.shape}"
    out = []
    for c in old.columns:
        off = (old[c].ne_missing(new[c])).sum()
        if off:
            most = f", by at most {(old[c] - new[c]).abs().max():.3g}" if old[c].dtype.is_numeric() else ""
            out.append(f"{c} in {off:,} of {len(old):,} rows{most}")
    return "; ".join(out) or "the same values"


def tables_apart(a: Path, b: Path) -> str:
    with h5py.File(a) as old, h5py.File(b) as new:
        if set(old["data"]) != set(new["data"]):
            return "other tables"
        apart = {k: np.abs(old["data"][k][()] - new["data"][k][()]) for k in old["data"]}
    cells = sum(m.size for m in apart.values())
    off = {k: int((m > 0).sum()) for k, m in apart.items()}
    most = sorted(((float(m.max()), k) for k, m in apart.items()), reverse=True)[:5]
    far = {limit: sum(int((m > limit).sum()) for m in apart.values()) / cells for limit in (0.15, 1)}
    return (
        f"{sum(off.values()) / cells:.3%} of the cells differ, {far[0.15]:.4%} by more than 0.1 and {far[1]:.4%} by more than 1; "
        f"the most: {', '.join(f'{k} {v:.3g}' for v, k in most)}"
    )


def sums(out: Path) -> None:
    lines = []
    for path in sorted(p for p in out.iterdir() if p.name != "SHA256SUMS"):
        with path.open("rb") as f:
            lines.append(f"{hashlib.file_digest(f, 'sha256').hexdigest()}  {path.name}\n")
    (out / "SHA256SUMS").write_text("".join(lines), encoding="utf-8")
    print("".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("choicegraph", type=Path, help="a clone at the commit of release.yaml")
    parser.add_argument("out", type=Path, help="the folder for the files of the release")
    parser.add_argument("--built", action="store_true", help="the clone has the data of an earlier build")
    args = parser.parse_args()
    about = yaml.safe_load((HERE / "release.yaml").read_text(encoding="utf-8"))
    clone, out = args.choicegraph.resolve(), args.out.resolve()
    example = clone / "examples/brisbane"
    out.mkdir(parents=True)
    raw = sources(example, about["copies"], example / "work/data")
    if not args.built:
        build(example)
    counted(example, about["expects"])
    pack_all(example, raw, out)
    compared(out / "brisbane-small.tar.gz", about["before"])
    tried(clone, out)
    sums(out)


if __name__ == "__main__":
    main()
