# ROMANCER 실행 검증 스크립트와 로그

보고서 11.3절과 부록 A의 실행 검증을 재현하는 파일이다. 저장소 파일은 고치지 않았고, 데모 폴더는 복사본에서 실행했다.

- 대상: RANDCorporation/ROMANCER 커밋 8c939e2(2024-10-14)
- 환경: Linux x86_64, Python 3.13.18, `pip install -r requirements.txt`(numpy 2.5.5, scipy 1.18.1, matplotlib 3.11.2, cartopy 0.26.0, shapely 2.2.0, dill 0.4.1, networkx 3.7, pytest 9.2.0)
- 실행일: 2026년 11월 18–19일, `MPLBACKEND=Agg`
- 로그의 `<repo>`는 저장소 경로, `<work>`는 작업 폴더, `<venv>`는 가상환경 경로다.

## 준비

```
git clone https://github.com/RANDCorporation/ROMANCER && cd ROMANCER && git checkout 8c939e2
python3 -m venv venv && venv/bin/pip install -r requirements.txt
cp -r demo/hotline /path/to/work/hotline      # 데모는 복사본에서 실행
```

모든 스크립트는 `scripts/romancer_alias.py`를 먼저 등록한다. `environment.py` 6행만 `romancer.romancer` 접두어를 쓰기 때문이며, 별칭은 `romancer.romancer.X`를 이미 설치된 `romancer.X`로 연결할 뿐 코드를 바꾸지 않는다.

## 스크립트와 11.3 표의 대응

| 11.3 번호 | 스크립트 | 실행 | 로그 |
| --- | --- | --- | --- |
| 1 | (별칭 없이 데모 실행) | `python hotline_demo.py` | logs/hotline/import_failure_as_installed.txt |
| 2 | run_commandpe.py, run_commandpe_actions.py | `python scripts/run_commandpe_actions.py <commandpe 복사본>` | logs/commandpe/ |
| 4, 10(메시지) | unit_checks.py | `python scripts/unit_checks.py <hotline 복사본>` | logs/checks/unit_checks.txt |
| 6, 13 | cbr_peace_test.py | `python scripts/cbr_peace_test.py <hotline 복사본>` | logs/checks/cbr_peace_test.txt |
| 11(첫 확전 6,859.6초), 9.6 추적 | run_hotline_traced.py | `python scripts/run_hotline_traced.py <hotline 복사본> plain` | logs/hotline/plain.txt |
| 8.6, 9.6(큐 비우기) | queue_clear_check.py | `python scripts/queue_clear_check.py <hotline 복사본>` | logs/checks/queue_clear_check.txt |
| 15(재현성) | run_hotline_traced.py | `PYTHONHASHSEED=0,1,2`로 plain, 그리고 joker 3회, cbr-run 2회 | logs/determinism/ |
| 17(테스트) | alias_plugin.py | `cd test && pytest -p alias_plugin` | logs/pytest/ |
| 18(되감기 뒤 재생) | rewind_test.py | `python scripts/rewind_test.py` | logs/checks/rewind_test.txt |

`run_hotline_traced.py`의 모드: `plain`(기본 실행), `main`(데모의 `__main__`과 같은 경로), `default-amyg`(기본 편도체), `cbr-run`(학습한 CBR로 결정), `joker`(Blue를 Joker로).
