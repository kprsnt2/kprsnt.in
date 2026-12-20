"""
AI Model Configuration for API endpoints
Change model names here to switch providers/models across all API functions.
"""
import os


def OpenAI(*args, **kwargs):
    """Build an ``openai.OpenAI`` client, importing the SDK on first use.

    The SDK (and pydantic under it) is the single heaviest import in the app,
    ~60% of module load time. Importing it lazily keeps it off the Cloud Run
    cold-start path: page requests never touch an LLM, so most instances never
    pay for it at all.
    """
    from openai import OpenAI as _OpenAI
    return _OpenAI(*args, **kwargs)

# ============================================
# MODEL NAMES — Change these to switch models
# ============================================

# Primary: NVIDIA (via OpenAI-compatible API)
NVIDIA_MODEL = "minimaxai/minimax-m3.1-flash"
NVIDIA_FALLBACK_MODELS = [
    "z-ai/glm-5.3-flash",
    "moonshotai/kimi-k3.1-pro",
]
NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
NVIDIA_EMBEDDING_MODEL = "nvidia/nv-embedqa-mistral-7b-v2"

# Backup: Groq (via OpenAI-compatible API)
GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_FALLBACK_MODELS = [
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
]
GROQ_BASE_URL = "https://api.groq.com/openai/v1"


# Last resort: OpenAI (requires positive credit balance)
OPENAI_MODEL = "gpt-5.4-mini"
OPENAI_MODEL_PREMIUM = NVIDIA_MODEL  # ai-insight uses this — points to NVIDIA primary
OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"

# Google Gemini (OpenAI-compatible endpoint)
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


# LLM request timeout (default 8.0s; override via AI_LLM_TIMEOUT in CI/CLI).
# The container has no 10s function ceiling, so this can be raised if a slow
# provider is timing out.
LLM_TIMEOUT = float(os.environ.get("AI_LLM_TIMEOUT", "8.0"))


# ============================================
# CLIENT FACTORIES
# ============================================

def get_nvidia_client(timeout=None):
    """Get the NVIDIA primary client."""
    api_key = os.environ.get("NVIDIA_API_KEY")
    if not api_key:
        return None
    return OpenAI(api_key=api_key, base_url=NVIDIA_BASE_URL, timeout=timeout or LLM_TIMEOUT)


def get_groq_client(timeout=None):
    """Get the Groq backup client."""
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    return OpenAI(api_key=api_key, base_url=GROQ_BASE_URL, timeout=timeout or LLM_TIMEOUT)


def get_openai_client(timeout=None):
    """Get the OpenAI last-resort client (no retries to fail fast)."""
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    return OpenAI(api_key=api_key, max_retries=0, timeout=timeout or LLM_TIMEOUT)


def get_gemini_client(timeout=None):
    """Get the Google Gemini OpenAI-compatible client."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return None
    return OpenAI(api_key=api_key, base_url=GEMINI_BASE_URL, max_retries=0, timeout=timeout or LLM_TIMEOUT)


# ============================================
# LLM CALL HELPERS
# ============================================

LAST_USED_MODEL = None


def call_llm(prompt, system_prompt=None, json_mode=False, temperature=0.7, model=None, timeout=None):
    """Call LLM: OpenAI → Gemini → NVIDIA → Groq fallback chain."""
    global LAST_USED_MODEL
    LAST_USED_MODEL = None
    effective_timeout = timeout or LLM_TIMEOUT
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    kwargs = {
        "messages": messages,
        "temperature": temperature,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    # 1. OpenAI (Primary as requested)
    openai = get_openai_client(timeout=effective_timeout)
    if openai:
        try:
            r = openai.chat.completions.create(model=OPENAI_MODEL, timeout=effective_timeout, **kwargs)
            LAST_USED_MODEL = f"openai:{OPENAI_MODEL}"
            return r.choices[0].message.content
        except Exception as e:
            print(f"[OpenAI] Failed: {e}")

    # 2. Gemini (gemini-flash-latest fallback)
    gemini = get_gemini_client(timeout=effective_timeout)
    if gemini:
        try:
            r = gemini.chat.completions.create(model=GEMINI_MODEL, timeout=effective_timeout, **kwargs)
            LAST_USED_MODEL = f"gemini:{GEMINI_MODEL}"
            return r.choices[0].message.content
        except Exception as e:
            print(f"[Gemini {GEMINI_MODEL}] Failed: {e}")

    # 3. NVIDIA (fallback)
    nvidia = get_nvidia_client(timeout=effective_timeout)
    if nvidia:
        for m in [model or NVIDIA_MODEL] + NVIDIA_FALLBACK_MODELS:
            try:
                r = nvidia.chat.completions.create(model=m, timeout=effective_timeout, **kwargs)
                LAST_USED_MODEL = f"nvidia:{m}"
                return r.choices[0].message.content
            except Exception as e:
                print(f"[NVIDIA {m}] Failed: {e}")

    # 4. Groq (last resort)
    groq = get_groq_client(timeout=effective_timeout)
    if groq:
        for m in [GROQ_MODEL] + GROQ_FALLBACK_MODELS:
            try:
                r = groq.chat.completions.create(model=m, timeout=effective_timeout, **kwargs)
                LAST_USED_MODEL = f"groq:{m}"
                return r.choices[0].message.content
            except Exception as e:
                print(f"[Groq {m}] Failed: {e}")

    return None


def call_llm_with_history(messages, system_prompt=None, json_mode=False, temperature=0.7, model=None, tools=None, tool_choice=None, timeout=None):
    """Call LLM with full message history (for chat). OpenAI → Gemini → NVIDIA → Groq."""
    effective_timeout = timeout or LLM_TIMEOUT
    full_messages = []
    if system_prompt:
        full_messages.append({"role": "system", "content": system_prompt})
    full_messages.extend(messages)

    kwargs = {
        "messages": full_messages,
        "temperature": temperature,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    if tools:
        kwargs["tools"] = tools
    if tool_choice:
        kwargs["tool_choice"] = tool_choice

    # 1. OpenAI (Primary as requested)
    openai = get_openai_client(timeout=effective_timeout)
    if openai:
        try:
            return openai.chat.completions.create(model=OPENAI_MODEL, timeout=effective_timeout, **kwargs)
        except Exception as e:
            print(f"[OpenAI] Failed: {e}")

    # 2. Gemini (gemini-flash-latest fallback)
    gemini = get_gemini_client(timeout=effective_timeout)
    if gemini:
        try:
            return gemini.chat.completions.create(model=GEMINI_MODEL, timeout=effective_timeout, **kwargs)
        except Exception as e:
            print(f"[Gemini {GEMINI_MODEL}] Failed: {e}")

    # 3. NVIDIA (fallback)
    nvidia = get_nvidia_client(timeout=effective_timeout)
    if nvidia:
        for m in [model or NVIDIA_MODEL] + NVIDIA_FALLBACK_MODELS:
            try:
                return nvidia.chat.completions.create(model=m, timeout=effective_timeout, **kwargs)
            except Exception as e:
                print(f"[NVIDIA {m}] Failed: {e}")

    # 3. Groq (last resort)
    groq = get_groq_client(timeout=effective_timeout)
    if groq:
        groq_kwargs = {k: v for k, v in kwargs.items() if k not in ('tools', 'tool_choice')}
        for m in [GROQ_MODEL] + GROQ_FALLBACK_MODELS:
            try:
                return groq.chat.completions.create(model=m, timeout=effective_timeout, **groq_kwargs)
            except Exception as e:
                print(f"[Groq {m}] Failed: {e}")

    return None


# ============================================
# EMBEDDINGS
# ============================================

def get_embedding(text, timeout=None):
    """Get embedding vector. NVIDIA → OpenAI fallback."""
    effective_timeout = timeout or LLM_TIMEOUT
    # 1. OpenAI embeddings (primary as requested)
    openai = get_openai_client(timeout=effective_timeout)
    if openai:
        try:
            r = openai.embeddings.create(model=OPENAI_EMBEDDING_MODEL, input=text, timeout=effective_timeout)
            return r.data[0].embedding
        except Exception as e:
            print(f"[OpenAI Embedding] Failed: {e}")

    # 2. NVIDIA embeddings (fallback)
    nvidia = get_nvidia_client(timeout=effective_timeout)
    if nvidia:
        try:
            r = nvidia.embeddings.create(model=NVIDIA_EMBEDDING_MODEL, input=text, timeout=effective_timeout)
            return r.data[0].embedding
        except Exception as e:
            print(f"[NVIDIA Embedding] Failed: {e}")

    return None
