"""
hand_controller.py – Pygame 연동용 백그라운드 손 동작 인식 모듈
MediaPipe 1.0 (Tasks API) + OpenCV + Pygame 스레드 처리 (제스처 인식률 개선 버전)
"""

import cv2
import mediapipe as mp
import numpy as np
import os
import sys
import json
import time
import math
import threading
import pygame
from camera_utils import LatestFrameReader, open_camera

# ══════════════════════════════════════════════════════════
#  경로 및 기본 설정
# ══════════════════════════════════════════════════════════
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CUSTOM_GESTURES_FILE = os.path.join(BASE_DIR, "custom_gestures.json")
MODEL_PATH = os.path.join(BASE_DIR, "hand_landmarker.task")

# MediaPipe 1.0 Tasks API
BaseOptions = mp.tasks.BaseOptions
HandLandmarker = mp.tasks.vision.HandLandmarker
HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
RunningMode = mp.tasks.vision.RunningMode
HandConnections = mp.tasks.vision.HandLandmarksConnections

PREVIEW_SIZE = (160, 120)

HAND_CONNECTIONS_SET = frozenset(
    (c.start, c.end) for c in HandConnections.HAND_CONNECTIONS
)

# ══════════════════════════════════════════════════════════
#  동작 인식 함수 정의 (개선된 관절 높이 비교 방식)
# ══════════════════════════════════════════════════════════
# 판별 규칙과 템플릿 비교는 gesture_recognizer.py 하나에 모아 두고
# 게임·학습 모드·손 동작 앱이 함께 쓴다.
from gesture_recognizer import recognize_gesture  # noqa: E402


def load_custom_gestures():
    if os.path.exists(CUSTOM_GESTURES_FILE):
        try:
            with open(CUSTOM_GESTURES_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def landmarks_to_dicts(lm_list):
    return [{"x": l.x, "y": l.y, "z": l.z} for l in lm_list]


def draw_hand_landmarks(image, lm_list, connections=HAND_CONNECTIONS_SET,
                        landmark_color=(0, 0, 255), connection_color=(0, 255, 0),
                        thickness=2, circle_radius=3):
    h, w, _ = image.shape
    px = [(int(l.x * w), int(l.y * h)) for l in lm_list]

    for start, end in connections:
        if start < len(px) and end < len(px):
            cv2.line(image, px[start], px[end], connection_color, thickness, cv2.LINE_AA)

    for pt in px:
        cv2.circle(image, pt, circle_radius, landmark_color, -1, cv2.LINE_AA)

# ══════════════════════════════════════════════════════════
#  HandController 클래스 (스레드 기반)
# ══════════════════════════════════════════════════════════
class FreshFrameReader:
    """OpenCV 카메라 버퍼 지연(Lag)을 방지하기 위해 항상 가장 최신 프레임 1장만 유지하는 리더"""
    def __init__(self, cap):
        self.cap = cap
        self.lock = threading.Lock()
        self.frame = None
        self.running = True
        self.t = threading.Thread(target=self._worker, daemon=True)
        self.t.start()

    def _worker(self):
        while self.running and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret and frame is not None:
                with self.lock:
                    self.frame = frame
            else:
                time.sleep(0.005)

    def read(self):
        with self.lock:
            if self.frame is None:
                return False, None
            # 원본 유지하며 복사본 반환
            return True, self.frame.copy()

    def stop(self):
        self.running = False


class HandController:
    def __init__(self, cam_index=0):
        self.cam_index = cam_index
        self.running = False
        self.thread = None
        self.lock = threading.Lock()

        self.is_detected = False
        self.hand_x = 0.5
        self.hand_y = 0.5
        self.gesture = "None"
        self.frame_rgb = None
        self.preview_surface = None

        self.custom_gestures = load_custom_gestures()

    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._safe_camera_loop, daemon=True)
        self.thread.start()
        print("[HandController] 백그라운드 손 동작 인식 스레드 시작됨")

    def _safe_camera_loop(self):
        try:
            self._camera_loop()
        except Exception as e:
            import traceback
            print(f"[HandController 오류] 카메라 스레드 예외: {e}")
            traceback.print_exc()
            self.running = False

    def _camera_loop(self):
        if not os.path.exists(MODEL_PATH):
            print(f"[HandController 에러] 모델 파일을 찾을 수 없습니다: {MODEL_PATH}")
            self.running = False
            return

        import shutil
        import tempfile
        try:
            model_path_to_use = MODEL_PATH
            if not MODEL_PATH.isascii():
                temp_dir = os.path.join(tempfile.gettempdir(), "everyone_mp")
                os.makedirs(temp_dir, exist_ok=True)
                temp_model = os.path.join(temp_dir, "hand_landmarker.task")
                if not os.path.exists(temp_model):
                    shutil.copy2(MODEL_PATH, temp_model)
                model_path_to_use = temp_model
        except Exception as e:
            model_path_to_use = MODEL_PATH

        options = HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=model_path_to_use),
            # VIDEO 모드: 이전 프레임의 손 위치를 추적에 재사용하므로
            # 손이 계속 보이는 동안은 손바닥 검출 단계를 건너뛰어 훨씬 빠르다.
            running_mode=RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )

        try:
            landmarker = HandLandmarker.create_from_options(options)
        except Exception as e:
            print(f"[HandController 에러] MediaPipe 초기화 실패: {e}")
            self.running = False
            return

        # 웹캠 기본 해상도(VGA 640x480)로 연다.
        cap = open_camera(self.cam_index, width=640, height=480)

        if cap is None or not cap.isOpened():
            print(f"[HandController 에러] 카메라를 열 수 없습니다 (index={self.cam_index})")
            landmarker.close()
            self.running = False
            return

        # 카메라 읽기를 별도 스레드로 분리해 항상 최신 프레임만 처리한다.
        reader = LatestFrameReader(cap)
        frame_id = 0
        last_timestamp_ms = 0
        preview_w, preview_h = PREVIEW_SIZE

        while self.running:
            frame_id, frame = reader.read(frame_id)
            if frame is None:
                continue

            frame = cv2.flip(frame, 1)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

            # VIDEO 모드는 타임스탬프가 반드시 증가해야 한다.
            timestamp_ms = int(time.monotonic() * 1000)
            if timestamp_ms <= last_timestamp_ms:
                timestamp_ms = last_timestamp_ms + 1
            last_timestamp_ms = timestamp_ms

            try:
                result = landmarker.detect_for_video(mp_image, timestamp_ms)
            except Exception:
                result = None

            detected = False
            hand_x_val = 0.5
            hand_y_val = 0.5
            gesture_val = "None"
            lm_list = None

            if result and result.hand_landmarks:
                lm_list = result.hand_landmarks[0]
                detected = True
                hand_x_val = max(0.0, min(1.0, lm_list[9].x))
                hand_y_val = max(0.0, min(1.0, lm_list[9].y))
                gesture_val = recognize_gesture(lm_list, self.custom_gestures)

            # 미리보기는 작은 화면에만 그려 원본 크기 그리기/변환 비용을 줄인다.
            small_frame = cv2.resize(
                rgb_frame, (preview_w, preview_h), interpolation=cv2.INTER_AREA
            )
            if lm_list is not None:
                draw_hand_landmarks(
                    small_frame, lm_list,
                    landmark_color=(255, 0, 0), connection_color=(0, 255, 0),
                    thickness=1, circle_radius=2,
                )
            cv2.putText(small_frame, gesture_val, (4, 14),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1, cv2.LINE_AA)

            with self.lock:
                self.is_detected = detected
                self.hand_x = hand_x_val
                self.hand_y = hand_y_val
                self.gesture = gesture_val
                self.frame_rgb = small_frame

            # CPU 과열 및 무의미한 회전 방지 (라즈베리파이 쿨링 및 응답성 균형)
            time.sleep(0.005)

        try:
            reader.stop()
            cap.release()
            landmarker.close()
        except Exception:
            pass
        print("[HandController] 스레드 정상 종료됨")

    def get_state(self):
        with self.lock:
            return self.is_detected, self.hand_x, self.hand_y, self.gesture

    def get_preview_surface(self):
        with self.lock:
            if self.frame_rgb is None:
                return None
            h, w, _ = self.frame_rgb.shape
            return pygame.image.frombuffer(self.frame_rgb.tobytes(), (w, h), "RGB")

    def stop(self):
        self.running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2.0)
