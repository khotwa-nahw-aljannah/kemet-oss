import json, os, re, subprocess, time, resource, unicodedata, sys

CLI = "/tmp/whisper.cpp/build/bin/whisper-cli"
FF = "/opt/instinct/media/bin/ffmpeg"
MODELS = {"tiny": "/tmp/whisper.cpp/models/ggml-tiny.bin",
          "base": "/tmp/whisper.cpp/models/ggml-base.bin",
          "small": "/tmp/whisper.cpp/models/ggml-small.bin"}
SAMPLE_FILE = "concat.json"
args = [a for a in sys.argv[1:] if not a.endswith(".json")]
for a in sys.argv[1:]:
    if a.endswith(".json"): SAMPLE_FILE = a

def norm(s):
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]", "", s)
    s = s.replace("\u0640", "")
    s = re.sub(r"[^\w\s\u0621-\u064A]", " ", s)
    s = re.sub(r"[أإآٱ]", "ا", s).replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", s).strip()

def wer(ref, hyp):
    r, h = norm(ref).split(), norm(hyp).split()
    d = [[0]*(len(h)+1) for _ in range(len(r)+1)]
    for i in range(len(r)+1): d[i][0] = i
    for j in range(len(h)+1): d[0][j] = j
    for i in range(1, len(r)+1):
        for j in range(1, len(h)+1):
            d[i][j] = min(d[i-1][j]+1, d[i][j-1]+1, d[i-1][j-1] + (r[i-1] != h[j-1]))
    return d[len(r)][len(h)], len(r)

raw = json.load(open(SAMPLE_FILE))
samples = raw if isinstance(raw, list) else [raw]
res = json.load(open("results.json")) if os.path.exists("results.json") else []
done = {(r["model"], r["file"]) for r in res}
for name in args:
    mp = MODELS[name]
    for s in samples:
        if (name, s["file"]) in done: continue
        wav = s["file"]
        before = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        t0 = time.time()
        p = subprocess.run([CLI, "-m", mp, "-f", wav, "-l", "ar", "-np", "-nt"], capture_output=True, text=True)
        el = time.time() - t0
        after = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        hyp = p.stdout.strip()
        errs, nref = wer(s["transcript"], hyp)
        row = {"model": name, "model_mb": round(os.path.getsize(mp)/1048576, 1), "file": s["file"],
               "dur": round(s["duration"], 2), "sec": round(el, 2), "rtf": round(el/s["duration"], 2),
               "peak_rss_mb": round(max(after, before)/1024, 1), "wer": round(errs/max(nref, 1)*100, 1),
               "ref_words": nref, "hyp": hyp, "ref": s["transcript"], "rc": p.returncode,
               "err": p.stderr[-400:] if p.returncode else ""}
        res.append(row)
        json.dump(res, open("results.json", "w"), ensure_ascii=False, indent=1)
        print(json.dumps({k: row[k] for k in ("model","dur","sec","rtf","peak_rss_mb","wer","ref_words")}, ensure_ascii=False), flush=True)
print("DONE", len(res))
