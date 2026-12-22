from __future__ import annotations

import asyncio
import json
import statistics
import sys
from pathlib import Path

from app.core.pipeline import run_audit
from app.schemas import DeclaredPolicyForm

ROOT_DIR = Path(__file__).resolve().parent.parent
GOLDEN_SET_PATH = ROOT_DIR / "synthetic_data" / "golden_set.json"


async def run_benchmark() -> int:
    cases = json.loads(GOLDEN_SET_PATH.read_text(encoding="utf-8"))

    # Warm-up run so cold model load does not skew latency metrics
    first = cases[0]
    warmup = await run_audit(
        (ROOT_DIR / first["front_image"]).read_bytes(),
        (ROOT_DIR / first["back_image"]).read_bytes(),
        DeclaredPolicyForm(**first["declared_form"]),
    )
    print(f"Warm-up ({first['case_id']}): total={warmup.timing.total_ms:.0f}ms (vlm={warmup.timing.vlm_ms:.0f}ms)\n")

    header = f"{'CASE ID':<30} {'VERDICT':<16} {'EXPECTED':<16} {'VLM(ms)':>9} {'TOTAL(ms)':>10} {'STATUS':>8}"
    print(header)
    print("-" * len(header))

    passed = 0
    vlm_times: list[float] = []
    total_times: list[float] = []
    failures: list[str] = []

    for case in cases:
        front_bytes = (ROOT_DIR / case["front_image"]).read_bytes()
        back_bytes = (ROOT_DIR / case["back_image"]).read_bytes()
        form = DeclaredPolicyForm(**case["declared_form"])
        res = await run_audit(front_bytes, back_bytes, form)

        expected_verdict = case["expected_verdict"]
        expected_codes = set(case["expected_error_codes"])
        actual_codes = {d.code for d in res.discrepancies}

        ok = (res.verdict == expected_verdict) and (actual_codes == expected_codes)
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        else:
            failures.append(
                f"{case['case_id']}: expected verdict={expected_verdict} codes={sorted(expected_codes)} "
                f"| got verdict={res.verdict} codes={sorted(actual_codes)} "
                f"| card={res.extracted_card.model_dump()}"
            )

        vlm_times.append(res.timing.vlm_ms)
        total_times.append(res.timing.total_ms)
        print(
            f"{case['case_id']:<30} {res.verdict:<16} {expected_verdict:<16} "
            f"{res.timing.vlm_ms:>9.1f} {res.timing.total_ms:>10.1f} {status:>8}"
        )

    print("-" * len(header))
    print(
        f"Accuracy: {passed}/{len(cases)} ({passed / len(cases) * 100:.1f}%) | "
        f"VLM avg={statistics.mean(vlm_times):.1f}ms, median={statistics.median(vlm_times):.1f}ms, "
        f"max={max(vlm_times):.1f}ms | Total avg={statistics.mean(total_times):.1f}ms"
    )

    if failures:
        print("\nFailure details:")
        for line in failures:
            print(f"  - {line}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(run_benchmark()))
