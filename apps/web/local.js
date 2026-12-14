// HF Static Space adapter. Query strings never leave the browser.
const cache = new Map();
function data(name) {
  if (!cache.has(name))
    cache.set(
      name,
      fetch(`./data/${name}.json`)
        .then((r) => {
          if (!r.ok) throw Error("Fixture unavailable");
          return r.json();
        })
        .catch((e) => {
          cache.delete(name);
          throw e;
        }),
    );
  return cache.get(name);
}
function execute(q, reference) {
  return new Promise((resolve, reject) => {
    const worker = new Worker("./prom-worker.js");
    let timer;
    function finish(err, value) {
      clearTimeout(timer);
      worker.terminate();
      if (err) reject(Error(err));
      else resolve(value);
    }
    timer = setTimeout(
      () => finish("Engine download timed out. Please retry."),
      60000,
    );
    worker.onerror = (e) => finish(e.message || "Worker unavailable");
    worker.onmessage = ({ data }) => {
      if (data === "ready") {
        clearTimeout(timer);
        timer = setTimeout(() => finish("Query exceeded three seconds"), 3000);
        worker.postMessage({ q, reference });
      } else finish(data.failure, data);
    };
  });
}
window.labLocal = async function (path) {
  if (path === "catalog") return data("catalog");
  const [base, params] = path.split("?");
  const [op, name, id] = base.split("/");
  const row = (await data(`${name}-${Math.floor(+id / 100)}`))[+id % 100];
  if (op === "case") return row;
  return execute(
    new URLSearchParams(params).get("q"),
    row.reference ?? row.correct_query,
  );
};
