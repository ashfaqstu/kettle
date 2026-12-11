"""python -m kettle <command>

  setup   download the real CASAS data (236 MB, once) and build the Relate store if it is missing
  demo    start Kettle and open the demo in your browser (http://127.0.0.1:8780)
  bench   re-run the benchmark on all 464 evaluated real days (writes bench/results.json)
  build   rebuild data/home from the real data
"""
import sys
import threading
import time
import webbrowser

from .data import RAW_ZIP, ROOT, download


def setup(full: bool = False):
    """The demo needs nothing extra: the store (data/home) and the 31-day replay window are committed.
    `setup --full` downloads the whole real home (236 MB) to re-run the benchmark and rebuild the store."""
    from .data import SUBSET
    if full or not SUBSET.exists():
        if not RAW_ZIP.exists():
            print("Downloading CASAS labeled free-living data from Zenodo (236 MB, CC BY 4.0)...", flush=True)
            download()
    if not (ROOT / "data" / "home").exists():
        from . import build
        build.main()
    print("Ready.")


def lan_ip() -> str:
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def demo(port: int = 8780, lan: bool = False, open_browser: bool = True):
    setup()
    import uvicorn
    url = f"http://127.0.0.1:{port}"
    if open_browser:
        threading.Thread(target=lambda: (time.sleep(6), webbrowser.open(url)), daemon=True).start()
    print(f"Kettle is starting at {url}  (Ctrl+C to stop)", flush=True)
    if lan:
        print(f"Family phones on the same Wi-Fi: http://{lan_ip()}:{port}/phone/rahim  (and /phone/mum, /phone/nadia, /phone/sara)",
              flush=True)
    uvicorn.run("kettle.server:app", host="0.0.0.0" if lan else "127.0.0.1", port=port, log_level="warning")


def main(argv=None):
    argv = argv or sys.argv[1:]
    cmd = argv[0] if argv else "demo"
    if cmd == "setup":
        setup(full="--full" in argv)
    elif cmd in ("demo", "start"):
        demo(lan="--lan" in argv, open_browser="--no-browser" not in argv)
    elif cmd == "bench":
        if not RAW_ZIP.exists():
            download()
        from . import bench
        bench.main()
    elif cmd == "build":
        from . import build
        build.main()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
