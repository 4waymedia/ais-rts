import json
import kuzu
import shutil
from pathlib import Path

data_root = Path('data')

# Test loading files.json
path = data_root / "extracted" / "files.json"
if path.exists():
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    print(f'files.json: {len(data) if isinstance(data, list) else "dict"} records')
    if isinstance(data, list) and data:
        print(f'First record keys: {list(data[0].keys())}')
        print(f'First record file_id: {data[0].get("file_id", "MISSING")}')
else:
    print('files.json not found')

# Test loading folders.json
path = data_root / "extracted" / "folders.json"
if path.exists():
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    print(f'folders.json: {len(data) if isinstance(data, list) else "dict"} records')
    if isinstance(data, list) and data:
        print(f'First record keys: {list(data[0].keys())}')
else:
    print('folders.json not found')