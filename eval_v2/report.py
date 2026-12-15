"""Rescore raw text against all five worlds. Never use submitted scores."""

import argparse
import json
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from statistics import mean

from lab.audit import expression
from lab.fixtures import Worker, match

from .build import digest, encode, load


def predictions(path, dataset, tasks):
    runs = defaultdict(dict)
    for row in map(json.loads, path.read_text().splitlines()):
        id = row["id"]
        if row["dataset"] != dataset or id not in tasks:
            raise ValueError(f"wrong dataset or unknown ID: {id}")
        if "condition" in row:
            answers = {row["condition"]: row["response"]}
        else:
            answers = {arm: row[arm]["response"] for arm in ("draft", "blind", "mcp")}
        for condition, response in answers.items():
            run = (row["model"], row["revision"], condition)
            if not all(isinstance(x, str) and x.strip() for x in run) or not isinstance(
                response, str
            ):
                raise ValueError("invalid prediction")
            if id in runs[run]:
                raise ValueError("duplicate prediction: " + id)
            runs[run][id] = response
    if not runs:
        raise ValueError("empty input")
    return runs


def grade(worker, expected, text):
    q = expression(text)
    if len(q.encode()) > 768:
        return "too_long"
    result = worker.run(q)
    if "syntax" in result:
        return "syntax"
    if "error" in result:
        return "execution"
    actual = result["worlds"]
    if match(expected, actual):
        return "correct"
    if not any(actual):
        return "empty"
    if match(expected[:1], actual[:1]):
        return "hidden_mismatch"
    return "mismatch"


def summarize(scores, keys):
    groups = defaultdict(list)
    for id, status in scores.items():
        groups[keys[id]["template"]].append(status == "correct")
    by_template = {
        name: {"n": len(vals), "correct": sum(vals), "accuracy": mean(vals)}
        for name, vals in sorted(groups.items())
    }
    return {
        "n": len(scores),
        "outcomes": dict(Counter(scores.values())),
        "accuracy": mean(s == "correct" for s in scores.values()),
        "macro": mean(v["accuracy"] for v in by_template.values()),
        "templates": by_template,
    }


def compare(before, after, keys):
    if before.keys() != after.keys():
        raise ValueError("paired comparisons require identical IDs")
    cells = Counter()
    transitions = Counter()
    deltas = defaultdict(list)
    for id, status in before.items():
        a, b = status == "correct", after[id] == "correct"
        cells[
            {
                (True, True): "retained",
                (True, False): "regressed",
                (False, True): "fixed",
                (False, False): "still_wrong",
            }[a, b]
        ] += 1
        transitions[status + " -> " + after[id]] += 1
        deltas[keys[id]["template"]].append(int(b) - int(a))
    changes = {name: mean(values) for name, values in sorted(deltas.items())}
    return dict(
        n=len(before),
        **{k: cells[k] for k in ("retained", "regressed", "fixed", "still_wrong")},
        macro_delta=mean(changes.values()),
        template_deltas=changes,
        transitions=dict(transitions),
    )


def report(paths, partial=False):
    dataset, tasks, keys = load()
    runs = {}
    for path in paths:
        for run, answers in predictions(path, dataset, tasks).items():
            if run in runs:
                raise ValueError("duplicate model/revision/condition")
            runs[run] = answers
    ids = next(iter(runs.values())).keys()
    if not partial and ids != tasks.keys():
        raise ValueError("incomplete run: use --partial for a pilot")
    if any(answers.keys() != ids for answers in runs.values()):
        raise ValueError("unpaired prediction IDs")
    scores = [{} for _ in runs]
    with closing(Worker(v2=True)) as worker:
        for id in sorted(ids):
            key = keys[id]
            expected = worker.run(key["reference"])["worlds"]
            if digest(encode(expected).encode()) != key["worlds_sha256"]:
                raise ValueError("fixture drift: " + id)
            for output, answers in zip(scores, runs.values(), strict=True):
                output[id] = grade(worker, expected, answers[id])
    summaries = [
        dict(
            index=i,
            model=model,
            revision=revision,
            condition=condition,
            **summarize(scores[i], keys),
            scores=scores[i],
        )
        for i, (model, revision, condition) in enumerate(runs)
    ]
    pairs = [
        dict(before=i, after=j, **compare(scores[i], scores[j], keys))
        for j in range(len(scores))
        for i in range(j)
    ]
    return {
        "dataset": dataset,
        "complete": ids == tasks.keys(),
        "runs": summaries,
        "comparisons": pairs,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--partial", action="store_true")
    args = parser.parse_args()
    print(json.dumps(report(args.paths, args.partial), indent=2))
