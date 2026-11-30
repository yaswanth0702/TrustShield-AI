"""Transfer the images from a reviewed Compose build to an offline staging host."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def output(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def revision():
    if output("git", "status", "--porcelain", "--untracked-files=normal"):
        raise SystemExit("Use a clean checkout of the reviewed commit")
    return output("git", "rev-parse", "HEAD")


def image_tag(service, image_id):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", service) or not re.fullmatch(r"sha256:[0-9a-f]{64}", image_id):
        raise SystemExit("Invalid image identity")
    return "trustshield-offline/" + service + ":" + image_id.split(":")[1]


def pack(destination):
    if destination.exists():
        raise SystemExit("Choose a new destination directory")
    commit = revision()
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        directory = Path(temp) / "bundle"
        directory.mkdir(mode=0o700)
        images = {}
        tags = []
        for service in output("docker", "compose", "config", "--services").splitlines():
            container = output("docker", "compose", "ps", "-q", service)
            image_id = output("docker", "inspect", "--format", "{{.Image}}", container)
            tag = image_tag(service, image_id)
            subprocess.run(["docker", "tag", image_id, tag], check=True)
            tags.append(tag)
            images[service] = image_id
        archive = directory / "images.tar"
        subprocess.run(["docker", "save", "-o", str(archive), *tags], check=True)
        manifest = directory / "manifest.json"
        manifest.write_text(json.dumps({"commit": commit, "images": images, "archive_sha256": digest(archive)}, indent=2))
        directory.rename(destination)
    print(digest(destination / "manifest.json"))


def load_images(directory, expected, override):
    manifest = directory / "manifest.json"
    if digest(manifest) != expected:
        raise SystemExit("Manifest digest differs from the trusted build record")
    data = json.loads(manifest.read_text())
    if data["commit"] != revision():
        raise SystemExit("Check out the bundle's exact Git commit")
    archive = directory / "images.tar"
    if digest(archive) != data["archive_sha256"]:
        raise SystemExit("Image archive checksum mismatch")
    services = set(output("docker", "compose", "config", "--services").splitlines())
    if set(data["images"]) != services:
        raise SystemExit("Bundle service list differs from Compose configuration")
    tags = {name: image_tag(name, image_id) for name, image_id in data["images"].items()}
    subprocess.run(["docker", "load", "-i", str(archive)], check=True)
    platform = output("docker", "version", "--format", "{{.Server.Os}}/{{.Server.Arch}}")
    for service, tag in tags.items():
        actual = output("docker", "image", "inspect", "--format", "{{.Id}} {{.Os}}/{{.Architecture}}", tag)
        if actual != data["images"][service] + " " + platform:
            raise SystemExit("Image identity or platform mismatch: " + service)
    override.write_text(json.dumps({"services": {s: {"image": tag, "pull_policy": "never"} for s, tag in tags.items()}}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pack_args = commands.add_parser("pack")
    pack_args.add_argument("directory", type=Path)
    load_args = commands.add_parser("load")
    load_args.add_argument("directory", type=Path)
    load_args.add_argument("manifest_sha256")
    load_args.add_argument("override", type=Path)
    args = parser.parse_args()
    if args.command == "pack":
        pack(args.directory.resolve())
    else:
        load_images(args.directory.resolve(), args.manifest_sha256, args.override)
