# ROMANCER 코드 분석과 개선

> 한 줄 요약: RAND의 핵 위기 확전 모델 ROMANCER의 공개 코드를 분석해 '인간다운 오류'를 만드는 부분의 결함 8개를 고치고, 이 모형에서는 상대 위협을 한 단계 높게 읽는 오인식 하나가 반복되는 것만으로 정체 상태가 상호 핵전쟁으로 바뀐다는 것을 확인했습니다.

- **학번**: 1002628901
- **이름**: 황성원 (Seongwon Hwang, 국방대학교 박사과정)
- **과목**: 에이전틱 AI (2026년 2학기)

## 📌 개요

- **문제**: ROMANCER는 핵 위기 확전을 다루는 다중 에이전트 모형입니다. 이론은 아무도 전쟁을 원하지 않아도 지도자들이 서로를 잘못 읽고 스트레스 속에서 잘못 판단하면 위기가 커질 수 있다고 봅니다. **실제 Python 코드는 이런 인간의 오류를 제대로 구현하고 있는가?**
- **한 일**
  1. RAND 보고서 두 편과 코드(커밋 `8c939e2`)를 읽고, 이론 요소 14개를 코드와 대응시켰습니다.
  2. 결함 18개를 찾았습니다. 그중 여럿은 프로그램이 멈추지 않고 틀린 결과를 내는 *조용한 실패*입니다.
  3. 그중 8개를 최소한으로 고치고(8개 파일, +28 / −19행) 같은 조건에서 원본과 수정본을 비교했습니다.
  4. 꺼져 있던 오인식 경로를 되살리고, Blue가 Red의 위협 k를 k+1로 읽는 '읽기 표'를 넣어 실험했습니다.
- **에이전틱 AI 관점**: 에이전트는 모델과 하네스로 이뤄집니다. ROMANCER는 사건 흐름은 탄탄하지만 관찰·검증·거버넌스가 약해 조용한 실패가 드러나지 않았습니다.

## 📊 핵심 결과 (Blue θ = 0.2, Red θ = 0.7, 하루 모의, 시드 고정)

| | 원본 코드 | 수정 코드 |
|---|---|---|
| 정상 지각 | 둘 다 Bellicosity에서 멈춤. 결의 추정 R̂가 0.5 → 0.8 → 0.5 → 0.0으로 깎임 | 둘 다 Bellicosity에서 멈춤. 첫 확전이 1,000초 빨라짐. R̂는 0.5 → 0.8 → 1.0으로 오름 |
| Blue가 Red의 위협을 한 단계 높게 읽음 | Blue는 Nuclear War, Red는 Hot War에서 멈춤(R̂가 0으로 깎였기 때문) | **두 나라 모두 Nuclear War** (Blue의 오독 7회) |

![정상 지각과 오인식에서의 단계 변화](docs/images/rung_paths.png)

하루짜리 데모의 한 설정에서 얻은 결과입니다. 오인식이 핵전쟁을 일으킨다는 뜻이 아니라, *이 모형 안에* 그런 확전 경로가 있다는 뜻입니다.

## 📁 폴더 안내

| 폴더 | 내용 |
|---|---|
| [`src/`](src/) | 작성한 코드: 수정 패치(`romancer_fixes.patch`, `apply_fixes.py`), 실험 실행기, 결함 확인 스크립트, 결과 요약 스크립트, 웹에서 바로 볼 수 있는 수정된 RAND 파일 8개 |
| [`presentation/`](presentation/) | 최종 발표 자료 20장(발표자 노트 포함): 영어 `1002628901_final.pptx` / `.pdf`, 한국어 `1002628901_final_KR.pptx` / `.pdf` |
| [`docs/`](docs/) | [기능](docs/features.md) · [구조](docs/architecture.md) · [빌드](docs/build.md) · [실행](docs/run.md) · [참고 문헌](docs/references.md) (영어) |
| [`execution_files/`](execution_files/) | `run_all.bat`(Windows), `run_all.sh`(Linux/macOS): 한 번 실행으로 모든 확인과 실험을 재현 |
| [`others/`](others/) | 보고서 전문(한국어 PDF), 발표 스크립트, 실행 결과 파일 |

## ⚙️ 실행 방법 (약 5분)

1. [Git](https://git-scm.com/downloads)과 [Python 3.12 이상](https://www.python.org/downloads/)을 설치합니다. (Windows는 설치 첫 화면에서 **"Add python.exe to PATH"** 체크)
2. 이 폴더를 받습니다.

   ```bash
   git clone --filter=blob:none --sparse https://github.com/cstpeace0191/Agentic_AI-Projects_2026_2.git
   cd Agentic_AI-Projects_2026_2
   git sparse-checkout set students/1002628901
   ```

3. 실행합니다.
   - **Windows**: `students/1002628901/execution_files/run_all.bat` 더블클릭
   - **Linux / macOS**: `bash students/1002628901/execution_files/run_all.sh`

보고서 6장·부록 C의 확인 스크립트는 원본 그대로 `src/report_checks/`에 있습니다. 7장의 수정·실험 스크립트는 부록 D를 바탕으로 2026년 12월 6일에 다시 구성했고, 7장의 수치를 그대로 재현합니다(대응표: [src/README.md](src/README.md)).

스크립트가 RAND ROMANCER(커밋 `8c939e2`)를 받아 수정본을 만들고, 패키지를 설치한 뒤, 결함 확인과 하루짜리 모의 12회를 돌려 `summary.md`를 만듭니다. API 키는 필요 없습니다. 자세한 내용은 [docs/run.md](docs/run.md)에 있습니다.

## 🤖 AI 활용

코드 분석, 실행 검증, 수정 실험, 발표 자료와 문서 초안 작성에 AI 코딩 에이전트 **Claude(Anthropic)** 를 많이 활용했습니다. 연구 질문과 방향 설정, 결과 검토와 해석은 직접 했습니다. 자세한 내용은 [docs/references.md](docs/references.md#ai-tools-used)에 있습니다.

## 📄 라이선스

`src/fixed_files/`의 파일은 MIT 라이선스인 RAND ROMANCER를 수정한 것입니다([`src/fixed_files/LICENSE-RAND-ROMANCER.txt`](src/fixed_files/LICENSE-RAND-ROMANCER.txt)).
