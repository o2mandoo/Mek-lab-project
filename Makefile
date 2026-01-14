.PHONY: up down sh test lint format dataset eval seed defeature defeature-one run batch batch-llm batch_defeature defeature-batch mesh mesh-batch eval_models report label label-llm clean-artifacts

FREECADCMD ?= /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd
SEED_STEP ?= input_files/nist_ctc_01_asme1_ap242-e1.stp
SEED_OUT ?= artifacts/seed_run
JOB_ID ?= $(shell date +%Y%m%d_%H%M%S)
RUN_STEP ?= $(SEED_STEP)
RUN_OUT ?= artifacts/$(JOB_ID)
RUN_RULES ?= rules/defeature_rules.json
RUN_MODE ?= automatic
RUN_SELECTED ?=
RUN_SCRIPT ?= scripts/defeature_runner.py
RUN_STATUS ?= scripts/print_run_status.py
RUN_LLM_MODEL ?=
LLM_MODEL ?= $(RUN_LLM_MODEL)
RUN_LLM_URL ?= http://localhost:11434
RUN_LLM_TIMEOUT ?= 120
RUN_JOB ?=
RUN_MESH_H ?=
RUN_LABEL_OUT ?=
BATCH_INPUT ?= input_files
BATCH_OUT ?= artifacts/batch_$(JOB_ID)
BATCH_RULES ?= $(RUN_RULES)
BATCH_MODE ?= $(RUN_MODE)
BATCH_SELECTED ?= $(RUN_SELECTED)
BATCH_LIMIT ?=
BATCH_LLM_MODEL ?= $(RUN_LLM_MODEL)
BATCH_LLM_URL ?= $(RUN_LLM_URL)
BATCH_LLM_TIMEOUT ?= $(RUN_LLM_TIMEOUT)
EVAL_MODELS ?= llama3.2:3b qwen2.5:7b qwen2.5:14b gpt-oss:20b

up:
	docker compose up -d --build

down:
	docker compose down

sh:
	docker compose run --rm dev bash

test:
	docker compose run --rm dev pytest -q

lint:
	docker compose run --rm dev ruff check .

format:
	docker compose run --rm dev ruff format .

dataset:
	@echo "TODO: dataset generation target is not wired yet."
	@exit 1

eval:
	@echo "TODO: evaluation target is not wired yet."
	@exit 1

seed:
	STEP_FILE=$(SEED_STEP) OUT_DIR=$(SEED_OUT) MODE=automatic RULES_JSON=$(RUN_RULES) $(FREECADCMD) -c scripts/defeature_runner.py

defeature:
	@echo "OUT_DIR=$(RUN_OUT)"; \
	STEP_FILE=$(RUN_STEP) OUT_DIR=$(RUN_OUT) MODE=$(RUN_MODE) RULES_JSON=$(RUN_RULES) SELECTED_ITEMS_JSON=$(RUN_SELECTED) LLM_MODEL=$(LLM_MODEL) LLM_URL=$(RUN_LLM_URL) LLM_TIMEOUT_SEC=$(RUN_LLM_TIMEOUT) $(FREECADCMD) -c "import runpy; runpy.run_path('$(RUN_SCRIPT)', run_name='__main__')"; \
	rc=$$?; \
	if [ -n "$(RUN_STATUS)" ]; then python3 "$(RUN_STATUS)" "$(RUN_OUT)" || true; fi; \
	python3 scripts/dataset_append.py --job "$(RUN_OUT)" || true; \
	exit $$rc

defeature-one:
	@if [ -z "$(RUN_STEP)" ]; then echo "RUN_STEP is required"; exit 1; fi
	@$(MAKE) defeature RUN_STEP="$(RUN_STEP)"

run: defeature

batch:
	BATCH_INPUT=$(BATCH_INPUT) BATCH_OUT=$(BATCH_OUT) BATCH_RULES=$(BATCH_RULES) BATCH_MODE=$(BATCH_MODE) BATCH_SELECTED=$(BATCH_SELECTED) BATCH_LIMIT=$(BATCH_LIMIT) BATCH_LLM_MODEL=$(BATCH_LLM_MODEL) BATCH_LLM_URL=$(BATCH_LLM_URL) BATCH_LLM_TIMEOUT_SEC=$(BATCH_LLM_TIMEOUT) FREECADCMD=$(FREECADCMD) python3 scripts/batch_defeature.py

defeature-batch: batch

batch_defeature: batch

mesh:
	@if [ -z "$(RUN_OUT)" ]; then echo "RUN_OUT is required (job folder)"; exit 1; fi
	@RUN_OUT=$(RUN_OUT) RUN_MESH_H=$(RUN_MESH_H) python3 scripts/mesh_runner.py

mesh-batch:
	python3 scripts/mesh_batch.py --root artifacts $(if $(RUN_MESH_H),--h "$(RUN_MESH_H)",)

eval_models:
	@if [ -z "$(RUN_STEP)" ]; then echo "RUN_STEP is required"; exit 1; fi
	@for model in $(EVAL_MODELS); do \
		ts=$$(date +%Y%m%d_%H%M%S); \
		safe=$$(echo $$model | tr ':.' '__'); \
		job="artifacts/$${ts}_$${safe}"; \
		echo "==> $$model -> $$job"; \
		$(MAKE) defeature RUN_STEP="$(RUN_STEP)" RUN_OUT="$$job" LLM_MODEL="$$model" RUN_STATUS=; \
		$(MAKE) mesh RUN_OUT="$$job"; \
	done

report:
	@ARTIFACTS_ROOT=artifacts python3 scripts/report_runs.py

label:
	@if [ -z "$(RUN_OUT)" ]; then echo "RUN_OUT is required (job folder)"; exit 1; fi
	@python3 scripts/label_init.py --job "$(RUN_OUT)"

label-llm:
	@if [ -z "$(RUN_OUT)" ]; then echo "RUN_OUT is required (job folder)"; exit 1; fi
	@LLM_MODEL=$(LLM_MODEL) LLM_URL=$(RUN_LLM_URL) LLM_TIMEOUT_SEC=$(RUN_LLM_TIMEOUT) \
		python3 scripts/label_llm.py --job "$(RUN_OUT)" $(if $(RUN_LABEL_OUT),--out "$(RUN_LABEL_OUT)",)

batch-llm:
	@$(MAKE) batch BATCH_LLM_MODEL="$(or $(BATCH_LLM_MODEL),gpt-oss:20b)" BATCH_LLM_URL="$(RUN_LLM_URL)" BATCH_LLM_TIMEOUT="$(RUN_LLM_TIMEOUT)"

clean-artifacts:
	rm -rf artifacts/*
