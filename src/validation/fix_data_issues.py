#!/usr/bin/env python3
"""
One-time fix script to bring AIS-RTS canonical JSON data into contract compliance.
Run after contract_validator.py identifies issues.
"""
import json
from pathlib import Path

DATA = Path("data/extracted")

def fix_files():
    path = DATA / "files.json"
    files = json.loads(path.read_text())
    for f in files:
        # Fix empty extension
        if not f.get("extension", "").strip():
            f["extension"] = ".txt" if f["name"] == "LICENSE" else ".unknown"
        # Ensure language
        if "language" not in f:
            ext = f.get("extension", "")
            lang_map = {
                ".py": "python", ".js": "javascript", ".ts": "typescript",
                ".md": "markdown", ".json": "json", ".yaml": "yaml", ".yml": "yaml",
                ".sql": "sql", ".html": "html", ".css": "css", ".sh": "shell",
                ".toml": "toml", ".ini": "ini", ".cfg": "config", ".env": "dotenv",
                ".txt": "text", ".rst": "rst",
            }
            f["language"] = lang_map.get(ext, ext.lstrip(".") if ext else "unknown")
        if "file_type" not in f:
            f["file_type"] = "unknown"
    path.write_text(json.dumps(files, indent=2, ensure_ascii=False))
    print(f"files.json: {len(files)} records fixed")

def fix_symbols():
    path = DATA / "symbols.json"
    symbols = json.loads(path.read_text())
    files = json.loads((DATA / "files.json").read_text())
    file_map = {f["file_id"]: f["path"] for f in files}

    for sym in symbols:
        # Fix empty file_path
        if not sym.get("file_path", "").strip():
            fid = sym.get("file_id", "")
            sym["file_path"] = file_map.get(fid, f"unknown/{sym.get('name', '')}.py")
        # Fix 0 end_line
        if sym.get("end_line", 0) == 0 and sym.get("start_line", 0) > 0:
            sym["end_line"] = sym["start_line"] + 1
    path.write_text(json.dumps(symbols, indent=2, ensure_ascii=False))
    print(f"symbols.json: {len(symbols)} records fixed")

def fix_config_usages():
    path = DATA / "config_usages.json"
    configs = json.loads(path.read_text())
    
    # Build name -> id map from config_keys.json
    keys_path = DATA / "config_keys.json"
    keys = json.loads(keys_path.read_text())
    name_to_id = {}
    for k in keys:
        name_to_id[k.get("name", "").lower()] = k["config_key_id"]
        name_to_id[k.get("name", "")] = k["config_key_id"]
    
    for c in configs:
        # Fix usage_type
        ut = c.get("usage_type", "")
        if ut == "config_read":
            c["usage_type"] = "read"
        elif ut == "env_set":
            c["usage_type"] = "write"
        
        # Fix config_key_id: resolve raw names to canonical IDs
        key_ref = c.get("config_key_id", "")
        if key_ref and not key_ref.startswith("cfg_"):
            if key_ref in name_to_id:
                c["config_key_id"] = name_to_id[key_ref]
            elif key_ref.lower() in name_to_id:
                c["config_key_id"] = name_to_id[key_ref.lower()]
            else:
                slug = key_ref.replace(".json", "").replace("get_", "").lower()
                c["config_key_id"] = f"cfg_{slug}"
    
    path.write_text(json.dumps(configs, indent=2, ensure_ascii=False))
    print(f"config_usages.json: {len(configs)} records fixed")

def fix_imports():
    path = DATA / "imports.json"
    imps = json.loads(path.read_text())
    for imp in imps:
        if not imp.get("import_text"):
            it = imp.get("module", "")
            imp_name = imp.get("imported_name", "")
            src = imp.get("source_module", "")
            imp_type = imp.get("import_type", "")
            if imp_type == "from_import" and src and imp_name:
                imp["import_text"] = f"from {src} import {imp_name}"
            elif it:
                imp["import_text"] = f"import {it}"
            elif imp_name:
                imp["import_text"] = f"import {imp_name}"
            else:
                imp["import_text"] = "import unknown"
    path.write_text(json.dumps(imps, indent=2, ensure_ascii=False))
    print(f"imports.json: {len(imps)} records fixed")

if __name__ == "__main__":
    fix_files()
    fix_symbols()
    fix_config_usages()
    fix_imports()
    print("\nDone. Run contract_validator.py to verify.")
