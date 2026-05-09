import os
import base64
from typing import Optional
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

class VLMClient:
    def __init__(self):
        self.api_key = os.getenv("LLM_API_KEY")
        self.base_url = os.getenv("LLM_BASE_URL")
        self.model = os.getenv("LLM_MODEL", "gpt-4o")
        self.max_tokens = int(os.getenv("MAX_TOKENS", "1024"))
        
        # Initialize OpenAI client using consolidated settings
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url
        )

    def get_critique(self, prompt: str, image_path: str) -> str:
        """
        Sends the rendered PNG to an OpenAI-compatible VLM for critique.
        """
        if not os.path.exists(image_path):
            return "STATUS: NOT_APPROVED\n- global: Rendered image not found. The engine may have failed."

        try:
            with open(image_path, "rb") as image_file:
                base64_image = base64.b64encode(image_file.read()).decode('utf-8')

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a critical Art Director. Scan the provided vector graphic and provide structured feedback. "
                                   "Use the format '- id: message' for specific layers, or '- global: message'. "
                                   "If the image perfectly matches the prompt, end your response with 'STATUS: APPROVED'."
                    },
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": f"Prompt: {prompt}\nProvide your critique."},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{base64_image}"
                                }
                            },
                        ],
                    }
                ],
                max_tokens=self.max_tokens,
            )

            return response.choices[0].message.content
        except Exception as e:
            # Fallback for prototype if server is not reachable
            print(f"VLM Error: {e}")
            if self.api_key == "your_key_here" or not self.base_url:
                return "STATUS: NOT_APPROVED\n- global: VLM API not configured or unreachable. Simulating feedback."
            return f"STATUS: NOT_APPROVED\n- global: VLM Error: {str(e)}"
