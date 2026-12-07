"""Put one paragraph's plain text (or a text file) on the Windows clipboard: python clip.py 57 | python clip.py file.txt"""
import json, subprocess, sys
from pathlib import Path
a = sys.argv[1]
if a.isdigit():
    P = {p["id"]: p for p in json.loads((Path(__file__).parent / "paras.json").read_text(encoding="utf-8"))}
    text = P[int(a)]["plain"]
else:
    text = Path(a).read_text(encoding="utf-8")
subprocess.run(["powershell", "-NoProfile", "-Command", "$input | Set-Clipboard"], input=text, text=True, encoding="utf-8")
print(len(text.split()), "words on clipboard")
