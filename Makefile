SHELL := /bin/bash
export TMPDIR := /tmp
export CGO_ENABLED := 0
PY := .venv/bin/python
WEB := apps/web
MODEL ?= flash
N ?= 30
SET ?= queries
PORT ?= 18762
.PHONY: setup doctor generate validate evaluate benchmark serve report release-dry-run web browser test download docker
setup:
	mkdir -p logs artifacts
	uv venv --allow-existing --python 3.13
	uv pip install -r requirements/mac.txt
	cd $(WEB) && npm ci
	$(MAKE) worker web
worker: main.go go.mod go.sum
	go build -trimpath -o worker .
web:
	cd $(WEB) && ./node_modules/.bin/tsc --noEmit --target es2022 --module esnext --moduleResolution bundler --jsx react-jsx --skipLibCheck --types vite/client main.tsx
	cd $(WEB) && ./node_modules/.bin/vite build
doctor:
	$(PY) -m lab.models doctor
download:
	$(PY) -m lab.models fetch $(MODEL)
generate: worker
	$(PY) -m lab
	$(PY) -m lab.scenarios
test: worker web
	$(PY) -m unittest -v
validate: test
	$(PY) -m tests.test_lab
browser:
	cd $(WEB) && LAB_URL=http://127.0.0.1:$(PORT) node smoke.mjs
evaluate: worker
	$(PY) -m lab.models run $(MODEL) --limit $(N) --set $(SET)
benchmark:
	$(PY) -m lab.models run $(MODEL) --bench
serve: worker web
	.venv/bin/uvicorn lab.api:app --port $(PORT) --host 127.0.0.1 --no-access-log
report:
	$(PY) -m scripts.release --report
release-dry-run: validate
	$(PY) -m scripts.release
	for d in release/*; do (cd "$$d" && shasum -a 256 -c SHA256SUMS --quiet) || exit 1; done
.PHONY: static-space
static-space: release-dry-run
	$(PY) -m scripts.static_space

docker:
	docker build -t o11y-lab:local .

# Local QueryDoctor experiments are optional and not bundled with the public lab.
-include querydoctor/targets.mk
