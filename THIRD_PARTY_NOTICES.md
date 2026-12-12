# 제3자 소프트웨어 고지 (Third-Party Notices)

Every One 자체 코드는 [MIT 라이선스](LICENSE)를 따릅니다.
아래 구성 요소는 각 저작자의 라이선스를 따르며, Every One의 MIT 라이선스가 적용되지 않습니다.

## 저장소에 포함된 파일

| 파일 | 출처 | 라이선스 |
|---|---|---|
| `hand_landmarker.task` | Google MediaPipe Hand Landmarker 모델 | Apache License 2.0 |

## 설치 시 내려받아 쓰는 라이브러리 (저장소에 포함하지 않음)

| 구성 요소 | 쓰임새 | 라이선스 |
|---|---|---|
| MediaPipe | 손 관절 21개 인식 | Apache 2.0 |
| OpenCV (opencv-python) | 웹캠 영상 읽기 | Apache 2.0 |
| pygame-ce | 게임 화면·소리·입력 | LGPL 2.1 이상 |
| Vosk API | 오프라인 음성 인식 | Apache 2.0 |
| vosk-model-small-ko-0.22 | 한국어 음성 모델 | Apache 2.0 |
| sounddevice | 마이크 입력 | MIT |
| python-evdev | Linux 가상 키보드·마우스 | BSD 3-Clause |
| pytmx | 마리오 맵 파일 읽기 | LGPL 3.0 |
| NumPy, Pillow | 수치 계산, 이미지 처리 | BSD 3-Clause, MIT-CMU(HPND) |

## 연동 게임 (저장소에 포함하지 않고, 설치 스크립트가 공식 배포처에서 내려받음)

| 게임 | 라이선스 | 연동 방식 |
|---|---|---|
| Chocolate Doom | GNU GPL v2 | 별도 프로세스로 실행, 가상 키보드·마우스 입력. 소스 수정 없음 |
| Freedoom 0.13.0 | BSD 3-Clause (Copyright © 2001-2024 Contributors to the Freedoom project) | Chocolate Doom의 게임 데이터 |
| SuperTuxKart 1.5 | 코드 GNU GPL v3 이상, 데이터는 GPL·CC-BY·CC-BY-SA·퍼블릭 도메인 혼합 | 별도 프로세스로 실행, 가상 키보드 입력. 소스 수정 없음 |
| MarioPygame (Winter091, 커밋 d4e1e43) | MIT (Copyright (c) 2019 Winter091) | 같은 프로세스에서 래퍼로 실행. 원본 소스 수정 없음 |

### MarioPygame 그림·소리에 관한 주의

MarioPygame의 코드는 MIT이지만, 게임 안의 캐릭터·그림·소리는 Nintendo의 저작물을 본뜬 것으로 MIT 라이선스가 적용되지 않습니다.
Every One은 이 자료를 저장소에 넣거나 재배포하지 않으며, 논문·포스터·영상에도 마리오 화면을 쓰지 않습니다.

## 재배포할 때

- `hand_landmarker.task`를 함께 배포하면 Apache 2.0 전문 또는 링크를 함께 제공합니다.
- Chocolate Doom·SuperTuxKart를 직접 묶어 배포하는 경우에는 GPL에 따라 해당 소스 코드(또는 소스를 받을 수 있는 방법)를 함께 제공해야 합니다. 현재 저장소는 이들을 묶지 않고 설치 시 공식 배포처에서 받으므로 해당하지 않습니다.
