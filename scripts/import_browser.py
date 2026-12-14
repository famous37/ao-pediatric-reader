#!/usr/bin/env python3
"""Verify and import the authorized browser-only RC, never editorial archives."""
import hashlib, json, shutil, stat, sys, zipfile
from pathlib import Path, PurePosixPath

PARTS = ["92c22ecfda18cba58f820eebab0931f8bc86174c73f9b11c36044b3e3e0d4fa6","f980d63a2d549585d927c3e465e24c6c943bea5776d0a7b7d0aee7aba2b56068","1c63229040996218e97e5981ed6cf75a92183e58037deb96dcc19083a14fd62e","a2a780f108046d7ab501d3a75e8fb6a94004fb5d6e8327829f8b3d8eba4cffce","30728b29fb852550a15eab4415199a085e05b47db6e95e6dc3d42f6f3c65d474","6e634107c4a921ca29a8d02ae988aea467795087db4c92322b181fbf1ecc8304","71833cba4e4a094037061d7472b8d47ceb6daf4f85ba5ff0e3ad72272c048b7a","00dc6f4774993f1d81858d685e4f1cfd59dc137012c2fe72bd320ed4821f659d","3dee5e8349cf6acc8b248a795754380db6da8488f17fdd1cce2a7116becf7774","6615e01f4d2bd6908a86a8c8fcf094cd146f8050646c8950ca7a5d42d618b2bc","7d77623c9644f970c01e5a8a78ccbd0fe4e47a7295462ba289da01a2923a8c5a","a2b279dc0a561e7872cb2b353495d7bf23890ce9e75495393daa05a96be48851","6738e9395e22a18052bac01f989777722841a63e400efbac9160b5e9289c833d","0e926930b89ac50186bbdd6c0e05fdd482af7a025ea2ded35395ac3f8708e3df","adfd76ad71e4191dbc58a54178d3f556b3845d0c3c0f11d8121b1924280f8414","f14f649b09ebb1009e997bc58e88c08fab82323e842901e0fc5b8b7b9e46bfb7"]
ARCHIVE = "f8c7cf4f316785effd5e338ab5fb977a0438d5a2649bad4b462809ee2134e6c4"
MANIFEST = "7818bccf85c1b7f755f1c80f93f83e9fd556187b5c5a41af0075eba53844db3e"
def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def main():
    source = Path(sys.argv[1])
    output = Path(sys.argv[2])
    assert not output.exists(), "Refusing to overwrite existing site"
    archive = source.parent / "browser-v85.zip"
    with archive.open("wb") as dst:
        for i, expected in enumerate(PARTS):
            name = f"ao-browser-v85.part-{i:02d}"
            matches = [p for p in source.rglob(name) if p.is_file() and not p.is_symlink()]
            assert len(matches) == 1, f"Part {i}: expected exactly one file, found {len(matches)}"
            p = matches[0]
            assert p.stat().st_size == (41943040 if i < 15 else 2100480), f"Part {i}: size mismatch"
            assert sha(p) == expected, f"Part {i}: SHA-256 mismatch"
            with p.open("rb") as src:
                shutil.copyfileobj(src, dst)
    assert archive.stat().st_size == 631246080 and sha(archive) == ARCHIVE
    with zipfile.ZipFile(archive) as z:
        raw = z.read("site-sha256.json")
        assert hashlib.sha256(raw).hexdigest() == MANIFEST
        manifest = json.loads(raw)
        assert len(manifest) == 7099
        assert len(z.namelist()) == 7100 and set(z.namelist()) == {"site/" + n for n in manifest} | {"site-sha256.json"}
        assert sum(n.endswith(".png") for n in manifest) == 4481
        assert sum(n.endswith(".svg") for n in manifest) == 616
        assert "index.html" in manifest and "ua/index.html" in manifest
        assert sum(x.file_size for x in z.infolist()) < 1000000000
        for n, expected in manifest.items():
            p = PurePosixPath(n)
            assert not p.is_absolute() and ".." not in p.parts and chr(92) not in n and ".git" not in p.parts
            assert p.suffix in {".html", ".css", ".js", ".png", ".svg"} or n == ".nojekyll"
            info = z.getinfo("site/" + n)
            assert not stat.S_ISLNK(info.external_attr >> 16)
            data = z.read(info)
            assert hashlib.sha256(data).hexdigest() == expected, n
            dest = output / n
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        assert {p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()} == set(manifest)
        assert all(sha(output / n) == h for n,h in manifest.items())
    (output.parent / "scripts" / "site-sha256.json").write_bytes(raw)
    print("Verified and extracted 7099 browser files, 4481 PNG, 616 SVG")
def verify_existing(output):
    raw = (output.parent / "scripts" / "site-sha256.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == MANIFEST
    manifest = json.loads(raw)
    assert len(manifest) == 7099
    assert {p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()} == set(manifest)
    # The original archive manifest remains immutable. This exact, reversible
    # editorial correction is documented in commit 3890db4 and its review note.
    # No other change is allowed, even within these three HTML files.
    corrected_esin = {
        "supplement/0506316871aaf5252b18.uk.html",
        "supplement/4c8b510a3aa029f63ad2.uk.html",
        "supplement/76aa85a56d9a8bc6f128.uk.html",
    }
    old_note = "<aside class=\"editorial-note\">Редакційна примітка: Перший альтернативний опис рисунка в оригіналі стосується метафізарного перелому дистального відділу стегнової кістки, хоча стаття присвячена плечовій кістці. Оригінальний опис перекладено без підміни; відповідність рисунка потребує клінічної перевірки.</aside>".encode("utf-8")
    close = b"</main>"
    reviewed = 0
    for n,h in manifest.items():
        p = output/n
        assert not p.is_symlink(), f"Unexpected symbolic link: {n}"
        if sha(p) == h:
            continue
        assert n in corrected_esin, f"Unexpected SHA-256 mismatch: {n}"
        data = p.read_bytes()
        assert data.count(close) == 1 and old_note not in data, f"Invalid reviewed ESIN change: {n}"
        restored = data.replace(close, old_note + close, 1)
        assert hashlib.sha256(restored).hexdigest() == h, f"Additional changes in reviewed ESIN article: {n}"
        reviewed += 1
    print(f"Verified existing complete site; {reviewed} exact documented ESIN corrections")
if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--verify":
        verify_existing(Path(sys.argv[2]))
    else:
        main()
