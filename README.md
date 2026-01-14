Mek-lab Defeaturing Data Generator (v0)
=======================================

```mermaid
flowchart TD
  A[STEP 입력] --> B[FreeCAD headless import]
  B --> C[Before metrics]
  C --> D[후보 탐지/그룹핑]
  D --> E{LLM 사용?}
  E -->|Yes| F[LLM policy JSON 생성/검증]
  E -->|No| G[규칙 기반 policy]
  F --> H[Defeature 시도/로그]
  G --> H
  H --> I[defeatured.step 내보내기]
  H --> J[operations/summary/before_metrics 저장]
  J --> K[labels.json 템플릿 생성]
  K --> L[LLM teacher 라벨 생성]
  L --> M[datasets/defeature_train.jsonl append]
  L --> N[reports/runs.csv append]
  N --> O[report 재생성 (옵션)]
```

목표
----
STEP 파일을 입력받아 Headless FreeCAD로 Defeature 데이터(후보/시도/로그)를 생성합니다.
완벽한 제거보다 **데이터 생성의 일관성**과 **실패 로그 기록**을 우선합니다.

환경
----
- macOS (Apple Silicon)
- FreeCAD headless: `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd`
- Ollama: `http://localhost:11434`

실행 방법
---------
기본 실행:

  make defeature

Alias:

  make run

입력 변경:

  make defeature RUN_STEP=path/to/file.stp RUN_OUT=artifacts/custom_job
  make defeature RUN_RULES=rules/defeature_rules.json RUN_MODE=automatic
  make defeature RUN_MODE=manual RUN_SELECTED=path/to/selected_items.json
  make defeature-one RUN_STEP=path/to/file.stp

LLM 사용(옵션):

  make defeature LLM_MODEL="gpt-oss:20b" RUN_LLM_URL=http://localhost:11434
  make defeature LLM_TEMPERATURE=0 LLM_SEED=42
  make defeature LLM_MODEL=off  # LLM 비활성화

배치 실행:

  make batch
  make batch-llm
  make batch_defeature

메쉬 벤치마크:

  make mesh RUN_OUT=artifacts/<job_id>
  make mesh RUN_OUT=artifacts/<job_id> RUN_MESH_H=2.5

리포트 재생성:

  make report

라벨 템플릿 생성:

  make label RUN_OUT=artifacts/<job_id>

LLM teacher 라벨 생성:

  make label-llm RUN_OUT=artifacts/<job_id> LLM_MODEL="gpt-oss:20b" RUN_LLM_URL=http://localhost:11434
  make label-llm RUN_OUT=artifacts/<job_id> RUN_LABEL_OUT="artifacts/<job_id>/labels_qwen2_5_7b.json" LLM_MODEL="qwen2.5:7b"

산출물
------
각 실행은 `artifacts/<job_id>/`에 저장됩니다.

- input.step
- operations.json (핵심)
- before_metrics.json
- summary.json
- defeatured.step (성공 시)
- after_metrics.json (after shape 있을 때)
- defeature_script.py (FreeCAD 재실행 스크립트)
- labels.json (라벨 템플릿)
- mesh_metrics.json / mesh_summary.json
- datasets/defeature_train.jsonl (append)
- reports/runs.csv (append)

데이터셋/라벨링
--------------
- 각 job은 `datasets/defeature_train.jsonl`에 1라인 JSON으로 누적됩니다.
- `labels.json`은 사람이 검수 후 작성하거나 `make label-llm`으로 teacher 라벨을 생성합니다.
- `reports/runs.csv`는 `make report`로 재생성할 수 있습니다.

주의
----
- FreeCAD GUI 모듈(FreeCADGui/FemGui)은 사용하지 않습니다.
- freecadcmd는 추가 argv를 파일로 인식할 수 있으므로 env vars 사용을 권장합니다.
