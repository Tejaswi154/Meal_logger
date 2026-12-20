from dotenv import load_dotenv
from google import genai

load_dotenv()  # Automatically loads GEMINI_API_KEY from .env
client = genai.Client()

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="Reply in 5 words: My API key is working!"
)
print(response.text)