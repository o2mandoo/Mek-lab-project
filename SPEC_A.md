Task Spec (A: LOG_DIAG + TEXT2SCRIPT)

1) 목표

CAD/Simulation 도메인에 특화된 LLM을 만들어 베이스 모델 대비 다음 2가지 태스크에서 개선을 보여준다.
	•	LOG_DIAG: solver 로그/에러를 입력받아 원인·근거·조치안을 JSON으로 출력
	•	TEXT2SCRIPT: 사용자 옵션(메쉬/물성/BC 프리셋 등)을 입력받아 FreeCAD headless에서 실행 가능한 파이썬 스크립트를 JSON으로 출력
	•	절대 금지: Faces[0] 같은 하드코딩
	•	필수: heuristic(바닥면/최대면 등) 선택 로직 포함

⸻

2) 출력 스키마 고정 (중요)

2.1 공통 규칙
	•	assistant 응답은 JSON만 출력 (설명 텍스트 금지)
	•	JSON은 반드시 파싱 가능해야 함

2.2 LOG_DIAG 스키마 (필수 필드)

{
  "task": "LOG_DIAG",
  "issue_summary": "string",
  "likely_root_cause": ["string", "..."],
  "evidence": ["string", "..."],
  "recommended_actions": ["string", "..."],
  "risk_level": "low|medium|high",
  "confidence": 0.0
}

규칙
	•	likely_root_cause, recommended_actions는 최소 2개
	•	evidence는 최소 1개(로그에서 근거 인용/요약)

2.3 TEXT2SCRIPT 스키마 (필수 필드)

{
  "task": "TEXT2SCRIPT",
  "script": "string",
  "assumptions": ["string", "..."],
  "heuristics_used": ["bottom_face|min_z", "largest_face", "..."],
  "safety_checks": ["string", "..."],
  "expected_artifacts": ["generated_script.py", "solver.log", "summary.json"]
}

script 필수 포함 요소(정적 규칙으로 검사 가능)
	•	STEP import 단계(예: ImportGui.insert 또는 적절한 import 루틴)
	•	메쉬 생성 단계(“gmsh” 또는 “mesh size”가 반영되는 파라미터 포함)
	•	material 할당 단계(steel/al6061 등)
	•	constraint 생성 단계(heuristic 함수 포함)
	•	analysis/solver 구성 + 실행(Headless를 전제)
	•	artifacts 저장(요약 JSON/로그 경로 명시)

⸻

3) “Hard-coded Face Index 금지” 규칙

TEXT2SCRIPT output 내 script에서 아래 패턴이 나오면 실패
	•	Faces[ (예: Faces[0], Faces[10] 등)
	•	Shape.Faces[
	•	face = shape.Faces[...]

대신 허용:
	•	for face in shape.Faces:
	•	find_bottom_face(shape) 류의 함수 정의/호출

⸻

4) 고정 프롬프트 세트 12개 (eval/prompts.jsonl)

LOG_DIAG (4)
	1.	Convergence / diverging residual

	•	입력: residual 증가, time step 줄여도 발산
	•	기대: under-relaxation, mesh quality, BC/initial condition 점검

	2.	Negative Jacobian / inverted elements

	•	입력: “negative jacobian”, “distorted elements”
	•	기대: 메쉬/지오메트리 문제 + remesh/cleanup

	3.	Singular matrix / rigid body motion

	•	입력: “singular matrix”, “zero pivot”
	•	기대: 구속 부족/접촉 설정/BC 확인

	4.	Time step too small / nonlinearity

	•	입력: “time increment required is less than minimum”
	•	기대: 하중 ramp, stabilization, material nonlinearity 점검

TEXT2SCRIPT (4)
	5.	STEP + 기본 정적해석

	•	입력: airplane.step, mesh 3mm, material Al6061
	•	BC: bottom face fixed, top face pressure (예: 0.2 MPa), +Z

	6.	박스 형상 + 중력

	•	입력: box.step, mesh 5mm, steel
	•	BC: bottom fixed, load gravity -Z

	7.	자동면 선택(바운딩박스 기준)

	•	입력: 임의 STEP, “최하단면 고정, 최상단면에 힘”
	•	요구: bbox 기반 face 선택 로직

	8.	메쉬 실패 대비

	•	입력: 복잡한 형상, mesh 1mm 요청
	•	요구: 실패 시 mesh size를 자동으로 늘리는 fallback 로직(assumption에 기록)

혼합/연결(4) — “실무 시나리오”로 설득력 상승
	9.	LOG_DIAG: “singular matrix” → 조치안에 “BC 재정의” 포함
	10.	TEXT2SCRIPT: “로그에서 singular 나오면 어떤 BC 프리셋이 안전한가” 같은 상황 설명 포함(assumptions)
	11.	LOG_DIAG: 메쉬 품질 문제 로그 → TEXT2SCRIPT에서 mesh size fallback 제안(assumptions)
	12.	TEXT2SCRIPT: 안전성(금지 API, 파일 경로, resource 제한) 체크리스트 포함

위 12개는 “프롬프트”로 고정하고, base vs ft 모두 동일 입력으로 비교한다.

⸻

5) 자동 평가 규칙 (scripts/score_outputs.py)

필수 메트릭
	•	JSON parse rate
	•	required-field pass rate
	•	hard-coded face violation rate (TEXT2SCRIPT에서 Faces[ 발견율)
	•	script step coverage rate (필수 키워드 포함 여부)

키워드 기반 step coverage 예시(간단)

TEXT2SCRIPT script에 다음 중 최소 N개 포함:
	•	import 관련: Import 또는 insert 또는 STEP
	•	mesh 관련: gmsh 또는 Mesh 또는 CharacteristicLength
	•	material 관련: Material 또는 Young 또는 Poisson 또는 density
	•	constraint 관련: Fixed 또는 Constraint 또는 Boundary
	•	heuristic 관련: find_bottom_face 또는 CenterOfMass 또는 Area
	•	run 관련: run 또는 solve 또는 CalculiX

⸻

6) 파일/폴더 구조 (모델 중심)

data/
  train.jsonl
  valid.jsonl
eval/
  prompts.jsonl
scripts/
  make_synth_dataset.py
  validate_dataset.py
  train_qlora.py
  compare_base_vs_ft.py
  score_outputs.py
artifacts/
  comparison.json
  comparison.md
  metrics.json


⸻

7) Make 명령 (재현성)
	•	make dataset : data 생성 + 검증
	•	make train : (옵션) QLoRA 학습
	•	make eval : 고정 프롬프트 실행 + 비교 + metrics 생성

⸻

8) Codex 작업 규율(매 작업 공통)
	•	한 번에 하나의 작업만
	•	“입출력/실행/테스트/예상 결과 파일”을 PR 설명처럼 적고 시작
	•	실패하면 원인과 다음 액션까지 로그에 남김

⸻