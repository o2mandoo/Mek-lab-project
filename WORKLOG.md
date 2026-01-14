작업 로그
=========

다음 작업 (To Do)
-----------------
- 로컬에서 `make run` 실행 후 summary/operations 확인.
- 로컬에서 `make defeature` 실행 후 timing 필드 기록 확인.
- 로컬에서 `make batch` 실행 후 batch_summary 및 개별 job 폴더 확인.
- 로컬에서 `make mesh RUN_JOB=artifacts/<job_id>` 실행 후 mesh_metrics_before/after 확인.
- 로컬에서 LLM(Ollama) 연결로 `make run` 동작 확인.
- 수동 선택 그룹핑 결과가 operations.json에 기록되는지 확인.
- 자동 후보 그룹(candidate_groups) 및 제거 attempt 결과 확인.
- LLM 후보 2~3개 비교 표 정리 후 최종 모델 선정 근거 작성.
- mesh_size_mm 기반 thresholds_used/scale_class 값이 operations.json에 잘 기록되는지 확인.
- fillet/chamfer/slot/pocket 후보가 기대대로 후보/그룹으로 기록되는지 확인.

2026-01-14
----------
완료
- `scripts/defeature_runner.py`: 헤드리스 defeaturing 실행 엔트리포인트 구성.
- `scripts/defeature_runner.py`: __file__ 미정의 환경에서도 경로 해석 가능하도록 보강.
- `src/defeature/domain/defeature_logic.py`: 규칙 로딩/후보 탐지/메트릭 계산 로직 추가.
- `src/defeature/domain/defeature_logic.py`: 수동 선택 Face 그룹핑(연결성+표면 타입) 로직 추가.
- `src/defeature/application/defeature_usecase.py`: 오케스트레이션 및 결과 아티팩트 기록 흐름 추가.
- `src/defeature/application/defeature_usecase.py`: 수동 그룹핑 결과를 operations.json에 기록.
- `src/defeature/application/defeature_usecase.py`: 제거 변경이 없어도 defeatured.step export 시도.
- `src/defeature/domain/defeature_logic.py`: 후보 Face 그룹핑(candidates) 지원 추가.
- `src/defeature/application/defeature_usecase.py`: 후보 그룹(candidate_groups) 기록 및 LLM 그룹 반영 추가.
- `src/defeature/infrastructure/freecad_adapter.py`: 원통면 hole fill 시도(실제 제거 attempt) 로직 추가.
- `src/defeature/application/llm_policy.py`: LLM 입력 프롬프트/JSON 파싱 정책 추가.
- `src/defeature/infrastructure/io_adapter.py`: JSON 로드/저장, 입력 복사, 출력 경로 보장 기능 추가.
- `src/defeature/infrastructure/freecad_adapter.py`: STEP import/export 어댑터 추가.
- `src/defeature/infrastructure/llm_adapter.py`: Ollama 호출 어댑터 추가.
- `Makefile`: `make run`, `make clean-artifacts` 타깃 및 env 변수 연결.
- `Makefile`: `make run`에서 runpy 실행 방식으로 스크립트 호출 안정화.
- `scripts/print_run_status.py`: summary/operations 기반 실행 요약 출력 추가.
- `Makefile`: `make run` 이후 status 요약 출력(`RUN_STATUS`) 추가.
- `Makefile`: `make run`에서 FreeCAD 실행 방식 개선(`RUN_SCRIPT` 추가).
- `AGENTS.md`, `docs/spec_defeaturing.md`, `README.md`: v0 스펙/실행법/출력물 문서화.
- `rules/defeature_rules.json`: 기본 규칙 파일 추가.
- `scripts/batch_defeature.py`: input_files 내 STEP 파일을 배치로 실행하는 스크립트 추가.
- `Makefile`: `make batch` 타깃 및 배치용 env 변수 추가.
- `README.md`: 배치 실행 방법/출력 위치 설명 추가.
- `AGENTS.md`: 배치 실행 옵션 명시.
- `AGENTS.md`: LLM (Ollama) 입력 변수 및 출력 포맷 가이드 추가.
- `AGENTS.md`: Defeaturing-Only 모델 범위로 미션/스코프 재정의.
- `AGENTS.md`, `docs/spec_defeaturing.md`, `README.md`: selected_groups 스키마/설명 추가.
- `AGENTS.md`, `docs/spec_defeaturing.md`, `README.md`: candidate_groups 스키마/설명 추가.
- `docs/spec_defeaturing.md`, `README.md`: defeatured.step 출력 규칙(무변경 가능) 명시.
- `src/defeature/domain/defeature_logic.py`: bbox 기반 mesh_size 추천값(h_reco) 계산 및 scale_class 분류 추가.
- `src/defeature/domain/defeature_logic.py`: mesh_size_mm 기반 thresholds_used(holes/fillet/chamfer/slot/pocket) 계산 로직 추가.
- `src/defeature/domain/defeature_logic.py`: chamfer/slot/pocket 후보 탐지 및 그룹핑 보조 로직 추가.
- `src/defeature/application/defeature_usecase.py`: thresholds_used/scale_class 기록 및 mesh_size_source 분기 처리 추가.
- `src/defeature/application/defeature_usecase.py`: hole/fillet/chamfer/slot/pocket 후보 생성 및 candidate_groups 기록 추가.
- `src/defeature/application/defeature_usecase.py`: 자동 모드에서 hole 제거 attempt에 op 이름 부여 및 params 기록 보강.
- `src/defeature/application/defeature_usecase.py`: chamfer 그룹핑 호출 오류 수정 및 invalid refs 로그 추가.
- `AGENTS.md`, `docs/spec_defeaturing.md`: thresholds_used, scale_class, 후보 타입 스키마 확장 반영.
- `Makefile`: make defeature/run alias 분리, make mesh/defeature-batch/mesh-batch 타깃 추가.
- `scripts/mesh_benchmark.py`: gmsh 기반 메쉬 벤치마크 실행 및 mesh_metrics_before/after 기록 추가.
- `scripts/mesh_batch.py`: batch 결과 디렉터리 순회 메쉬 벤치마크 실행 추가.
- `src/defeature/domain/defeature_logic.py`: before/after metrics에 bbox_diag_mm 기록 추가.
- `src/defeature/application/defeature_usecase.py`: summary/operations에 timing(시작/종료/경과/LLM) 기록 추가.
- `README.md`, `AGENTS.md`: defeature/mesh 실행 방법과 mesh_metrics 산출물 설명 추가.
- `src/defeature/domain/defeature_logic.py`: 원통면 Axis 타입(Vector/Axis) 모두 대응하도록 axis_dir/axis_loc 추출 로직 보강.
- `src/defeature/infrastructure/freecad_adapter.py`: 원통면 Axis 타입 차이 대응(방향/기준점) 보강.
- `src/defeature/application/defeature_usecase.py`: large_planar_face 보존 규칙을 그룹 전체 기준으로 완화(슬롯/포켓/챔퍼).
- `src/defeature/application/defeature_usecase.py`: chamfer/pocket/slot 제거 attempt 실제 호출 추가.
- `src/defeature/application/defeature_usecase.py`: 제거 성공 여부와 무관하게 defeatured.step export 시도하도록 수정.
- `src/defeature/infrastructure/freecad_adapter.py`: chamfer/pocket 제거용 extrude/fuse 로직 추가.
- `src/defeature/infrastructure/freecad_adapter.py`: 제거 시 참조 face 인덱스 안정성을 위해 원본 shape 기반으로 face 참조하도록 수정.
- `src/defeature/application/defeature_usecase.py`: 원본 shape 복사본을 사용해 chamfer/pocket/slot 제거 시 face 참조 안정화.
- `src/defeature/infrastructure/freecad_adapter.py`: 제거 함수에 source_shape 인자 추가(원본 shape 기준 face 참조).
- `src/defeature/infrastructure/freecad_adapter.py`: fuse 전 교차 여부 및 솔리드 증가 여부 확인으로 분리 솔리드 생성 방지.
- `src/defeature/application/defeature_usecase.py`: chamfer/pocket/slot 제거 깊이 fallback 값 추가(0값 보정).
- `src/defeature/infrastructure/freecad_adapter.py`: pocket/slot 제거 시 깊이를 약간 오버익스트루드해 교차 실패를 줄이도록 보강.
- `src/defeature/infrastructure/freecad_adapter.py`: 교차 검사 대신 fuse 결과의 솔리드 수 증가 여부로 분리 솔리드 방지(접촉만 하는 경우 허용).
- `src/defeature/infrastructure/freecad_adapter.py`: hole 제거 시 전체 형상 bbox 축 길이로 원통 높이를 계산해 관통 홀 채움 누락 방지.
- `src/defeature/infrastructure/freecad_adapter.py`: fillet 제거 attempt 로직 추가(토러스 면 제거 시도).
- `src/defeature/application/defeature_usecase.py`: fillet_candidate 제거 attempt 연결 및 오류 로그 기록.
- `src/defeature/application/script_generator.py`: defeature 실행 재현용 FreeCAD 스크립트 생성기 추가.
- `src/defeature/application/defeature_usecase.py`: summary/operations에 generated_script 기록 및 자동 스크립트 생성 연결.
- `AGENTS.md`, `README.md`, `docs/spec_defeaturing.md`: defeature_script.py 산출물 명시.
- `src/defeature/domain/schemas.py`: LLM JSON 스키마 검증/기본값 보정 로직 추가.
- `src/defeature/domain/shape_summary.py`: shape 요약 메트릭 생성 로직 추가.
- `src/defeature/application/llm_policy.py`: LLM 정책 프롬프트/파싱을 strict JSON 스키마 기반으로 교체.
- `src/defeature/infrastructure/llm_client_ollama.py`: Ollama HTTP 클라이언트 추가.
- `src/defeature/application/defeature_usecase.py`: LLM 정책 적용, shape_summary 기록, attempts_plan 필터링, llm 메타 기록 추가.
- `scripts/log_experiment.py`: experiments.csv에 실행 결과를 append하는 로거 추가.
- `scripts/batch_defeature.py`: runpy 실행 방식 및 배치 로그 실험 기록 추가.
- `Makefile`: defeature-one 타깃 및 실행 후 실험 로그 기록 추가.
- `prompts/defeature_policy_prompt.md`: LLM 정책 프롬프트 템플릿 추가.
- `tests/test_llm_schema.py`: LLM 스키마 검증 단위 테스트 추가.
- `AGENTS.md`, `README.md`, `docs/spec_defeaturing.md`: LLM 정책/experiments.csv/스키마 필드 업데이트.
- `src/common/infrastructure/runs_logger.py`: runs.csv append 전용 로거(락 포함) 추가.
- `scripts/log_run.py`: per-job JSON을 읽어 runs.csv에 한 줄 기록하는 로거 추가.
- `src/mesh/{domain,application,infrastructure}`: gmsh 기반 메시 실행 유스케이스/CLI 유틸 추가.
- `scripts/mesh_runner.py`: mesh_summary.json/mesh_metrics.json 생성 실행 스크립트 추가.
- `Makefile`: mesh 타깃을 mesh_runner로 교체, eval_models 타깃 추가, runs.csv 로깅 연결.
- `scripts/mesh_batch.py`: mesh_runner + runs.csv 로깅 방식으로 재구성.
- `scripts/batch_defeature.py`: log_run으로 교체 및 runpy 실행 방식 유지.
- `src/defeature/application/defeature_usecase.py`: LLM 정책 스키마 적용, shape_summary 기록, attempts_plan 필터링, DEFATURE_TIME_MS 기록 추가.
- `src/defeature/domain/shape_summary.py`: shape 요약을 operations.json에 기록하도록 연결.
- `AGENTS.md`, `README.md`, `docs/spec_defeaturing.md`: runs.csv/mesh_outputs/eval_models 명시로 업데이트.

2026-01-15
----------
완료
- `src/defeature/application/defeature_usecase.py`: LLM 상태 변수 초기화 위치 오류 수정.
- `Makefile`: RUN_LOG 옵션 추가(로그 제어), EVAL_MODELS 변수 추가, eval_models 로깅 중복 방지.
- `Makefile`: mesh-batch에 RUN_LOG 환경 전달 추가.
- `scripts/mesh_batch.py`: RUN_LOG=0일 때 runs.csv 로깅 생략하도록 수정.
- `AGENTS.md`: mesh_metrics/mesh_summary 스키마 최신화 및 mesh 명령 설명 보정.
- `README.md`: EVAL_MODELS 안내와 runs.csv 중복 방지용 RUN_LOG 사용법 추가.

2026-01-15 (추가)
-----------------
완료
- `src/defeature/infrastructure/llm_client_ollama.py`: Ollama 호출을 requests 기반으로 변경.
- `src/defeature/domain/schemas.py`: LLM 출력 스키마를 selected_groups 중심으로 변경.
- `src/defeature/application/llm_policy.py`: 프롬프트/스키마를 selected_groups JSON으로 갱신, prompts 경로 수정.
- `prompts/defeature_policy_prompt.md`: selected_groups 기준 지시문으로 업데이트.
- `src/defeature/application/defeature_usecase.py`: LLM 선택 그룹 반영, requests 예외 처리, label.json 템플릿 자동 생성 추가.
- `scripts/defeature_runner.py`: LLM 기본 모델(gpt-oss:20b) 및 URL 기본값 적용.
- `scripts/dataset_append.py`: job_dir 기반 JSONL/CSV 데이터셋 append 스크립트 추가.
- `scripts/batch_defeature.py`: 배치 완료 후 dataset_append 호출로 변경.
- `scripts/mesh_batch.py`: mesh 배치에서 기존 runs.csv 로깅 제거.
- `Makefile`: defeature 종료 후 dataset_append 연결, batch-llm 타깃 추가, eval_models 로깅 간소화.
- `AGENTS.md`, `README.md`: datasets/defeature_train.jsonl 및 datasets/runs.csv, label.json 안내 추가.
- `docs/spec_defeaturing.md`: LLM 선택 그룹 스키마(selected_groups)로 갱신.
- `tests/test_llm_schema.py`: LLM JSON 스키마 테스트를 selected_groups 형식으로 갱신.
- `README.md`, `AGENTS.md`: RUN_LOG 관련 안내 제거 및 최신 실행 흐름 반영.
- `AGENTS.md`, `README.md`: LLM 기본 모델(gpt-oss:20b) 안내 추가.

2026-01-15 (라벨링 파이프라인)
-----------------------------
완료
- `src/defeature/application/defeature_usecase.py`: labels.json 템플릿 자동 생성으로 전환.
- `scripts/dataset_append.py`: labels.json 반영 및 reports/runs.csv 컬럼 확장.
- `scripts/report_runs.py`: artifacts 스캔으로 runs.csv 재생성 스크립트 추가.
- `scripts/__init__.py`: report_runs/dataset_append 공용 import을 위한 패키지 마커 추가.
- `Makefile`: batch_defeature/report 타깃 추가.
- `AGENTS.md`, `README.md`: labels.json + reports/runs.csv 라벨링 워크플로우 문서화.

2026-01-15 (배치 진행상황)
-------------------------
완료
- `scripts/batch_defeature.py`: tqdm 기반 진행바 추가 및 Ctrl+C 시 부분 summary 저장.
- `README.md`: 배치 타임아웃 설정 예시(BATCH_LLM_TIMEOUT) 및 tqdm 안내 추가.

2026-01-15 (라벨 편의/타임아웃 기본값)
------------------------------------
완료
- `Makefile`: LLM 기본 타임아웃 120초로 상향, label 타깃 추가.
- `scripts/label_init.py`: labels.json 생성/확인 스크립트 추가.
- `scripts/defeature_runner.py`: LLM 기본 타임아웃 120초로 상향.
- `README.md`, `AGENTS.md`: label 타깃 및 LLM 기본 타임아웃 안내 추가.

2026-01-15 (제거 안정성 보강)
---------------------------
완료
- `src/defeature/infrastructure/freecad_adapter.py`: 원통형 홀 제거 시 그룹 기반 단일 실린더 생성으로 변경.
- `src/defeature/infrastructure/freecad_adapter.py`: 인접 면 포함 높이 계산 + 반경 패딩 적용으로 홀 미충전 보완.
- `src/defeature/infrastructure/freecad_adapter.py`: fuse 후 bbox 확장/유효성 체크 + removeSplitter로 이상 형상 완화.
- `src/defeature/application/defeature_usecase.py`: 홀 제거 시 반경 패딩 파라미터 전달.
- `src/defeature/application/defeature_usecase.py`: 홀 후보 탐지 범위를 preserve_hole_min까지 확장해 중간 크기 홀도 제거 시도.
- `src/defeature/infrastructure/freecad_adapter.py`: 홀 제거 실패 시 fallback(전체 bbox span) 재시도 및 volume 변화 체크 추가.
- `src/defeature/application/defeature_usecase.py`: 홀 반경 패딩을 작은 고정 비율로 조정.
- `src/defeature/infrastructure/freecad_adapter.py`: 인접 planar face의 inner wire 기반 extrude fallback 추가.
- `src/defeature/infrastructure/freecad_adapter.py`: planar face의 inner wire 다중 처리로 비원형/복수 홀 채움 보강.
- `src/defeature/infrastructure/freecad_adapter.py`: 홀 축 방향으로 inner wire를 extrude하는 추가 fallback(axis_wire) 도입.
- `src/defeature/infrastructure/freecad_adapter.py`: 원통면 클러스터링에 축 오프셋 기준을 추가하고, 패딩 후보/ bbox 허용치를 조정해 hole fill 실패를 완화.
- `src/defeature/infrastructure/freecad_adapter.py`: 원통면 그룹핑을 radius+axis 방향 기준으로 되돌려 면 인식 동작을 이전 방식으로 복구.
- `docs/troubleshooting_hole_fill.md`: hole fill 실패 원인/디버깅 절차 트러블슈팅 문서 추가.

대기
- `make run` 로컬 실행으로 FreeCAD 결과 검증.
- `make batch` 로컬 실행으로 배치 출력 검증.

메모
- 제거 작업은 v0에서 stub 처리되며 attempts는 실패로 기록됨.

2026-01-15 (LLM 라벨링 추가)
--------------------------
완료
- `scripts/label_llm.py`: Ollama를 사용해 labels.json을 자동 생성하는 LLM 라벨러 스크립트 추가.
- `Makefile`: label-llm 타깃 추가 및 RUN_LABEL_OUT 지원으로 모델별 라벨 파일 저장 가능.
- `AGENTS.md`, `README.md`: LLM 라벨 생성 명령과 워크플로우 설명 추가.
- `notebooks/defeature_eval.ipynb`: 20b→7b→3b 라벨 생성/비교를 한 파일에서 실행하는 제출용 노트북 추가.
- `notebooks/defeature_eval.ipynb`: 노트북 설명을 한글로 변경하고 실패 시 stdout/stderr를 출력하도록 개선.
- `notebooks/defeature_eval.ipynb`: 사전 점검 셀 추가(FreeCAD/STEP/Ollama 확인) 및 에러 메시지에 stdout/stderr 포함.
- `notebooks/defeature_eval.ipynb`: run()이 실패 시 출력 로그를 항상 보여주고, defeature 셀에서 명시적으로 실패를 알리도록 개선.
- `notebooks/defeature_eval.ipynb`: repo 루트를 자동 탐색하고 make를 -C로 실행하도록 수정(작업 디렉터리 오류 방지).
- `scripts/label_llm.py`: scripts 패키지 import를 위해 ROOT_DIR를 sys.path에 추가.
- `notebooks/defeature_eval.ipynb`: labels.json 존재 시 teacher 라벨 생성 스킵 로직 추가.
- `src/defeature/infrastructure/llm_client_ollama.py`: temperature/seed 옵션 지원 및 파서 추가.
- `src/defeature/infrastructure/llm_adapter.py`: temperature/seed 옵션 지원 추가.
- `scripts/defeature_runner.py`: LLM_TEMPERATURE/LLM_SEED env 파싱 추가.
- `src/defeature/application/defeature_usecase.py`: LLM 호출에 temperature/seed 전달 및 기록.
- `scripts/label_llm.py`: LLM_TEMPERATURE/LLM_SEED 적용 및 라벨 노트에 기록.
- `notebooks/defeature_eval.ipynb`: feature_labels 기준 비교로 좁히고 temperature/seed 고정값 전달.
- `AGENTS.md`, `README.md`: LLM_TEMPERATURE/LLM_SEED 문서화.
- `README.md`: 한글 버전으로 재작성 및 머메이드 플로우차트(세로) 최상단 추가.
