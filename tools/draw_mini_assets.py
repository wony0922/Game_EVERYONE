"""모기 잡기(FLY SWATTER)용 모기 2장과 폭탄 1장을 코드로 직접 그린다 (외부 이미지 사용 없음).

사용법: python tools/draw_mini_assets.py [출력 폴더]  (기본: Every One/assets)

4배 크기로 그린 뒤 줄여서 가장자리를 부드럽게 한다.
게임은 모기를 76x50, 폭탄을 42x52로 줄여 쓰고, 모기에 노랑/어둠 색을 곱해 변형을 만든다.
그래서 모기는 중간 밝기의 색으로 칠해 색을 곱해도 형태가 보이게 한다.
"""
import math, os, sys
from PIL import Image, ImageDraw, ImageFilter

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "Every One", "assets")
SS = 4


def poly_line(d, pts, width, fill):
    """여러 점을 잇는 굵은 선. 관절마다 원을 찍어 이음새를 둥글게 한다."""
    for a, b in zip(pts, pts[1:]):
        d.line([a, b], fill=fill, width=width)
    for p in pts:
        r = width / 2
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=fill)


def mosquito(wing_up):
    W, H = 760, 480
    img = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = lambda *v: [x * SS for x in v]
    leg = (170, 150, 122, 255)
    body_dark = (128, 104, 80, 255)
    body_light = (225, 205, 165, 255)

    # 다리 6개: 몸통 아래 가슴에서 시작해 관절 두 번 꺾여 내려간다
    legs = [
        [(300, 215), (250, 265), (150, 300), (40, 330)],
        [(320, 222), (300, 300), (270, 400), (255, 470)],
        [(345, 225), (390, 300), (480, 360), (560, 420)],
        [(355, 222), (430, 270), (560, 300), (700, 330)],
        [(330, 224), (340, 310), (330, 400), (320, 470)],
        [(310, 218), (270, 290), (190, 360), (120, 400)],
    ]
    for pts in legs:
        poly_line(d, [tuple(s(*p)) for p in pts], 14 * SS, leg)

    # 날개(반투명): 가슴 위에서 뒤쪽으로 뻗는다
    wing = Image.new("RGBA", img.size, (0, 0, 0, 0))
    wd = ImageDraw.Draw(wing)
    if wing_up:
        shapes = [[(330, 170), (420, 40), (560, 10), (600, 40), (470, 150), (360, 190)],
                  [(345, 175), (470, 70), (610, 60), (620, 95), (480, 170), (370, 195)]]
    else:
        shapes = [[(330, 170), (470, 110), (640, 120), (660, 150), (500, 190), (360, 195)],
                  [(345, 175), (480, 150), (620, 175), (615, 200), (470, 205), (370, 200)]]
    for shp in shapes:
        pts = [tuple(s(*p)) for p in shp]
        wd.polygon(pts, fill=(220, 235, 245, 160))
        wd.line(pts + [pts[0]], fill=(235, 240, 245, 230), width=6 * SS)
    img = Image.alpha_composite(img, wing)
    d = ImageDraw.Draw(img)

    # 배(abdomen): 줄무늬 마디 8개가 뒤로 갈수록 가늘어진다
    for i in range(8):
        cx = 400 + i * 32
        cy = 205 + i * 6
        rx = 30 - i * 1.2
        ry = 40 - i * 3.2
        color = body_light if i % 2 == 0 else body_dark
        d.ellipse(s(cx - rx, cy - ry, cx + rx, cy + ry), fill=color)
    # 가슴(thorax)
    d.ellipse(s(285, 150, 405, 245), fill=(150, 128, 100, 255))
    d.ellipse(s(300, 160, 370, 205), fill=(185, 165, 130, 255))
    # 머리와 큰 눈
    d.ellipse(s(225, 175, 295, 240), fill=(120, 100, 82, 255))
    d.ellipse(s(232, 182, 278, 228), fill=(60, 70, 62, 255))
    d.ellipse(s(243, 190, 258, 205), fill=(200, 215, 205, 255))
    # 주둥이(긴 침)와 더듬이
    poly_line(d, [tuple(s(*p)) for p in [(232, 222), (150, 262), (40, 300)]], 10 * SS, (150, 126, 100, 255))
    poly_line(d, [tuple(s(*p)) for p in [(245, 190), (190, 150), (130, 120)]], 7 * SS, leg)
    poly_line(d, [tuple(s(*p)) for p in [(250, 185), (215, 130), (175, 95)]], 7 * SS, leg)

    return img.resize((W, H), Image.LANCZOS)


def bomb():
    W, H = 450, 560
    img = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = lambda *v: [x * SS for x in v]
    # 몸통과 마개
    d.ellipse(s(20, 200, 340, 520), fill=(28, 28, 32, 255))
    d.rounded_rectangle(s(205, 170, 285, 235), radius=10 * SS, fill=(55, 55, 62, 255))
    # 광택
    d.arc(s(60, 240, 300, 480), 185, 250, fill=(235, 235, 240, 255), width=14 * SS)
    d.ellipse(s(78, 300, 100, 322), fill=(235, 235, 240, 255))
    # 도화선: 마개에서 위로 휘어 올라간다
    fuse = [(245, 175), (262, 145), (285, 120), (310, 105)]
    poly_line(d, [tuple(s(*p)) for p in fuse], 14 * SS, (190, 150, 95, 255))
    for a, b in zip(fuse, fuse[1:]):
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        d.line(s(mx - 7, my - 4, mx + 7, my + 4), fill=(120, 90, 55, 255), width=3 * SS)
    # 불꽃: 별 모양 + 짧은 빛줄기
    cx, cy = 330, 92
    star = []
    for k in range(16):
        r = 58 if k % 2 == 0 else 28
        a = math.pi * 2 * k / 16
        star.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    d.polygon([tuple(s(*p)) for p in star], fill=(255, 205, 40, 255))
    star2 = [(cx + (v[0] - cx) * 0.5, cy + (v[1] - cy) * 0.5) for v in star]
    d.polygon([tuple(s(*p)) for p in star2], fill=(255, 245, 190, 255))
    for a_deg in (-100, -55, -10, 35, 200, 240):
        a = math.radians(a_deg)
        p1 = (cx + 68 * math.cos(a), cy + 68 * math.sin(a))
        p2 = (cx + 88 * math.cos(a), cy + 88 * math.sin(a))
        d.line(s(*p1, *p2), fill=(30, 30, 30, 255), width=9 * SS)
    img = img.resize((W, H), Image.LANCZOS)
    return img


os.makedirs(OUT, exist_ok=True)
mosquito(False).save(os.path.join(OUT, "mosquito_1.png"), optimize=True)
mosquito(True).save(os.path.join(OUT, "mosquito_2.png"), optimize=True)
bomb().save(os.path.join(OUT, "mosquito_bomb.png"), optimize=True)
print("saved", os.listdir(OUT))
