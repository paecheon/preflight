#!/usr/bin/env python3
"""Preflight: checks a Gno package before a permanent mainnet deploy.
Heuristic checks only. A pass is NOT a security audit."""
import argparse, base64, hashlib, json, pathlib, re, sys, urllib.request

PATH_RE = re.compile(r"^gno\.land/([rp])/([a-z0-9_]+)((?:/[a-z0-9_]+)+)$")
BAD_STDLIB = {"os", "os/exec", "net", "net/http", "fmt", "reflect", "sync", "unsafe"}
DEPOSIT_PER_BYTE = 100  # ugnot

def strip(src):
    """Blank out comments and string literals so keyword checks don't misfire."""
    return re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|`[^`]*`',
                  lambda m: '""' if m[0][0] in '"`' else " ", src, flags=re.S)

def imports(src):
    out = []
    for block, single in re.findall(r'^import\s*(?:\((.*?)\)|(?:[\w.]+\s+)?("[^"]+"))', src, re.M | re.S):
        out += re.findall(r'"([^"]+)"', re.sub(r"//[^\n]*", "", block or single))
    return out

def exists(rpc, pkgpath):
    body = {"jsonrpc": "2.0", "id": 1, "method": "abci_query", "params": {
        "path": "vm/qfile", "data": base64.b64encode(pkgpath.encode()).decode(),
        "height": "0", "prove": False}}
    req = urllib.request.Request(rpc, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        base = json.load(r)["result"]["response"]["ResponseBase"]
    return not base.get("Error") and bool(base.get("Data"))

def source_hash(files):
    h = hashlib.sha256()
    for f in sorted(files, key=lambda p: p.name):
        data = f.read_bytes()
        h.update(f"{f.name}\0{len(data)}\0".encode() + data)
    return h.hexdigest()

def check(directory, rpc=None):
    d = pathlib.Path(directory)
    errors, warnings = [], []
    gno = sorted(d.glob("*.gno"))
    code = [f for f in gno if not f.name.endswith(("_test.gno", "_filetest.gno"))]
    mod = d / "gnomod.toml"
    text = mod.read_text() if mod.exists() else ""
    m = re.search(r'^\s*module\s*=\s*"([^"]+)"', text, re.M)
    path = m[1] if m else ""
    pm = PATH_RE.match(path)
    if not pm:
        errors.append(f"gnomod.toml: missing or invalid module path: {path!r}")
    if not code:
        errors.append("no .gno source files")
    names = set()
    for f in gno:
        src = f.read_text()
        clean = strip(src)
        pkg = re.search(r"^package\s+(\w+)", clean, re.M)
        if f in code and pkg:
            names.add(pkg[1])
        for imp in imports(src):
            if imp in BAD_STDLIB:
                errors.append(f"{f.name}: import {imp!r} is not available on chain")
            elif imp.startswith("gno.land/") and rpc and f in code:
                try:
                    if not exists(rpc, imp):
                        errors.append(f"{f.name}: {imp} not found on target chain")
                except Exception as e:
                    warnings.append(f"could not check {imp}: {e}")
        if f not in code:
            continue
        if re.search(r"(^|[;{]\s*)go\s+[\w.]+\(|\bgo\s+func\b|\bchan\b|\bselect\s*\{", clean, re.M):
            errors.append(f"{f.name}: goroutines and channels are not supported")
        if "OriginCaller(" in clean:
            warnings.append(f"{f.name}: OriginCaller() is the tx signer, not the caller; unsafe for permissions")
        if re.search(r"^var\s+[A-Z]\w*", clean, re.M):
            warnings.append(f"{f.name}: exported package variable; check other code can't misuse it")
    if len(names) > 1:
        errors.append(f"several package names: {sorted(names)}")
    elif names and pm:
        parts = path.split("/")
        last = parts[-2] if re.fullmatch(r"v\d+", parts[-1]) else parts[-1]
        if last not in names:
            warnings.append(f"package name {names.pop()!r} differs from path element {last!r}")
    if len(gno) == len(code):
        warnings.append("no tests")
    if pm and pm[1] == "r" and not any(re.search(r"^func\s+Render\(", strip(f.read_text()), re.M) for f in code):
        warnings.append("realm has no Render(); its gnoweb page will be empty")
    if rpc and pm:
        try:
            if exists(rpc, path):
                errors.append(f"{path} is already taken on the target chain")
        except Exception as e:
            warnings.append(f"could not check whether the path is free: {e}")
    size = sum(f.stat().st_size for f in gno) + len(text.encode())
    return {"path": path, "errors": errors, "warnings": warnings,
            "hash": source_hash(gno), "deposit_ugnot": size * DEPOSIT_PER_BYTE}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("directory")
    ap.add_argument("--rpc", help="e.g. https://rpc.gno.land:443")
    a = ap.parse_args()
    r = check(a.directory, a.rpc)
    for e in r["errors"]: print("FAIL ", e)
    for w in r["warnings"]: print("WARN ", w)
    if not a.rpc: print("NOTE  no --rpc: imports and path availability not checked")
    print(f"\n{r['path']}\nsource hash: {r['hash']}")
    print(f"rough storage deposit: {r['deposit_ugnot']/1e6:.3f} GNOT (source size only; state adds more)")
    print(f"report args: {r['path']} {r['hash']} {len(r['errors'])} {len(r['warnings'])}")
    sys.exit(1 if r["errors"] else 0)

if __name__ == "__main__":
    main()
