importScripts("./wasm_exec.js");
function flatten(world) {
  const rows = new Map();
  for (const { metric, values } of world) {
    const labels = Object.entries(metric).sort(([a], [b]) =>
      a.localeCompare(b),
    );
    for (const [t, v] of values) rows.set(JSON.stringify([labels, t]), v);
  }
  return rows;
}
function matches(actual, expected) {
  return (
    !!actual &&
    actual.length === expected.length &&
    actual.every((world, i) => {
      const a = flatten(world),
        b = flatten(expected[i]);
      return (
        a.size === b.size &&
        Array.from(a).every(([key, value]) => {
          if (!b.has(key)) return false;
          const target = b.get(key);
          if (target === value) return true;
          const x = Number(target),
            y = Number(value);
          return (
            Number.isFinite(x) &&
            Number.isFinite(y) &&
            Math.abs(x - y) <=
              Math.max(1e-9, 1e-6 * Math.max(Math.abs(x), Math.abs(y)))
          );
        })
      );
    })
  );
}
onmessage = ({ data: { q, reference } }) => {
  try {
    const result = JSON.parse(promQuery(q)),
      expected = JSON.parse(promQuery(reference)).worlds;
    if (!expected) throw Error("Reference could not execute");
    postMessage({ result, expected, passed: matches(result.worlds, expected) });
  } catch (e) {
    postMessage({ failure: String(e) });
  }
};
(async () => {
  const go = new Go();
  const response = await fetch("./engine.bin");
  const raw = await new Response(
    response.body.pipeThrough(new DecompressionStream("gzip")),
  ).arrayBuffer();
  const { instance } = await WebAssembly.instantiate(raw, go.importObject);
  await go.run(instance);
})().catch((e) => postMessage({ failure: String(e) }));
