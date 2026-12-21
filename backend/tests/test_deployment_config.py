"""Static deployment contracts for the Vercel, Render, and Supabase topology."""

from __future__ import annotations

import json
from pathlib import Path

from app.main import (
    DEFAULT_ORIGINS,
    DEFAULT_PREVIEW_ORIGIN_REGEX,
    _configured_origins,
    _configured_preview_origin_regex,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def test_vercel_builds_the_frontend_from_repository_root() -> None:
    config = json.loads((REPOSITORY_ROOT / "vercel.json").read_text(encoding="utf-8"))

    assert config["installCommand"] == "cd frontend && npm ci"
    assert (
        config["buildCommand"]
        == "cd frontend && npx ng build --define __API_BASE_URL__=\"'$API_BASE_URL'\""
    )
    assert config["outputDirectory"] == "frontend/dist/frontend/browser"


def test_angular_development_build_defines_only_the_local_api_base_url() -> None:
    config = json.loads((REPOSITORY_ROOT / "frontend" / "angular.json").read_text(encoding="utf-8"))
    configurations = config["projects"]["frontend"]["architect"]

    assert configurations["build"]["configurations"]["development"]["define"] == {
        "__API_BASE_URL__": "'http://127.0.0.1:8000'"
    }
    assert "define" not in configurations["build"]["configurations"]["production"]


def test_render_free_dockerfile_uses_no_persistent_pdf_disk() -> None:
    render = (REPOSITORY_ROOT / "render.yaml").read_text(encoding="utf-8")
    dockerfile = (REPOSITORY_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")

    assert "type: web" in render
    assert "runtime: docker" in render
    assert "plan: free" in render
    assert "disk:" not in render
    assert "SUPABASE_DB_URL" in render
    assert "COPY backend/pyproject.toml backend/poetry.lock ./" in dockerfile
    assert "COPY backend/README.md ./" in dockerfile
    assert dockerfile.index("COPY backend/README.md ./") < dockerfile.index("poetry install")
    assert "poetry install --only main --no-root --no-interaction" in dockerfile
    assert "COPY backend/app ./app" in dockerfile
    assert "/data/chroma" not in dockerfile
    assert 'CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]' in dockerfile


def test_render_blueprint_configures_current_default_model_and_rates() -> None:
    render = (REPOSITORY_ROOT / "render.yaml").read_text(encoding="utf-8")

    assert "- key: OPENAI_MODEL\n        value: gpt-6-luna" in render
    assert '- key: OPENAI_INPUT_COST_PER_MILLION\n        value: "0.10"' in render
    assert '- key: OPENAI_OUTPUT_COST_PER_MILLION\n        value: "0.50"' in render
    assert "gpt-5-mini" not in render


def test_deployment_environment_templates_keep_api_and_cors_values_non_secret() -> None:
    frontend_environment = (REPOSITORY_ROOT / "frontend" / ".env.example").read_text(
        encoding="utf-8"
    )
    backend_environment = (REPOSITORY_ROOT / "backend" / ".env.example").read_text(encoding="utf-8")

    assert "API_BASE_URL=http://localhost:8000" in frontend_environment
    assert (
        "CORS_ALLOWED_ORIGINS=http://localhost:4200,https://portfolio2026.vercel.app"
        in backend_environment
    )
    assert (
        "CORS_PREVIEW_ORIGIN_REGEX=^https://portfolio2026(?:-[a-z0-9-]+)?\\.vercel\\.app$"
        in backend_environment
    )
    assert "OPENAI_API_KEY=" in backend_environment
    assert "SUPABASE_DB_URL=" in backend_environment
    assert "PDF_RAG_PERSIST_DIRECTORY" not in backend_environment
    assert "BREVO_API_KEY=" in backend_environment
    assert "BREVO_SENDER_EMAIL=" in backend_environment
    assert "BREVO_RECIPIENT_EMAIL=" in backend_environment


def test_cors_origins_accept_only_explicit_environment_values() -> None:
    assert _configured_origins("https://preview.example,http://localhost:4200") == (
        "https://preview.example",
        "http://localhost:4200",
    )
    assert _configured_origins("  ") == DEFAULT_ORIGINS
    assert _configured_origins("*,https://preview.example") == ("https://preview.example",)
    assert (
        _configured_preview_origin_regex("^https://.*\\.example$") == DEFAULT_PREVIEW_ORIGIN_REGEX
    )
