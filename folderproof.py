"""Portable, local folder snapshots and comparisons."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys

FORMAT = 1
CHUNK = 1024 * 1024


def fingerprint(path):
    """Read a regular file in bounded chunks and detect ordinary concurrent edits."""
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError(f"not a regular file: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
            raise ValueError(f"file changed while opening: {path}")
        for block in iter(lambda: stream.read(CHUNK), b""):
            digest.update(block)
        after = os.fstat(stream.fileno())
    current = path.lstat()
    def identity(info):
        return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    if identity(before) != identity(after) or identity(after) != identity(current):
        raise ValueError(f"file changed during scan: {path}")
    return {"bytes": after.st_size, "sha256": digest.hexdigest()}


def scan(root):
    root = Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("root must be a real directory, not a symlink")
    files, skipped = {}, []
    def fail(error):
        raise error
    for directory, dirs, names in os.walk(root, followlinks=False, onerror=fail):
        parent = Path(directory)
        for name in sorted(dirs):
            child = parent / name
            if child.is_symlink():
                dirs.remove(name)
                skipped.append(child.relative_to(root).as_posix())
        for name in sorted(names):
            child = parent / name
            rel = child.relative_to(root).as_posix()
            if not stat.S_ISREG(child.lstat().st_mode):
                skipped.append(rel)
                continue
            files[rel] = fingerprint(child)
    return {"format": FORMAT, "files": dict(sorted(files.items())), "skipped": sorted(skipped)}


def load_manifest(path):
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or type(manifest.get("format")) is not int or manifest["format"] != FORMAT:
        raise ValueError("unsupported manifest format")
    if not isinstance(manifest.get("files"), dict) or not isinstance(manifest.get("skipped"), list):
        raise ValueError("invalid manifest structure")
    def safe_name(name):
        return isinstance(name, str) and bool(name) and not PurePosixPath(name).is_absolute() and all(part not in ("", ".", "..") for part in name.split("/"))
    for name, value in manifest["files"].items():
        if not safe_name(name) or not isinstance(value, dict):
            raise ValueError("invalid file entry")
        size, digest = value.get("bytes"), value.get("sha256")
        if type(size) is not int or size < 0 or not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("invalid file fingerprint")
    if any(not safe_name(name) for name in manifest["skipped"]):
        raise ValueError("invalid skipped entry")
    return manifest


def compare(before, after):
    a, b = before["files"], after["files"]
    return {
        "added": sorted(b.keys() - a.keys()),
        "removed": sorted(a.keys() - b.keys()),
        "changed": sorted(name for name in a.keys() & b.keys() if a[name] != b[name]),
        "skipped_before": before["skipped"],
        "skipped_after": after["skipped"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    snap = commands.add_parser("snapshot", help="save file hashes and sizes")
    snap.add_argument("folder", type=Path)
    snap.add_argument("manifest", type=Path)
    check = commands.add_parser("check", help="compare a folder with a saved manifest")
    check.add_argument("folder", type=Path)
    check.add_argument("manifest", type=Path)
    diff = commands.add_parser("diff", help="compare two saved manifests")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    for command in (check, diff):
        command.add_argument("--json", action="store_true", help="emit machine-readable results")
    args = parser.parse_args(argv)
    try:
        if args.command == "snapshot":
            if args.manifest.resolve().is_relative_to(args.folder.resolve()):
                raise ValueError("save the manifest outside the scanned folder")
            manifest = scan(args.folder)
            with args.manifest.open("x", encoding="utf-8") as target:
                json.dump(manifest, target, indent=2, ensure_ascii=True)
                target.write("\n")
            print(f"Saved {len(manifest['files'])} files; skipped {len(manifest['skipped'])} non-regular entries.")
            return 3 if manifest["skipped"] else 0
        before = load_manifest(args.manifest if args.command == "check" else args.before)
        after = scan(args.folder) if args.command == "check" else load_manifest(args.after)
        result = compare(before, after)
        if args.json:
            print(json.dumps(result, indent=2, ensure_ascii=True))
        else:
            for key, items in result.items():
                print(f"{key}: {len(items)}")
                for name in items:
                    print("  " + json.dumps(name, ensure_ascii=True))
        if result["skipped_before"] or result["skipped_after"]:
            return 3
        return int(any(result[k] for k in ("added", "removed", "changed")))
    except (OSError, ValueError, UnicodeError) as exc:
        print(f"folderproof: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
