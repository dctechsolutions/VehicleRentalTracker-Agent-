"""LLM helper. API key na ho to bhi system chalay (fallback text)."""
import os

from dotenv import load_dotenv

load_dotenv()


def get_llm():
    from langchain.chat_models import init_chat_model
    return init_chat_model(os.environ["LLM_MODEL"], temperature=0)


def llm_say(prompt: str, fallback: str) -> str:
    if not os.getenv("LLM_MODEL"):
        return fallback
    try:
        return get_llm().invoke(prompt).content
    except Exception as e:
        return f"{fallback} (LLM unavailable: {type(e).__name__})"
