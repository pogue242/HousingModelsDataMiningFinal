"""Download the NYC DOF final assessment roll files (FY2009-FY2027) into raw/.

The file list is scraped from the archive page and the current assessments page.
Each download is checked against the server's Content-Length and opened as a zip.
Files already in raw/ that pass the checks are skipped, so the script can be rerun.
Run from this folder: python3 fetch_rolls.py
"""
import re, sys, time, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PAGES = ["https://www.nyc.gov/site/finance/property/property-assessment-roll-archives.page",
         "https://www.nyc.gov/site/finance/property/property-assessments.page"]
HOST = "https://www.nyc.gov"
UA = {"User-Agent": "Mozilla/5.0"}
RAW = Path("raw")


def fetch(url, timeout=600):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout)


def ok(path, size):
    if not path.exists() or path.stat().st_size != size:
        return False
    try:
        with zipfile.ZipFile(path) as z:
            return z.testzip() is None
    except zipfile.BadZipFile:
        return False


def download(href):
    path = RAW / href.split("/")[-1]
    for t in range(5):
        try:
            with fetch(HOST + href) as r:
                size = int(r.headers["Content-Length"])
                if ok(path, size):
                    return f"skip {path.name}"
                path.write_bytes(r.read())
            if ok(path, size):
                return f"OK {path.name} {size:,} bytes"
            print(f"retry {path.name}: bad size or zip", flush=True)
        except Exception as e:
            print(f"retry {path.name}: {e}", flush=True)
        time.sleep(15 * (t + 1))
    return f"FAILED {path.name}"


def main():
    RAW.mkdir(exist_ok=True)
    hrefs = sorted({h for p in PAGES for h in re.findall(r'href="(/assets/finance/downloads/tar/[^"]+\.(?:zip|xlsx|pdf))"',
                                                          fetch(p).read().decode("utf-8", "replace"))})
    zips = [h for h in hrefs if h.endswith(".zip")]
    for h in hrefs:  # layout docs
        if not h.endswith(".zip"):
            (RAW / h.split("/")[-1]).write_bytes(fetch(HOST + h).read())
    print(f"{len(zips)} zip files", flush=True)
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(download, zips))
    print("\n".join(res))
    bad = [r for r in res if r.startswith("FAILED")]
    print("DONE" if not bad else f"{len(bad)} FAILED")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
