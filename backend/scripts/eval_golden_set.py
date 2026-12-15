"""Measure grounded Q&A against a "golden set" (spec §5.7, F4).

A golden set is a JSON file of questions whose right answers you know:

    {
      "questions": [
        {"q": "What is 3NF?", "file": "Lecture3.pdf", "page": 12},
        {"q": "Who painted the Mona Lisa?", "not_found": true}
      ]
    }

Run it against a running server (make dev):

    uv run python scripts/eval_golden_set.py golden.json [--base-url URL] [--course-id ID]

Targets from the spec: at least 85% of in-scope questions cite a correct page,
and at least 9 of 10 out-of-scope questions return "not found".
"""

import argparse
import json
import sys

import httpx


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("golden_file")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--course-id")
    args = parser.parse_args()

    with open(args.golden_file, encoding="utf-8") as f:
        questions = json.load(f)["questions"]

    in_scope = correct = out_scope = refused = 0
    with httpx.Client(base_url=args.base_url, timeout=120) as client:
        for item in questions:
            body = {"question": item["q"]}
            if args.course_id:
                body["course_id"] = args.course_id
            result = client.post("/api/v1/ask", json=body).json()
            if "error" in result:  # e.g. the AI provider was busy: count it as a fail
                result = {"status": "error", "citations": []}
            if item.get("not_found"):
                out_scope += 1
                ok = result["status"] == "not_found"
                refused += ok
            else:
                in_scope += 1
                ok = any(
                    c["file_name"] == item["file"]
                    and c["page_start"] <= item["page"] <= c["page_end"]
                    for c in result.get("citations", [])
                )
                correct += ok
            cited = ", ".join(
                f"{c['file_name']} p{c['page_start']}" for c in result.get("citations", [])
            )
            print(f"{'PASS' if ok else 'FAIL'}  {item['q'][:60]:60}  {result['status']:9}  {cited}")

    print()
    if in_scope:
        print(f"Correct page cited: {correct}/{in_scope} = {correct / in_scope:.0%} (target 85%)")
    if out_scope:
        print(f"Out-of-scope refused: {refused}/{out_scope} (target 9 of 10)")
    passed = (not in_scope or correct / in_scope >= 0.85) and (
        not out_scope or refused / out_scope >= 0.9
    )
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
