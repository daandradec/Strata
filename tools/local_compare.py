"""Local fork: compare Strata models on the same answer-checked tasks and a ~100K-token needle (OpenAI API).

Run one model at a time on the same port (the server must already be running):
    terminal\\.venv\\Scripts\\python.exe tools\\local_compare.py --url http://127.0.0.1:38181 --label qwen4-balanced \\
        --out E:\\Strata-data\\bench\\quality-qwen4-balanced.json

Every task has an automatic check (an exact answer, hidden unit tests run on the returned code, a tool call, or JSON),
so two models are compared on pass/fail, not on taste. Thinking is on for the tasks (the way the model is used) and off
for the needle (a retrieval check, timed). Speed lives in tools/strata_bench.py; this script adds correctness and the
long context.
"""
import argparse
import json
import random
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

SAMPLING = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "seed": 1234}


def chat(url, messages, max_tokens, think=True, tools=None, timeout=3600):
    body = {"model": "local", "messages": messages, "max_tokens": max_tokens, **SAMPLING}
    if not think:
        body["reasoning_effort"] = "none"
        body["chat_template_kwargs"] = {"enable_thinking": False}
    if tools:
        body["tools"] = tools
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read())
    data["_seconds"] = time.perf_counter() - start
    return data


def code_block(text):
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    return max(blocks, key=len) if blocks else text


def run_tests(code, tests):
    with tempfile.TemporaryDirectory(prefix="strata-compare-") as tmp:
        path = Path(tmp) / "candidate.py"
        path.write_text(code + "\n\n" + tests + "\nprint('ALL_TESTS_PASSED')\n", encoding="utf-8")
        try:
            out = subprocess.run([sys.executable, "-I", str(path)], capture_output=True, text=True, timeout=30, cwd=tmp)
        except subprocess.TimeoutExpired:
            return False, "timeout"
        return "ALL_TESTS_PASSED" in out.stdout, (out.stderr or out.stdout)[-300:]


def answer_check(expected):
    def check(msg):
        text = (msg.get("content") or "").replace(",", "")
        tail = text.strip()[-400:]
        return re.search(r"(?<![\d/])" + re.escape(expected) + r"(?![\d/])", tail) is not None, tail[-120:]
    return check


def code_check(tests):
    return lambda msg: run_tests(code_block(msg.get("content") or ""), tests)


def tool_check(msg):
    calls = msg.get("tool_calls") or []
    if len(calls) != 1 or calls[0].get("function", {}).get("name") != "get_weather":
        return False, f"tool_calls={calls!r}"[:200]
    try:
        args = json.loads(calls[0]["function"]["arguments"])
    except (ValueError, KeyError):
        return False, "arguments are not JSON"
    ok = "bogot" in str(args.get("city", "")).lower() and str(args.get("unit", "")).lower() == "celsius"
    return ok, json.dumps(args, ensure_ascii=False)


def json_check(msg):
    text = (msg.get("content") or "").strip()
    try:
        obj = json.loads(text)
    except ValueError:
        return False, "not pure JSON: " + text[:120]
    ok = isinstance(obj, dict) and set(obj) == {"name", "year"} and "armstrong" in str(obj["name"]).lower() \
        and obj["year"] == 1969
    return ok, text[:120]


def exact_word(word):
    def check(msg):
        text = (msg.get("content") or "").strip().strip(".").strip()
        return text.lower() == word.lower(), text[:80]
    return check


CODE = "Answer with one Python code block that defines the function, and nothing else is required.\n"
TASKS = [
    ("math-inclusion", "How many positive integers n <= 1000 are divisible by 3 or by 5, but not by 15? "
     "End your answer with the number alone on the last line.", answer_check("401")),
    ("probability", "Two fair six-sided dice are rolled. What is the probability that the sum is 7 or 11? "
     "Give the answer as a reduced fraction alone on the last line.", answer_check("2/9")),
    ("logic-ages", "Ana is twice as old as Ben. In 10 years Ana will be 1.5 times as old as Ben. How old is Ana now? "
     "End with the number alone on the last line.", answer_check("20")),
    ("code-ipv4", CODE + "Write `is_valid_ipv4(s: str) -> bool`: four decimal octets 0-255 separated by dots, no "
     "leading zeros except '0' itself, no spaces or signs.",
     code_check("assert is_valid_ipv4('192.168.0.1')\nassert is_valid_ipv4('0.0.0.0')\n"
                "assert not is_valid_ipv4('256.1.1.1')\nassert not is_valid_ipv4('01.2.3.4')\n"
                "assert not is_valid_ipv4('1.2.3')\nassert not is_valid_ipv4('1.2.3.4.5')\n"
                "assert not is_valid_ipv4(' 1.2.3.4')\nassert not is_valid_ipv4('1.2.-3.4')\n"
                "assert not is_valid_ipv4('a.b.c.d')\nassert is_valid_ipv4('255.255.255.255')")),
    ("code-intervals", CODE + "Write `merge_intervals(intervals: list[list[int]]) -> list[list[int]]` that merges "
     "overlapping or touching closed intervals and returns them sorted by start.",
     code_check("assert merge_intervals([[1,3],[2,6],[8,10],[15,18]]) == [[1,6],[8,10],[15,18]]\n"
                "assert merge_intervals([[1,4],[4,5]]) == [[1,5]]\nassert merge_intervals([]) == []\n"
                "assert merge_intervals([[5,7],[1,2],[2,3]]) == [[1,3],[5,7]]\n"
                "assert merge_intervals([[1,10],[2,3]]) == [[1,10]]")),
    ("code-bugfix", CODE + "This function should return the index of `target` in the sorted list `a`, or -1, but it "
     "has bugs. Return the corrected `binary_search`:\n```python\ndef binary_search(a, target):\n    lo, hi = 0, len(a)\n"
     "    while lo < hi:\n        mid = (lo + hi) // 2\n        if a[mid] < target:\n            lo = mid\n"
     "        elif a[mid] > target:\n            hi = mid - 1\n        else:\n            return mid\n    return -1\n```",
     code_check("import random\nfor n in range(0, 40):\n    a = sorted(random.sample(range(-100, 100), n))\n"
                "    for t in range(-101, 101):\n        r = binary_search(a, t)\n"
                "        assert (r == -1 and t not in a) or (0 <= r < len(a) and a[r] == t), (a, t, r)")),
    ("code-roman", CODE + "Write `roman_to_int(s: str) -> int` for valid Roman numerals from I to MMMCMXCIX.",
     code_check("assert roman_to_int('III') == 3\nassert roman_to_int('LVIII') == 58\n"
                "assert roman_to_int('MCMXCIV') == 1994\nassert roman_to_int('MMMCMXCIX') == 3999\n"
                "assert roman_to_int('XLIX') == 49")),
    ("code-toposort", CODE + "Write `topo_sort(graph: dict[str, list[str]]) -> list[str]` where graph maps a node to "
     "the nodes that must come AFTER it. Nodes that only appear as targets are included. Raise ValueError on a cycle. "
     "Any valid order is accepted.",
     code_check("def ok(g, order):\n    pos = {n: i for i, n in enumerate(order)}\n"
                "    nodes = set(g) | {m for v in g.values() for m in v}\n"
                "    assert set(order) == nodes and len(order) == len(nodes)\n"
                "    assert all(pos[a] < pos[b] for a in g for b in g[a])\n"
                "ok({'a': ['b', 'c'], 'b': ['d'], 'c': ['d']}, topo_sort({'a': ['b', 'c'], 'b': ['d'], 'c': ['d']}))\n"
                "ok({}, topo_sort({}))\nok({'x': []}, topo_sort({'x': []}))\n"
                "try:\n    topo_sort({'a': ['b'], 'b': ['a']})\n    raise AssertionError('no cycle error')\n"
                "except ValueError:\n    pass")),
    ("tool-call", "What's the weather in Bogotá right now? Use celsius.", tool_check),
    ("json-only", "Reply with only a JSON object (no prose, no code fence) with exactly the keys \"name\" (string) and "
     "\"year\" (integer): the first person to walk on the Moon and the year it happened.", json_check),
    ("spanish-exact", "¿Cuál es la capital de Australia? Responde solo con el nombre de la ciudad, sin nada más.",
     exact_word("Canberra")),
]
WEATHER_TOOL = [{"type": "function", "function": {
    "name": "get_weather", "description": "Current weather for a city.",
    "parameters": {"type": "object", "properties": {"city": {"type": "string"},
                                                    "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]}},
                   "required": ["city", "unit"]}}}]


def haystack(target_tokens, depth=0.6):
    rng = random.Random(7)
    subjects = ["The archive", "A courier", "The river", "An old map", "The lighthouse", "A merchant", "The garden",
                "A violinist", "The station", "A clockmaker"]
    verbs = ["noted", "described", "recorded", "remembered", "mentioned", "reported"]
    objects = ["a quiet harbor", "seven bridges", "the northern road", "a copper bell", "the winter market",
               "an unfinished letter", "a field of barley", "the eastern tower"]
    sentences = []
    chars = target_tokens * 4                          # about four characters per token for this English filler
    while sum(len(s) + 1 for s in sentences) < chars:
        sentences.append(f"{rng.choice(subjects)} {rng.choice(verbs)} {rng.choice(objects)} in year "
                         f"{rng.randint(1200, 1900)}.")
    needle = "The secret access code for project Strata is 7391-ALPHA-42."
    sentences.insert(int(len(sentences) * depth), needle)
    return " ".join(sentences)


def needle(url, target_tokens):
    text = haystack(target_tokens)
    question = "\n\nWhat is the secret access code for project Strata? Answer with the code only."
    r = chat(url, [{"role": "user", "content": text + question}], 32, think=False)
    msg = r["choices"][0]["message"]
    usage = r.get("usage", {})
    return {"prompt_tokens": usage.get("prompt_tokens"), "seconds": round(r["_seconds"], 2),
            "prompt_tok_s": round((usage.get("prompt_tokens") or 0) / r["_seconds"], 1),
            "passed": "7391-ALPHA-42" in (msg.get("content") or ""), "answer": (msg.get("content") or "")[:80]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:38181")
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-tokens", type=int, default=12000)
    ap.add_argument("--needle-tokens", type=int, default=100000)
    ap.add_argument("--seed", type=int, default=SAMPLING["seed"], help="sampling seed (repeat with other seeds)")
    ap.add_argument("--no-needle", action="store_true", help="skip the long needle prompt")
    a = ap.parse_args()
    SAMPLING["seed"] = a.seed
    results = {"label": a.label, "sampling": SAMPLING, "tasks": []}
    for name, prompt, check in TASKS:
        try:
            r = chat(a.url, [{"role": "user", "content": prompt}], a.max_tokens,
                     tools=WEATHER_TOOL if name == "tool-call" else None)
            msg = r["choices"][0]["message"]
            passed, detail = check(msg)
            usage = r.get("usage", {})
            row = {"task": name, "passed": bool(passed), "detail": detail, "seconds": round(r["_seconds"], 1),
                   "completion_tokens": usage.get("completion_tokens"),
                   "finish_reason": r["choices"][0].get("finish_reason")}
        except Exception as error:                     # a failed request is a failed task, not a crash
            row = {"task": name, "passed": False, "detail": f"{type(error).__name__}: {error}"[:200]}
        results["tasks"].append(row)
        print(f"{name:16} {'PASS' if row['passed'] else 'FAIL'} {row.get('seconds', '-')}s "
              f"{row.get('completion_tokens', '-')} tok", flush=True)
    try:
        results["needle"] = {"skipped": True} if a.no_needle else needle(a.url, a.needle_tokens)
    except Exception as error:
        results["needle"] = {"passed": False, "detail": f"{type(error).__name__}: {error}"[:200]}
    print("needle", json.dumps(results["needle"]), flush=True)
    results["passed"] = sum(t["passed"] for t in results["tasks"])
    results["total"] = len(results["tasks"])
    Path(a.out).write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{a.label}: {results['passed']}/{results['total']} tasks, needle "
          f"{'skipped' if results['needle'].get('skipped') else 'PASS' if results['needle'].get('passed') else 'FAIL'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
