"""Run a pure test module without the DB fixtures (sandbox has no Postgres)."""
import asyncio, importlib.util, inspect, sys, traceback
path = sys.argv[1]
spec = importlib.util.spec_from_file_location("pure_test", path)
mod = importlib.util.module_from_spec(spec)
sys.path.insert(0, ".")
spec.loader.exec_module(mod)
passed = failed = skipped = 0
for name in sorted(dir(mod)):
    if not name.startswith("test_"):
        continue
    fn = getattr(mod, name)
    if not callable(fn):
        continue
    try:
        if inspect.iscoroutinefunction(fn):
            asyncio.run(fn())
        else:
            fn()
        passed += 1
    except TypeError as e:
        if "fixture" in str(e) or "argument" in str(e):
            skipped += 1
        else:
            failed += 1
            print("FAIL", name, "->", str(e)[:200])
    except Exception as e:
        failed += 1
        print("FAIL", name, "->", type(e).__name__, str(e)[:200])
print(f"{path}: passed {passed} failed {failed} skipped {skipped}")
