"""Audit percentile sensitivity without changing the five-world leaderboard inputs."""

from contextlib import closing

from lab import Worker, match, read
from lab.run import MODELS, expression
from scripts.release import records


def audit():
    flash = {
        r["id"]: expression(r["response"])
        for r in records("predictions")
        if (r["model"], r["revision"]) == MODELS["flash"][:2]
    }
    rows = [r for r in read("queries") if r["category"] == "histograms"]
    if not rows or any(r["id"] not in flash for r in rows):
        raise ValueError("Requires all recorded Flash histogram responses")
    original = probe = recorded = 0
    with closing(Worker()) as default, closing(Worker(histogram_probe=True)) as extra:
        for row in rows:
            q = row["reference"]
            swap = (
                q.replace("0.95", "0.99", 1)
                if "0.95" in q
                else q.replace("0.99", "0.95", 1)
            )
            if q == swap:
                raise ValueError(f"No percentile to swap: {q}")
            original += not match(default.run(swap)["worlds"], row["worlds"])
            reference = extra.run(q)["worlds"]
            probe += not match(extra.run(swap)["worlds"], reference)
            recorded += match(extra.run(flash[row["id"]]).get("worlds"), reference)
    print(
        f"Percentile swaps detected: original {original}/{len(rows)}, probe {probe}/{len(rows)}"
    )
    print(f"Recorded Flash responses matching probe: {recorded}/{len(rows)}")


if __name__ == "__main__":
    audit()
