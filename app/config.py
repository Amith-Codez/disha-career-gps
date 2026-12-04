"""Central configuration and domain constants for Disha — Career GPS."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Filesystem paths
BASE_DIR: Path = Path(__file__).resolve().parent.parent
APP_DIR: Path = Path(__file__).resolve().parent
DATA_DIR: Path = APP_DIR / "data"
ROUTES_DATA_PATH: Path = DATA_DIR / "routes.json"
PUBLIC_DIR: Path = BASE_DIR / "public"

load_dotenv(BASE_DIR / ".env", override=False)

# Environment defaults
DEFAULT_GEMINI_MODEL: str = "gemini-3.5-flash-lite"
DEFAULT_GROQ_MODEL: str = "openai/gpt-oss-20b"
GROQ_API_URL: str = "https://api.groq.com/openai/v1/chat/completions"
AI_TIMEOUT_SECONDS: float = 8.0
AI_CACHE_TTL_SECONDS: int = 3600
AI_CACHE_MAX_SIZE: int = 256
AI_TEMPERATURE: float = 0.3

# Assessment and input validation bounds
ASSESSMENT_QUESTION_COUNT: int = 10
RIASEC_SCORE_MIN: int = 1
RIASEC_SCORE_MAX: int = 5
YEARS_BEFORE_EARNING_MIN: int = 2
YEARS_BEFORE_EARNING_MAX: int = 7
STUDENT_NAME_MAX_LENGTH: int = 60
CHECKIN_NOTE_MAX_LENGTH: int = 300
MAX_CHECKIN_HISTORY_ITEMS: int = 52
MILESTONE_ID_MAX_LENGTH: int = 64
ROUTE_ID_MAX_LENGTH: int = 64

# Weekly planning bounds
HOURS_PER_WEEK_MIN: int = 1
HOURS_PER_WEEK_MAX: int = 40
DEFAULT_HOURS_PER_WEEK: int = 10
LOAD_FACTOR_MIN: float = 0.5
LOAD_FACTOR_MAX: float = 1.5
DEFAULT_LOAD_FACTOR: float = 1.0
MIN_WEEKLY_TASKS: int = 3
MAX_WEEKLY_TASKS: int = 5
DEFAULT_WEEKLY_TASKS: int = 4
LIGHT_LOAD_THRESHOLD: float = 0.85
HEAVY_LOAD_THRESHOLD: float = 1.15
LIGHT_HOURS_CUTOFF: float = 6.0
HEAVY_HOURS_CUTOFF: float = 15.0
MINUTES_PER_HOUR: int = 60
TASK_MINUTES_MIN: int = 15
TASK_MINUTES_MAX: int = 240
TASK_MINUTES_ROUND_STEP: int = 5
TASK_TITLE_MAX_CHARS: int = 80
TASK_DETAIL_MAX_CHARS: int = 200
AI_WHY_MAX_CHARS: int = 240
AI_RISK_MAX_CHARS: int = 160

# Timeline & ranking constants
TOP_ROUTES_COUNT: int = 3
DAYS_PER_WEEK: int = 7
SCORE_MIN: int = 0
SCORE_MAX: int = 100
PERCENT_SCALE: int = 100

# RIASEC scoring & constraint penalties
RIASEC_DIMENSIONS: tuple[str, ...] = ("R", "I", "A", "S", "E", "C")
QUESTION_RIASEC_WEIGHTS: tuple[dict[str, float], ...] = (
    {"R": 1.0},  # Q1: hands-on building, fixing, or working with tools/devices
    {"I": 1.0},  # Q2: solving math, logic, or science puzzles
    {"A": 1.0},  # Q3: drawing, visual design, or creative expression
    {"S": 1.0},  # Q4: helping, teaching, or supporting people
    {"E": 1.0},  # Q5: leading teams, pitching ideas, or starting ventures
    {"C": 1.0},  # Q6: organizing records, numbers, or structured rules
    {"I": 0.6, "R": 0.4},  # Q7: coding, computers, or technical troubleshooting
    {"A": 0.6, "E": 0.4},  # Q8: designing products, media, or user experiences
    {"S": 0.5, "I": 0.5},  # Q9: understanding biology, health, or medicine
    {"C": 0.6, "E": 0.4},  # Q10: managing money, budgets, or business accounts
)

BUDGET_ORDER: dict[str, int] = {"low": 1, "medium": 2, "high": 3}
BUDGET_MISMATCH_PENALTY: float = 0.6
DURATION_MISMATCH_PENALTY: float = 0.8

# Reroute rules
LOW_COMPLETION_THRESHOLD: float = 0.40
LOW_COMPLETION_MULTIPLIER: float = 0.7
HIGH_COMPLETION_THRESHOLD: float = 0.90
HIGH_COMPLETION_STREAK_WEEKS: int = 2
HIGH_COMPLETION_MULTIPLIER: float = 1.2
EXAM_NOTE_MULTIPLIER: float = 0.6
REROUTE_MIN_FIT: int = 50
LOAD_FACTOR_PRECISION: int = 2
COMPLETION_RATE_PRECISION: int = 4

EXAM_KEYWORDS: tuple[str, ...] = (
    "exam",
    "exams",
    "test",
    "tests",
    "board",
    "boards",
    "practical",
    "practicals",
    "revision",
)

ROUTE_INTEREST_KEYWORDS: dict[str, tuple[str, ...]] = {
    "design-bdes": ("design", "art", "drawing", "sketch", "ui", "ux", "creative", "graphic"),
    "bipc-health": (
        "biology",
        "doctor",
        "medical",
        "medicine",
        "neet",
        "pharma",
        "health",
        "nurse",
    ),
    "mec-commerce-ca": (
        "business",
        "money",
        "accounts",
        "accounting",
        "commerce",
        "finance",
        "ca",
    ),
    "mpc-btech-cse": (
        "code",
        "coding",
        "computer",
        "computers",
        "app",
        "software",
        "programming",
    ),
    "polytechnic-ecet": ("polytechnic", "diploma", "hardware", "workshop", "polycet"),
    "iti-apprentice": ("iti", "electrician", "trade", "apprentice", "technician", "wiring"),
}

# API security, caching & rate limiting constants
API_PREFIX: str = "/api"
RATE_LIMIT_REQUESTS: int = 30
RATE_LIMIT_WINDOW_SECONDS: int = 60
MAX_REQUEST_BODY_BYTES: int = 32_768
GZIP_MINIMUM_SIZE_BYTES: int = 500
STATIC_CACHE_CONTROL: str = "public, max-age=3600"
CSP_POLICY: str = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)
SECURITY_HEADERS: dict[str, str] = {
    "Content-Security-Policy": CSP_POLICY,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=(), payment=(), usb=()",
    "X-Frame-Options": "DENY",
}


def get_gemini_api_key() -> str:
    """Return the Gemini API key from environment variables."""
    return os.getenv("GEMINI_API_KEY", "").strip()


def get_gemini_model() -> str:
    """Return the configured Gemini model name from environment variables."""
    model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()
    return model or DEFAULT_GEMINI_MODEL


def get_groq_api_key() -> str:
    """Return the optional Groq backup API key from environment variables."""
    return os.getenv("GROQ_API_KEY", "").strip()


def get_groq_model() -> str:
    """Return the configured Groq backup model name from environment variables."""
    model = os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip()
    return model or DEFAULT_GROQ_MODEL
