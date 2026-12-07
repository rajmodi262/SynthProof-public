"""Download the top-N selected arXiv PDFs and extract their text with pdftotext.

    python corpus_nov23_fetch.py 150
Writes corpus_2026-11-23/pdf/<id>.pdf and txt/<id>.txt; skips files that already exist; one
request every 3 s (arXiv's crawl guidance). Logs failures to fetch_log.json.
"""
import json, subprocess, sys, time, urllib.request
from pathlib import Path

C = Path(__file__).resolve().parents[1] / "corpus_2026-11-23"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 150
(C / "pdf").mkdir(exist_ok=True)
(C / "txt").mkdir(exist_ok=True)
sel = json.loads((C / "selected.json").read_text(encoding="utf-8"))[:N]
log = {}
for i, p in enumerate(sel, 1):
    aid = p["arxiv"]
    pdf, txt = C / "pdf" / f"{aid}.pdf", C / "txt" / f"{aid}.txt"
    if not pdf.exists():
        try:
            req = urllib.request.Request(f"https://arxiv.org/pdf/{aid}",
                                         headers={"User-Agent": "literature-survey-script/1.0"})
            data = urllib.request.urlopen(req, timeout=60).read()
            if not data.startswith(b"%PDF"):
                raise ValueError("not a PDF")
            pdf.write_bytes(data)
        except Exception as e:  # noqa: BLE001
            log[aid] = f"download: {e}"
            print(i, aid, "FAIL", e, flush=True)
            time.sleep(3)
            continue
        time.sleep(3)
    if not txt.exists():
        r = subprocess.run(["pdftotext", "-enc", "UTF-8", str(pdf), str(txt)], capture_output=True)
        if r.returncode:
            log[aid] = f"pdftotext: {r.stderr[:200]!r}"
    print(i, aid, "ok", flush=True)
(C / "fetch_log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
print("done", N - len(log), "of", N)
