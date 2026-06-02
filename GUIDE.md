# Awesome Stars

A Python CLI tool that fetches your GitHub starred repositories, classifies them
with AI, and generates a clean awesome-list style `readme.md`.

This project intentionally does **not** use GitHub native Star Lists because
GitHub does not expose a public API for managing them.

## Features

- Fetches all starred repositories from `GET /user/starred`
- Handles GitHub pagination via Link headers
- Classifies repositories with Pydantic AI + OpenRouter (default)
- Caches fetched and classified data in JSON files
- Generates compact, GitHub-friendly markdown grouped by categories

## Requirements

- Python 3.14+
- [uv](https://docs.astral.sh/uv/)
- GitHub token with access to user starred repositories
- OpenRouter API key (default provider)

## Setup

1. Copy env template:

```bash
cp .env.example .env
```

2. Fill required values in `.env`:

- `GITHUB_TOKEN`
- `OPENROUTER_API_KEY`

3. Install dependencies:

```bash
uv sync
```

## GitHub token setup

Create a fine-grained GitHub token and grant read access to user
activity/starred repositories (as available in the token UI). Export it as
`GITHUB_TOKEN`.

## OpenRouter setup

Create an API key at [OpenRouter](https://openrouter.ai/) and set:

- `OPENROUTER_API_KEY`
- optional `OPENROUTER_MODEL` (default: `openai/gpt-4o-mini`)
- optional `OPENROUTER_BASE_URL` (default: `https://openrouter.ai/api/v1`)

## Commands

```bash
uv run awesome-stars fetch
uv run awesome-stars classify
uv run awesome-stars generate
uv run awesome-stars run
```

Useful flags:

- `--limit` for smaller test runs
- `classify --force` to reclassify all repositories
- `classify --batch-size 20` to tune batch sizes
- `generate --output path/to/readme.md` for custom output

## Data files

- `data/stars.json`: fetched starred repository metadata (updated in place on each fetch)
- `data/classified.json`: stable classification checkpoint keyed by `full_name`

By default, classify runs incrementally: repositories already present in
`data/classified.json` are skipped, and only new repositories are
sent to the AI model. Existing classifications are not overwritten unless you
run `classify --force`.

The fetch step still pulls your full starred list from GitHub so the tool can
discover newly starred repositories.

If you have old nested paths, migrate once:

```bash
cp data/stars/stars.json data/stars.json
cp data/classified/classified.json data/classified.json
```

## How categories work

The classifier is instructed with preferred categories but can create better
ones when needed. It also receives existing category names to keep naming
consistent and reduce duplicates.

## Limitations

- This tool does not update GitHub native Star Lists.
- It generates an external awesome-list style markdown file.
- Classification quality depends on repo metadata and model quality.
- OpenRouter structured output quality can vary across models.
