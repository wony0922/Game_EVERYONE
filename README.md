# Every One

**라즈베리파이 4와 USB 웹캠·마이크만으로, 손동작과 음성으로 조작하는 게임 플랫폼**

키보드·마우스·게임패드 없이 카메라 앞에서 손을 움직이고 말하는 것만으로 13가지 게임을 고르고 플레이할 수 있습니다. 전시회처럼 여러 사람이 잠깐씩 들러 바로 참여하는 공간을 위해 만들었습니다.

- 2026 대구대학교 공학제 **장려상**
- 딸깍 팀 (대구대학교 컴퓨터공학전공)

| BURGER TOWER | FLY SWATTER |
| --- | --- |
| ![BURGER TOWER](docs/images/burger_tower.png) | ![FLY SWATTER](docs/images/fly_swatter.png) |
| **PATTERN LINE** | **SKI GAME** |
| ![PATTERN LINE](docs/images/pattern_line.png) | ![SKI GAME](docs/images/ski_game.png) |

## 주요 특징

- **손 인식:** MediaPipe Hand Landmarker로 손 관절 21개를 추출해 주먹(Fist), 가리키기(Point), V, 손바닥(Open Palm)을 규칙 기반으로 판별합니다. 손의 위치는 화면 좌표로 바꿔 게임 속 대상이 손을 따라 움직입니다.
- **사용자 정의 제스처:** 예시 몇 개만 보여 주면 저장된 예시와의 좌표 거리 비교(템플릿 매칭)로 새 제스처를 추가할 수 있습니다. 별도 모델 학습이 필요 없습니다.
- **오프라인 음성 인식:** Vosk 한국어 소형 모델에 게임별 단어 목록 제한(grammar)을 적용해 네트워크 없이 짧은 단어를 인식합니다.
- **인식 1회, 모든 게임이 공유:** 카메라와 인식 모델을 메뉴 시작 시 한 번만 띄우고 모든 게임이 같은 결과를 읽습니다. 카메라 스레드는 가장 최근 프레임만 넘기고, MediaPipe는 추적(VIDEO) 모드로 동작해 저사양 기기에서도 지연을 줄였습니다.
- **기존 게임 연동:** 인식 결과를 운영체제 가상 입력(Linux uinput, Windows SendInput)으로 바꿔 DOOM, SuperTuxKart 같은 오픈소스 게임을 소스 수정 없이 손동작으로 조작합니다.
- **공통 조작:** 가리키기로 이동, 주먹으로 실행, V를 1초 유지하면 나가기. 모든 처리는 기기 안에서 하며 영상과 음성을 저장하거나 전송하지 않습니다.

## 게임 목록

| 구분 | 게임 | 내용 |
| --- | --- | --- |
| 손 | **PONG** | 손이나 방향키로 패들을 움직여 공을 받아냅니다. |
| 손 | **DOOM WAVE** | 시점을 돌려 적을 조준하고 주먹, 클릭 또는 키보드로 발사합니다. |
| 손 | **1945 AIR COMBAT** | 기체를 조종해 적을 격추하고 보스와 전투합니다. |
| 손 | **ONE CARD** | 카드를 내거나 뽑으며 손패를 먼저 비우는 원카드 게임입니다. |
| 음성 | **STROOP COLOR** | 글자의 뜻이 아니라 글자에 칠해진 실제 색깔을 말합니다. 숫자 키도 지원합니다. |
| 음성 | **369 GAME** | 차례에 맞는 숫자 또는 "짝"을 말합니다. 키보드 입력도 지원합니다. |
| 미니게임 | **BURGER TOWER** | 주먹으로 재료를 집고 손바닥을 펴서 내려놓아 순서대로 버거를 쌓습니다. |
| 미니게임 | **FLY SWATTER** | 손바닥을 펴서 범위를 정하고 주먹을 쥐어 모기를 잡습니다. |
| 미니게임 | **PATTERN LINE** | 손가락으로 숫자 원을 1, 2, 3 순서대로 잇습니다. |
| 미니게임 | **SKI GAME** | 손을 좌우로 움직여 스키어를 조종하며 코스를 내려갑니다. |
| 연동 | **DOOM** | 오픈소스 둠 엔진(Chocolate Doom)과 무료 데이터(Freedoom)를 손동작으로 조작합니다. 별도 설치가 필요합니다. |
| 연동 | **SUPERTUXKART** | 오픈소스 카트 레이싱 게임을 손을 핸들 삼아 조작합니다. 별도 설치가 필요합니다. |
| 연동 | **MARIO** | MarioPygame(MIT) 1-1 스테이지를 손 기울기와 주먹 점프로 플레이합니다. 별도 설치가 필요합니다. |

각 게임의 상세 조작은 게임 시작 전 안내 화면과 게임 내 안내 문구를 확인하세요.

## 측정 결과

`measure_everyone.py`로 측정한 값입니다. PC에서 참가자 1명으로 측정했으며, 표본이 작아 참고용입니다.

| 항목 | 결과 |
| --- | --- |
| 제스처 인식률 (4종 × 20회) | 93.8% (75/80) |
| 음성 인식률, 단어 목록 제한 사용 | 85.0% |
| 음성 인식률, 제한 없음 | 5.0% |

Raspberry Pi 4(RAM 1GB)에서는 최신 프레임 처리와 추적 모드를 적용해 손동작 반영 지연이 약 3~4초에서 약 1초로 줄었습니다(관찰값).

## 시스템 요구 사항

### Windows

- Windows 10/11
- Python 3.14
- 카메라: 손동작 조작 및 손 인식 기능 사용 시 필요
- 마이크: 음성 입력 기능 사용 시 필요
- 스피커 또는 이어폰: 음성 안내/효과음 사용 시 권장

### Raspberry Pi

- **64비트 Raspberry Pi OS (aarch64), Bookworm(버전 12) 이상**
- Raspberry Pi 4 권장
- 그래픽 데스크톱 환경
- USB 웹캠 권장
- 저장소 루트의 `hand_landmarker.task` 모델 파일

Raspberry Pi의 CSI 카메라는 환경에 따라 OpenCV에서 바로 열리지 않을 수 있어 USB 웹캠 사용을 권장합니다. MediaPipe 처리 속도는 PC보다 낮을 수 있습니다. SSH 전용 헤드리스 환경은 Pygame/Tkinter 화면을 표시할 수 없어 지원하지 않습니다.

## 설치 및 실행

### Windows

1. 저장소를 내려받습니다.

   ```powershell
   git clone https://github.com/wony0922/Game_EVERYONE.git
   cd Game_EVERYONE
   ```

2. Python 3.14를 설치하고 저장소 루트에서 의존성을 설치합니다.

   ```powershell
   py -3.14 -m pip install -r requirements.txt
   ```

3. 게임 메뉴를 실행합니다.

   ```powershell
   .\Every One\EveryOne_Start.bat
   ```

   또는 루트에서 필요한 패키지를 설치한 뒤 직접 실행할 수 있습니다.

   ```powershell
   py -3.14 "Every One\main.py"
   ```

   게임 실행 배치 파일은 Python 3.14와 주요 패키지를 확인하고, 없으면 설치를 시도합니다. 패키지 설치에는 인터넷 연결이 필요합니다.

### Raspberry Pi (한 번에 설치)

처음 설치할 때는 아래 한 줄로 기본 패키지, 음성 모델, DOOM, SuperTuxKart, 마리오를 모두 설치하고 점검합니다. 끝나면 바탕화면에 **Every One** 아이콘이 생겨 더블클릭으로 실행할 수 있습니다.

```bash
python3 install_all.py               # 전체 설치 + 점검 + 바탕화면 아이콘
python3 install_all.py --check-only  # 설치 없이 점검만 (시연 전 확인용)
```

가상 입력 장치 권한이 처음 설정되면 재부팅(`sudo reboot`)이 한 번 필요합니다. 게임별로 따로 설치하려면 `install_voice_model.py`, `install_doom.py`, `install_supertuxkart.py`, `install_mario.py`를 각각 실행합니다.

### Raspberry Pi (직접 실행)

데스크톱 세션에서 저장소 루트로 이동한 뒤 실행합니다.

```bash
chmod +x run_raspberrypi.sh
./run_raspberrypi.sh
```

스크립트가 Raspberry Pi OS 64비트와 Bookworm 이상인지 확인한 뒤, 필요한 OS 패키지, 사용자 그룹 권한(video, audio), Python 가상환경/패키지 및 카메라 장치를 자동으로 확인하고 게임 메뉴를 시작합니다. 첫 설치에는 인터넷 연결과 시스템 패키지 설치를 위한 sudo 비밀번호가 필요합니다. 음성인식 모델 역시 게임 실행 시 없으면 자동으로 다운로드됩니다.

학습 전용 모드와 별도 손 인식 앱도 같은 자동 준비 과정을 거쳐 실행할 수 있습니다.

```bash
./run_raspberrypi.sh game       # 게임 메뉴
./run_raspberrypi.sh learning  # 5개 샘플 학습 및 테스트
./run_raspberrypi.sh hand-app  # 손동작 인식 앱
./run_raspberrypi.sh setup     # 설치만 하고 종료
```

스크립트는 데스크톱 GUI 세션에서 실행해야 합니다. 터미널에서 실행할 때 `./run_raspberrypi.sh`를 사용하세요. 파일 관리자에서 더블클릭 실행은 파일 관리자 설정에 따라 다릅니다.

`fonts-noto-cjk`는 모든 게임 화면의 한글 글꼴과 Tkinter의 한글 표시를 위해 필요합니다. 프로그램은 Windows에서 맑은 고딕을, Linux에서 Noto CJK/Nanum 글꼴을 우선 사용합니다. USB 카메라는 Linux V4L2 백엔드로 열며, Pi에서는 CPU 부하를 줄이기 위해 640×480을 요청합니다. MediaPipe 추론과 게임 프레임 속도는 데스크톱 PC보다 낮을 수 있습니다.

Raspberry Pi CSI 카메라는 `libcamera` 경로 때문에 OpenCV V4L2 장치로 바로 열리지 않을 수 있으므로 USB 웹캠 사용을 권장합니다. USB 카메라가 열리지 않으면 `ls -l /dev/video0`으로 장치와 권한을 확인하세요. 사용자를 `video` 그룹에 추가한 경우 로그아웃 후 다시 로그인해야 권한이 반영됩니다. Tkinter와 Pygame 창을 띄우므로 SSH 전용 헤드리스 환경에서는 실행할 수 없습니다.

### 음성 모델

한국어 Vosk 음성 모델(`vosk-model-small-ko-0.22`)은 게임 실행 시 없으면 자동으로 다운로드 및 압축 해제됩니다. 오프라인 환경 등에서 수동으로 준비해야 하는 경우 [Vosk 모델 목록](https://alphacephei.com/vosk/models)에서 `vosk-model-small-ko-0.22`를 내려받아 압축을 푼 다음, 해당 폴더를 `Every One/` 폴더에 두거나 `VOSK_MODEL_PATH` 환경 변수에 지정하세요. Windows에서 모델 경로에 한글이 있으면 게임이 임시 영문 junction을 만들어 모델을 엽니다. 게임은 마이크로 색깔 이름을 듣고, `1`~`6` 키 입력도 대체 조작으로 지원합니다. 음성인식 의존성(Vosk, sounddevice)이 없을 때도 현재 Python 환경에 자동으로 설치합니다.

## 라이선스

Every One 자체 코드는 [MIT 라이선스](LICENSE)를 따릅니다.
MediaPipe 모델, 음성 모델, 연동 게임(Chocolate Doom, Freedoom, SuperTuxKart, MarioPygame) 등 제3자 구성 요소의 라이선스는 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)를 참고하십시오.

## 성능 측정

`measure_everyone.py`로 제스처 인식률, 처리 속도, 음성 인식률, 자원 사용량, SUS 점수를 잴 수 있습니다.

```
python measure_everyone.py perf --seconds 60 --label PC
python measure_everyone.py gesture --participant P01
python measure_everyone.py summary
```
