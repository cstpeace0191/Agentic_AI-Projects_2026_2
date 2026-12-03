# 다중 에이전트 기반 볼 혼합 최적화 디지털 트윈

## 프로젝트 개요

본 프로젝트는 디지털 트윈 시뮬레이션 환경에서 볼 혼합 최적화를 수행하는 다중 에이전트 시스템입니다. 디지털 트윈의 시뮬레이션 모델 파라미터화를 위한 LLM 기반 다중 에이전트 시스템 연구를 기반으로 구현되었습니다.

본 애플리케이션은 Flask 웹 인터페이스, Google Gemini, Google ADK, 시뮬레이션 기반 최적화, 실험 기록을 위한 영구 메모리, 안전성 검증, 평가 및 사용자 피드백 기능을 통합합니다.

## 주요 기능

- 관찰, 계획, 의사결정 및 요약을 위한 다중 에이전트 워크플로
- 챗봇 인터페이스를 통한 자연어 명령
- 가벼운 볼, 일반 볼, 무거운 볼의 디지털 트윈 시뮬레이션
- Google Gemini 및 Google ADK 연동
- SQLite 기반 실험 기록 및 학습 메모리
- 후보 행동에 대한 안전성 검증 및 평가
- 최적화 과정 중 사용자 피드백 반영
- 혼합 품질 및 공간 균일성 지표

## 사용 기술

Python, Flask, Flask-SocketIO, Google Gemini, Google ADK, NumPy, Matplotlib, SQLite

## 프로젝트 구조

- `src/` - 애플리케이션 소스 코드 및 시뮬레이션
- `docs/` - 프로젝트 문서
- `presentation/` - 최종 발표 자료

## 문서

- [주요 기능](docs/features.md)
- [시스템 아키텍처](docs/architecture.md)
- [빌드 및 환경 설정](docs/build.md)
- [프로젝트 실행 방법](docs/run.md)
- [참고 문헌](docs/references.md)

## 실행 방법

설치, 환경 설정 및 실행 방법은 [프로젝트 실행 방법](docs/run.md)을 참고하십시오.

## 참고 연구

Xia et al. (2024), *LLM Experiments with Simulation: Large Language Model Multi-Agent System for Simulation Model Parametrization in Digital Twins.*

https://arxiv.org/abs/2405.18092
