"""KEMET eval harness: يشغّل مهام حقيقية على طبقة الأدوات ويسجّل pass/fail.

الاستخدام:  PYTHONPATH=. python evals/run_eval.py [--json out.json] [--md docs/EVAL.md]
"""
import argparse, asyncio, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import tool_intent  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


class FakeModel:
    """موديل وهمي لاختبار الهارنس نفسه — مش بينفّذ أي طلب شبكة."""

    name = "fake"

    async def complete(self, turns):
        return "جواب تجريبي: covalent electrons 7 40 44 ميتوكوندريا البناء الضوئي تشبيه يذهبوا doesn't has have 2H2"

    async def stream(self, turns):
        yield "جواب تجريبي"


async def _provider(fake: bool = False):
    """أول مزوّد شغال من السجل (حتى لو بلا مفتاح)، وإلا مفيش."""
    if fake:
        return FakeModel()
    try:
        from app import model_registry

        chain = model_registry.usable()
        if not chain:
            return None
        return model_registry.build(chain[0])
    except Exception:  # noqa: BLE001 — مفيش مزوّد: المهام دي تفضل غير مقاسة
        return None


def norm(s):
    return re.sub(r"[,\u066c\s]", "", str(s)).replace("٫", ".")


async def run_task(task, provider=None):
    exp = task["expect"]
    res = {"id": task["id"], "cat": task["cat"], "prompt": task["prompt"]}
    if exp.get("model_needed"):
        if provider is None:
            res.update(status="unmeasured",
                       detail="محتاج موديل — مفيش مفتاح مضبوط دلوقتي")
            return res
        try:
            answer = await provider.complete([{"role": "user", "text": task["prompt"]}])
        except Exception as exc:  # noqa: BLE001
            res.update(status="fail", detail=f"provider error: {type(exc).__name__}")
            return res
        answer = (answer or "").strip()
        if not answer:
            res.update(status="fail", detail="رد فاضي من الموديل")
            return res
        wanted = exp.get("contains_any")
        if wanted:
            ok = any(word.lower() in answer.lower() for word in wanted)
            res.update(status="pass" if ok else "fail",
                       detail=f"متوقع أحد: {wanted} | {answer[:100]}")
            return res
        ok = len(answer) >= 10
        res.update(status="pass" if ok else "fail", detail=answer[:100])
        return res
    try:
        picked = tool_intent.detect(task["prompt"])
    except Exception as exc:  # noqa: BLE001
        res.update(status="fail", detail=f"detect error: {exc}")
        return res
    want_tool = exp.get("tool")
    got_tool = picked[0] if picked else None
    if got_tool != want_tool:
        res.update(status="fail", detail=f"tool {got_tool!r} != {want_tool!r}")
        return res
    if not got_tool:
        res.update(status="pass", detail="مفيش أداة — صح")
        return res
    try:
        out = await tool_intent.handle(task["prompt"])
    except Exception as exc:  # noqa: BLE001
        res.update(status="fail", detail=f"handle error: {exc}")
        return res
    text = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
    if exp.get("value") is not None:
        if norm(exp["value"]) in norm(text):
            res.update(status="pass", detail=text[:90])
        else:
            res.update(status="fail", detail=f"expected {exp['value']} in: {text[:120]}")
        return res
    if exp.get("contains"):
        ok = exp["contains"] in text
        res.update(status="pass" if ok else "fail", detail=text[:110])
        return res
    if exp.get("min_results") is not None:
        n = len(re.findall(r"https?://", text))
        ok = n >= exp["min_results"]
        res.update(status="pass" if ok else "fail", detail=f"{n} روابط | {text[:90]}")
        return res
    if exp.get("honest_empty"):
        ok = ("مفيش" in text) or len(re.findall(r"https?://", text)) >= 1
        res.update(status="pass" if ok else "fail", detail=text[:110])
        return res
    res.update(status="pass" if text.strip() else "fail", detail=text[:90])
    return res


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=os.path.join(HERE, "last_run.json"))
    ap.add_argument("--md")
    ap.add_argument("--fake-model", action="store_true",
                    help="اختبار الهارنس نفسه بموديل وهمي (بلا شبكة)")
    ap.add_argument("--only-model", action="store_true",
                    help="مهام الموديل بس (أسرع قياس للجودة)")
    ap.add_argument("--only-tools", action="store_true",
                    help="مهام طبقة الأدوات بس (بلا شبكة، سريعة)")
    ap.add_argument("--sample", type=int, default=0,
                    help="أول N مهمة موديل بترتيب الـid — عيّنة ثابتة للمقارنة قبل/بعد")
    args = ap.parse_args()
    tasks = json.load(open(os.path.join(HERE, "tasks.json"), encoding="utf-8"))["tasks"]
    if args.only_tools:
        tasks = [t for t in tasks if not t["expect"].get("model_needed")]
    if args.only_model:
        tasks = [t for t in tasks if t["expect"].get("model_needed")]
    if args.sample:
        tasks = sorted(tasks, key=lambda t: t["id"])[:args.sample]
    provider = await _provider(args.fake_model)
    results = []
    for index, task in enumerate(tasks, start=1):
        one = await run_task(task, provider)
        if task["expect"].get("model_needed") and provider is not None:
            # الخدمة المجانية بلا مفتاح: طلب واحد في المرة. فاصل صغير بين
            # المهام بيقلل الـ429 وبيخلي القياس يعكس جودة الموديل مش زحمة.
            await asyncio.sleep(3.0)
        results.append(one)
        # طباعة وكتابة تدريجية: لو الجولة اتقطعت، النتيجة الجزئية بتفضل موجودة
        print(("PASS " if one["status"] == "pass" else
               "FAIL " if one["status"] == "fail" else "SKIP ") + one["id"],
              flush=True)
        json.dump({"partial": True, "results": results},
                  open(args.json, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    cats = {}
    for r in results:
        c = cats.setdefault(r["cat"], {"pass": 0, "fail": 0, "unmeasured": 0})
        c[r["status"]] += 1
    provider_failures = [r for r in results
                         if r["status"] == "fail" and str(r.get("detail", "")).startswith("provider error")]
    total = {"pass": sum(1 for r in results if r["status"] == "pass"),
             "fail": sum(1 for r in results if r["status"] == "fail"),
             "unmeasured": sum(1 for r in results if r["status"] == "unmeasured")}
    measured = total["pass"] + total["fail"]
    report = {"total": total, "measured": measured,
              "provider_failures": len(provider_failures),
              "provider_failure_ids": [r["id"] for r in provider_failures],
              "wrong_answers": sum(1 for r in results
                                   if r["status"] == "fail" and r not in provider_failures),
              "model": getattr(provider, "name", "") if provider else "",
              "score": round(100.0 * total["pass"] / measured, 1) if measured else 0.0,
              "by_category": cats, "results": results}
    json.dump(report, open(args.json, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps({k: report[k] for k in ("total", "measured", "score",
                                             "provider_failures", "wrong_answers",
                                             "by_category")},
                     ensure_ascii=False, indent=2))
    for r in results:
        if r["status"] == "fail":
            print("FAIL", r["id"], r["prompt"], "→", r["detail"])
    if args.md:
        write_md(args.md, report)
    return report


def write_md(path, rep):
    lines = ["# KEMET — قياس القدرة (Eval)", "",
             "القياس ده على **طبقة الأدوات الحقيقية** (`tool_intent` + `tool_executor`): هل كيميت بيفهم الطلب ويختار الأداة الصح ويرجّع جواب صح؟", "",
             f"- إجمالي المهام: **{sum(rep['total'].values())}**",
             f"- مقاسة: **{rep['measured']}** · نجحت: **{rep['total']['pass']}** · فشلت: **{rep['total']['fail']}**",
             f"- **النسبة: {rep['score']}%**",
             f"- محتاجة موديل (مش مقاسة هنا): **{rep['total']['unmeasured']}**", "",
             "## بالفئة", "", "| الفئة | نجح | فشل | مش مقاسة |", "| --- | --- | --- | --- |"]
    for cat, c in sorted(rep["by_category"].items()):
        lines.append(f"| {cat} | {c['pass']} | {c['fail']} | {c['unmeasured']} |")
    lines += ["", "## المهام اللي فشلت", ""]
    fails = [r for r in rep["results"] if r["status"] == "fail"]
    if not fails:
        lines.append("مفيش فشل في المقاس.")
    for r in fails:
        lines.append(f"- `{r['id']}` {r['prompt']} → {r['detail']}")
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    asyncio.run(main())
