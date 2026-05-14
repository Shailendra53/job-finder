import os

PROFILE = {
    "name": "Your Name",
    "location": "Your City",        # used as LinkedIn search location and work preference default
    "visa_required": False,
    "years_experience": 5,
    "education": "Your Degree, Your University",
    "target_roles": [
        "Software Engineer",
        "Software Developer",
        "Backend Engineer",
        "Backend Developer",
        "Systems Engineer",
        "AI Engineer",
        "AI Developer",
        "ML Engineer",
    ],
    "skills": {
        "languages": ["Python", "Go", "Java", "SQL"],
        "ai_ml": ["LangChain", "RAG", "PyTorch"],
        "cloud_devops": ["Docker", "Kubernetes", "Git", "AWS"],
        "databases": ["PostgreSQL", "MySQL", "MongoDB"],
        "frameworks": ["FastAPI", "Django", "Flask"],
        "concepts": ["Microservices", "Distributed Systems", "REST"],
    },
    "min_match_score": 65,
}

SEARCH_KEYWORDS = [
    "software engineer",
    "backend engineer",
    "software developer",
    "C++ developer",
    "Python developer",
    "AI engineer",
    "ML engineer",
    "systems engineer",
    "golang developer",
]

SCRAPERS_ENABLED = {
    "linkedin": True,           # local jobs via LinkedIn guest API (no key needed)
    "remotive": True,           # remote tech jobs (no key needed)
    "remoteok": True,           # remote tech jobs JSON API (no key needed)
    "weworkremotely": True,     # remote jobs RSS feed (no key needed)
    "himalayas": True,          # remote jobs API (no key needed)
    "adzuna": False,            # optional: requires free API key at developer.adzuna.com
    "jooble": False,            # optional: requires free API key at jooble.org/api/about
    "jobsdb": False,            # Asia-Pacific jobs via JobsDB scraper
    "ctgoodjobs": False,        # Asia-Pacific jobs via CTgoodJobs scraper
    "jobicy": True,             # remote jobs JSON API (no key needed)
    "workingnomads": True,      # remote jobs JSON API (no key needed)
}

# API keys loaded from .env
ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID", "")
ADZUNA_APP_KEY = os.getenv("ADZUNA_APP_KEY", "")
JOOBLE_API_KEY = os.getenv("JOOBLE_API_KEY", "")

SCHEDULE_INTERVAL_HOURS = 12

OLLAMA_MODEL = "qwen2.5:14b"

# LLM backend — options: "ollama", "lmstudio", "openai", "anthropic", "gemini"
# Override via LLM_BACKEND in .env
LLM_BACKEND = os.getenv("LLM_BACKEND", "ollama")

# LM Studio local server settings
LM_STUDIO_BASE_URL = os.getenv("LM_STUDIO_BASE_URL", "http://localhost:1234/v1")
LM_STUDIO_MODEL    = os.getenv("LM_STUDIO_MODEL", "local-model")

# OpenAI settings
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL   = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# Anthropic / Claude settings
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL   = os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")

# Google Gemini settings
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL   = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

# Hard ceiling on LLM threads — never exceeded regardless of hardware.
# Override via LLM_THREAD_HARD_CAP in .env if needed.
LLM_THREAD_CAP = int(os.getenv("LLM_THREAD_CAP", "8"))

# Fallback thread count when cpu_count cannot be determined.
# Override via LLM_FALLBACK_THREADS in .env if needed.
LLM_FALLBACK_THREADS = int(os.getenv("LLM_FALLBACK_THREADS", "4"))

# Soft memory cap for the pipeline process in MB.
# Override via MAX_MEMORY_MB in .env if needed.
MAX_MEMORY_MB = int(os.getenv("MAX_MEMORY_MB", "256"))
