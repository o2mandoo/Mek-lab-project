🏛️ FreeCAD Universal CAE Agent + CAD/Simulation LLM — Project Guidelines (v1.1)

1. One-liner (한 줄 정의)

이 프로젝트는 CAD/Simulation 도메인에 특화된 LLM(튜닝/평가 포함) 을 만들고, 그 모델을 활용해 STEP → FreeCAD+CalculiX 정적해석 자동화를 수행하는 재현 가능한 MVP를 제공한다.

⸻

1. Project Mission (목표)

1.1 Primary Mission (과제 핵심: Model-first)

CAD/Simulation 도메인에 특화된 LLM을 구축하여 다음 태스크에서 베이스 모델 대비 개선을 보여준다.

Target Tasks (최소 2개 권장)
	•	LOG_DIAG: solver 로그/에러 → 원인/근거/조치안을 JSON으로 출력
	•	TEXT2SCRIPT or TEXT2DECK: 폼 입력 또는 자연어 요구 → FreeCAD 스크립트/CalculiX input(.inp) 생성
	•	(옵션) SCRIPT_VALIDATE: 생성 스크립트의 누락/위험 요소 검출

1.2 Secondary Mission (데모/응용: Agent Track)

비전문가도 사용할 수 있는 CAE 자동화 에이전트를 구축한다.
사용자가 STEP 형상을 업로드하고 옵션(메쉬/물성/해석/BC 프리셋)을 선택하면 FreeCAD + CalculiX 기반 구조 정적 해석을 자동 수행한다.

Core Value
“Automation through Logic, not Hard-coding.”
	•	Face 인덱스(Faces[0]) 같은 하드코딩 금지
	•	기하학적 추론(heuristics)으로 타겟(바닥면/최대면 등) 선택

Target Domain
	•	v1: Structural Static Analysis (구조 정적 해석)
	•	v2+: Modal/Buckling/Thermal 등

⸻

2. Deliverables & Success Criteria (제출물 / 성공 기준)

2.1 필수 제출물(과제 요구 충족)
	1.	재현 가능한 코드(Notebook 또는 scripts)
	•	dataset 생성/검증 → (옵션)튜닝 → 평가(베이스 vs 튜닝)
	2.	1–2페이지 리포트
	•	데이터 설계, 튜닝 선택 이유, 평가 결과(정량+샘플), 인사이트
	3.	(옵션) dataset(jsonl/csv)

2.2 성공 기준(“개선”을 수치로 보여주기)
	•	JSON parse rate ↑
	•	required-field pass rate ↑ (필드 누락률 ↓)
	•	(TEXT2DECK/SCRIPT) 형식 규칙 통과율 ↑ (필수 섹션/키워드 포함)
	•	(LOG_DIAG) 액션 항목의 구체성/근거 포함률 ↑ (휴리스틱 점수 가능)

⸻

3. Scope & MVP Definition (범위 고정 / MVP)

3.1 Model Track MVP (필수)
	•	고정 프롬프트 세트(최소 12개)
	•	베이스 vs 튜닝 비교 산출물 자동 생성
	•	artifacts/comparison.json, artifacts/metrics.json, artifacts/comparison.md

3.2 Agent Track MVP (선택, 데모용)
	•	STEP 업로드 ✅
	•	폼 옵션 선택 ✅
	•	Mesh size (mm)
	•	Material (Steel/Al6061 등)
	•	Analysis type (Static only)
	•	BC preset (Fixed + Load preset)
	•	자동 실행 ✅
	•	Import → Meshing → Material → Constraints → Solve → Result summary
	•	결과 저장 ✅
	•	artifacts/<job_id>/...에 저장

의도적 제한(중요)
	•	BC/Load는 “프리셋 + heuristic face selection” 기반
	•	의미 기반(날개/동체) 인식은 v2 이후

⸻

4. Environment & Tech Stack (환경 / 기술 스택)

4.1 개발 장비
	•	Local: Apple Silicon MacBook Pro (M4 Pro)
	•	OS: macOS Sequoia
	•	Container: Docker Desktop

4.2 실행 전략(LLM/CAE)
	•	Inference (Local): 로컬 OSS ~20B Quantized를 호스트에서 서빙
	•	llama.cpp / MLX server 권장
	•	컨테이너는 LLM_BASE_URL=http://host.docker.internal:<port>
	•	Training (Cloud): Colab/원격 GPU
	•	Unsloth + LoRA/QLoRA (권장)

주의: macOS Docker는 Metal 가속이 제한적이므로 “LLM은 호스트”, “CAE는 컨테이너” 분리가 안정적이다.

4.3 소프트웨어 스택
	•	Backend: FastAPI (선택, 데모용)
	•	CAE: FreeCAD 0.21+ (Headless)
	•	Solver: CalculiX(ccx)
	•	Mesher: Gmsh
	•	Model stack(튜닝): transformers/datasets/peft/trl + bitsandbytes(가능 시)
	•	Testing: pytest, Lint/Format: ruff

⸻

5. Architecture (4-Tier Clean Architecture) — 두 트랙에 공통 적용

5.1 Layer Responsibilities
	1.	Presentation: API/CLI (UI는 얇게)
	2.	Application: UseCases (dataset/train/eval/run orchestration)
	3.	Domain: 규칙/스키마/검증/heuristics (외부 의존성 0)
	4.	Infrastructure: LLM client, FreeCAD runner, storage, docker controller

5.2 Ports 표준
	•	LLMClientPort, StoragePort
	•	FreeCADRunnerPort, MesherPort, SolverPort
	•	(모델 트랙) TrainerPort, EvaluatorPort

⸻

6. Data & Output Contracts (데이터/출력 규격 고정)

6.1 Dataset Schema (JSONL 고정)
	•	id, task, messages, meta
	•	assistant output은 JSON only

6.2 Model Output Contracts (task별 필수 필드)
	•	LOG_DIAG:
	•	issue_summary, likely_root_cause[], evidence[], recommended_actions[], risk_level
	•	TEXT2SCRIPT:
	•	script, assumptions[], heuristics_used[], safety_checks[], expected_artifacts[]
	•	TEXT2DECK(선택):
	•	solver, input_deck, assumptions[], sanity_checks[]

⸻

7. Evaluation Design (평가 설계: 과제의 중심)

7.1 고정 프롬프트 세트
	•	최소 12개 (task별 4개 이상)
	•	동일 입력으로 base vs finetuned 비교

7.2 자동 지표(최소)
	•	JSON parse rate
	•	required-field pass rate
	•	규칙 통과율(스크립트/덱의 필수 섹션 존재, 금지 API 미포함)
	•	(옵션) LOG_DIAG 액션 항목 품질 휴리스틱(근거 포함 여부 등)

7.3 산출물
	•	artifacts/comparison.json (raw)
	•	artifacts/comparison.md (사람이 읽는 버전)
	•	artifacts/metrics.json (정량)

⸻

8. Key Implementation Rules (핵심 구현 규칙)

8.1 절대 규칙: Hard-coded Face Index 금지

❌ 금지: Faces[0]
✅ 권장: heuristic selection 함수 호출

8.2 Heuristic Selection Strategy (v1 필수)
	•	bottom_face, top_face, largest_face
	•	bbox_extreme_face(axis, min/max)
	•	planar_face(가능하면)

⸻

9. FreeCAD Scripting Pattern (Agent 트랙 표준)

스크립트 단계(주석 포함):
	1.	Import STEP
	2.	Sanity check(solid/scale/bbox)
	3.	Meshing(Gmsh, target size)
	4.	Material assign
	5.	Constraints(heuristics)
	6.	FEM Analysis + CalculiX
	7.	Run(headless)
	8.	Result extraction (max Von Mises 등)
	9.	Artifacts 저장

⸻

10. Docker & Reproducibility (재현성 규칙)

10.1 원칙
	•	CAE 실행(FreeCAD+ccx+gmsh)은 Docker에서 재현 가능해야 함
	•	스크린샷 필요 시 xvfb 사용(옵션)

10.2 Artifacts 규칙
	•	artifacts/<job_id>/ 하위에:
	•	input.step, generated_script.py, solver.log, summary.json, result.png(옵션)

⸻

11. API Design (Form-based UI 우선, 선택)

챗봇 UI는 v1 제외.
v1은 “폼 입력 → 실행”으로 제한.
	•	GET /health
	•	POST /jobs (STEP + options)
	•	GET /jobs/{id}
	•	GET /jobs/{id}/artifacts
	•	POST /jobs/{id}/run

⸻

12. Vibe Coding Rules (Codex 작업 규율)

12.1 매 작업마다 포함
	•	Goal, 변경 파일, 입출력 스키마, 실행 명령, 테스트, 예상 산출물

12.2 DoD (프로젝트 전체)
	•	make format/lint/test 통과
	•	make eval 실행 시 metrics.json 생성
	•	(선택) 샘플 STEP 1개로 job 실행 → summary.json 생성

⸻

13. Workflow (권장 작업 순서: 모델 우선)
	1.	스키마/고정 프롬프트/평가 스크립트 먼저 확정
	2.	dataset 생성 + 검증기
	3.	LoRA/QLoRA 튜닝 스크립트(옵션)
	4.	base vs ft 비교 리포트 자동 생성
	5.	(선택) Agent 데모: FreeCAD Runner + jobs API 연결

⸻

14. Philosophy

우리는 “앱”이 아니라 도메인 특화 모델을 만드는 것이 1순위다.
앱은 모델이 쓰일 자리를 보여주는 가벼운 데모다.
유연(Flexible), 논리적(Logical), 재현 가능(Reproducible).

⸻

