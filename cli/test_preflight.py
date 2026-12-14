import pathlib, tempfile, unittest
from preflight import check

def pkg(src, path="gno.land/r/demo/app"):
    d = pathlib.Path(tempfile.mkdtemp())
    (d / "gnomod.toml").write_text(f'module = "{path}"\ngno = "0.9"\n')
    (d / "app.gno").write_text(src)
    return d

class T(unittest.TestCase):
    def test_clean(self):
        r = check(pkg('package app\n\nfunc Render(p string) string { return "go func( chan" }\n'))
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["warnings"], ["no tests"])
    def test_bad(self):
        r = check(pkg('package app\n\nimport (\n\t"os"\n)\n\nfunc F() { go func() {}() }\n', "bad/path"))
        self.assertEqual(len(r["errors"]), 3)
    def test_hash_changes(self):
        self.assertNotEqual(check(pkg("package app\n"))["hash"], check(pkg("package app\n\n"))["hash"])

unittest.main()
