#
#                         __..----~~~~~~~~----..__
#                   _..-''    __..----------..__  ``-.._
#               _.-'     _.-''                ``-._   `-._
#            .-'     _.-'                          `-._   '-.
#           /__..---'                                  `---..__\
#
#
#       ___ ___  _  _ __        _____ _  _  ___ ___
#      |_ _/ _ \| \| |\ \      / /_ _| \| |/ __/ __|
#       | | (_) | .` | \ \ /\ / / | || .` | (_ \__ \
#      |___\___/|_|\_|  \_/\_/ |___|_|\_|\___|___/
#
#
#              BEYOND THE HORIZON. BEYOND THE DATA.
#                         THIS IS IONWINGS.
#
#                    https://ionwings.gr
#
#               Copyright (c) 2026 IonWings.
#                     All rights reserved.
#

# Release checks apply to tracked documentation and artwork as well as the files distributed to receivers.

"""Build the approved feeder bundle from a pinned Agent and reviewed installer files."""
import argparse
import hashlib
import io
import tomllib
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile
import zipfile
import zlib

ROOT = Path(__file__).resolve().parent
UPSTREAM = ROOT.parent / "ionwings-ground-station"
REPO = "Greekforce1821/ionwings-feeder"
KEY = "04663A7009D1C0556779ABD2020FFC6BBA243F70"
VERSION = r"\d+\.\d+\.\d+(?:-rc\.\d+)?"
PREFIX = "ionwings-feeder/"
AGENT = "agent/ionwings_agent/"
HEADER = (ROOT / ".gitignore").read_bytes().split(b"\n\n", 1)[0] + b"\n"
HEADER_SHA256 = "bab5b91a8608bbaf064e95b27e9d9d1fe3541662deae69b4362fe6266e26588e"
FILES = (
    "LICENSE", "README.md", "configure-location.sh", "diagnostics.sh", "install.sh",
    "lib/bootstrap.sh", "lib/deployment/raspberry-pi/configure-location.sh",
    "lib/deployment/raspberry-pi/install.sh", "lib/deployment/raspberry-pi/ionwings-station-agent.service",
    "lib/deployment/raspberry-pi/uninstall.sh", "lib/deployment/raspberry-pi/update.sh",
    "lib/installer.py", "uninstall.sh", "update.sh",
)
MANIFEST = ROOT / "release.toml"
DIST = ROOT / "dist"


def require(condition, message):
    """Stop the release before a failed prerequisite can affect published assets."""
    if not condition:
        raise SystemExit(message)


def git(*args, repo=UPSTREAM):
    """Return raw Git output so packaged source bytes retain their original encoding."""
    return sp.check_output(["git", "-C", repo, *args])


def trusted(repo, ref):
    """Require a valid commit signature from the configured primary key."""
    git("verify-commit", ref, repo=repo)
    require(git("log", "-1", "--format=%GP", ref, repo=repo).decode().strip() == KEY,
            "Unrecognized signing key")


def current_agent():
    """Resolve and authenticate the latest upstream revision before comparing pins."""
    git("fetch", "--no-tags", "origin", "main")
    ref = git("rev-parse", "FETCH_HEAD").decode().strip()
    trusted(UPSTREAM, ref)
    return ref


def agent_version(ref):
    """Read the version from the selected revision without executing upstream code."""
    init = git("show", ref + ":" + AGENT + "__init__.py").decode()
    return re.search(r'^__version__ = "(' + VERSION + r')"$', init, re.M)[1]


def prepare(version, pin):
    """Align the installer version and manifest with the verified Agent revision."""
    require(re.fullmatch(VERSION, version) and version != pin["installer"], "Choose a new installer version")
    ref = current_agent()
    agent = agent_version(ref)
    for name in ("README.md", "lib/installer.py", "update.sh"):
        file = ROOT / "installer" / name
        text = file.read_text().replace(pin["installer"], version).replace(pin["agent"], agent)
        file.write_text(text)
    pin.update(installer=version, agent=agent, commit=ref)
    preamble = MANIFEST.read_text().partition('installer = "')[0]
    MANIFEST.write_text(preamble + "".join(f'{k} = "{v}"\n' for k,v in pin.items()))


def check_header(name, data):
    # Documentation images keep the exact source signature in metadata supported by each format.
    """Verify the project signature using the native representation of each file type."""
    if name in {"docs/feeder.svg", "docs/signal.svg", "docs/download.svg", "docs/terminal.svg", "docs/support.svg"}:
        metadata = b"<metadata><![CDATA[\n" + HEADER + b"]]></metadata>"
        require(data.startswith(b"<svg ") and data.partition(b"\n")[2].startswith(metadata),
                "Missing IonWings signature in " + name)
        return
    if re.fullmatch(r"docs/terminal/[a-z-]+\.png", name):
        # The copyright text must immediately follow the mandatory PNG header.
        credit = b"Copyright\0" + HEADER
        require(data.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR")
                and data[33:].startswith(len(credit).to_bytes(4, "big") + b"tEXt" + credit),
                "Missing IonWings signature in " + name)
        return
    if data.startswith(b"#!"):
        data = data.partition(b"\n")[2]
    if name.endswith(".md"):
        data = data.removeprefix(b"<!--\n")
    require(data.startswith(HEADER), "Missing IonWings signature in " + name)


def check_comment(name, data):
    """Require a purpose comment separate from the shared copyright notice."""
    if name.endswith(".png"):
        # The copyright chunk follows IHDR and the comment follows the copyright chunk.
        offset = 45 + int.from_bytes(data[33:37], "big")
        size = int.from_bytes(data[offset:offset + 4], "big")
        block = data[offset + 4:offset + 8 + size]
        checksum = data[offset + 8 + size:offset + 12 + size]
        require(block.startswith(b"tEXtComment\0") and checksum == zlib.crc32(block).to_bytes(4, "big"),
                "Missing or damaged PNG comment in " + name)
        note = block.partition(b"\0")[2]
    else:
        body = data.partition(HEADER)[2]
        if name.endswith((".md", ".svg")):
            end = b"-->" if name.endswith(".md") else b"]]></metadata>"
            line = body.partition(end)[2].lstrip().partition(b"\n")[0]
            note = line[4:-3] if line.startswith(b"<!--") and line.endswith(b"-->") else b""
        else:
            line = body.lstrip().partition(b"\n")[0]
            note = line[2:] if line.startswith(b"# ") else b""
    require(note.strip(), "Missing file comment in " + name)


def package(pin):
    """Build a reproducible archive and test its extracted contents before signing."""
    require(hashlib.sha256(HEADER).hexdigest() == HEADER_SHA256, "IonWings signature changed")
    for path in git("ls-files", "-z", repo=ROOT).decode().split("\0"):
        if path:
            data = (ROOT / path).read_bytes()
            check_header(path, data)
            check_comment(path, data)
    ref = pin["commit"]
    require(re.fullmatch("[a-f0-9]{40}", ref), "Invalid Agent commit")
    trusted(UPSTREAM, ref)
    require(agent_version(ref) == pin["agent"], "Agent version mismatch")
    version = pin["installer"]
    require(re.fullmatch(VERSION, version), "Invalid installer version")
    # Explicit file list excludes local configs, signing material and build output.
    files = {}
    for name in FILES:
        path = ROOT / "installer" / name
        require(path.resolve() == path and (ROOT / "installer") in path.resolve().parents,
                "Invalid installer path")
        files[name] = path.read_bytes()
    require(f'VERSION = "{version}"'.encode() in files["lib/installer.py"], "Installer version mismatch")
    require(f'ionwings-feeder-v{version}.zip'.encode() in files["README.md"], "Update installer instructions")
    for path in git("ls-tree", "-r", "--name-only", ref, AGENT).decode().splitlines():
        require(re.fullmatch(AGENT + r"[A-Za-z0-9_]+\.py", path), "Review new Agent files")
        source = git("show", ref + ":" + path)
        files["lib/" + path] = source if source.startswith(HEADER) else HEADER + b"\n" + source
    for name, data in files.items():
        check_header(name, data)
        require(not re.search(rb"(?i)\b[a-f0-9]{64}\b|\b[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\b|BEGIN .*PRIVATE KEY", data),
                "Review possible private material in " + name)
        if name.endswith(".py"):
            compile(data, name, "exec")
        if name.endswith(".sh"):
            sp.run(["sh", "-n"], input=data, check=True)
    files["SHA256SUMS"] = HEADER + "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())
    ).encode()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(PREFIX + name)
            info.create_system = 3
            info.external_attr = (0o100755 if "/" not in name and name.endswith(".sh") else 0o100644) << 16
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    result = output.getvalue()
    with tempfile.TemporaryDirectory() as work, zipfile.ZipFile(io.BytesIO(result)) as archive:
        require(archive.testzip() is None, "ZIP verification failed")
        archive.extractall(work)
        cwd = Path(work) / PREFIX
        sp.run(["shasum", "-a", "256", "-c", "SHA256SUMS"], cwd=cwd, check=True, stdout=sp.DEVNULL)
        sp.run([sys.executable, "-IB", "lib/installer.py", "--help"], cwd=cwd, check=True, stdout=sp.DEVNULL)
        sp.run(["sh", "install.sh", "--help"], cwd=cwd, check=True, stdout=sp.DEVNULL)
    return result


def release(pin, publish):
    """Build locally and publish only after verifying the source and release policy."""
    version = pin["installer"]
    data = package(pin)
    folder = DIST / ("v" + version)
    folder.mkdir(parents=True, exist_ok=True)
    zipfile_path = folder / f"ionwings-feeder-v{version}.zip"
    zipfile_path.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    print(zipfile_path, digest, flush=True)
    if not publish:
        return

    require(git("branch", "--show-current", repo=ROOT).strip() == b"main", "Use main")
    require(not git("status", "--porcelain", repo=ROOT), "Commit reviewed changes first")
    trusted(ROOT, "HEAD")
    sp.run([sys.executable, "-B", "tests/test_terminal.py"], check=True)
    head = git("rev-parse", "HEAD", repo=ROOT).decode().strip()
    require(git("ls-remote", "origin", "refs/heads/main", repo=ROOT).decode().split()[0] == head,
            "Push signed main before publishing")
    upstream = current_agent()
    require(not git("diff", "--name-only", pin["commit"], upstream, "--", AGENT, "deployment/raspberry-pi"),
            "Review upstream changes and prepare a new candidate")
    require(sp.check_output(["gh", "api", f"repos/{REPO}", "--jq", ".visibility"]).strip() == b"public",
            "Expected the public feeder repository")
    require(sp.check_output(["gh", "api", f"repos/{REPO}/immutable-releases", "--jq", ".enabled"]).strip() == b"true",
            "Enable immutable releases first")
    tag = "v" + version
    alias = folder / "ionwings-feeder.zip"
    alias.write_bytes(data)
    sums = folder / "SHA256SUMS"
    sums.write_text(HEADER.decode() + "".join(f"{digest}  {p.name}\n" for p in (zipfile_path, alias)))
    public = folder / "release-key.gpg"
    public.write_bytes(sp.check_output(["gpg", "--export-options", "export-minimal", "--export", KEY]))
    signature = folder / "SHA256SUMS.sig"
    sp.run(["gpg", "--yes", "--local-user", KEY, "--output", signature, "--detach-sign", sums], check=True)
    sp.run(["gpg", "--verify", signature, sums], check=True)
    if not git("tag", "--list", tag, repo=ROOT).strip():
        git("tag", "-s", tag, "-m", "IonWings Feeder " + tag, repo=ROOT)
    git("verify-tag", tag, repo=ROOT)
    require(git("rev-list", "-1", tag, repo=ROOT).decode().strip() == head, "Tag is already in use")
    git("push", "origin", "refs/tags/" + tag, repo=ROOT)
    notes = (f"Station Agent v{pin['agent']} | Fresh setup or antenna relocation with `sudo bash install.sh --location`.\n\n"
             f"Download **{zipfile_path.name}** or the identical **ionwings-feeder.zip**. "
             "Use the packaged installer, not the GitHub source archives. "
             "Verify the signed checksums before installation. Obtain credentials privately.\n\n"
             "Older Debian with Python 3.7? Keep the system Python. Setup detects a compatible "
             "Python 3.11+ installed with altinstall. Extract into a clean folder and run "
             "`bash install.sh --check` before fresh setup.\n\n"
             f"SHA-256: {digest}\n\nAgent revision: {pin['commit']}")
    if "-rc." in version:
        notes = "Public download. Station credentials require administrator approval.\n\n" + notes
    assets = [zipfile_path, alias, sums, signature, public]
    sp.run(["gh", "release", "create", tag, "--repo", REPO, "--verify-tag", "--latest",
            "--title", "IonWings Feeder " + tag, "--notes", notes, *assets], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        sp.run(["gh", "release", "download", tag, "--repo", REPO, "--dir", tmp], check=True)
        for file in assets:
            require((Path(tmp) / file.name).read_bytes() == file.read_bytes(), "Remote asset mismatch")


if __name__ == "__main__":
    os.chdir(ROOT)
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["build", "prepare", "publish", "check"])
    parser.add_argument("version", nargs="?")
    args = parser.parse_args()
    pin = tomllib.loads(MANIFEST.read_text())
    if args.command == "check":
        changes = git("diff", "--name-only", pin["commit"], current_agent(), "--", AGENT, "deployment/raspberry-pi")
        print(changes.decode() or "Agent and deployment files are current.")
        sys.exit(bool(changes))
    if args.command == "prepare":
        require(args.version, "Provide the next installer version")
        prepare(args.version, pin)
    release(pin, args.command == "publish")
