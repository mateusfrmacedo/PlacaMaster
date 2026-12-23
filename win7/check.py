"""Check normal and delay-loaded dependencies in the packaged Windows binaries."""

from pathlib import Path
import pefile

root = Path("dist/PlacaMaster-Win7-x64")
assert (root / "python38.dll").exists()
count = 0
for path in root.rglob("*"):
    if path.suffix.lower() not in (".dll", ".pyd", ".exe"):
        continue
    with pefile.PE(str(path), fast_load=True) as binary:
        binary.parse_data_directories(directories=[1, 13])
        for table in ("DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT"):
            for entry in getattr(binary, table, []):
                if entry.dll.lower().startswith(b"api-ms-win-core-path-"):
                    raise RuntimeError(f"{path}: {entry.dll}")
        count += 1
print("Binários verificados:", count)
