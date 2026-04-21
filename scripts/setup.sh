#!/usr/bin/env bash
# scripts/setup.sh — install git hooks for this repo.
# Run once after cloning: bash scripts/setup.sh
set -euo pipefail

if ! ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"; then
    echo "Error: not inside a git repository" >&2
    exit 1
fi

UV="${UV:-$(command -v uv 2>/dev/null || echo "$HOME/.local/bin/uv")}"
if [[ ! -x "$UV" ]]; then
    echo "Error: uv not found. Install with: curl -LsSf https://astral.sh/uv/install.sh | sh" >&2
    exit 1
fi

HOOKS="$ROOT/.git/hooks"

# ---------------------------------------------------------------------------
# pre-commit: ruff format check → ruff lint → tests
# ---------------------------------------------------------------------------
cat > "$HOOKS/pre-commit" << 'EOF'
#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
UV="${UV:-$(command -v uv 2>/dev/null || echo "$HOME/.local/bin/uv")}"

cd "$ROOT/app"

echo "▶ ruff format --check"
"$UV" run ruff format --check .

echo "▶ ruff check"
"$UV" run ruff check .

echo "▶ pytest"
"$UV" run pytest -q --ignore=tests/e2e

echo "✓ pre-commit passed"
EOF
chmod +x "$HOOKS/pre-commit"
echo "installed .git/hooks/pre-commit"

# ---------------------------------------------------------------------------
# post-merge: sync deps so the venv stays current after a pull
# ---------------------------------------------------------------------------
cat > "$HOOKS/post-merge" << 'EOF'
#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
UV="${UV:-$(command -v uv 2>/dev/null || echo "$HOME/.local/bin/uv")}"

echo "▶ uv sync --dev"
"$UV" sync --dev --project "$ROOT/app"

echo "✓ post-merge done"
EOF
chmod +x "$HOOKS/post-merge"
echo "installed .git/hooks/post-merge"
