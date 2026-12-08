"""시험용 대화 캡처 이미지를 만든다 (실제 개인정보 없음).

실행 (week15 폴더에서): python extract/make_sample.py
→ test_image.png : 중간에 시간이 바뀌는 팀플 약속 대화
"""
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "test_image.png")

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\malgun.ttf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
]

DIVIDER = "2026년 11월 16일 월요일"
MESSAGES = [  # (보낸 사람, 내용, 내가 보냈는지)
    ("민수", "이번 주 팀플 회의 언제 할까?", False),
    ("나", "모레 저녁 6시 어때?", True),
    ("민수", "좋아 강남역 스타벅스에서 보자", False),
    ("지현", "나 6시는 수업 있어ㅠ 7시로 미뤄도 돼?", False),
    ("민수", "그럼 7시로 하자. 장소는 그대로!", False),
    ("나", "ㅇㅋ 수요일 7시 강남역 스타벅스", True),
]


def font(size):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    raise SystemExit("한글 글꼴을 찾지 못했어요")


def main():
    W, H = 720, 1280
    img = Image.new("RGB", (W, H), (186, 206, 224))
    d = ImageDraw.Draw(img)
    f, small = font(30), font(22)

    d.rectangle([0, 0, W, 90], fill=(170, 190, 210))
    d.text((30, 26), "팀플 4조", font=font(34), fill=(20, 20, 20))

    y = 130
    tw = d.textlength(DIVIDER, font=small)
    d.rounded_rectangle([(W - tw) / 2 - 20, y - 6, (W + tw) / 2 + 20, y + 34], 20, fill=(160, 180, 200))
    d.text(((W - tw) / 2, y), DIVIDER, font=small, fill=(255, 255, 255))
    y += 80

    for name, text, mine in MESSAGES:
        tw = d.textlength(text, font=f)
        bw, bh = tw + 40, 64
        if mine:
            x0 = W - 30 - bw
            d.rounded_rectangle([x0, y, W - 30, y + bh], 18, fill=(254, 229, 0))
            d.text((x0 + 20, y + 14), text, font=f, fill=(20, 20, 20))
            y += bh + 30
        else:
            d.text((30, y), name, font=small, fill=(60, 60, 60))
            y += 34
            d.rounded_rectangle([30, y, 30 + bw, y + bh], 18, fill=(255, 255, 255))
            d.text((50, y + 14), text, font=f, fill=(20, 20, 20))
            y += bh + 30

    img.save(OUT)
    print("saved", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
