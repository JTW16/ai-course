import base64
import os
from openai import OpenAI
from PIL import Image
import io

class GemmaClient:
    def __init__(self, api_key=None, base_url="https://krchoi.com/gemma4/v1"):
        self.client = OpenAI(
            base_url=base_url,
            api_key=api_key or os.getenv("GEMMA_API_KEY", "EMPTY")
        )
        self.model = "gemma4"

    def _preprocess_image(self, image_bytes):
        """Convert any image format to JPEG bytes using Pillow."""
        img = Image.open(io.BytesIO(image_bytes))
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        return buf.getvalue()

    def extract_raw_text(self, image_bytes_list, prompt, current_date):
        """Sends images and prompt to Gemma 4 and returns the raw text response."""
        parts = [{"type": "text", "text": f"{prompt}\n\nToday's date: {current_date}"}]
        
        for img_bytes in image_bytes_list:
            jpeg_bytes = self._preprocess_image(img_bytes)
            base64_data = base64.b64encode(jpeg_bytes).decode("ascii")
            parts.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{base64_data}"}
            })

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": parts}]
        )
        return response.choices[0].message.content