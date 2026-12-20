import runpy
import sys
import time

import sources as S

STEPS = ["map", "shapes", "live", "designs", "scores", "base", "pres", "eda"]


def main():
    todo = sys.argv[1:] or STEPS
    print(S.describe(), flush=True)
    S.DATA.mkdir(parents=True, exist_ok=True)
    S.join_parts()
    for step in STEPS:
        if step not in todo:
            continue
        t = time.time()
        print(f"== {step}", flush=True)
        if step == "eda":
            S.build_panels()
        path = str(S.BUILD / f"build_{step}.py")
        sys.argv = [path]
        runpy.run_path(path, run_name="__main__")
        print(f"== {step} done in {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    main()
