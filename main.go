// Local PromQL worker. One JSON request per line; no remote storage or filesystem access.
package main

import (
	"bufio"
	"context"
	"encoding/json"
	"fmt"
	"github.com/prometheus/prometheus/model/labels"
	"github.com/prometheus/prometheus/promql"
	"github.com/prometheus/prometheus/promql/parser"
	"github.com/prometheus/prometheus/storage"
	"github.com/prometheus/prometheus/tsdb/chunkenc"
	"github.com/prometheus/prometheus/tsdb/chunks"
	"github.com/prometheus/prometheus/util/annotations"
	"os"
	"time"
)

type point struct {
	chunks.Sample
	t int64
	v float64
}

func (p point) T() int64                 { return p.t }
func (p point) F() float64               { return p.v }
func (p point) Type() chunkenc.ValueType { return chunkenc.ValFloat }

type series struct {
	list []storage.Series
	i    int
}

func (s *series) Next() bool                      { s.i++; return s.i <= len(s.list) }
func (s *series) At() storage.Series              { return s.list[s.i-1] }
func (*series) Err() error                        { return nil }
func (*series) Warnings() annotations.Annotations { return nil }

// Five worlds: normal, counter reset, intermittent scrape loss, burst, missing pod.
func world(w int) storage.Queryable { return fixture(w, false) }

func fixture(w int, v2 bool) storage.Queryable {
	pods := 4
	if v2 {
		pods = 8
	}
	var all []storage.Series
	for a, svc := range []string{"cart", "pay", "search", "auth", "orders"} {
		for b := 0; b < pods; b++ {
			if w == 4 && b == 3 {
				continue
			}
			base := map[string]string{"service": svc, "pod": fmt.Sprintf("%s-%d", svc, b), "zone": []string{"east", "west"}[b%2], "cluster": []string{"blue", "green"}[(b/2)%2]}
			for k, name := range []string{"cpu_cores", "cpu_limit", "memory_bytes", "http_total", "http_total", "duration_seconds_bucket", "duration_seconds_bucket", "duration_seconds_bucket", "duration_seconds_bucket"} {
				ls := map[string]string{"__name__": name}
				for key, val := range base {
					ls[key] = val
				}
				if k == 3 || k == 4 {
					ls["code"] = []string{"200", "500"}[k-3]
				}
				if k >= 5 {
					ls["le"] = []string{"0.1", "0.5", "1", "+Inf"}[k-5]
				}
				var samples []chunks.Sample
				var count float64
				for i := 0; i <= 90; i++ {
					if w == 1 && i == 86 && b == 0 {
						count = 0
					}
					n := float64(1 + a + b + w)
					jitter := float64((i*i+3*b+i*a+w)%17 + 1)
					if w == 3 && i > 85 {
						jitter *= 4
					}
					v := []float64{n/12 + jitter/100, 2 + n/5, (n*90 + jitter) * 1048576, 50*n + jitter, 1 + jitter*float64(b+1)/8, 2*n + jitter/10, 8*n + jitter, 12*n + jitter*2, 15*n + jitter*3}[k]
					// Opt-in diagnostic only. Both p95 and p99 fall inside
					// the last finite bucket instead of saturating at its bound.
					if w == 5 && k >= 5 {
						v = n * [...]float64{20, 80, 99.5, 100}[k-5]
					}
					if v2 && k >= 5 {
						// Vary the distribution over time as well as across pods.
						// Even the smallest finite CDF at 1s exceeds 0.99.
						phase := float64((i*i+7*b+3*a+i*w)%23) / 22
						tail := float64((3*i+b*b+a+w)%19) / 18
						v = (1000*n + jitter*10) * [...]float64{0.18 + phase*0.12, 0.65 + phase*0.2, 0.992 + tail*0.007, 1}[k-5]
					}
					if k >= 3 {
						count += v
						v = count
					}
					if w == 2 && i%7 == 0 {
						continue
					}
					samples = append(samples, point{t: int64(i) * 60000, v: v})
				}
				all = append(all, storage.NewListSeries(labels.FromMap(ls), samples))
			}
		}
	}
	return &storage.MockQueryable{MockQuerier: &storage.MockQuerier{SelectMockFunction: func(_ bool, _ *storage.SelectHints, ms ...*labels.Matcher) storage.SeriesSet {
		s := &series{}
	outer:
		for _, v := range all {
			for _, m := range ms {
				if !m.Matches(v.Labels().Get(m.Name)) {
					continue outer
				}
			}
			s.list = append(s.list, v)
		}
		return s
	}}}
}

var engine = promql.NewEngine(promql.EngineOpts{MaxSamples: 100000, Timeout: time.Second, LookbackDelta: 5 * time.Minute, EnableAtModifier: true})
var db []storage.Queryable

func run(q string) (out map[string]any) {
	defer func() {
		if recover() != nil {
			out = map[string]any{"error": "engine rejected query"}
		}
	}()
	if len(q) > 768 {
		return map[string]any{"error": "query too long"}
	}
	expr, err := parser.ParseExpr(q)
	if err != nil {
		return map[string]any{"syntax": err.Error()}
	}
	bad := false
	parser.Inspect(expr, func(n parser.Node, _ []parser.Node) error {
		switch n.(type) {
		case *parser.SubqueryExpr:
			bad = true
		}
		return nil
	})
	if bad {
		return map[string]any{"error": "subqueries disabled"}
	}
	var results []json.RawMessage
	for _, d := range db {
		ctx := context.Background()
		query, e := engine.NewRangeQuery(ctx, d, nil, q, time.Unix(5100, 0), time.Unix(5400, 0), time.Minute)
		if e != nil {
			return map[string]any{"error": e.Error()}
		}
		res := query.Exec(ctx)
		if res.Err != nil {
			query.Close()
			return map[string]any{"error": res.Err.Error()}
		}
		raw, e := json.Marshal(res.Value)
		if string(raw) == "null" {
			raw = []byte("[]")
		}
		query.Close()
		if e != nil {
			return map[string]any{"error": e.Error()}
		}
		results = append(results, raw)
	}
	return map[string]any{"worlds": results, "canonical": expr.String()}
}
func main() {
	mode := ""
	if len(os.Args) == 2 {
		mode = os.Args[1]
	}
	for w := 0; w < 5; w++ {
		db = append(db, fixture(w, mode == "--v2" || mode == "--v2-visible"))
		if mode == "--v2-visible" {
			break
		}
	}
	if len(os.Args) == 2 && os.Args[1] == "--histogram-probe" {
		db = []storage.Queryable{world(5)}
	}
	in := bufio.NewScanner(os.Stdin)
	enc := json.NewEncoder(os.Stdout)
	for in.Scan() {
		var q string
		if json.Unmarshal(in.Bytes(), &q) != nil {
			break
		}
		if enc.Encode(run(q)) != nil {
			break
		}
	}
}
