import React, { useEffect, useState } from "react";

type Trace = {
  id: string;
  template: string;
  intent: string;
  reference: string;
  observation: unknown;
  answers: { text: string; status: string }[];
};
const names = ["First draft", "Blind review", "MCP review"];
const passes = (r: Trace, i: number) => r.answers[i].status === "correct";
const filters: [string, (r: Trace) => boolean][] = [
  ["MCP fixed draft", (r) => !passes(r, 0) && passes(r, 2)],
  ["MCP beat blind review", (r) => !passes(r, 1) && passes(r, 2)],
  ["Blind review beat MCP", (r) => passes(r, 1) && !passes(r, 2)],
  ["All tasks", () => true],
];
export default function Feedback() {
  const [rows, setRows] = useState<Trace[]>([]),
    [error, fail] = useState(false),
    [filter, choose] = useState(0),
    [index, select] = useState(0);
  useEffect(() => {
    fetch("./feedback.json")
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then(setRows)
      .catch(() => fail(true));
  }, []);
  if (error) return <p>Could not load recorded queries. Reload to retry.</p>;
  if (!rows.length) return <p>Loading recorded queries…</p>;
  const cases = rows.filter(filters[filter][1]);
  const row = cases[index];
  return (
    <div className="feedback">
      <h2>Does seeing the query result help?</h2>
      <p>
        O11y-1 Flash reviewed the same first draft twice: once without feedback
        and once with the result of one MCP query. We graded all three answers
        across five synthetic traffic patterns.
      </p>
      <table>
        <thead>
          <tr>
            <th>4-bit MLX</th>
            <th>Correct</th>
            <th>Accuracy</th>
          </tr>
        </thead>
        <tbody>
          {names.map((label, i) => {
            const n = rows.filter((r) => passes(r, i)).length;
            return (
              <tr key={label}>
                <th scope="row">{label}</th>
                <td>
                  {n} / {rows.length}
                </td>
                <td>{((100 * n) / rows.length).toFixed(1)}%</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p>
        With feedback, Flash fixed 12 drafts and broke none. Compared with blind
        review, it gained 14 answers and lost 5. All five losses were on the
        same pod-count template.
      </p>
      <div className="pager">
        <select
          aria-label="Comparison"
          value={filter}
          onChange={(e) => {
            choose(+e.target.value);
            select(0);
          }}
        >
          {filters.map(([label, test], i) => (
            <option key={label} value={i}>
              {label} ({rows.filter(test).length})
            </option>
          ))}
        </select>
        <select
          aria-label="Feedback case"
          value={index}
          onChange={(e) => select(+e.target.value)}
        >
          {cases.map((r, i) => (
            <option key={r.id} value={i}>
              {i + 1} · {r.template}
            </option>
          ))}
        </select>
      </div>
      <h3>{row.intent}</h3>
      {row.answers.map((a, i) => (
        <div key={names[i]}>
          {i === 2 && (
            <details key={row.id}>
              <summary>Execution result shown to Flash</summary>
              <pre>{JSON.stringify(row.observation, null, 2)}</pre>
            </details>
          )}
          <strong>
            {names[i]} · {a.status.replaceAll("_", " ")}
          </strong>
          <pre>{a.text || "(empty response)"}</pre>
        </div>
      ))}
      <strong>Reference</strong>
      <pre>{row.reference}</pre>
      <p>
        Recorded case {row.id}. The harness ran the draft on normal traffic
        only. These are ten variants of 50 templates, not 500 independent
        scenarios. The editable playground uses the original v1 fixtures.
      </p>
      <a
        href="https://github.com/erayack/o11y-1-mlx-eval/tree/main/eval_v2"
        target="_blank"
        rel="noreferrer"
      >
        Methods and full traces
      </a>
    </div>
  );
}
