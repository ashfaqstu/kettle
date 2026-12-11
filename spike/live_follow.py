"""Gate 1 spike: a Python writer holds the store open; the relate CLI reads it with --read-only=live."""
import subprocess, time, os, shutil, sys
import relate

RELATE = os.path.expandvars(r"%LOCALAPPDATA%\Programs\relate\relate.exe")
path = os.path.join(os.path.dirname(__file__), "_live_store")
shutil.rmtree(path, ignore_errors=True)
w = relate.connect(path)
w.execute("CREATE (:Tick {i: 0})")
for i in range(1, 6):
    w.execute("CREATE (:Tick {i: $i})", {"i": i})
    time.sleep(0.3)
    out = subprocess.run([RELATE, "--read-only=live", "-d", path, "--json", "MATCH (t:Tick) RETURN count(t) AS n"],
                         capture_output=True, text=True, timeout=30)
    print(i, out.returncode, out.stdout.strip()[:200], out.stderr.strip()[:200])
w.close()
