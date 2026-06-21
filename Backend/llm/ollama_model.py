import os
from dotenv import load_dotenv
from langchain_ollama import ChatOllama

# Load environment variables from .env file
load_dotenv()

model_name = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

# Initialize ChatOllama client
llm = ChatOllama(
    model=model_name,
    base_url=base_url,
    temperature=0,
    timeout=3.0
)
