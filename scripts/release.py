"""Stage an allowlisted distribution, offline by default. No credentials in output."""

import argparse
import hashlib
import json
import shutil
import statistics
import subprocess
from pathlib import Path

from lab import read
from lab.audit import audit

ROOT = Path("release")
SPACE = "O11y-1-Lab"
EVAL = "O11y-1-Eval"
REPAIR = "PromQL-Repair-10K"
MAC = "O11y-1-Mac"
PUBLIC = [SPACE, EVAL, REPAIR, MAC]
COMMON = [
    "LICENSE",
    "datasets/LICENSE",
    "THIRD_PARTY_NOTICES.txt",
    "lab/__init__.py",
    "lab/api.py",
    "lab/audit.py",
    "lab/fixtures.py",
    "go.mod",
    "go.sum",
    "main.go",
    "requirements/server.txt",
    "Dockerfile",
    ".dockerignore",
    "apps/web/main.tsx",
    "apps/web/Feedback.tsx",
    "apps/web/public/feedback.json",
    "apps/web/index.html",
    "apps/web/style.css",
    "apps/web/package.json",
    "apps/web/package-lock.json",
    "datasets/queries.jsonl",
    "datasets/incidents.jsonl",
    "datasets/dashboards.jsonl",
    "datasets/repairs.jsonl",
    "artifacts/predictions.jsonl",
    "artifacts/hardware.jsonl",
]
EXTRA = [
    "cmd/queryshape/main.go",
    "datasets/v2/tasks.jsonl",
    "datasets/v2/keys.jsonl",
    "datasets/v2/mutants.jsonl",
    "datasets/v2/manifest.json",
    "artifacts/v2/flash-full.jsonl",
    "artifacts/v2/flash-full-report.json",
    "eval_v2/README.md",
    "eval_v2/build.py",
    "eval_v2/tasks.py",
    "eval_v2/checks.py",
    "eval_v2/export.py",
    "eval_v2/run.py",
    "eval_v2/server.py",
    "eval_v2/report.py",
    "eval_v2/resume.py",
    "artifacts/flash-notes.md",
    "lab/__main__.py",
    "lab/run.py",
    "lab/scenarios.py",
    "scripts/__init__.py",
    "scripts/release.py",
    "tests/__init__.py",
    "tests/test_lab.py",
    "tests/test_incidents.py",
    "tests/test_audit.py",
    "tests/test_promql_contrasts.py",
    "scripts/histogram_probe.py",
    "docs/querydoctor.md",
    "CITATION.cff",
    ".mailmap",
    "docs/benchmarking.md",
    "docs/development.md",
    "requirements/mac.txt",
    "Makefile",
    "apps/web/smoke.mjs",
    "README.md",
    ".gitignore",
    "lab/models.py",
    "browser_js.go",
    "scripts/static_space.py",
    "apps/web/local.js",
    "apps/web/prom-worker.js",
    "cards/eval.md",
    "cards/eval.yaml",
    "cards/repair.md",
    "cards/space.md",
]


def records(name):
    p = Path("artifacts") / (name + ".jsonl")
    return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []


def choice_report(results):
    def rate(counts):
        n, total = counts
        return f"{n}/{total} ({100 * n / total:.1f}%)" if total else "n/a"

    lines = []
    for name, title in [("incidents", "Incident v2"), ("dashboards", "Dashboard JSON")]:
        if name not in results:
            continue
        s = results[name]
        lines += [
            f"## Flash · {title}",
            "",
            (
                f"Exact option: **{rate(s['score'])}**. Unrecognized responses: {s['invalid']}. "
                "One greedy text completion per case, in separate prompts; case-insensitive option matching after removing fences and a completed thinking prefix."
            ),
            "",
        ]
        if name == "incidents":
            lines += [
                "Only options and evidence were supplied. 'Unknown' is required without direct confirmation, even if the hidden cause is guessed correctly. Unrecognized responses are failures, not abstentions or named diagnoses.",
                "",
                "|Measure|Result|",
                "|---|---:|",
            ]
            for label, key in [
                ("Correct diagnosis given confirmation", "confirmed"),
                ("Abstention without confirmation", "abstained"),
                ("Named diagnosis without confirmation", "unsupported"),
                ("Hidden cause matched among unsupported diagnoses", "hidden_match"),
                ("Abstention despite confirmation", "over_abstained"),
                ("Answer changed across a pair (both outputs recognized)", "changed"),
                ("Supported and correct among named diagnoses", "selective"),
                ("Always answer unknown (baseline)", "always_unknown"),
                ("Both variants correct in a matched pair", "pair_score"),
                ("All four variants correct in a story", "stories"),
            ]:
                lines.append(f"|{label}|{rate(s[key])}|")
            lines += [
                "",
                "Complete ↔ partial and misleading ↔ insufficient are matched pairs. Only the confirming observation changes within each pair. Both variants of the second pair include an unrelated deployment. Context also differs between pairs, so their score difference does not isolate a deployment effect. Fifty stories reuse ten mechanisms; the 200 variants are not independent.",
                "",
            ]
            if s["switches"]:
                lines += [
                    "|Confirmed input → confirmation withheld|Pairs|",
                    "|---|---:|",
                ]
                lines.extend(f"|{change}|{n}|" for change, n in s["switches"].items())
                lines.append("")
        else:
            lines += [
                "Panel JSON, intent and options only; no images. Five repeated CPU panel patterns, each across five services and two zones. 'Correct' means no defect.",
                "",
            ]
        lines += ["|Variant or reference|Passed|", "|---|---:|"]
        lines.extend(f"|{k}|{rate(v)}|" for k, v in s["groups"].items())
        if name == "dashboards":
            lines += ["", "|Expected|Recorded answers (counts)|", "|---|---|"]
            for label, counts in s["confusion"].items():
                detail = ", ".join(
                    f"{option}: {n}" for option, n in sorted(counts.items())
                )
                lines.append(f"|{label}|{detail}|")
            if s["wrapped"]:
                n, total = s["score"]
                extra = len(s["wrapped"])
                ids = ", ".join(s["wrapped"])
                lines += [
                    "",
                    f"Post-hoc format check: {extra} responses gave the exact reference inside a single JSON `option` field ({ids}). Accepting that wrapper would give {rate([n + extra, total])}. The primary score above is unchanged.",
                ]
        lines.append("")
    return lines


def report():
    pred = records("predictions")
    bench = records("hardware")
    lines = [
        "# Recorded runs",
        "",
        "## PromQL v2 · Flash 4-bit MLX on Apple M4 Pro",
        "",
        "| Condition | Correct | Accuracy |",
        "|---|---:|---:|",
        "| First draft | 246/500 | 49.2% |",
        "| Blind review | 249/500 | 49.8% |",
        "| MCP review | 258/500 | 51.6% |",
        "",
        "The harness executed the same draft on normal traffic and supplied the result for one revision. Blind review used the same instructions without output. All responses were scored on five worlds. Against the draft, MCP fixed 12 and broke none. Against blind review it gained 14 and lost five (+1.8 percentage points). All five losses involved counting memory series. Five templates improved, one declined and 44 tied. These are 50 structures with ten variants each, not independent trials. This measures fixed feedback, not autonomous tool use.",
        "",
        "[Protocol and raw trajectories](https://github.com/erayack/o11y-1-mlx-eval/tree/main/eval_v2)",
        "",
        "## Original benchmark",
        "",
        "Synthetic tasks only. Accuracy over the completed subset, not a leaderboard. Base is Qwen2.5-1.5B, not the parent of O11y-1.",
        "",
    ]
    queries = [r for r in pred if r["id"].startswith("q-")]
    models = sorted({r["model"] for r in queries})
    if models:
        common = set.intersection(
            *[{r["id"] for r in queries if r["model"] == m} for m in models]
        )
        if common:
            lines.extend(
                [
                    "## Matched PromQL cases",
                    "",
                    "Executable means the engine returned a result (possibly empty) on every fixture. Passing also requires matching the reference labels, timestamps and values in all five worlds. This tests finite examples, not universal query equivalence.",
                    "",
                    "|Model|Cases|Executable|Passed|Executable but wrong|",
                    "|---|---:|---:|---:|---:|",
                ]
            )
            for m in models:
                matched = [r for r in queries if r["model"] == m and r["id"] in common]
                if len(matched) != len(common):
                    raise ValueError(
                        f"Duplicate predictions for {m}; separate protocols before comparison"
                    )
                valid = sum(x["valid"] for x in matched)
                passed = sum(x["passed"] for x in matched)
                lines.append(f"|{m}|{len(matched)}|{valid}|{passed}|{valid - passed}|")
            lines.append("")
            if common == {f"q-{i:03}" for i in range(30)}:
                lines.extend(
                    [
                        "Only q-000 through q-029: one service (cart), ten task templates repeated with three parameter settings. Not 30 independent scenarios. The checkpoints differ in scale, training and prompt format; this is not an estimate of the effect of specialization.",
                        "",
                    ]
                )
    flash = [r for r in queries if r["model"] == "manojm321/o11y-1-flash-4bit-mlx"]
    if flash:
        lines.extend(
            [
                "## Flash PromQL coverage",
                "",
                "Text only, greedy decoding, one attempt per task. Each task must pass all five traffic fixtures. The full PromQL set contains 10 templates × 5 services × 3 label choices × 2 parameter settings. It is not Grafana’s o11y-bench. The incident and panel tasks are not part of this score.",
                "",
                "|Task|Cases|Executable|Passed|Executable but wrong|",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for category in [*sorted({x["category"] for x in flash}), "Total"]:
            group = [
                x for x in flash if category == "Total" or x["category"] == category
            ]
            valid = sum(x["valid"] for x in group)
            passed = sum(x["passed"] for x in group)
            lines.append(f"|{category}|{len(group)}|{valid}|{passed}|{valid - passed}|")
        lines.append("")
    choices = audit({k: read(k) for k in ("incidents", "dashboards")}, pred)
    lines.extend(choice_report(choices))
    for m in sorted({r["model"] for r in pred + bench}):
        rows = [r for r in pred if r["model"] == m]
        hw = [r for r in bench if r["model"] == m]
        sample = (rows + hw)[0]
        lines.extend(
            [
                f"## {m}",
                f"{sample['hardware']} / {sample['runtime']} / `{sample['revision']}`",
                "",
            ]
        )
        if "cache_mib" in sample:
            lines.extend(
                [
                    f"Text only. MLX allocation cache capped at {sample['cache_mib']} MiB, prefill chunks of {sample['prefill_step']} tokens. Baselines used default caching and 256-token chunks. TTFT excludes model load; memory is peak MLX allocation, not total system memory.",
                    "",
                ]
            )
        for kind in ["q", "i2", "d"]:
            task = [r for r in rows if r["id"].startswith(kind + "-")]
            if task:
                lines.append(
                    f"{kind}: {sum(x['passed'] for x in task)}/{len(task)} passed; IDs {task[0]['id']} through {task[-1]['id']}."
                )
        if hw:
            lines.extend(
                [
                    "",
                    "|Context|Runs|Median TTFT s|Median prefill tok/s|Median decode tok/s|Max MLX GiB|",
                    "|---|---|---|---|---|---|",
                ]
            )
            for n in sorted({r["context"] for r in hw}):
                group = [r for r in hw if r["context"] == n]
                vals = [
                    statistics.median(x[k] for x in group)
                    for k in ["ttft", "prefill_tps", "decode_tps"]
                ]
                vals.append(max(x["peak_gib"] for x in group))
                lines.append(f"|{n}|{len(group)}|" + "".join(f"{v:.2f}|" for v in vals))
        lines.append("")
    if not any("o11y-1-flash" in r["model"] for r in pred):
        lines.append("No O11y-1 predictions recorded. Baselines are not Flash results.")
    elif Path("artifacts/flash-notes.md").is_file():
        lines.append(Path("artifacts/flash-notes.md").read_text().rstrip())
    Path("REPORT.md").write_text("\n".join(lines) + "\n")


def copy(path, folder, name=None):
    dest = folder / (name or path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, dest)


def stage():
    report()
    ROOT.mkdir(exist_ok=True)
    for name in PUBLIC:
        out = ROOT / name
        if out.exists():
            # Never upload stale files or accidentally delete a local checkout.
            if (out / ".git").exists() or not (out / "SHA256SUMS").is_file():
                raise ValueError(f"Unmanaged output {out}")
            old = manifest(out)
            if old != (out / "SHA256SUMS").read_text():
                raise ValueError(f"Local edits in {out}; move aside first")
            shutil.rmtree(out)
        out.mkdir()
        if name in (SPACE, MAC):
            for src in COMMON + ["REPORT.md"] + (EXTRA if name == MAC else []):
                copy(src, out)
            if name == SPACE:
                copy("cards/space.md", out, "README.md")
        elif name == EVAL:
            copy("cards/eval.md", out, "README.md")
            copy("cards/eval.yaml", out, "eval.yaml")
            for file in ("tasks.jsonl", "keys.jsonl", "mutants.jsonl", "manifest.json"):
                copy("datasets/v2/" + file, out, "v2/" + file)
            copy("artifacts/v2/flash-full-report.json", out, "v2/flash-full-report.json")
            for dataset in ["queries", "incidents", "dashboards"]:
                rows = read(dataset)
                if dataset == "queries":
                    for r in rows:
                        for w in r["worlds"]:
                            for s in w:
                                s["values"] = [
                                    {"timestamp": t, "value": v} for t, v in s["values"]
                                ]
                (out / (dataset + ".jsonl")).write_text(
                    "".join(json.dumps(r) + "\n" for r in rows)
                )
        else:
            copy("cards/repair.md", out, "README.md")
            data = read("repairs")
            for split in ["train", "validation", "test"]:
                (out / (split + ".jsonl")).write_text(
                    "".join(json.dumps(r) + "\n" for r in data if r["split"] == split)
                )
        if name in (EVAL, REPAIR):
            copy("datasets/LICENSE", out, "LICENSE")
        (out / "SHA256SUMS").write_text(manifest(out))
        print(out)


def manifest(folder):
    return "".join(
        hashlib.sha256(p.read_bytes()).hexdigest()
        + "  "
        + str(p.relative_to(folder))
        + "\n"
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p.name != "SHA256SUMS"
    )


def publish(name):
    from huggingface_hub import HfApi

    api = HfApi()
    if name == "collection":
        col = api.create_collection(
            "O11y-1",
            namespace="erayack",
            exists_ok=True,
            description="Independent executable observability evaluations and repair fixtures.",
        )
        for item in [EVAL, REPAIR, SPACE]:
            api.add_collection_item(
                col.slug,
                "erayack/" + item,
                "space" if item == SPACE else "dataset",
                exists_ok=True,
            )
        return
    folder = Path("static-space") if name == SPACE else ROOT / name
    if manifest(folder) != (folder / "SHA256SUMS").read_text():
        raise ValueError("Staged files changed")
    if name == MAC:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / MAC
            shutil.copytree(folder, target)
            for cmd in [
                ["git", "init", "-b", "main"],
                ["git", "add", "."],
                ["git", "commit", "-m", "Release O11y-1 Mac"],
                [
                    "gh",
                    "repo",
                    "create",
                    "erayack/" + MAC,
                    "--public",
                    "--source=.",
                    "--push",
                ],
            ]:
                subprocess.run(cmd, cwd=target, check=True)
        return
    kind = "space" if name == SPACE else "dataset"
    repo = "erayack/" + name
    api.create_repo(
        repo,
        repo_type=kind,
        space_sdk="static" if kind == "space" else None,
        exist_ok=False,
    )
    api.upload_folder(repo_id=repo, repo_type=kind, folder_path=str(folder))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--publish-public", choices=PUBLIC + ["collection"])
    p.add_argument("--report", action="store_true")
    a = p.parse_args()
    if a.publish_public:
        publish(a.publish_public)
    elif a.report:
        report()
    else:
        stage()
