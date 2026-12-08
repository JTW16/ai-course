"""실제 젬마4 서버로 캡처 한 장 이상을 보내 결과를 본다.

실행 (week15 폴더에서): python -m extract.try_server test_image.png [다른 캡처 ...]
"""
import json
import sys
import time

from extract.gemma_client import GemmaClient
from extract.main import build_prompt
from extract.parser import process_events


def main(paths):
    images = [open(p, "rb").read() for p in paths]
    start = time.time()
    raw = GemmaClient().extract_raw_text(images, build_prompt())
    print(f"응답 시간: {time.time() - start:.1f}초")
    print("젬마 원문:", raw)
    print("정리 결과:", json.dumps(process_events(raw), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:] or ["test_image.png"])
