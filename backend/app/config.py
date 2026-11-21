"""Settings, read from the environment or a .env file in backend/."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    database_url: str = Field(
        default=f"sqlite:///{(DATA_DIR / 'app.sqlite').as_posix()}", alias="APP_DATABASE_URL"
    )
    # Without a key the product still works: numbers, plan tables and PDF need no AI.
    # auto: use the AI when it is configured (an OpenAI-compatible provider, below),
    # otherwise the no-AI example runner.
    # example: never call the AI (offline demo, tests).
    agent_mode: str = Field(default="auto", alias="APP_AGENT_MODE")
    # A run that takes longer than this is interrupted.
    run_deadline_seconds: int = Field(default=900, alias="APP_RUN_DEADLINE_SECONDS")
    # A review of a statement is watched live: it gets far less time than a business plan.
    review_deadline_seconds: int = Field(default=300, alias="APP_REVIEW_DEADLINE_SECONDS")
    # Any OpenAI-compatible chat-completions API with tool calling (DeepSeek, a reseller, a
    # local server). When the address and the key are both set, the AI runner is used.
    llm_base_url: str | None = Field(default=None, alias="APP_LLM_BASE_URL")
    llm_api_key: str | None = Field(default=None, alias="APP_LLM_API_KEY")
    llm_model: str = Field(default="deepseek-chat", alias="APP_LLM_MODEL")
    # Backups when that provider fails: VoiceLab models (key: VOICELAB_API_KEY), tried in
    # order, comma-separated, each optionally with a reasoning effort after a colon. The run
    # moves down the list and keeps its conversation; it never moves back up.
    # aisha-halo at its default effort (max) spends the whole answer thinking: keep :low.
    llm_backups: str = Field(default="aisha-halo:low,aisha-muon", alias="APP_LLM_BACKUP_MODELS")
    llm_backup_base_url: str = Field(
        default="https://api.voicelab.uz/v1", alias="APP_LLM_BACKUP_BASE_URL"
    )
    # Used only when VOICELAB_API_KEY is set.
    llm_backup_enabled: bool = Field(default=True, alias="APP_LLM_BACKUP_ENABLED")
    # Requests to the model per plan run and per chat answer (one request may call many tools).
    llm_max_rounds: int = Field(default=40, alias="APP_LLM_MAX_ROUNDS")
    llm_chat_max_rounds: int = Field(default=10, alias="APP_LLM_CHAT_MAX_ROUNDS")
    # Seconds to wait for one answer from the model, and the most it may write in one answer.
    llm_timeout_seconds: float = Field(default=180, alias="APP_LLM_TIMEOUT_SECONDS")
    llm_max_tokens: int = Field(default=8192, alias="APP_LLM_MAX_TOKENS")
    # Web research for that runner's planner. tavily (needs TAVILY_API_KEY) or searxng (needs
    # APP_SEARXNG_URL); unset: no web research, the market section uses the district statistics.
    search_provider: str | None = Field(default=None, alias="APP_SEARCH_PROVIDER")
    tavily_api_key: str | None = Field(default=None, alias="TAVILY_API_KEY")
    searxng_url: str | None = Field(default=None, alias="APP_SEARXNG_URL")
    # Budget per plan run: searches, pages read, and the share of the run deadline that
    # research may use. Past any of them the web tools refuse and the model writes.
    research_max_searches: int = Field(default=8, alias="APP_RESEARCH_MAX_SEARCHES")
    research_max_reads: int = Field(default=12, alias="APP_RESEARCH_MAX_READS")
    research_time_share: float = Field(default=0.5, alias="APP_RESEARCH_TIME_SHARE")
    # Seconds for one search or one page, and the most page text the model gets per page.
    research_timeout_seconds: float = Field(default=20, alias="APP_RESEARCH_TIMEOUT_SECONDS")
    research_page_chars: int = Field(default=8000, alias="APP_RESEARCH_PAGE_CHARS")
    # Runs normally work in a background thread; tests run them inline.
    run_in_background: bool = Field(default=True, alias="APP_RUN_IN_BACKGROUND")
    # Pause between steps of the example runner, so the screen can be followed.
    example_step_seconds: float = Field(default=0.7, alias="APP_EXAMPLE_STEP_SECONDS")
    # Pause between the steps of an action the user approved, so the screen can show each one.
    action_step_seconds: float = Field(default=0.7, alias="APP_ACTION_STEP_SECONDS")
    # Data packs prepared for the user (a declaration's lines) are written here, one folder
    # per workspace.
    packs_dir: Path = Field(default=DATA_DIR / "packs", alias="APP_PACKS_DIR")
    # Centrix's voice on the research screen and in the chat: VoiceLab text to speech
    # (docs.voicelab.uz). Without a key the voice is hidden and nothing else changes.
    voicelab_api_key: str | None = Field(default=None, alias="VOICELAB_API_KEY")
    voicelab_base_url: str = Field(default="https://api.voicelab.uz", alias="VOICELAB_BASE_URL")
    # lison-v2 is the expressive model: it reads mood tags ([happy] ...); 1.5 credits a character.
    # lison (v1) costs 1 and speaks without tags (the mood then sets only the speed).
    voicelab_model: str = Field(default="lison-v2", alias="VOICELAB_MODEL")
    # A voice id (voice_...) per language; unset: DEFAULT_VOICES in app/voice.py, else the first
    # voice VoiceLab lists for the language.
    voicelab_voice_uz: str | None = Field(default=None, alias="VOICELAB_VOICE_UZ")
    voicelab_voice_ru: str | None = Field(default=None, alias="VOICELAB_VOICE_RU")
    voicelab_voice_en: str | None = Field(default=None, alias="VOICELAB_VOICE_EN")
    # Multiplies the speed each mood sets (app/voice.py MOOD_STYLE).
    voicelab_speed: float = Field(default=1.0, alias="VOICELAB_SPEED")
    voicelab_timeout_seconds: float = Field(default=20, alias="VOICELAB_TIMEOUT_SECONDS")
    # 1 switches the voice off entirely (speech and dictation): nothing is sent to VoiceLab.
    voice_off: bool = Field(default=False, alias="APP_VOICE_OFF")
    # Spoken lines are kept here as WAV files, so a line is generated once.
    voice_cache_dir: Path = Field(default=DATA_DIR / "voice", alias="APP_VOICE_CACHE_DIR")
    # Development only: 1 answers every line with a short generated tone instead of calling
    # VoiceLab (no key needed), to see the voice on screen. Never set it in production.
    voicelab_fake: bool = Field(default=False, alias="VOICELAB_FAKE")
    # Origins allowed to call the API from a browser during development.
    cors_origins: list[str] = Field(
        default=["http://localhost:5173", "http://127.0.0.1:5173"], alias="APP_CORS_ORIGINS"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
