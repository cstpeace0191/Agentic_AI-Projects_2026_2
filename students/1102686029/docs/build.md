# 개발 환경과 빌드

이 프로젝트는 Python 스크립트라 컴파일 단계가 없습니다. "빌드"는 실험용·데모용 컨테이너 이미지를 만드는 것입니다.

## 개발·실행 환경

| 용도 | 환경 |
|---|---|
| GPU 실험 | Jetson AGX Thor, JetPack R39.2, 전력 모드 MAXN, Docker + NVIDIA runtime |
| 실험 컨테이너 | `nvcr.io/nvidia/pytorch:26.05-py3` (PyTorch 2.12, Python 3.12) + transformers 4.57.1, accelerate 1.10.1, qwen-vl-utils 0.0.14 |
| 분석·데모 클라이언트 | macOS (Apple M2), Python 3.12, `src/requirements.txt` |
| 모델 | `Qwen/Qwen2.5-VL-3B-Instruct` (그라운딩), `Qwen/Qwen2.5-3B-Instruct` (E5 BE 부하) |
| 데이터 | HuggingFace `likaixin/ScreenSpot-Pro` (images + annotations, 약 3.2 GB) |

## 의존성 설치 (분석·데모)

```bash
cd src
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## 컨테이너 이미지 만들기 (Jetson)

```bash
cd src/experiments/docker
docker build -t ssp-eval:26.05 -f Dockerfile .         # 실험용
docker build -t ssp-demo:26.05 -f Dockerfile.demo .    # 데모용 (ssp-eval + gradio)
```

## 데이터와 모델 받기

```bash
python src/fetch_data.py dataset --out data/ScreenSpot-Pro   # 전체 데이터셋
python src/fetch_data.py examples                            # 데모 예시 6장만
huggingface-cli download Qwen/Qwen2.5-VL-3B-Instruct         # 모델 (약 7 GB, 처음 실행 시 자동으로도 받음)
git clone https://github.com/likaixin2000/ScreenSpot-Pro-GUI-Grounding   # 공식 프롬프트·채점 코드 (실험 스크립트가 import)
```

모델 가중치와 데이터셋은 저장소 규칙에 따라 올리지 않았습니다.

## execution_files/

`execution_files/`의 셸 스크립트는 빌드가 필요 없습니다. 실행 방법은 [run.md](run.md)를 보세요.
