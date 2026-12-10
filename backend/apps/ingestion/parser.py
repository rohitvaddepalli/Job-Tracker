import json
import logging
from typing import Literal

import httpx
from django.conf import settings
from pydantic import BaseModel, Field

from .filters import is_ats_domain

logger = logging.getLogger(__name__)

CONFIDENCE_THRESHOLD = 0.65

SYSTEM_PROMPT = """You are an expert job-application email parser for Job Tracker.
Extract structured JSON matching the JobEmailExtraction schema.
Rules:
1. Never return an ATS platform name ("Greenhouse", "Workday", "Lever", "Ashby", "iCIMS",
   "SmartRecruiters", "LinkedIn") as company_name. Infer the actual hiring employer from the
   subject, greeting, body, or email footer.
2. Keep summary strictly <= 140 characters, factual, 1 sentence.
3. Set action_required=true if the candidate must reply, schedule an interview, or complete
   an assessment/form.
4. Set deadline_iso in ISO-8601 format (UTC) if a deadline is mentioned, otherwise null.
5. Classify event_type as one of: applied, assessment, interview, offer, rejected,
   recruiter_reply, other.
"""


class JobEmailExtraction(BaseModel):
    is_job_related: bool
    confidence: float = Field(ge=0.0, le=1.0)
    company_name: str | None = None
    role_title: str | None = None
    event_type: Literal[
        "applied",
        "assessment",
        "interview",
        "offer",
        "rejected",
        "recruiter_reply",
        "other",
    ] = "other"
    action_required: bool = False
    deadline_iso: str | None = None
    summary: str = Field(max_length=200, default="")


def _build_user_prompt(
    sender_name: str,
    sender_email: str,
    subject: str,
    received_at_iso: str,
    cleaned_body: str,
) -> str:
    return (
        f"Sender Name: {sender_name}\n"
        f"Sender Email: {sender_email}\n"
        f"Subject: {subject}\n"
        f"Received At: {received_at_iso}\n"
        f"Body:\n{cleaned_body[:6000]}"
    )


def _strip_json_fences(raw: str) -> str:
    text = (raw or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text or "{}"


def _call_gemini(prompt: str, api_key: str | None = None) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key or settings.GEMINI_API_KEY)
    schema_hint = json.dumps(JobEmailExtraction.model_json_schema())
    response = client.models.generate_content(
        model="gemma-4-31b-it",
        contents=(
            f"{SYSTEM_PROMPT}\nRespond ONLY with valid JSON matching: "
            f"{schema_hint}\n\n{prompt}"
        ),
        config=types.GenerateContentConfig(
            temperature=0.1,
        ),
    )
    return _strip_json_fences(response.text or "{}")


def _call_groq(prompt: str, api_key: str | None = None) -> str:
    from groq import Groq

    client = Groq(api_key=api_key or settings.GROQ_API_KEY)
    schema_hint = json.dumps(JobEmailExtraction.model_json_schema())
    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {
                "role": "system",
                "content": f"{SYSTEM_PROMPT}\nRespond ONLY with valid JSON matching: {schema_hint}",
            },
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
    )
    return _strip_json_fences(completion.choices[0].message.content or "{}")


def _call_openai_compat(
    *,
    url: str,
    api_key: str,
    model: str,
    prompt: str,
) -> str:
    schema_hint = json.dumps(JobEmailExtraction.model_json_schema())
    resp = httpx.post(
        url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        f"{SYSTEM_PROMPT}\nRespond ONLY with valid JSON matching: {schema_hint}"
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
        },
        timeout=45.0,
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    return _strip_json_fences(content or "{}")


def _call_openrouter(prompt: str, api_key: str | None = None) -> str:
    return _call_openai_compat(
        url="https://openrouter.ai/api/v1/chat/completions",
        api_key=api_key or settings.OPENROUTER_API_KEY,
        model=getattr(settings, "OPENROUTER_MODEL", "google/gemma-4-31b-it:free"),
        prompt=prompt,
    )


def _call_opencode(prompt: str, api_key: str | None = None) -> str:
    return _call_openai_compat(
        url="https://opencode.ai/zen/v1/chat/completions",
        api_key=api_key or settings.OPENCODE_API_KEY,
        model=getattr(settings, "OPENCODE_MODEL", "big-pickle"),
        prompt=prompt,
    )


def _call_ollama(
    prompt: str, base_url: str | None = None, model: str | None = None
) -> str:
    resolved_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
    resolved_model = (
        model or getattr(settings, "OLLAMA_MODEL", "qwen3.5:2b") or "qwen3.5:2b"
    )
    resp = httpx.post(
        f"{resolved_url}/api/chat",
        json={
            "model": resolved_model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "format": JobEmailExtraction.model_json_schema(),
            "stream": False,
            "options": {"temperature": 0.1},
        },
        timeout=60.0,
    )
    resp.raise_for_status()
    return _strip_json_fences(resp.json().get("message", {}).get("content", "{}"))


def _is_configured(val: str | None) -> bool:
    return bool(val and not val.startswith("your-"))


def parse_job_email(
    sender_name: str,
    sender_email: str,
    subject: str,
    received_at_iso: str,
    cleaned_body: str,
    llm_config: dict | None = None,
) -> tuple[JobEmailExtraction, bool]:
    """Parse email using Gemma 4 -> Groq -> OpenRouter -> OpenCode -> Ollama fallback chain.

    Returns (extraction, needs_review_override).
    """
    cfg = llm_config or {}
    gemini_key = cfg.get("gemini_api_key") or settings.GEMINI_API_KEY
    groq_key = cfg.get("groq_api_key") or settings.GROQ_API_KEY
    openrouter_key = cfg.get("openrouter_api_key") or getattr(
        settings, "OPENROUTER_API_KEY", ""
    )
    opencode_key = cfg.get("opencode_api_key") or getattr(settings, "OPENCODE_API_KEY", "")
    ollama_url = cfg.get("ollama_base_url") or getattr(settings, "OLLAMA_BASE_URL", "")
    ollama_model = cfg.get("ollama_model") or getattr(settings, "OLLAMA_MODEL", "qwen3.5:2b")

    prompt = _build_user_prompt(sender_name, sender_email, subject, received_at_iso, cleaned_body)

    providers: list[tuple[str, callable]] = []
    if _is_configured(gemini_key):
        providers.append(("gemini", lambda: _call_gemini(prompt, api_key=gemini_key)))
    if _is_configured(groq_key):
        providers.append(("groq", lambda: _call_groq(prompt, api_key=groq_key)))
    if _is_configured(openrouter_key):
        providers.append(
            ("openrouter", lambda: _call_openrouter(prompt, api_key=openrouter_key))
        )
    if _is_configured(opencode_key):
        providers.append(("opencode", lambda: _call_opencode(prompt, api_key=opencode_key)))
    if ollama_url:
        providers.append(
            ("ollama", lambda: _call_ollama(prompt, base_url=ollama_url, model=ollama_model))
        )

    if not providers:
        raise RuntimeError(
            "Configure GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY, "
            "OPENCODE_API_KEY, or OLLAMA_BASE_URL."
        )

    last_exc: Exception | None = None
    raw_json = "{}"
    for name, call_fn in providers:
        try:
            raw_json = call_fn()
            break
        except Exception as exc:
            last_exc = exc
            logger.warning("LLM provider %s failed (%s); trying next fallback.", name, exc)
    else:
        assert last_exc is not None
        raise last_exc

    extraction = JobEmailExtraction.model_validate_json(raw_json)
    extraction.summary = (extraction.summary or "")[:140]

    needs_review_override = False
    if extraction.confidence < CONFIDENCE_THRESHOLD:
        if is_ats_domain(sender_email):
            needs_review_override = True
        else:
            extraction.is_job_related = False

    return extraction, needs_review_override
