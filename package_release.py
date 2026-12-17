import hashlib
import importlib.metadata
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from version import VERSION

ROOT = Path(__file__).resolve().parent
RELEASES = ROOT / "releases"
NAME = f"AccessCube-v{VERSION}"
PUBLIC = ("README.md", "CHANGELOG.md", "LICENSE")
SOURCES = (
    "access_cube.py",
    "cube.py",
    "ir.py",
    "localization.py",
    "voice.py",
    "version.py",
    "smoke.py",
    "package_release.py",
    "AccessCube.spec",
    "requirements.txt",
    "Build_Release.bat",
    "Start_Access_Cube.bat",
    "nvdaControllerClient.dll",
    ".gitignore",
)


def check_deps():
    if sys.platform != "win32" or sys.maxsize < 2**32 or sys.version_info[:2] != (3, 12):
        raise RuntimeError("Windows x64 and Python 3.12 are required.")
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8-sig").splitlines():
        if line.strip():
            name, version = line.split("==")
            if importlib.metadata.version(name) != version:
                raise RuntimeError(f"Install {line}")


def checksum(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def assets():
    for name in PUBLIC:
        yield ROOT / name
    for folder, pattern in (
        ("docs", "*.md"),
        ("lang", "*.json"),
        ("lang", "*.md"),
        ("licenses", "**/*"),
    ):
        for path in sorted((ROOT / folder).glob(pattern)):
            if path.is_file() and not path.is_symlink():
                yield path


def archive(output, files):
    with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=5) as bundle:
        for path, relative in files:
            if (
                path.suffix.lower() in {".bank", ".preset", ".log", ".pyc"}
                or "cubesuite" in path.name.lower()
            ):
                raise ValueError(f"Unexpected file in release: {path}")
            bundle.write(path, relative)
    with ZipFile(output) as bundle:
        bad = bundle.testzip()
        if bad:
            raise RuntimeError(f"Archive verification failed for {bad}")
    digest = checksum(output)
    output.with_suffix(".sha256").write_text(f"{digest}  {output.name}\n", encoding="ascii")
    print(output.name, digest)


def run(*args, cwd=ROOT, env=None, timeout=None):
    subprocess.run(args, cwd=cwd, env=env, check=True, timeout=timeout)


def prepare(output):
    app = output / "access_cube"
    source = output / "source"
    source.mkdir()
    for path in assets():
        relative = path.relative_to(ROOT)
        for folder in (app, source):
            dest = folder / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
    for path in [*(ROOT / name for name in SOURCES), *sorted(ROOT.glob("test_*.py"))]:
        shutil.copy2(path, source / path.name)


def package(output):
    for directory, label in (("access_cube", "Windows-x64"), ("source", "Source")):
        files = sorted(p for p in (output / directory).rglob("*") if p.is_file())
        if directory == "access_cube" and any(p.suffix.lower() == ".bat" for p in files):
            raise ValueError("Batch files belong in the source package only.")
        archive(output / f"{NAME}-{label}.zip", ((p, p.relative_to(output)) for p in files))


def build():
    check_deps()
    os.chdir(ROOT)
    os.environ.pop("ACCESS_CUBE_LANG_DIR", None)
    RELEASES.mkdir(exist_ok=True)
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="release-") as folder:
        temp = Path(folder)
        output = temp / "output"
        app = output / "AccessCube"
        os.environ["LOCALAPPDATA"] = str(temp / "profile")
        print("Running automated tests")
        run(sys.executable, "-m", "unittest", "-v")
        print("Building Access Cube", VERSION)
        run(
            sys.executable,
            "-m",
            "PyInstaller",
            "--log-level",
            "WARN",
            "--distpath",
            str(output),
            "--workpath",
            str(temp / "work"),
            "AccessCube.spec",
        )
        app = app.rename(output / "access_cube")
        prepare(output)
        print("Testing the Windows executable")
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        run(str(app / "AccessCube.exe"), "--smoke-test", cwd=temp, env=env, timeout=150)
        result = (temp / "smoke-result.txt").read_text()
        print(result)
        if not result.startswith("PASS ") or VERSION not in result:
            raise RuntimeError("Packaged smoke test failed.")
        package(output)
        target = RELEASES / f"v{VERSION}"
        index = 1
        while target.exists():
            index += 1
            target = RELEASES / f"v{VERSION}-{index}"
        output.rename(target)
        pointer = RELEASES / "latest.tmp"
        pointer.write_text(target.name + "\n", encoding="ascii")
        pointer.replace(RELEASES / "latest.txt")
        print("Release folder", target)


if __name__ == "__main__":
    if sys.argv[1:] == ["--check-deps"]:
        check_deps()
    else:
        build()
