import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)


def generate_answer(prompt):
    """Return Gemini's reply, or None if it failed or was empty."""

    try:

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )

        return response.text or None

    except Exception as e:

        print(f"Gemini Error: {e}")

        return None
