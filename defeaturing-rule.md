AGENTS.md 준수. 목표는 defeaturing data(operations.json) 품질을 높이는 것.
이번 v0의 실무 목표는 "메쉬 생성 시간 단축"이며, 기준은 mesh_size_mm(h) 대비 너무 작은 디테일을 제거/기록하는 것이다.
절대 mm 하드코딩을 피하고, h 기반 비율 규칙을 기본으로 한다.

[입력]

RULES_JSON에 mesh_size_mm(h)를 반드시 포함 (없으면 default 3.0)
STEP_FILE, OUT_DIR, MODE 유지
LLM 연결은 v1에서 하되, v0는 규칙 기반 + (옵션) LLM이 thresholds를 추천하면 반영
[1) 후보 타입 추가 (candidates.type)]

hole_candidate: cylindrical face 기반 (existing)
fillet_candidate: small blend surfaces
chamfer_candidate: small planar strip between two faces
slot_candidate: rectangular through opening
pocket_candidate: blind pocket
[2) thresholds_used (mesh 기반 자동 계산)]
h = mesh_size_mm
기본 임계값(초기 실무값):

remove_hole_max_diameter_mm = 2.0 * h
remove_fillet_max_radius_mm = 0.75 * h
remove_chamfer_max_width_mm = 0.75 * h
remove_slot_max_width_mm = 1.5 * h
remove_pocket_max_depth_mm = 1.5 * h
보존 임계값:
preserve_hole_min_diameter_mm = 4.0 * h
preserve_large_planar_faces_top_n = 10
operations.json에 thresholds_used를 반드시 기록 (최종 적용된 숫자).

[3) 각 후보(candidate)는 최소 파라미터 포함]

refs: 포함된 Face refs(그룹 단위 가능)
estimated_size_mm: (hole_diameter, fillet_radius, chamfer_width, slot_width, pocket_depth 중 가능한 것)
confidence: 0~1
preserve_reason: 보존 규칙에 걸리면 문자열로 기록 ("large_planar_face", "functional_hole", ...)
[4) 그룹핑 규칙(피처 단위 데이터 중요)]

hole_group: 같은 axis + 유사 radius + 연결(edge 공유)인 cylindrical faces를 하나로 묶기
fillet_group: 연속(edge 공유) + 유사 radius의 작은 곡면 스트립 묶기
slot/pocket: 내부 루프 + 주변 측면들 + (있으면) 바닥면을 묶기
각 group은 operations.json에 candidate_groups로 기록하고, group_id 부여.
[5) attempts 기록(제거는 best-effort)]

v0에서는 제거 성공률이 낮아도 됨.
단, 각 attempt는 op, target_refs/group_id, params(thresholds)와 status, error를 반드시 기록.
[6) WORKLOG.md 업데이트]
WORKLOG.md에 한국어로 "어떤 파일에 어떤 후보/룰/스키마를 추가했는지"를 명확히 기록.
이미 완료된 항목 재검토는 금지.
[7) mesh_size_mm(h) 추천 로직 추가 (적용은 입력값 우선)]

STEP import 후 part_obj.Shape.BoundBox로 bbox_diag_mm(대각선 길이)를 계산한다.
bbox_diag_mm = sqrt((XLength)^2 + (YLength)^2 + (ZLength)^2)
추천 메쉬 크기 h_reco_mm을 계산한다:
h_reco_mm = clamp(bbox_diag_mm / 200.0, 1.0, 10.0)
(clamp는 min/max로 제한)
RULES_JSON에 mesh_size_mm(h)가 주어지면:
h_used_mm = mesh_size_mm (입력값 우선)
h_reco_mm은 "추천값"으로만 기록
mesh_size_mm(h)가 없으면:
h_used_mm = h_reco_mm
operations.json의 thresholds_used에 다음을 반드시 포함해 기록한다:
bbox_diag_mm
mesh_size_recommended_mm (h_reco_mm)
mesh_size_used_mm (h_used_mm)
mesh_size_source: "input" | "recommended"
이후 모든 defeaturing 임계값(holes/fillet/chamfer/slot/pocket)은 h_used_mm 기준으로 계산한다.
[8) 규모 분류 기록(선택)]
bbox_diag_mm 기준으로 scale_class를 기록:
small: < 200mm
medium: 200~2000mm
large: > 2000mm
operations.json에 scale_class를 기록한다.



AGENTS.md를 Single Source of Truth로 준수. WORKLOG.md는 한국어로, “어떤 파일에 어떤 기능을 추가/수정했는지” 파일별로 업데이트.

Goal:
(1) make run을 make defeature로 명확히 교체(단 run은 alias로 유지)
(2) defeaturing 단계 timing(시작/끝/경과초 + LLM 경과초)을 summary.json과 operations.json에 기록
(3) make mesh 단계 추가: artifacts/<job_id>의 input.step vs defeatured.step에 대해 Gmsh CLI로 meshing 수행, mesh_time_sec/요소수/노드수/성공여부를 before/after JSON으로 저장
(4) bbox 기반 mesh size 추천값(h_reco_mm)을 계산해 mesh metrics에 기록 (실제 사용 mesh h는 RUN_MESH_H 우선, 없으면 추천값 사용)

Constraints:
- Headless only (no FreeCADGui/FemGui imports).
- 실패해도 artifacts는 반드시 생성: summary.json, operations.json, before_metrics.json(이미 있음), mesh_metrics_before.json(가능하면), mesh_metrics_after.json(가능하면/없으면 skipped 기록).
- FreeCAD CLI는 extra argv를 파일로 오인할 수 있으니 입력은 env vars로만.
- Gmsh는 Docker가 아니라 host에서 실행한다고 가정(사전 설치는 사용자 영역). 실패 시에도 mesh_metrics_*.json은 "failed" 상태로 기록.
- 응답은 반드시: Goal / Files changed / Exact run command(s) / Expected artifacts / Notes.

============================================================
A) Makefile 수정 (루트 Makefile)
============================================================

1) 기존 run 타깃은 삭제하지 말고 alias로 변경:
- 기존: make run이 freecadcmd를 호출하던 로직을
- 변경: make run은 make defeature를 호출하는 alias

2) 새 타깃 make defeature 추가:
- 현재 make run에서 쓰던 환경변수 셋업을 그대로 가져오되,
  OUT_DIR 기본값은 artifacts/$(shell date +%Y%m%d_%H%M%S)
- freecadcmd 실행 형태는 반드시:
  /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -c "import runpy; runpy.run_path('scripts/defeature_runner.py', run_name='__main__')"
- env vars: STEP_FILE, OUT_DIR, MODE, RULES_JSON, SELECTED_ITEMS_JSON, LLM_MODEL, LLM_URL, LLM_TIMEOUT_SEC
- 기존 변수 이름 유지하되, Makefile에서는 RUN_*를 받고 env로 export하는 방식 유지

3) 새 타깃 make mesh 추가:
- 입력: RUN_JOB (필수) = artifacts/<job_id> 경로
- 동작:
  - python3 scripts/mesh_benchmark.py --job "$(RUN_JOB)" --which before [--h $(RUN_MESH_H)]
  - python3 scripts/mesh_benchmark.py --job "$(RUN_JOB)" --which after  [--h $(RUN_MESH_H)]
- after 단계는 $(RUN_JOB)/defeatured.step가 없으면 "skipped"로 기록하고 정상 종료

4) 새 타깃 make defeature-batch / make mesh-batch (옵션이지만 가능하면 추가):
- defeature-batch: python3 scripts/batch_defeature.py (현재 batch 스크립트가 scripts/가 아니라면 위치에 맞춰 조정)
- mesh-batch: artifacts/batch_* 폴더를 순회하며 각 job에 make mesh RUN_JOB=... 실행 (간단 구현: python 배치 스크립트로)

============================================================
B) defeature runner timing 기록 (scripts/defeature_runner.py 및 usecase)
============================================================

전제: 현재 src/defeature/* 구조(Feature-first clean architecture)를 유지.

1) summary.json 스키마 확장:
- summary.json에 아래 필드 추가/갱신
  - "started_at": ISO8601 (local time ok)
  - "finished_at": ISO8601
  - "timing": {
      "defeature_elapsed_sec": float,
      "llm_elapsed_sec": float | null,
      "llm_status": "used|skipped|failed"
    }

2) operations.json에도 timing 기록(선호):
- operations.json root에 "timing" 추가:
  - "timing": {
      "defeature_elapsed_sec": float,
      "llm_elapsed_sec": float | null,
      "mesh_h_reco_mm": float | null
    }
- 이미 thresholds_used가 있다면 그 옆에 유지

3) LLM 호출이 실제로 붙어있다면:
- LLM 호출 전후로 perf_counter로 재서 llm_elapsed_sec 기록
- LLM 미사용이면 llm_status="skipped" llm_elapsed_sec=null
- 실패하면 llm_status="failed" 에러는 summary.notes 또는 summary.error에 간단 기록
- LLM 출력이 JSON 스키마를 못 맞추면 fallback으로 규칙 기반으로 진행, but llm_status는 "failed"로 기록

4) 시간 측정 위치:
- 가장 바깥 orchestration(usecase)에서 전체 defeaturing 구간을 감싸서 측정
- started_at/finished_at은 runner에서 찍어도 OK(일관성 유지)

============================================================
C) Mesh benchmark 스크립트 추가 (scripts/mesh_benchmark.py 신규)
============================================================

새 파일: scripts/mesh_benchmark.py

요구사항:
- CLI args:
  - --job <artifacts/job_dir> (필수)
  - --which before|after (필수)
  - --h <float> (선택)  # mm
- 입력 step 파일:
  - before => <job>/input.step
  - after  => <job>/defeatured.step (없으면 skipped JSON 생성 후 종료)
- 출력:
  - before => <job>/mesh_metrics_before.json
  - after  => <job>/mesh_metrics_after.json

메트릭 JSON 스키마(v0):
{
  "job_id": "<foldername>",
  "which": "before|after",
  "status": "completed|failed|skipped",
  "reason": "<skipped/failed reason or null>",
  "input_step": "input.step|defeatured.step",
  "gmsh": { "version": "<string or null>", "command": "<string>" },
  "mesh": {
    "h_used_mm": <float or null>,
    "h_reco_mm": <float or null>,
    "h_source": "override|recommended|unknown",
    "mesh_time_sec": <float or null>,
    "num_nodes": <int or null>,
    "num_elements": <int or null>,
    "output_msh": "<relative path or null>"
  },
  "bbox_diag_mm": <float or null>
}

구현 상세:
- bbox_diag_mm 및 추천 h 계산:
  - job/before_metrics.json 에서 bbox_diag_mm를 읽을 것
  - 없으면 null
  - h_reco_mm = clamp(bbox_diag_mm/200, 1.0, 10.0) (bbox_diag_mm가 있을 때만)
- h_used_mm 결정:
  - --h가 주어지면 h_used_mm=--h, h_source="override"
  - 아니면 h_reco_mm가 있으면 사용, h_source="recommended"
  - 둘 다 없으면 3.0 사용, h_source="unknown"
- Gmsh 실행:
  - output msh: <job>/mesh_<which>.msh
  - command 예:
    gmsh "<step_path>" -3 -clmax <h_used_mm> -o "<msh_path>" -format msh2
  - subprocess로 실행, stdout/stderr 캡처(문자열로 metrics에 넣을 필요는 없고 실패 reason에 요약)
  - 시간은 perf_counter로 측정
- 요소수/노드수 파싱:
  - 가장 쉬운 방식: gmsh 실행 후 `gmsh "<msh>" -info` 출력에서 Nodes/Elements를 regex로 파싱
  - 또는 msh 파일 헤더에서 직접 파싱(가능하면 -info가 더 간단)
  - 파싱 실패해도 completed는 유지, nodes/elements는 null
- gmsh 버전:
  - `gmsh --version` 호출해서 문자열 기록(실패하면 null)

실패/스킵 처리:
- after인데 defeatured.step 없으면 status="skipped" reason="defeatured.step not found"
- gmsh 실행 실패하면 status="failed" reason에 returncode/요약
- 어떤 경우든 mesh_metrics_*.json은 반드시 생성

============================================================
D) AGENTS.md / README.md / WORKLOG.md 업데이트
============================================================

1) AGENTS.md
- Commands 섹션에 아래 추가/갱신:
  - make defeature (기본)
  - make run (alias)
  - make mesh RUN_JOB=...
- Output artifacts 목록에 아래 추가:
  - mesh_metrics_before.json
  - mesh_metrics_after.json
  - mesh_before.msh / mesh_after.msh (선택, 생성되면 기록)

2) README.md
- “How to run”에 defeature → mesh 순서 명시
- 예시 커맨드 포함

3) WORKLOG.md (한국어)
- 상단 To Do/Done 갱신
- 이번 변경사항을 파일별로 기록:
  - Makefile: defeature/mesh 타깃 추가, run alias 처리
  - scripts/mesh_benchmark.py: gmsh 기반 meshing 벤치마크 추가
  - defeature runner/usecase: timing 기록 추가
  - AGENTS/README: 문서 갱신

============================================================
E) 완료 조건(DoD)
============================================================

1) make defeature RUN_STEP=input_files/<sample>.stp 실행 시
- artifacts/<job_id>/summary.json + operations.json + before_metrics.json 생성 확인
- summary.json에 timing.defeature_elapsed_sec 존재

2) make mesh RUN_JOB=artifacts/<job_id> 실행 시
- mesh_metrics_before.json 생성
- defeatured.step가 있으면 mesh_metrics_after.json도 생성
- 없으면 after는 skipped JSON 생성

Return in response:
- Files changed list
- Exact commands to run (defeature + mesh)
- Expected artifacts list

============================================================
Now implement all above.
