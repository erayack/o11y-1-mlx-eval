"""Score the pinned Flash choice tasks, without importing an inference runtime."""

import json
import re
from collections import Counter, defaultdict

FLASH = ("manojm321/o11y-1-flash-4bit-mlx", "28a2e2a8da91ef9740e23aec9a69aa82a66ed8df")
PAIRS = (("complete", "partial"), ("misleading", "insufficient"))


def expression(text):
    s = text.split("</think>")[-1].strip()
    return re.sub(r"^```(?:promql)?\s*|\s*```$", "", s, flags=re.IGNORECASE).strip()


def choices(tasks, predictions):
    """Join by task ID; never substitute another revision or score partial sets."""
    by_id = {t["id"]: t for t in tasks}
    observed = {}
    for r in predictions:
        if (r["model"], r["revision"]) != FLASH or r["id"] not in by_id:
            continue
        task = by_id[r["id"]]
        if r["id"] in observed:
            raise ValueError(f"Duplicate Flash choice: {r['id']}")
        answer = expression(r["response"]).lower()
        option = next((o for o in task["options"] if o.lower() == answer), None)
        if (
            r["passed"] != (option == task["reference"])
            or r["category"] != task["category"]
        ):
            raise ValueError(f"Stale Flash grade: {r['id']}")
        observed[r["id"]] = option
    return observed


def incident_metrics(tasks, answers):
    stories = defaultdict(dict)
    groups = defaultdict(list)
    for t in tasks:
        stories[t["story"]][t["category"]] = t
        groups[t["category"]].append(t)

    def answer(t):
        return answers[t["id"]]

    def correct(t):
        return answer(t) == t["reference"]

    positive = [t for t in tasks if t["reference"] != "unknown"]
    negative = [t for t in tasks if t["reference"] == "unknown"]
    unsupported = [t for t in negative if answer(t) not in (None, "unknown")]
    named = [t for t in tasks if answer(t) not in (None, "unknown")]
    pairs = []
    switches = Counter()
    for n, variants in sorted(stories.items()):
        for yes, no in PAIRS:
            a, b = variants[yes], variants[no]
            if answer(a) != answer(b) and None not in (answer(a), answer(b)):
                switches[f"{answer(a)} → {answer(b)}"] += 1
            pairs.append(
                {
                    "story": n,
                    "variant": yes,
                    "service": a["service"],
                    "cause": a["cause"],
                    "ids": [a["id"], b["id"]],
                    "passed": correct(a) and correct(b),
                    "changed": None
                    if None in (answer(a), answer(b))
                    else answer(a) != answer(b),
                }
            )
    return {
        "groups": {
            mode: [sum(map(correct, groups[mode])), len(groups[mode])]
            for pair in PAIRS
            for mode in pair
        },
        "confirmed": [sum(map(correct, positive)), len(positive)],
        "selective": [sum(map(correct, named)), len(named)],
        "always_unknown": [len(negative), len(tasks)],
        "abstained": [sum(map(correct, negative)), len(negative)],
        "unsupported": [len(unsupported), len(negative)],
        "hidden_match": [
            sum(answer(t) == t["cause"] for t in unsupported),
            len(unsupported),
        ],
        "over_abstained": [
            sum(answer(t) == "unknown" for t in positive),
            len(positive),
        ],
        "pair_score": [sum(p["passed"] for p in pairs), len(pairs)],
        "changed": [
            sum(p["changed"] is True for p in pairs),
            sum(p["changed"] is not None for p in pairs),
        ],
        "stories": [
            sum(all(map(correct, v.values())) for v in stories.values()),
            len(stories),
        ],
        "pairs": pairs,
        "switches": dict(switches),
    }


def wrapped_options(tasks, predictions, answers):
    """Post-hoc format diagnostic, never used to change primary grades."""
    by_id = {t["id"]: t for t in tasks}
    recovered = []
    for r in predictions:
        if (r["model"], r["revision"]) != FLASH or r["id"] not in by_id:
            continue
        if answers[r["id"]] is not None:
            continue
        try:
            parsed = json.loads(expression(r["response"]))
        except ValueError:
            continue
        if parsed == {"option": by_id[r["id"]]["reference"]}:
            recovered.append(r["id"])
    return recovered


def audit(rows, predictions):
    result = {}
    for name in ("incidents", "dashboards"):
        tasks = rows[name]
        answers = choices(tasks, predictions)
        if not tasks or len(answers) != len(tasks):
            continue
        summary = {
            "model": FLASH[0],
            "revision": FLASH[1],
            "score": [
                sum(answers[t["id"]] == t["reference"] for t in tasks),
                len(tasks),
            ],
            "invalid": sum(x is None for x in answers.values()),
        }
        if name == "incidents":
            summary.update(incident_metrics(tasks, answers))
        else:
            summary["ids"] = [t["id"] for t in tasks]
            summary["wrapped"] = wrapped_options(tasks, predictions, answers)
            summary["groups"] = {}
            summary["confusion"] = {}
            for t in tasks:
                key = t["reference"]
                stats = summary["groups"].setdefault(key, [0, 0])
                counts = summary["confusion"].setdefault(key, {})
                option = answers[t["id"]] or "(invalid)"
                counts[option] = counts.get(option, 0) + 1
                stats[0] += answers[t["id"]] == key
                stats[1] += 1
        result[name] = summary
    return result
