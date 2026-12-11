import os, shutil, subprocess, time
from kettle.store import Store
from pathlib import Path

RELATE = os.path.expandvars(r"%LOCALAPPDATA%\Programs\relate\relate.exe")
p = Path(__file__).parent / "_diag_store"
shutil.rmtree(p, ignore_errors=True)
s = Store(p)


def seen(label):
    out = subprocess.run([RELATE, "--read-only=live", "-d", str(p), "--json", f"MATCH (n:{label}) RETURN count(n) AS n"],
                         capture_output=True, text=True)
    return out.stdout.split('"n":')[1].split("}")[0] if '"n":' in out.stdout else out.stderr[:200]


s.q("CREATE (:A {i: 1})")
print("autocommit write seen:", seen("A"))
s.call(lambda: s._conn.executemany("CREATE (:B {i: $i})", [{"i": 1}, {"i": 2}]))
print("executemany seen:", seen("B"))
s.tx([("CREATE (:C {i: 1})", {})])
print("tx write seen:", seen("C"))
s.q("CREATE (:D {i: 1})")
print("autocommit after tx seen:", seen("D"))
print("autocommit flag:", s.call(lambda: s._conn.autocommit))
s.close()
print("after close C:", seen("C"), "D:", seen("D"))
