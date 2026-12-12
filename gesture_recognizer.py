"""
gesture_recognizer.py – 게임(hand_controller), 학습 모드(Learning_Mode), 손 동작 앱(hand_app)이
함께 쓰는 제스처 판별 모듈.

판별 순서
  1) 사용자 정의 템플릿 중 가장 가까운 것의 거리가 TEMPLATE_THRESHOLD 미만이면 그 이름
     (사용자가 직접 등록한 손 모양이 기본 규칙보다 우선한다. 예: OK가 주먹 규칙에 가려지지 않음)
  2) 기본 규칙 4개를 Point → Victory → Fist → Open Palm 순서로 검사
  3) 어느 것도 아니면 "Unknown"

템플릿 비교는 손목(0번)을 원점으로 옮기고 손목~중지 MCP(9번) 거리로 나눈 좌표를 쓴다.
그래서 손이 화면 어디에 있든, 카메라와 거리가 얼마든 같은 손 모양이면 거리가 작다.
"""

import math

BASIC_GESTURES = ("Point", "Victory", "Fist", "Open Palm")

# 저장소의 표본 25개(정규화 좌표) 기준: 같은 제스처끼리 최근접 거리 최대 0.33(중앙값 0.09),
# 다른 제스처끼리 최소 0.46. 그 사이에서 같은 제스처 쪽에 가깝게 정했다.
TEMPLATE_THRESHOLD = 0.30


# ──────────────────────────────────────────────────────────
#  좌표 접근 (MediaPipe 랜드마크 객체와 dict 모두 지원)
# ──────────────────────────────────────────────────────────
def _xyz(p):
    if isinstance(p, dict):
        return float(p.get("x", 0.0)), float(p.get("y", 0.0)), float(p.get("z", 0.0))
    return float(p.x), float(p.y), float(p.z)


def _dy(a, b):
    return abs(_xyz(a)[1] - _xyz(b)[1])


def _y(p):
    return _xyz(p)[1]


# ──────────────────────────────────────────────────────────
#  기본 규칙 (손끝 TIP과 중간 관절 PIP의 높이 비교)
# ──────────────────────────────────────────────────────────
def detect_point(lm):
    """가리키기 (Point): 검지만 펴지고 나머지 손가락은 접힘"""
    wrist = lm[0]
    index_extended = _y(lm[8]) < _y(lm[6]) and _dy(lm[8], wrist) > 0.12
    others_curled = all(_y(lm[tip]) > _y(lm[pip]) for tip, pip in [(12, 10), (16, 14), (20, 18)])
    return index_extended and others_curled


def detect_victory(lm):
    """승리 V (Victory): 검지와 중지만 펴지고 나머지 손가락은 접힘"""
    index_mid_extended = _y(lm[8]) < _y(lm[6]) and _y(lm[12]) < _y(lm[10])
    ring_pinky_curled = all(_y(lm[tip]) > _y(lm[pip]) for tip, pip in [(16, 14), (20, 18)])
    return index_mid_extended and ring_pinky_curled


def detect_fist(lm):
    """주먹 (Fist): 네 손가락 모두 접혀 있음"""
    wrist = lm[0]
    return all(_y(lm[tip]) > _y(lm[pip]) or _dy(lm[tip], wrist) < 0.13
               for tip, pip in [(8, 6), (12, 10), (16, 14), (20, 18)])


def detect_open_palm(lm):
    """펴진 손 (Open Palm): 네 손가락 모두 확실히 펴져 있음"""
    wrist = lm[0]
    return all(_y(lm[tip]) < _y(lm[pip]) and _dy(lm[tip], wrist) > 0.12
               for tip, pip in [(8, 6), (12, 10), (16, 14), (20, 18)])


GESTURE_DEFINITIONS = [
    ("Point", detect_point),
    ("Victory", detect_victory),
    ("Fist", detect_fist),
    ("Open Palm", detect_open_palm),
]


# ──────────────────────────────────────────────────────────
#  이름 정리: "주먹 (Fist)" 같은 학습 모드 이름을 게임이 쓰는 "Fist"로
# ──────────────────────────────────────────────────────────
def canonical_name(name):
    for basic in BASIC_GESTURES:
        if name == basic or f"({basic})" in name:
            return basic
    return name


# ──────────────────────────────────────────────────────────
#  템플릿 비교
# ──────────────────────────────────────────────────────────
def normalize_landmarks(lm):
    """손목을 원점으로, 손목~중지 MCP 거리를 1로 맞춘 (x, y, z) 목록."""
    pts = [_xyz(p) for p in lm]
    x0, y0, z0 = pts[0]
    scale = math.hypot(pts[9][0] - x0, pts[9][1] - y0) or 1e-6
    return [((x - x0) / scale, (y - y0) / scale, (z - z0) / scale) for x, y, z in pts]


def normalized_distance(a, b):
    """정규화된 두 손 모양 사이의 RMS 거리."""
    if len(a) != len(b) or not a:
        return float("inf")
    total = 0.0
    for (ax, ay, az), (bx, by, bz) in zip(a, b):
        total += (ax - bx) ** 2 + (ay - by) ** 2 + (az - bz) ** 2
    return math.sqrt(total / len(a))


_template_cache = {}


def prepare_templates(custom_gestures):
    """custom_gestures.json 형식 목록을 (이름, 정규화 좌표) 목록으로. 같은 목록은 한 번만 계산한다."""
    key = (id(custom_gestures), len(custom_gestures))
    cached = _template_cache.get(key)
    if cached is not None and cached[0] is custom_gestures:
        return cached[1]
    prepared = []
    for cg in custom_gestures:
        stored = cg.get("landmarks") or []
        if len(stored) == 21:
            prepared.append((canonical_name(cg.get("name", "")), normalize_landmarks(stored)))
    _template_cache.clear()
    _template_cache[key] = (custom_gestures, prepared)
    return prepared


def best_template(lm, custom_gestures):
    """(이름, 거리) — 가장 가까운 템플릿. 템플릿이 없으면 (None, inf)."""
    templates = prepare_templates(custom_gestures)
    if not templates:
        return None, float("inf")
    query = normalize_landmarks(lm)
    best_name, best_dist = None, float("inf")
    for name, pts in templates:
        d = normalized_distance(query, pts)
        if d < best_dist:
            best_name, best_dist = name, d
    return best_name, best_dist


def recognize_gesture(lm, custom_gestures=(), threshold=TEMPLATE_THRESHOLD):
    """손 랜드마크 21개 → 제스처 이름 ("Point", "Victory", "Fist", "Open Palm", 사용자 정의 이름, "Unknown")."""
    if custom_gestures:
        name, dist = best_template(lm, custom_gestures)
        if name and dist < threshold:
            return name
    for name, detect_fn in GESTURE_DEFINITIONS:
        if detect_fn(lm):
            return name
    return "Unknown"
