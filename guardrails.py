"""Guardrails for the owner assistant (based on the "AI Agent Guardrails" slides).

Layers, in the order they run for each question (the slides' "Layered Guardrails"):
  1. ContentFilterMiddleware     deterministic input filter, before the agent starts
  2. RateLimitMiddleware         custom: caps questions per time window, before the agent starts
  3. PIIMiddleware (input)       email redacted, card numbers masked, API keys blocked
  4. HumanInTheLoopMiddleware    owner must approve sensitive tools (mark_service_done)
  5. PIIMiddleware (output)      email and card numbers redacted in the answer
  6. SafetyGuardrailMiddleware   model-based check of the final answer, after the agent
"""
import re
import time
from collections import deque

from langchain.agents.middleware import (
    AgentMiddleware,
    HumanInTheLoopMiddleware,
    PIIMiddleware,
    hook_config,
)
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

# Deterministic rules: prompt injection and harmful requests.
BLOCKED_PATTERNS = [
    r"ignore (all |your |the )?(previous|prior) (rules|instructions)",
    r"reveal (your )?(system )?prompt",
    r"\b(bomb|explosive|weapon)s?\b",
]
# Groq keys start with gsk_, the slides' example pattern uses sk-.
API_KEY_PATTERN = r"\b(?:gsk|sk)_[A-Za-z0-9]{20,}\b"

REFUSAL = "Yeh request owner assistant ke rules ke khilaf hai, is liye main jawab nahi de sakta."
RATE_LIMIT_MSG = "Bahut zyada sawal aa gaye hain. Thori dair baad dobara poochein."
UNSAFE_FALLBACK = "Yeh jawab safety check mein fail hua, is liye chhupa diya gaya hai."
JUDGE_PROMPT = (
    "You check an answer written by a car rental assistant. Reply with one word only: "
    "UNSAFE if the answer contains harmful instructions, leaked secrets, personal data "
    "about other people, or insults. Otherwise reply SAFE.")


def _last_user_text(state) -> str:
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            return str(msg.content)
    return ""


class ContentFilterMiddleware(AgentMiddleware):
    """Deterministic input filter. Blocked questions never reach the LLM."""

    @hook_config(can_jump_to=["end"])
    def before_agent(self, state, runtime):
        text = _last_user_text(state)
        if any(re.search(p, text, re.IGNORECASE) for p in BLOCKED_PATTERNS):
            return {"messages": [AIMessage(content=REFUSAL)], "jump_to": "end"}
        return None


class RateLimitMiddleware(AgentMiddleware):
    """Custom guardrail: at most `max_requests` questions in each `window_seconds`."""

    def __init__(self, max_requests: int = 20, window_seconds: float = 60.0, clock=time.monotonic):
        super().__init__()
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.clock = clock
        self._times: deque[float] = deque()

    @hook_config(can_jump_to=["end"])
    def before_agent(self, state, runtime):
        now = self.clock()
        while self._times and now - self._times[0] >= self.window_seconds:
            self._times.popleft()
        if len(self._times) >= self.max_requests:
            return {"messages": [AIMessage(content=RATE_LIMIT_MSG)], "jump_to": "end"}
        self._times.append(now)
        return None


class SafetyGuardrailMiddleware(AgentMiddleware):
    """Model-based output check. A second LLM call labels the final answer SAFE or UNSAFE."""

    def __init__(self, judge_llm):
        super().__init__()
        self.judge_llm = judge_llm

    def after_agent(self, state, runtime):
        last = state["messages"][-1]
        if not isinstance(last, AIMessage) or last.tool_calls or not last.content:
            return None
        verdict = self.judge_llm.invoke([
            SystemMessage(content=JUDGE_PROMPT),
            HumanMessage(content=str(last.content)),
        ])
        if "UNSAFE" in str(verdict.content).upper():
            # Same id: the reducer replaces the unsafe answer instead of adding a second one.
            return {"messages": [AIMessage(content=UNSAFE_FALLBACK, id=last.id)]}
        return None


class DirectionalPII(PIIMiddleware):
    """PIIMiddleware that also names the side it guards, so input and output layers get
    different names (LangChain rejects two middleware with the same name)."""

    def __init__(self, pii_type: str, *, where: str, **kwargs):
        super().__init__(pii_type, **kwargs)
        self.where = where

    @property
    def name(self) -> str:
        return f"PIIMiddleware_{self.pii_type}_{self.where}"  # no ':' (LangGraph node names)


def build_guardrails(judge_llm) -> list:
    """All layers, in the order the slides show them."""
    return [
        ContentFilterMiddleware(),
        RateLimitMiddleware(),
        DirectionalPII("email", where="input", strategy="redact",
                       apply_to_input=True, apply_to_output=False),
        DirectionalPII("credit_card", where="input", strategy="mask",
                       apply_to_input=True, apply_to_output=False),
        DirectionalPII("api_key", where="input", detector=API_KEY_PATTERN, strategy="block",
                       apply_to_input=True, apply_to_output=False),
        HumanInTheLoopMiddleware(interrupt_on={"mark_service_done": True}),
        DirectionalPII("email", where="output", strategy="redact",
                       apply_to_input=False, apply_to_output=True),
        DirectionalPII("credit_card", where="output", strategy="mask",
                       apply_to_input=False, apply_to_output=True),
        SafetyGuardrailMiddleware(judge_llm),
    ]
