import yaml
from dotenv import load_dotenv
from google import genai

load_dotenv()
model = yaml.safe_load(open("config.yaml", encoding="utf-8"))["model"]
client = genai.Client()
reply = client.models.generate_content(model=model, contents="Reply with the single word: ready")
print(reply.text)
