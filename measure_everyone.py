"""
measure_everyone.py - Every One 논문 5장 실측 자동화 스크립트

저장소 루트(hand_controller.py가 있는 폴더)에 복사해서 실행한다.
게임과 같은 인식 코드(hand_controller.recognize_gesture)를 그대로 쓰므로
측정값이 곧 게임에서의 인식 성능이다.

  python measure_everyone.py gesture --participant P01      # 실험 A: 제스처 인식률 (+ 처리 속도)
  python measure_everyone.py perf --seconds 60               # 실험 B: 손 인식 FPS·프레임당 처리 시간
  python measure_everyone.py monitor --seconds 120 --label supertuxkart
                                                              # 실험 E: 게임 실행 중 CPU·메모리·온도
  python measure_everyone.py voice --participant P01          # 실험 D: 음성 인식률 (grammar 유무 비교)
  python measure_everyone.py sus --participant P01            # 실험 F: SUS 설문
  python measure_everyone.py summary                          # 모든 결과를 논문 표(markdown)로 정리

결과는 measure_results/ 폴더에 쌓이고, summary가 measure_results/summary.md를 만든다.
영상·음성은 저장하지 않는다. 숫자 결과만 저장한다.
"""

import argparse
import collections
import json
import os
import platform
import random
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
GAME_DIR = os.path.join(ROOT, "Every One")
# 저장소 최상위 모듈(voice_dependencies 등)이 'Every One' 폴더의 같은 이름 모듈보다 먼저 잡히게 한다.
for p in (GAME_DIR, ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

RESULT_DIR = os.path.join(ROOT, "measure_results")
GESTURES = ["Point", "Victory", "Fist", "Open Palm"]
GESTURE_KO = {"Point": "가리키기 (검지만 펴기)", "Victory": "V (검지·중지 펴기)",
              "Fist": "주먹", "Open Palm": "손바닥 (다섯 손가락 펴기)"}


# ──────────────────────────────────────────────────────────
#  공통: 결과 저장, 시스템 자원
# ──────────────────────────────────────────────────────────
def save_record(kind, record):
    os.makedirs(RESULT_DIR, exist_ok=True)
    record = dict(record, kind=kind, time=time.strftime("%Y-%m-%d %H:%M:%S"),
                  machine=platform.machine(), system=platform.system(),
                  node=platform.node())
    path = os.path.join(RESULT_DIR, f"{kind}.jsonl")
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"[저장] {path}")


class SystemSampler:
    """CPU 사용률(%), 이 프로세스 메모리(MB), 전체 사용 메모리(MB), SoC 온도(°C)."""

    def __init__(self):
        try:
            import psutil
            self.psutil = psutil
            self.proc = psutil.Process()
            psutil.cpu_percent(None)
        except ImportError:
            self.psutil = None
        self._last_stat = self._read_proc_stat()

    @staticmethod
    def _read_proc_stat():
        try:
            with open("/proc/stat") as f:
                vals = [int(v) for v in f.readline().split()[1:]]
            return sum(vals), vals[3] + vals[4]
        except OSError:
            return None

    def cpu(self):
        if self.psutil:
            return self.psutil.cpu_percent(None)
        now = self._read_proc_stat()
        if not now or not self._last_stat:
            return None
        total, idle = now[0] - self._last_stat[0], now[1] - self._last_stat[1]
        self._last_stat = now
        return 100.0 * (1 - idle / total) if total else None

    def memory(self):
        if self.psutil:
            vm = self.psutil.virtual_memory()
            return self.proc.memory_info().rss / 2**20, (vm.total - vm.available) / 2**20
        try:
            info = {}
            with open("/proc/meminfo") as f:
                for line in f:
                    k, v = line.split(":")
                    info[k] = int(v.split()[0])
            used = (info["MemTotal"] - info["MemAvailable"]) / 1024
            with open("/proc/self/status") as f:
                rss = next(int(l.split()[1]) for l in f if l.startswith("VmRSS")) / 1024
            return rss, used
        except (OSError, KeyError, StopIteration):
            return None, None

    @staticmethod
    def temperature():
        try:
            with open("/sys/class/thermal/thermal_zone0/temp") as f:
                return int(f.read().strip()) / 1000.0
        except (OSError, ValueError):
            return None

    def sample(self):
        rss, used = self.memory()
        return {"cpu": self.cpu(), "rss_mb": rss, "used_mb": used, "temp_c": self.temperature()}


def mean_sd(values):
    values = [v for v in values if v is not None]
    if not values:
        return None, None
    return statistics.fmean(values), (statistics.stdev(values) if len(values) > 1 else 0.0)


def pct(values, q):
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    return values[min(len(values) - 1, int(round(q * (len(values) - 1))))]


# ──────────────────────────────────────────────────────────
#  손 인식: 게임(HandController)과 같은 설정으로 직접 돌린다
# ──────────────────────────────────────────────────────────
class Recognizer:
    def __init__(self, cam_index=0, video=None):
        import cv2
        import mediapipe as mp
        import hand_controller as hc
        from camera_utils import LatestFrameReader, open_camera

        self.cv2, self.mp, self.hc = cv2, mp, hc
        self.custom = hc.load_custom_gestures()
        options = hc.HandLandmarkerOptions(
            base_options=hc.BaseOptions(model_asset_path=hc.MODEL_PATH),
            running_mode=hc.RunningMode.VIDEO, num_hands=1,
            min_hand_detection_confidence=0.5, min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5)
        self.landmarker = hc.HandLandmarker.create_from_options(options)
        if video:
            self.cap = cv2.VideoCapture(video)
            self.reader = None
        else:
            self.cap = open_camera(cam_index, width=640, height=480)
            if self.cap is None or not self.cap.isOpened():
                raise SystemExit("카메라를 열 수 없습니다.")
            self.reader = LatestFrameReader(self.cap)
        self.frame_id = 0
        self.last_ts = 0
        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    def step(self):
        """프레임 하나를 처리해 (gesture, detected, x, y, proc_ms)를 돌려준다. 프레임이 없으면 None."""
        if self.reader:
            self.frame_id, frame = self.reader.read(self.frame_id)
        else:
            ok, frame = self.cap.read()
            frame = frame if ok else None
        if frame is None:
            return None
        t0 = time.perf_counter()
        frame = self.cv2.flip(frame, 1)
        rgb = self.cv2.cvtColor(frame, self.cv2.COLOR_BGR2RGB)
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        ts = int(time.monotonic() * 1000)
        if ts <= self.last_ts:
            ts = self.last_ts + 1
        self.last_ts = ts
        result = self.landmarker.detect_for_video(image, ts)
        gesture, detected, x, y = "None", False, 0.5, 0.5
        if result and result.hand_landmarks:
            lm = result.hand_landmarks[0]
            detected, x, y = True, lm[9].x, lm[9].y
            gesture = self.hc.recognize_gesture(lm, self.custom)
        proc_ms = (time.perf_counter() - t0) * 1000
        return gesture, detected, x, y, proc_ms

    def close(self):
        if self.reader:
            self.reader.stop()
        self.cap.release()
        self.landmarker.close()


# ──────────────────────────────────────────────────────────
#  화면 (pygame, 한글 글꼴은 게임과 같은 font_utils 사용)
# ──────────────────────────────────────────────────────────
class Screen:
    def __init__(self, title):
        import pygame
        self.pg = pygame
        pygame.init()
        self.surf = pygame.display.set_mode((960, 540))
        pygame.display.set_caption(title)
        try:
            from font_utils import get_font
            self.big, self.mid, self.small = get_font(56, True), get_font(30), get_font(20)
        except Exception:
            self.big, self.mid, self.small = (pygame.font.Font(None, s) for s in (64, 36, 24))
        self.clock = pygame.time.Clock()

    def draw(self, lines, color=(240, 240, 240), bg=(18, 18, 26)):
        self.surf.fill(bg)
        y = 90
        for text, font in lines:
            img = font.render(text, True, color)
            self.surf.blit(img, ((960 - img.get_width()) // 2, y))
            y += img.get_height() + 22
        self.pg.display.flip()

    def poll(self):
        """ESC/창 닫기 → 'quit', 스페이스 → 'pause'."""
        for e in self.pg.event.get():
            if e.type == self.pg.QUIT or (e.type == self.pg.KEYDOWN and e.key == self.pg.K_ESCAPE):
                return "quit"
            if e.type == self.pg.KEYDOWN and e.key == self.pg.K_SPACE:
                return "pause"
        return None

    def wait_space(self, lines):
        while True:
            self.draw(lines)
            ev = self.poll()
            if ev == "quit":
                return False
            if ev == "pause":
                return True
            self.clock.tick(30)


# ──────────────────────────────────────────────────────────
#  실험 A: 제스처 인식률
# ──────────────────────────────────────────────────────────
def run_gesture(args):
    rec = Recognizer(args.camera, args.video)
    scr = Screen("Every One 측정 - 제스처 인식률")
    order = [g for g in GESTURES for _ in range(args.trials)]
    random.Random(args.participant).shuffle(order)

    if not scr.wait_space([("제스처 인식률 측정", scr.big),
                           (f"참가자 {args.participant} · 총 {len(order)}회", scr.mid),
                           ("화면에 나오는 손 모양을 카메라에 보여 주세요", scr.mid),
                           ("스페이스: 시작 / 일시정지   ESC: 중단(여기까지 저장)", scr.small)]):
        rec.close()
        return

    trials, proc_all = [], []
    for i, target in enumerate(order, 1):
        phases = [("prep", args.prep, (255, 220, 120)), ("sample", args.sample, (120, 230, 140)),
                  ("rest", args.rest, (150, 150, 160))]
        frames = []
        aborted = False
        for phase, dur, color in phases:
            end = time.monotonic() + dur
            while time.monotonic() < end:
                ev = scr.poll()
                if ev == "quit":
                    aborted = True
                    break
                if ev == "pause":
                    if not scr.wait_space([("일시정지", scr.big), ("스페이스: 계속", scr.mid)]):
                        aborted = True
                        break
                    end = time.monotonic() + dur
                out = rec.step()
                if out is None:
                    continue
                gesture, detected, _, _, proc_ms = out
                proc_all.append(proc_ms)
                if phase == "sample":
                    frames.append(gesture)
                head = {"prep": "준비하세요", "sample": "측정 중 - 그대로 유지", "rest": "손을 내리세요"}[phase]
                scr.draw([(f"{i} / {len(order)}", scr.small),
                          (GESTURE_KO[target] if phase != "rest" else "휴식", scr.big),
                          (head, scr.mid),
                          (f"현재 인식: {gesture}", scr.small)], color=color)
            if aborted:
                break
        if aborted:
            break
        counts = collections.Counter(frames)
        predicted = counts.most_common(1)[0][0] if counts else "None"
        trials.append({"target": target, "predicted": predicted,
                       "frame_correct": counts.get(target, 0), "frames": len(frames)})

    rec.close()
    scr.pg.quit()
    if trials:
        m, sd = mean_sd(proc_all)
        save_record("gesture", {"participant": args.participant, "trials": trials,
                                "proc_ms_mean": m, "proc_ms_sd": sd,
                                "frame_size": [rec.width, rec.height]})
        ok = sum(t["target"] == t["predicted"] for t in trials)
        print(f"인식률 {ok}/{len(trials)} = {100 * ok / len(trials):.1f}%")


# ──────────────────────────────────────────────────────────
#  실험 B: 처리 속도 (화면 없이 인식만)
# ──────────────────────────────────────────────────────────
def run_perf(args):
    rec = Recognizer(args.camera, args.video)
    sampler = SystemSampler()
    print(f"{args.seconds}초 동안 측정합니다. 카메라 앞에서 손을 움직여 주세요"
          f"{' (손 없이 측정하려면 손을 치우세요)' if not args.video else ''}.")
    proc, per_second, sys_samples = [], [], []
    frames_this_sec, detected_frames, total_frames = 0, 0, 0
    start = sec_start = time.monotonic()
    while time.monotonic() - start < args.seconds:
        out = rec.step()
        if out is None:
            if args.video:
                break
            continue
        _, detected, _, _, proc_ms = out
        proc.append(proc_ms)
        frames_this_sec += 1
        total_frames += 1
        detected_frames += detected
        if time.monotonic() - sec_start >= 1.0:
            per_second.append(frames_this_sec / (time.monotonic() - sec_start))
            sys_samples.append(sampler.sample())
            print(f"  {per_second[-1]:5.1f} fps  처리 {proc_ms:5.1f} ms")
            frames_this_sec, sec_start = 0, time.monotonic()
        time.sleep(0.005)  # 게임 코드와 같은 쉬는 시간
    rec.close()
    fps_m, fps_sd = mean_sd(per_second)
    p_m, p_sd = mean_sd(proc)
    save_record("perf", {"label": args.label, "seconds": args.seconds,
                         "fps_mean": fps_m, "fps_sd": fps_sd,
                         "proc_ms_mean": p_m, "proc_ms_sd": p_sd, "proc_ms_p95": pct(proc, 0.95),
                         "hand_ratio": detected_frames / total_frames if total_frames else None,
                         "cpu_mean": mean_sd([s["cpu"] for s in sys_samples])[0],
                         "rss_mb_mean": mean_sd([s["rss_mb"] for s in sys_samples])[0],
                         "temp_c_max": max((s["temp_c"] for s in sys_samples if s["temp_c"]), default=None),
                         "frame_size": [rec.width, rec.height]})


# ──────────────────────────────────────────────────────────
#  실험 E: 게임을 따로 켜 둔 상태에서 시스템 자원만 기록
# ──────────────────────────────────────────────────────────
def run_monitor(args):
    sampler = SystemSampler()
    if sampler.psutil is None and not os.path.exists("/proc/stat"):
        print("이 OS에서는 psutil이 필요합니다: pip install psutil")
    print(f"[{args.label}] {args.seconds}초 동안 1초마다 CPU·메모리·온도를 기록합니다. 지금 게임을 하세요.")
    samples = []
    start = time.monotonic()
    while time.monotonic() - start < args.seconds:
        time.sleep(1.0)
        s = sampler.sample()
        samples.append(s)
        print(f"  CPU {s['cpu'] if s['cpu'] is not None else '-'}%  사용 메모리 {s['used_mb'] or '-'} MB  온도 {s['temp_c'] or '-'} °C")
    save_record("monitor", {"label": args.label, "seconds": args.seconds,
                            "cpu_mean": mean_sd([s["cpu"] for s in samples])[0],
                            "cpu_max": max((s["cpu"] for s in samples if s["cpu"] is not None), default=None),
                            "used_mb_mean": mean_sd([s["used_mb"] for s in samples])[0],
                            "temp_c_max": max((s["temp_c"] for s in samples if s["temp_c"]), default=None)})


# ──────────────────────────────────────────────────────────
#  실험 D: 음성 인식률 (같은 녹음을 grammar 있는/없는 인식기에 모두 넣어 비교)
# ──────────────────────────────────────────────────────────
def run_voice(args):
    import sounddevice as sd
    from vosk import KaldiRecognizer, Model, SetLogLevel
    # 'Every One' 폴더에도 같은 이름의 모듈이 있어, 저장소 최상위 파일을 경로로 직접 불러온다.
    import importlib.util
    _spec = importlib.util.spec_from_file_location("root_voice_dependencies", os.path.join(ROOT, "voice_dependencies.py"))
    _vd = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_vd)
    find_vosk_model, get_valid_input_device, pick_input_samplerate = (
        _vd.find_vosk_model, _vd.get_valid_input_device, _vd.pick_input_samplerate)
    from Stroop_Game import COLOR_ALIASES

    SetLogLevel(-1)
    # VOSK_MODEL_PATH는 모델 폴더 자체이거나 모델 폴더를 담은 폴더여도 된다(find_vosk_model이 둘 다 확인).
    model_dir = find_vosk_model([GAME_DIR, ROOT])
    if model_dir and not model_dir.isascii() and os.name == "nt":
        print("[주의] Windows의 Vosk는 한글 등 ASCII가 아닌 경로의 모델을 열지 못할 수 있습니다:", model_dir)
    if not model_dir:
        raise SystemExit("Vosk 모델을 찾지 못했습니다. STROOP 게임을 한 번 실행하거나 VOSK_MODEL_PATH를 지정하세요.")
    model = Model(str(model_dir))
    device = get_valid_input_device(sd)
    rate = pick_input_samplerate(sd)
    words = [a for aliases in COLOR_ALIASES.values() for a in aliases]
    grammar = json.dumps(words + ["[unk]"], ensure_ascii=False)

    order = [c for c in COLOR_ALIASES for _ in range(args.trials)]
    random.Random(args.participant + "-voice").shuffle(order)
    scr = Screen("Every One 측정 - 음성 인식률")
    if not scr.wait_space([("음성 인식률 측정", scr.big),
                           (f"참가자 {args.participant} · 총 {len(order)}회", scr.mid),
                           ("화면에 나오는 색 이름을 평소 목소리로 말해 주세요", scr.mid),
                           ("스페이스: 시작   ESC: 중단(여기까지 저장)", scr.small)]):
        return

    trials = []
    for i, target in enumerate(order, 1):
        if scr.poll() == "quit":
            break
        scr.draw([(f"{i} / {len(order)}", scr.small), (f"“{target}”", scr.big), ("지금 말하세요", scr.mid)],
                 color=(120, 230, 140))
        audio = sd.rec(int(args.record * rate), samplerate=rate, channels=1, dtype="int16", device=device)
        sd.wait()
        data = audio.tobytes()
        row = {"target": target}
        for name, rec in (("grammar", KaldiRecognizer(model, rate, grammar)), ("free", KaldiRecognizer(model, rate))):
            t0 = time.perf_counter()
            rec.AcceptWaveform(data)
            text = json.loads(rec.FinalResult()).get("text", "")
            row[name + "_text"] = text
            row[name + "_ms"] = (time.perf_counter() - t0) * 1000
            compact = text.replace(" ", "")
            row[name + "_ok"] = any(a in compact for a in COLOR_ALIASES[target])
        trials.append(row)
        scr.draw([(f"{i} / {len(order)}", scr.small), ("인식 결과", scr.mid),
                  (row["grammar_text"] or "(없음)", scr.big)], color=(150, 150, 160))
        time.sleep(0.6)
    scr.pg.quit()
    if trials:
        save_record("voice", {"participant": args.participant, "record_seconds": args.record,
                              "samplerate": rate, "trials": trials})
        for name in ("grammar", "free"):
            ok = sum(t[name + "_ok"] for t in trials)
            print(f"{name}: {ok}/{len(trials)} = {100 * ok / len(trials):.1f}%")


# ──────────────────────────────────────────────────────────
#  실험 F: SUS (System Usability Scale, Brooke 1996) 10문항
# ──────────────────────────────────────────────────────────
SUS_ITEMS = [
    "이 시스템을 자주 사용하고 싶다.",
    "이 시스템은 불필요하게 복잡하다.",
    "이 시스템은 사용하기 쉽다.",
    "이 시스템을 사용하려면 기술적인 도움이 필요할 것 같다.",
    "이 시스템의 여러 기능이 잘 통합되어 있다.",
    "이 시스템은 일관성이 없는 부분이 너무 많다.",
    "대부분의 사람들이 이 시스템을 금방 배울 것 같다.",
    "이 시스템은 사용하기 매우 번거롭다.",
    "이 시스템을 사용하는 데 자신감이 있었다.",
    "이 시스템을 사용하기 전에 배워야 할 것이 많았다.",
]


def sus_score(answers):
    return 2.5 * sum((a - 1) if i % 2 == 0 else (5 - a) for i, a in enumerate(answers))


def run_sus(args):
    print("각 문항에 1(전혀 아니다) ~ 5(매우 그렇다)로 답해 주세요.")
    answers = []
    for i, q in enumerate(SUS_ITEMS, 1):
        while True:
            a = input(f"{i:2d}. {q} > ").strip()
            if a in {"1", "2", "3", "4", "5"}:
                answers.append(int(a))
                break
            print("   1~5 중 하나를 입력하세요.")
    extra = {k: input(f"{label} (건너뛰려면 Enter) > ").strip()
             for k, label in (("age_group", "연령대"), ("device_experience", "게임 기기 사용 경험(상/중/하)"))}
    score = sus_score(answers)
    save_record("sus", dict({"participant": args.participant, "answers": answers, "score": score}, **extra))
    print(f"SUS 점수: {score:.1f} / 100")


# ──────────────────────────────────────────────────────────
#  summary: 논문 표로 정리
# ──────────────────────────────────────────────────────────
def load(kind):
    path = os.path.join(RESULT_DIR, f"{kind}.jsonl")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def fmt(v, digits=1, unit=""):
    return "-" if v is None else f"{v:.{digits}f}{unit}"


def run_summary(args):
    out = ["# Every One 실측 결과", ""]

    g = load("gesture")
    if g:
        labels = GESTURES + ["기타(Unknown/None/사용자 정의)"]
        cm = {t: collections.Counter() for t in GESTURES}
        for rec in g:
            for t in rec["trials"]:
                p = t["predicted"] if t["predicted"] in GESTURES else labels[-1]
                cm[t["target"]][p] += 1
        out += [f"## 실험 A. 제스처 인식률 (참가자 {len({r['participant'] for r in g})}명)", "",
                "| 실제 \\ 인식 | " + " | ".join(labels) + " | 인식률 |",
                "|" + " --- |" * (len(labels) + 2)]
        total_ok = total = 0
        for t in GESTURES:
            n = sum(cm[t].values())
            ok = cm[t][t]
            total_ok, total = total_ok + ok, total + n
            out.append(f"| {t} | " + " | ".join(str(cm[t][l]) for l in labels) + f" | {fmt(100 * ok / n if n else None)}% |")
        out.append(f"| 전체 | " + " | " * (len(labels) - 1) + f" | {fmt(100 * total_ok / total if total else None)}% |")
        per_person = [100 * sum(t["target"] == t["predicted"] for t in r["trials"]) / len(r["trials"]) for r in g]
        m, sd = mean_sd(per_person)
        out += ["", f"참가자별 인식률 평균 {fmt(m)}% (표준편차 {fmt(sd)}), 측정 중 프레임당 처리 시간 평균 "
                    f"{fmt(mean_sd([r['proc_ms_mean'] for r in g])[0])} ms", ""]

    p = load("perf")
    if p:
        out += ["## 실험 B. 손 인식 처리 속도", "",
                "| 측정 | 기기 | FPS 평균 (표준편차) | 프레임당 처리 ms 평균 / 95% | 손 검출 비율 | CPU | 최고 온도 |",
                "| --- | --- | --- | --- | --- | --- | --- |"]
        for r in p:
            out.append(f"| {r['label']} | {r['node']} ({r['machine']}) | {fmt(r['fps_mean'])} ({fmt(r['fps_sd'])}) | "
                       f"{fmt(r['proc_ms_mean'])} / {fmt(r['proc_ms_p95'])} | {fmt(100 * r['hand_ratio'] if r['hand_ratio'] is not None else None, 0)}% | "
                       f"{fmt(r['cpu_mean'], 0)}% | {fmt(r['temp_c_max'])} °C |")
        out.append("")

    v = load("voice")
    if v:
        trials = [t for r in v for t in r["trials"]]
        out += [f"## 실험 D. 음성 인식률 (참가자 {len({r['participant'] for r in v})}명, {len(trials)}회)", "",
                "| 조건 | 인식률 | 인식 처리 시간 평균 |", "| --- | --- | --- |"]
        for name, ko in (("grammar", "grammar 사용 (게임과 같음)"), ("free", "grammar 미사용")):
            ok = sum(t[name + "_ok"] for t in trials)
            out.append(f"| {ko} | {fmt(100 * ok / len(trials))}% | {fmt(mean_sd([t[name + '_ms'] for t in trials])[0])} ms |")
        out.append("")

    mon = load("monitor")
    if mon:
        out += ["## 실험 E. 자원 사용량", "", "| 상황 | 기기 | CPU 평균 / 최대 | 사용 메모리 | 최고 온도 |",
                "| --- | --- | --- | --- | --- |"]
        for r in mon:
            out.append(f"| {r['label']} | {r['node']} | {fmt(r['cpu_mean'], 0)}% / {fmt(r['cpu_max'], 0)}% | "
                       f"{fmt(r['used_mb_mean'], 0)} MB | {fmt(r['temp_c_max'])} °C |")
        out.append("")

    s = load("sus")
    if s:
        m, sd = mean_sd([r["score"] for r in s])
        out += [f"## 실험 F. SUS (참가자 {len(s)}명)", "", f"평균 {fmt(m)}점 (표준편차 {fmt(sd)}), "
                f"최소 {fmt(min(r['score'] for r in s))}, 최대 {fmt(max(r['score'] for r in s))}", ""]

    if len(out) == 2:
        out.append("아직 결과가 없습니다.")
    text = "\n".join(out)
    os.makedirs(RESULT_DIR, exist_ok=True)
    with open(os.path.join(RESULT_DIR, "summary.md"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(text)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("gesture")
    a.add_argument("--participant", required=True)
    a.add_argument("--trials", type=int, default=20, help="제스처당 시도 횟수 (기본 20)")
    a.add_argument("--prep", type=float, default=1.5, help="손 모양을 만드는 시간(초)")
    a.add_argument("--sample", type=float, default=1.0, help="판정에 쓰는 시간(초), 이 동안 가장 많이 나온 결과를 채택")
    a.add_argument("--rest", type=float, default=1.0)
    b = sub.add_parser("perf")
    b.add_argument("--seconds", type=int, default=60)
    b.add_argument("--label", default="손 인식만")
    for sp in (a, b):
        sp.add_argument("--camera", type=int, default=0)
        sp.add_argument("--video", help="카메라 대신 동영상 파일로 측정")
    m = sub.add_parser("monitor")
    m.add_argument("--seconds", type=int, default=120)
    m.add_argument("--label", required=True, help="예: supertuxkart, stroop, menu")
    d = sub.add_parser("voice")
    d.add_argument("--participant", required=True)
    d.add_argument("--trials", type=int, default=10, help="색 이름당 시도 횟수 (기본 10)")
    d.add_argument("--record", type=float, default=2.0, help="한 번 녹음 시간(초)")
    f = sub.add_parser("sus")
    f.add_argument("--participant", required=True)
    sub.add_parser("summary")
    args = ap.parse_args()
    {"gesture": run_gesture, "perf": run_perf, "monitor": run_monitor, "voice": run_voice,
     "sus": run_sus, "summary": run_summary}[args.cmd](args)


if __name__ == "__main__":
    main()
