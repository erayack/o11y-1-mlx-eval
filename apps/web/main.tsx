import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import * as ec from "echarts/core";
import { LineChart } from "echarts/charts";
import {
  TooltipComponent,
  GridComponent,
  LegendComponent,
} from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
import "./style.css";
import Feedback from "./Feedback";
ec.use([
  LineChart,
  TooltipComponent,
  GridComponent,
  LegendComponent,
  SVGRenderer,
]);
const tabs = [
  "Overview",
  "PromQL Playground",
  "Query Doctor",
  "Incident Room",
  "Model Arena",
  "Hardware Explorer",
];
const worlds = [
  "Normal",
  "Counter reset",
  "Scrape loss",
  "Burst",
  "Missing pod",
];
async function get(path: string) {
  const local = (
    window as Window & { labLocal?: (path: string) => Promise<unknown> }
  ).labLocal;
  if (local) return local(path);
  const r = await fetch("/api/" + path);
  if (!r.ok) throw Error((await r.json()).detail || "Request failed");
  return r.json();
}
function Plot({
  lines,
  labels,
}: {
  lines: Record<string, number[]>;
  labels: string[];
}) {
  const ref = useRef<HTMLDivElement>(null);
  const theme = React.useContext(Theme);
  useEffect(() => {
    const c = ec.init(ref.current!, undefined, { renderer: "svg" });
    const style = getComputedStyle(document.documentElement);
    const token = (key: string) => style.getPropertyValue("--ds-" + key).trim();
    const axis = {
      axisLabel: {
        color: token("muted"),
        fontFamily: "monospace",
        fontSize: 11,
      },
      axisLine: { lineStyle: { color: token("border-strong") } },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: token("border") } },
    };
    c.setOption({
      animation: false,
      color: ["accent", "data-b", "data-c", "data-d", "data-e"].map(token),
      grid: { left: 45, right: 22, top: 20, bottom: 68 },
      tooltip: {
        trigger: "axis",
        renderMode: "richText",
        backgroundColor: token("bg"),
        borderColor: token("dim"),
        textStyle: { color: token("text") },
      },
      legend: {
        type: "scroll",
        bottom: 0,
        textStyle: {
          color: token("muted"),
          fontFamily: "monospace",
          fontSize: 11,
        },
        itemWidth: 18,
        itemHeight: 7,
        pageTextStyle: { color: token("text") },
      },
      xAxis: {
        ...axis,
        type: "category",
        data: labels,
        boundaryGap: false,
        splitLine: { show: false },
      },
      yAxis: {
        ...axis,
        type: "value",
        scale: true,
        splitNumber: 4,
        axisLabel: {
          ...axis.axisLabel,
          formatter: (v: number) => Number(v.toPrecision(4)).toString(),
        },
      },
      series: Object.entries(lines).map(([name, data]) => ({
        type: "line",
        name,
        data,
        symbolSize: 6,
        lineStyle: {
          width: 2,
          type: name.startsWith("Run") ? "dashed" : "solid",
        },
      })),
    });
    const obs = new ResizeObserver(() => c.resize());
    obs.observe(ref.current!);
    return () => {
      obs.disconnect();
      c.dispose();
    };
  }, [lines, labels, theme]);
  return <div ref={ref} className="plot" />;
}
function Chart({ result }: { result: any }) {
  const [w, set] = useState(0);
  const lines: Record<string, number[]> = {};
  for (const [prefix, data] of [
    ["Target", result.expected],
    ["Run", result.result.worlds],
  ] as const) {
    for (const s of (data?.[w] || []).slice(0, 8)) {
      lines[prefix + " " + Object.values(s.metric).join("/")] = Array.from(
        { length: 6 },
        (_, i) =>
          Number(s.values.find((v: any) => v[0] === 5100 + i * 60)?.[1] ?? NaN),
      );
    }
  }
  return (
    <>
      <div className="row">
        <strong role="status" className={result.passed ? "ok" : "bad"}>
          {result.passed ? "Matches all five worlds" : "Does not match"}
        </strong>
        <select
          title="Traffic pattern"
          aria-label="Fixture"
          value={w}
          onChange={(e) => set(+e.target.value)}
        >
          {worlds.map((x, i) => (
            <option key={x} value={i}>
              {x}
            </option>
          ))}
        </select>
      </div>
      {result.result.error || result.result.syntax ? (
        <pre className="bad">{result.result.error || result.result.syntax}</pre>
      ) : null}
      {Object.keys(lines).length ? (
        <Plot
          lines={lines}
          labels={["01:25", "01:26", "01:27", "01:28", "01:29", "01:30"]}
        />
      ) : (
        <p>No samples for this fixture.</p>
      )}
      <small>First eight series per query · all series are scored</small>
    </>
  );
}
function Task({
  item,
  path,
  overview,
  preds,
}: {
  item: any;
  path: string;
  overview: boolean;
  preds: any[];
}) {
  const [q, edit] = useState(item.broken_query ?? item.reference),
    [result, show] = useState<any>(),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [reveal, toggle] = useState(false),
    [guess, pick] = useState(""),
    [count, more] = useState(2);
  async function run() {
    try {
      wait(true);
      fail("");
      show(await get(`run/${path}?q=${encodeURIComponent(q)}`));
    } catch (e: any) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    if (overview) run();
  }, []);
  const incident = item.kind === "incident",
    panel = item.kind === "dashboard";
  const target = item.correct_query ?? item.reference;
  return (
    <section>
      <article>
        <small>
          {incident && !reveal
            ? "Incident investigation"
            : `${item.id} · ${item.family ?? item.category}`}
        </small>
        <h2>{incident ? `${item.service} latency spike` : item.intent}</h2>
        {panel && (
          <img
            alt="Synthetic dashboard panel"
            src={"data:image/png;base64," + item.png}
          />
        )}
        {incident && (
          <>
            <ol>
              {item.evidence.slice(0, count).map((s: string) => (
                <li key={s}>{s}</li>
              ))}
            </ol>
            {count < item.evidence.length && (
              <button onClick={() => more(count + 1)}>
                Reveal next signal
              </button>
            )}
          </>
        )}
        {incident || panel ? (
          <>
            <p>
              {incident
                ? "Choose a cause only if directly confirmed. Otherwise choose “unknown”."
                : "Which option describes the panel?"}
            </p>
            <select
              aria-label="Diagnosis"
              value={guess}
              onChange={(e) => {
                pick(e.target.value);
                toggle(false);
              }}
            >
              <option value="">Select an answer</option>
              {item.options.map((x: string) => (
                <option key={x}>{x}</option>
              ))}
            </select>{" "}
            <button
              disabled={!guess || count < (item.evidence?.length ?? 0)}
              onClick={() => toggle(true)}
            >
              Check
            </button>
          </>
        ) : (
          <>
            <label htmlFor="editor">PromQL expression</label>
            <textarea
              id="editor"
              aria-label="PromQL"
              spellCheck={false}
              value={q}
              maxLength={768}
              disabled={busy}
              onChange={(e) => {
                edit(e.target.value);
                show(null);
              }}
            />
            <div className="row">
              <button aria-busy={busy} disabled={busy} onClick={run}>
                {busy ? "Executing…" : "Run query"}
              </button>
              <button className="quiet" onClick={() => toggle(!reveal)}>
                {reveal ? "Hide answer" : "Show answer"}
              </button>
            </div>
            {item.schema && (
              <details>
                <summary>Metric schema</summary>
                {item.schema}
              </details>
            )}
          </>
        )}
        {reveal && (
          <>
            <pre>{target}</pre>
            {item.correct_query && (
              <button
                onClick={() => {
                  edit(target);
                  show(null);
                }}
              >
                Apply reference
              </button>
            )}
            {guess && (
              <p>
                {guess === target ? "Correct." : "Try another case."}{" "}
                {incident &&
                  (target === "unknown"
                    ? `The evidence does not confirm a cause. Withheld signal: ${item.decisive}`
                    : `Confirmed by: ${item.decisive}`)}
              </p>
            )}
          </>
        )}
      </article>
      <article>
        <h3>
          {incident
            ? "p95 latency · ms"
            : panel
              ? "Panel specification"
              : "Execution trace"}
        </h3>
        {error && <p role="alert">{error}</p>}
        {result ? (
          <Chart result={result} />
        ) : incident ? (
          <Plot
            lines={{ [item.service]: item.latency }}
            labels={item.latency.map((_: any, i: number) => "12:0" + i)}
          />
        ) : panel ? (
          <pre>{JSON.stringify(item.dashboard, null, 2)}</pre>
        ) : (
          <p>
            Run the expression against five simulated traffic patterns. Results
            are compared by label, timestamp and value.
          </p>
        )}
        {preds
          .filter((p) => p.id === item.id && (!(incident || panel) || reveal))
          .map((p) => (
            <details key={p.key}>
              <summary>{p.model} · recorded answer</summary>
              <pre>{p.response}</pre>
            </details>
          ))}
      </article>
    </section>
  );
}
function Browser({
  name,
  info,
  overview = false,
}: {
  name: string;
  info: any;
  overview?: boolean;
}) {
  const [i, set] = useState(overview ? 3 : 0),
    [item, load] = useState<any>(),
    [error, fail] = useState("");
  const n = info.sizes[name];
  const path = name + "/" + i;
  useEffect(() => {
    let active = true;
    load(null);
    fail("");
    get("case/" + path)
      .then((x) => active && load(x))
      .catch((e) => active && fail(e.message));
    return () => {
      active = false;
    };
  }, [path]);
  return (
    <>
      {!overview && (
        <div className="pager">
          <button
            aria-label="Previous case"
            onClick={() => set((i + n - 1) % n)}
          >
            ‹
          </button>{" "}
          Case{" "}
          <input
            aria-label="Case number"
            type="number"
            min={1}
            max={n}
            value={i + 1}
            onChange={(e) =>
              set(Math.min(n, Math.max(1, Math.trunc(+e.target.value))) - 1)
            }
          />{" "}
          of {n.toLocaleString()}{" "}
          <button aria-label="Next case" onClick={() => set((i + 1) % n)}>
            ›
          </button>
          {name === "queries" && (
            <select
              aria-label="Query category"
              value={i % 10}
              onChange={(e) => set(i - (i % 10) + Number(e.target.value))}
            >
              {[
                "Selectors",
                "Aggregation",
                "Rates",
                "Ratios",
                "Histograms",
                "Kubernetes",
                "Vector matching",
                "Offset",
                "Missing data",
                "SLO",
              ].map((label, index) => (
                <option key={label} value={index}>
                  {label}
                </option>
              ))}
            </select>
          )}
          {name === "repairs" && (
            <select
              aria-label="Mutation"
              value={Math.floor(i / 1000)}
              onChange={(e) => set(+e.target.value * 1000)}
            >
              {[
                "Syntax",
                "Aggregation",
                "Grouping",
                "Rate",
                "Denominator",
                "Matcher",
                "Vector",
                "Histogram",
                "Window",
                "Unchanged",
              ].map((s, j) => (
                <option value={j} key={s}>
                  {s}
                </option>
              ))}
            </select>
          )}
        </div>
      )}
      {error ||
        (item ? (
          <Task
            key={path}
            item={item}
            path={path}
            overview={overview}
            preds={info.predictions}
          />
        ) : (
          "Loading fixture…"
        ))}
    </>
  );
}
function Reports({
  info,
  hardware,
  feedback,
}: {
  info: any;
  hardware: boolean;
  feedback: boolean;
}) {
  const [task, choose] = useState(feedback ? "feedback" : "queries");
  if (hardware) return <RunReport info={info} hardware />;
  const labels = {
    queries: "PromQL v1",
    feedback: "PromQL v2 · MCP",
    incidents: "Incidents",
    dashboards: "Dashboard JSON",
  };
  return (
    <>
      <div className="pager" role="group" aria-label="Recorded task">
        {Object.entries(labels).map(
          ([key, label]) =>
            (key === "queries" || key === "feedback" || info.audit?.[key]) && (
              <button
                key={key}
                aria-pressed={key === task}
                onClick={() => choose(key)}
              >
                {label}
              </button>
            ),
        )}
      </div>
      {task === "feedback" ? (
        <Feedback />
      ) : task === "queries" ? (
        <RunReport info={info} hardware={false} />
      ) : (
        <ChoiceReport key={task} info={info} task={task} />
      )}
    </>
  );
}

function fraction([n, total]: [number, number]) {
  return total
    ? `${n}/${total} · ${+((100 * n) / total).toFixed(1)}%`
    : "Not available";
}

function ChoiceReport({ info, task }: { info: any; task: string }) {
  const summary = info.audit[task];
  const incident = task === "incidents";
  const [index, select] = useState(0);
  const [rows, load] = useState<any[]>([]);
  const [error, fail] = useState("");
  const pair = summary.pairs?.[index];
  const byId = new Map<string, any>(
    info.predictions
      .filter(
        (p: any) =>
          p.model === summary.model && p.revision === summary.revision,
      )
      .map((p: any) => [p.id, p]),
  );
  useEffect(() => {
    let active = true;
    const ids: string[] = pair?.ids ?? [summary.ids[index]];
    load([]);
    fail("");
    Promise.all(
      ids.map(async (id) => {
        const row: any = await get(`case/${task}/${Number(id.split("-")[1])}`);
        if (row.id !== id)
          throw Error("Recorded case and dataset version differ");
        return row;
      }),
    )
      .then((items) => {
        if (active) load(items);
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
  }, [index, summary, task, pair]);
  const measures = incident
    ? {
        "Confirmed cause identified": summary.confirmed,
        "Correct abstentions": summary.abstained,
        "Unsupported diagnoses": summary.unsupported,
        "Of those, matched hidden cause": summary.hidden_match,
        "Changed answer in pair": summary.changed,
        "Both answers correct": summary.pair_score,
        "All four variants correct": summary.stories,
      }
    : summary.groups;
  return (
    <>
      <section className="audit">
        <article>
          <small>O11y-1 Flash · 4-bit MLX · recorded</small>
          <h2>{fraction(summary.score)} correct</h2>
          <p>
            {incident
              ? "A plausible diagnosis is not enough. Without direct confirmation the required answer is “unknown”, even if the model names the hidden cause."
              : "Flash saw the panel specification as JSON, not a screenshot. It chose one of five options for each of 50 synthetic panels."}
          </p>
          {!incident && summary.wrapped.length > 0 && (
            <p>
              {summary.wrapped.length} responses put the right label inside
              JSON. These fail the exact-option rule.
            </p>
          )}
          <p>
            {incident ? "50 stories × 4 variants" : "5 patterns × 10 panels"} ·{" "}
            {summary.invalid} unrecognized responses
          </p>
        </article>
        <article>
          <h3>{incident ? "Evidence and abstention" : "By expected answer"}</h3>
          <table>
            <tbody>
              {Object.entries(measures).map(([label, counts]) => (
                <tr key={label}>
                  <th scope="row">{label}</th>
                  <td>{fraction(counts as [number, number])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </article>
      </section>
      <div className="pager">
        <label htmlFor="review">
          {incident ? "Compare evidence" : "Inspect panel"}
        </label>
        <select
          id="review"
          value={index}
          onChange={(e) => select(Number(e.target.value))}
        >
          {incident
            ? summary.pairs.map((p: any, i: number) => (
                <option key={i} value={i}>
                  {i + 1} · {p.service} · {p.cause} ·{" "}
                  {p.variant === "complete" ? "plain" : "deployment"}
                </option>
              ))
            : summary.ids.map((id: string, i: number) => (
                <option key={id} value={i}>
                  {id} · {byId.get(id).passed ? "pass" : "fail"}
                </option>
              ))}
        </select>
      </div>
      {incident && (
        <p>
          Only the highlighted observation changes. Flash answered each version
          separately.
        </p>
      )}
      {error ? (
        <p role="alert">{error}</p>
      ) : !rows.length ? (
        <p>Loading case…</p>
      ) : (
        <section className="audit" aria-live="polite">
          {rows.map((row, i) => {
            const run = byId.get(row.id);
            return (
              <article key={row.id}>
                <small>
                  {row.id} · {row.category}
                </small>
                <h3>
                  {incident
                    ? i
                      ? "Confirmation withheld"
                      : "Cause confirmed"
                    : row.dashboard.title}
                </h3>
                <strong className={run.passed ? "ok" : "bad"}>
                  {run.passed
                    ? "Pass"
                    : summary.wrapped?.includes(row.id)
                      ? "Fail · JSON wrapper"
                      : "Fail"}
                </strong>
                <p>
                  Expected: <b>{row.reference}</b>
                </p>
                <p>Flash response:</p>
                <pre>{run.response || "(empty)"}</pre>
                <details>
                  <summary>Options shown to Flash</summary>
                  <p>{row.options.join(" · ")}</p>
                </details>
                {incident ? (
                  <ol>
                    {row.evidence.map((line: string, j: number) => (
                      <li key={j}>
                        {rows[1 - i].evidence[j] !== line ? (
                          <mark>{line}</mark>
                        ) : (
                          line
                        )}
                      </li>
                    ))}
                  </ol>
                ) : (
                  <>
                    <p>{row.intent}</p>
                    <pre>{JSON.stringify(row.dashboard, null, 2)}</pre>
                  </>
                )}
              </article>
            );
          })}
        </section>
      )}
    </>
  );
}

function RunReport({ info, hardware }: { info: any; hardware: boolean }) {
  const [scope, setScope] = useState("matched");
  const all: any[] = hardware
    ? info.hardware
    : info.predictions.filter((r: any) => r.id.startsWith("q-"));
  const isFlash = (r: any) => r.model === "manojm321/o11y-1-flash-4bit-mlx";
  const flash = all.filter(isFlash);
  const models = Array.from(new Set(all.map((r) => r.model)));
  const shared = models.map(
    (model) => new Set(all.filter((r) => r.model === model).map((r) => r.id)),
  );
  const matched = all.filter((r) => shared.every((ids) => ids.has(r.id)));
  const data = hardware
    ? all
    : scope === "flash"
      ? flash
      : matched.length
        ? matched
        : all;
  const ids = Array.from(new Set(data.map((d) => d.id)));
  const [id, set] = useState(ids[0]);
  const [row, load] = useState<any>();
  useEffect(() => {
    let active = true;
    load(undefined);
    if (id) {
      get("case/queries/" + Number(id.split("-")[1]))
        .then((x) => {
          if (active) load(x);
        })
        .catch(() => {
          if (active) load({ intent: "Case unavailable" });
        });
    }
    return () => {
      active = false;
    };
  }, [id]);
  if (!data.length) return <p>No measured runs available yet.</p>;
  return (
    <>
      <p>
        {hardware
          ? "Apple M4 Pro · 24 GiB. Time to first token (TTFT) excludes model load. Peak memory is MLX allocation, not total system memory."
          : "Recorded model outputs, not live inference. Passing requires matching the reference labels, timestamps and values across all five traffic patterns."}
      </p>
      {hardware && flash.length > 0 && (
        <p>
          Flash used 64-token prefill chunks and a 64 MiB allocation cache. The
          16,384-token attempt stopped at the memory guard. The two Qwen
          baselines used 256-token chunks and default caching.
        </p>
      )}
      {!hardware && (
        <>
          {flash.length > 0 && (
            <>
              <p>
                <b>O11y-1 Flash · 4-bit MLX</b> —{" "}
                {flash.filter((r) => r.passed).length} of {flash.length} passed.{" "}
                {flash.filter((r) => r.valid && !r.passed).length} expressions
                executed but returned different results.
              </p>
              <div className="pager" role="group" aria-label="Evaluation scope">
                <button
                  aria-pressed={scope === "matched"}
                  onClick={() => {
                    setScope("matched");
                    set(matched[0]?.id);
                  }}
                >
                  Shared cases ({new Set(matched.map((r) => r.id)).size})
                </button>
                <button
                  aria-pressed={scope === "flash"}
                  onClick={() => {
                    setScope("flash");
                    set(flash[0].id);
                  }}
                >
                  Flash only ({flash.length})
                </button>
              </div>
              <p>
                {scope === "matched"
                  ? "Same prompts across models, one service. Model sizes and prompt formats differ."
                  : "Flash only. Ten PromQL task templates with different services, windows and grouping labels."}
              </p>
            </>
          )}
          <select
            aria-label="Recorded case"
            value={id}
            onChange={(e) => set(e.target.value)}
          >
            {ids.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
          <h2>{row?.intent ?? row?.service}</h2>
          <pre>{row?.reference}</pre>
        </>
      )}
      <section className="reports">
        {Array.from(new Set(data.map((d) => d.model))).map((model) => {
          const runs = data.filter((d) => d.model === model);
          const first = runs[0];
          return (
            <article key={model}>
              <h3>{model}</h3>
              <small>
                {first.hardware} · {first.runtime}
              </small>
              {hardware ? (
                <>
                  <Plot
                    lines={{ "Decode tok/s": runs.map((r) => r.decode_tps) }}
                    labels={runs.map((r) => String(r.context))}
                  />
                  <table>
                    <thead>
                      <tr>
                        {[
                          "Tokens",
                          "Run",
                          "TTFT s",
                          "Prefill/s",
                          "Decode/s",
                          "GiB",
                        ].map((h) => (
                          <th key={h}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {runs.map((r) => (
                        <tr key={r.key}>
                          {[
                            r.context,
                            r.repeat,
                            r.ttft,
                            r.prefill_tps,
                            r.decode_tps,
                            r.peak_gib,
                          ].map((v, i) => (
                            <td key={i}>{+v.toFixed(2)}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </>
              ) : (
                <>
                  <p>
                    {runs.filter((r) => r.passed).length} / {runs.length} passed
                    · {runs.filter((r) => r.valid).length} executable
                  </p>
                  <details>
                    <summary>Scores by category</summary>
                    <table>
                      <thead>
                        <tr>
                          <th>Category</th>
                          <th>Pass</th>
                          <th>Cases</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Array.from(new Set(runs.map((r) => r.category))).map(
                          (category) => {
                            const group = runs.filter(
                              (r) => r.category === category,
                            );
                            return (
                              <tr key={category}>
                                <td>{category}</td>
                                <td>{group.filter((r) => r.passed).length}</td>
                                <td>{group.length}</td>
                              </tr>
                            );
                          },
                        )}
                      </tbody>
                    </table>
                  </details>
                  {runs
                    .filter((r) => r.id === id)
                    .map((r) => (
                      <div key={r.key}>
                        <pre>{r.response}</pre>
                        <strong className={r.passed ? "ok" : "bad"}>
                          {r.passed ? "Pass" : "Fail"}
                        </strong>{" "}
                        · {r.category} · {r.tokens} tokens ·{" "}
                        {(r.ttft ?? r.seconds)?.toFixed(2)}s{" "}
                        {r.ttft ? "to first token" : "total"}
                        <p>{r.error}</p>
                      </div>
                    ))}
                  {!runs.some((r) => r.id === id) &&
                    "Not evaluated on this case."}
                </>
              )}
            </article>
          );
        })}
      </section>
    </>
  );
}
const Theme = React.createContext("light");
function Wave() {
  return (
    <svg className="wave" viewBox="0 0 440 176" aria-hidden="true">
      {Array.from({ length: 42 }, (_, i) =>
        Array.from({ length: 15 }, (_, j) => {
          const x = i / 41,
            f =
              Math.sin(10 * x - (1.7 * j) / 15) *
              Math.exp(-Math.pow((x - 0.53) * 3.3, 2)),
            v = Math.cos(23 * x + j / 7);
          return (
            <circle
              key={i + "-" + j}
              cx={15 + 10 * i}
              cy={88 + (j - 7) * 8 + (35 * f + 12 * v) * Math.sin(Math.PI * x)}
              r={
                1.05 +
                1.4 *
                  Math.pow(Math.sin(x * Math.PI), 3) *
                  (1 - Math.abs(j - 7) / 10)
              }
              fill={
                j > 4 && j < 10 ? "var(--ds-accent)" : "var(--ds-crosshair)"
              }
              opacity={j > 4 && j < 10 ? 1 : 0.72}
            />
          );
        }),
      )}
    </svg>
  );
}
function App() {
  const [mode, choose] = useState(
    new URLSearchParams(location.search).get("theme") || "auto",
  );
  const [system, setSystem] = useState(
    matchMedia("(prefers-color-scheme: dark)").matches,
  );
  const theme = mode === "auto" ? (system ? "dark" : "light") : mode;
  React.useLayoutEffect(() => {
    if (mode === "auto") delete document.documentElement.dataset.theme;
    else document.documentElement.dataset.theme = mode;
  }, [mode]);
  useEffect(() => {
    const m = matchMedia("(prefers-color-scheme: dark)");
    const update = () => setSystem(m.matches);
    m.addEventListener("change", update);
    return () => m.removeEventListener("change", update);
  }, []);

  const [feedback, showFeedback] = useState(false),
    [tab, set] = useState(0),
    [info, load] = useState<any>(),
    [panels, switchTo] = useState(false),
    [error, fail] = useState("");
  useEffect(() => {
    get("catalog")
      .then(load)
      .catch((e) => fail(e.message));
  }, []);
  return (
    <Theme.Provider value={theme}>
      <a href="#content" className="skip">
        Skip to workbench
      </a>
      <main>
        <header>
          <a className="brand" href="./">
            <svg aria-hidden="true" width="32" height="27" viewBox="0 0 32 27">
              <path
                stroke="currentColor"
                strokeWidth="2"
                fill="none"
                d="M0 14h6l4-7 5 16 5-20 5 11h7"
              />
            </svg>{" "}
            O11y-1 Lab
          </a>
          <div className="modes" aria-label="Color scheme" role="group">
            {["auto", "light", "dark"].map((x) => (
              <button
                key={x}
                aria-pressed={mode === x}
                onClick={() => choose(x)}
              >
                {x[0].toUpperCase() + x.slice(1)}
              </button>
            ))}
          </div>
        </header>
        <nav aria-label="Lab views">
          {tabs.map((t, i) => (
            <button
              aria-current={i === tab ? "page" : undefined}
              onClick={() => {
                showFeedback(false);
                set(i);
              }}
              key={t}
            >
              {t}
            </button>
          ))}
        </nav>
        {error || !info ? (
          error || "Loading…"
        ) : (
          <div key={tab} id="content" tabIndex={-1}>
            {!tab ? (
              <div className="intro">
                <div>
                  <h1>Does your query match the intent?</h1>
                  <p>
                    Edit the PromQL expression and compare its output with the
                    reference across five traffic patterns.
                  </p>
                  <button
                    className="quiet"
                    onClick={() => {
                      showFeedback(true);
                      set(4);
                    }}
                  >
                    PromQL v2: inspect 12 fixes with MCP
                  </button>
                </div>
                <Wave />
              </div>
            ) : (
              <h1>{tabs[tab]}</h1>
            )}

            {tab === 3 && (
              <button className="quiet" onClick={() => switchTo(!panels)}>
                {panels ? "Browse incidents" : "Audit dashboard panels"}
              </button>
            )}
            {tab < 4 ? (
              <Browser
                key={String(panels)}
                name={
                  [
                    "queries",
                    "queries",
                    "repairs",
                    panels ? "dashboards" : "incidents",
                  ][tab]
                }
                info={info}
                overview={!tab}
              />
            ) : (
              <Reports hardware={tab === 5} feedback={feedback} info={info} />
            )}
          </div>
        )}
        <footer>
          <span>
            Independent evaluation by{" "}
            <a
              href="https://huggingface.co/erayack"
              target="_blank"
              rel="noopener noreferrer"
            >
              Eray Acikgoz
            </a>
          </span>
        </footer>
      </main>
    </Theme.Provider>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
