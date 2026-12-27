"""Offline two-library comparison. Pass the release source folder or its source zip."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
BASE = "5cacc00add6487a9c479db9d1d5e21327fd3fe93"
TARGETS = ["legend", "bins", "colorbar", "colorsteps"]


def stage(source, dest):
    manifest = {}
    for line in (HERE / "release.sha256").read_text().splitlines():
        digest, name = line.split("  ", 1)
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError(name)
        manifest[name] = digest
    if len(manifest) != 214 or sum(n.startswith("R/") for n in manifest) != 206:
        raise ValueError("Invalid release manifest")

    def copy(get):
        for name, digest in manifest.items():
            data = get(name)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Source mismatch at {name}. Expected commit {BASE}.")
            path = dest / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    if source.is_dir():
        copy(lambda n: (source / n).read_bytes())
    else:
        with ZipFile(source) as z:
            roots = [n[:-11] for n in z.namelist() if n.endswith("/DESCRIPTION") and n.count("/") == 1]
            if len(roots) != 1:
                raise ValueError("Provide a GitHub source zip with a single root")
            copy(lambda n: z.read(roots[0] + n))
    print("Verified 206 R files and 8 package or test files.", flush=True)


def modify(root):
    patch = (HERE / "title.patch").read_text().splitlines()
    removed = {s[1:] for s in patch if s.startswith("-    params$title <-")}
    added = {s[1:] for s in patch if s.startswith('+    params["title"] <-')}
    if len(removed) != 1 or len(added) != 1:
        raise ValueError("Unexpected patch")
    old, new = removed.pop(), added.pop()
    for target in TARGETS:
        f = root / "R" / f"guide-{target}.R"
        src = f.read_text()
        if src.count(old) != 1:
            raise ValueError(f"Unexpected source: {target}")
        f.write_text(src.replace(old, new))


def run(source):
    r = shutil.which("R")
    rs = shutil.which("Rscript")
    if not r or not rs:
        raise ValueError("R and Rscript required")
    with tempfile.TemporaryDirectory(dir=HERE, prefix=".replay-") as tmp:
        work = Path(tmp)
        src = work / "source"
        stage(source, src)
        env = {"PATH": os.defpath + ":/usr/local/bin:/opt/homebrew/bin",
               "HOME": tmp, "TMPDIR": tmp, "LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8",
               "R_LIBS_USER": str(work / "absent"), "R_LIBS_SITE": str(work / "absent"),
               "R_ENVIRON_USER": "/dev/null", "R_PROFILE_USER": "/dev/null",
               "R_DEFAULT_PACKAGES": "datasets,utils,grDevices,graphics,stats,methods"}
        for state in ("before", "after"):
            lib = work / state
            lib.mkdir()
            if state == "after":
                modify(src)
            print(f"Building {state}", flush=True)
            subprocess.run([r, "CMD", "INSTALL", "--no-configure", "--no-docs", "--no-help",
                            "--no-html", "--no-multiarch", "--no-byte-compile", "-l", lib, src],
                           env=env, check=True, cwd=work, timeout=120)
            subprocess.run([rs, "--vanilla", HERE / "release.R", state, HERE / "title.patch"],
                           cwd=work, env=env, check=True, timeout=120)
        subprocess.run([rs, "--vanilla", HERE / "compare.R"], cwd=work, env=env,
                       check=True, timeout=120)
        for name in ("comparison.png", "results.csv"):
            os.replace(work / name, HERE / name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    run(cli.parse_args().source.resolve())
