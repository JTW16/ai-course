"""젬마4 호출 (SPEC 7장 구현 계약)."""
import base64
import io
import os

from openai import OpenAI, APIConnectionError, APIStatusError, APITimeoutError
from PIL import Image, ImageOps, UnidentifiedImageError

BASE_URL = "https://krchoi.com/gemma4/v1"
MODEL = "gemma4"

# 큰 캡처는 긴 변을 이 크기로 줄여 보낸다. 대화 글씨는 이 정도면 충분히 읽힌다.
MAX_SIDE = 2000
# 젬마 서버가 응답하지 않을 때 기다리는 최대 시간(초).
# 실습 서버는 붐비면 캡처 한 장에 1~2분 걸리기도 해서 넉넉히 둔다.
TIMEOUT_SECONDS = float(os.getenv("GEMMA_TIMEOUT", "180"))


class ImageError(Exception):
    """사진을 열 수 없을 때."""


class GemmaServerError(Exception):
    """젬마 서버에 접속하지 못했거나 오류로 답했을 때."""


def to_jpeg(image_bytes):
    """어떤 형식의 이미지든 JPEG 바이트로 바꾼다. 큰 이미지는 줄인다."""
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img = ImageOps.exif_transpose(img)  # 폰 사진 회전 정보 반영
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
        raise ImageError(str(e)) from e
    if img.mode != "RGB":
        img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))  # 비율 유지, 작으면 그대로
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


class GemmaClient:
    def __init__(self, api_key=None, base_url=BASE_URL):
        self.client = OpenAI(
            base_url=base_url,
            api_key=api_key or os.getenv("GEMMA_API_KEY", "EMPTY"),
            timeout=TIMEOUT_SECONDS,
            max_retries=0,  # 느린 요청을 다시 보내면 기다림만 두 배가 된다
        )
        self.model = MODEL

    def extract_raw_text(self, image_bytes_list, prompt):
        """이미지들과 프롬프트를 한 요청에 담아 보내고 답 텍스트를 돌려준다."""
        parts = [{"type": "text", "text": prompt}]
        for img_bytes in image_bytes_list:
            data = base64.b64encode(to_jpeg(img_bytes)).decode("ascii")
            parts.append({
                "type": "image_url",
                "image_url": {"url": "data:image/jpeg;base64," + data},
            })

        try:
            reply = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": parts}],
            )
        except (APIConnectionError, APITimeoutError) as e:
            raise GemmaServerError("젬마 서버에 연결하지 못했어요") from e
        except APIStatusError as e:
            raise GemmaServerError(f"젬마 서버 오류 ({e.status_code})") from e

        content = reply.choices[0].message.content if reply.choices else None
        if not content:
            raise GemmaServerError("젬마 서버가 빈 답을 보냈어요")
        return content
