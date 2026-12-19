# FolderProof

**Know exactly what changed in a folder — without uploading a single file.**

Verify a backup, compare a project before and after a migration, or record a portable snapshot of an important folder. FolderProof streams SHA-256 hashes and compares file contents rather than relying on timestamps. It never writes to the scanned folder.

## Quick start

Python 3.10+; no third-party dependencies.

```sh
git clone https://github.com/Ganeshredd/folderproof.git
cd folderproof
python folderproof.py snapshot /path/to/folder ../baseline.json
python folderproof.py check /path/to/folder ../baseline.json
```

Example result:

```text
added: 1
  "notes/new.txt"
removed: 0
changed: 1
  "report.csv"
skipped_before: 0
skipped_after: 0
```

Compare two manifests without accessing either folder:

```sh
python folderproof.py diff ../baseline.json ../new-snapshot.json --json
```

## What it does

- Streams files in 1 MiB chunks, including binary and large files.
- Stores relative paths, byte sizes and SHA-256 digests in deterministic JSON.
- Reports added, removed and content-changed files.
- Ignores timestamp-only changes and reports skipped symlinks or other non-regular entries.
- Supports JSON output for shell scripts and CI.
- Refuses to overwrite an existing snapshot or put it inside the scanned folder.

| Exit code | Meaning |
| --- | --- |
| 0 | Snapshot succeeded or all compared files matched |
| 1 | Files differ |
| 2 | Invalid input or scan error |
| 3 | Scan skipped non-regular entries; review completeness |

## Limits and privacy

The snapshot contains relative filenames and hashes, which may themselves be sensitive. Keep it private if needed. FolderProof does not copy, restore, encrypt, sign or monitor files. It does not compare permissions, timestamps, empty directories or symlink targets. Use it on a stable, trusted directory; it is not a forensic tool or a defense against malicious concurrent filesystem manipulation. Keep the reference manifest separately in a trusted location. A hash match does not prove authenticity if the manifest was replaced.

## Tests

```sh
python -m unittest discover -s tests -v
```

Issues and improvements are welcome. If FolderProof saves you time, consider giving the repository a star.

MIT license.
