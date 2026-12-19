"""A made-up Claude Code setup in a throwaway home folder, for the tests."""

import json
from pathlib import Path


def w(path, text, crlf=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = text.replace("\n", "\r\n") if crlf else text
    path.write_bytes(data.encode("utf-8"))


def build(root):
    root = Path(root)
    home = root / "home"
    proj = root / "app"
    c = home / ".claude"

    w(c / "CLAUDE.md", "# My rules\n\n- Answer short.\n- Run tests before you say done.\n\nSee @docs/style.md for style.\n\n"
      "```bash\n@not-an-import.md\n```\n")
    w(c / "docs" / "style.md", "Use plain words. No em dashes.\n")
    w(c / "rules" / "typescript.md", "---\npaths:\n  - \"src/**/*.ts\"\n  - \"src/**/*.tsx\"\n---\n# TypeScript\n\nUse strict types.\n")
    w(c / "rules" / "git" / "commits.md", "Write commit messages in the imperative.\n")

    w(c / "skills" / "review" / "SKILL.md", "---\nname: review\ndescription: Review the current diff for bugs\n"
      "allowed-tools: Bash(git diff:*) Read\nargument-hint: [focus]\n---\n\nCurrent diff:\n!`git diff HEAD`\n\n"
      "Focus on $ARGUMENTS. Run `${CLAUDE_SKILL_DIR}/scripts/lint.sh` first.\n\n```bash\ngit log -1 -- $ARGUMENTS\n```\n")
    w(c / "skills" / "review" / "scripts" / "lint.sh", "#!/bin/sh\necho lint\n")
    w(c / "skills" / "deploy" / "SKILL.md", "---\nname: deploy\ndescription: |\n  Deploy the app.\n  Only when asked.\n"
      "disable-model-invocation: true\ncontext: fork\n---\nDeploy $0 to $1. It costs $5 a month.\n")
    w(c / "skills" / "notes" / "SKILL.md", "Keep notes in NOTES.md.\n")

    w(c / "commands" / "fix-issue.md", "---\ndescription: Fix a GitHub issue\nargument-hint: [number]\nmodel: haiku\n---\n"
      "Fix issue #$ARGUMENTS. Read @src/app.ts first. Mail me at me@example.com.\n")
    w(c / "commands" / "frontend" / "component.md", "Make a React component named $ARGUMENTS.\n")
    w(c / "commands" / "review.md", "Review everything.\n")

    w(c / "agents" / "reviewer.md", "---\nname: reviewer\ndescription: Reviews code, read only\ntools: Read, Grep, Glob\n"
      "model: sonnet\ncolor: blue\n---\nYou review code. Never edit files.\n")
    w(c / "agents" / "research.md", "---\nname: research\ndescription: Looks things up\ntools: [Read, WebSearch, Bash, mcp__docs__search]\n"
      "effort: max\n---\nYou research. Cite sources with '''triple''' quotes.\n")

    settings = {
        "permissions": {
            "allow": ["Bash(git status:*)", "Bash(npm run test)", "Read(~/.zshrc)", "WebFetch(domain:github.com)",
                      "mcp__github", "WebSearch"],
            "deny": ["Read(./.env)", "Bash(rm -rf:*)", "Edit(//etc/**)", "Read(**/*.pem)"],
        },
        "hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "python3 ~/.claude/hooks/guard.py"}]},
                           {"matcher": "Read|Grep", "hooks": [{"type": "command", "command": "echo read"}]}],
            "PostToolUse": [{"matcher": "Edit|MultiEdit|Write", "hooks": [
                {"type": "command", "command": "\"$CLAUDE_PROJECT_DIR\"/.claude/hooks/format.sh", "timeout": 120}]}],
            "SessionStart": [{"matcher": "startup", "hooks": [{"type": "command", "command": "cat NOTES.md"}]},
                             {"matcher": "compact", "hooks": [{"type": "command", "command": "echo compacted"}]}],
            "Stop": [{"hooks": [{"type": "command", "command": "node", "args": ["check.js", "--fast"]}]}],
            "Notification": [{"hooks": [{"type": "command", "command": "notify-send hi"}]}],
            "UserPromptSubmit": [{"hooks": [{"type": "prompt", "prompt": "Is this safe?"}]}],
        },
        "enabledPlugins": {"formatter@market": True},
    }
    w(c / "settings.json", json.dumps(settings, indent=2))

    cj = {
        "numStartups": 12,
        "mcpServers": {
            "github": {"type": "stdio", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-github"],
                       "env": {"GITHUB_TOKEN": "${GITHUB_TOKEN}"}},
            "local-db": {"command": "uvx", "args": ["db-mcp"], "env": {"DB_URL": "postgres://localhost/dev"}},
            "docs": {"type": "http", "url": "https://docs.example.com/mcp", "headers": {"Authorization": "Bearer ${DOCS_KEY}"}},
            "legacy": {"type": "sse", "url": "https://old.example.com/sse"},
        },
        "projects": {str(proj).replace("\\", "/"): {"mcpServers": {"private": {"command": "my-mcp"}}}},
    }
    w(home / ".claude.json", json.dumps(cj, indent=2))

    mem = c / "projects" / "C--app" / "memory"
    w(mem / "MEMORY.md", "- [Style](style.md)\n")

    # what the user already has in the new tools
    w(home / ".codex" / "config.toml", "model = \"gpt-6.3-astra\"\n\n[profiles.lean]\nmodel_reasoning_effort = \"medium\"\n")
    w(home / ".codex" / "AGENTS.md", "# Mine\n\nKeep it short.\n", crlf=True)
    w(home / ".gemini" / "antigravity-cli" / "settings.json", json.dumps({"model": "Gemini Neon", "permissions": {"allow": ["command(git)"]}}, indent=2))
    w(home / ".agents" / "skills" / "notes" / "SKILL.md", "---\nname: notes\ndescription: mine\n---\nMine.\n")

    # a project with its own Claude Code setup
    w(proj / "CLAUDE.md", "# App\n\nUse pnpm.\n")
    w(proj / "packages" / "api" / "CLAUDE.md", "API rules.\n")
    w(proj / ".claude" / "rules" / "api.md", "---\npaths: src/api/**/*.ts\n---\nValidate input with zod.\n")
    w(proj / ".claude" / "skills" / "release" / "SKILL.md", "---\nname: release\ndescription: Cut a release\n---\nTag and push.\n")
    w(proj / ".claude" / "commands" / "ship.md", "Ship $ARGUMENTS now.\n")
    w(proj / ".claude" / "agents" / "tester.md", "---\nname: tester\ndescription: Runs tests\ntools: Bash, Read\n---\nRun the tests.\n")
    w(proj / ".claude" / "settings.json", json.dumps({
        "permissions": {"allow": ["Bash(pnpm test:*)"], "deny": ["Read(/secrets)"]},
        "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "./scripts/check.sh"}]}]}}, indent=2))
    w(proj / ".mcp.json", json.dumps({"mcpServers": {"sentry": {"type": "http", "url": "https://mcp.sentry.dev/mcp"},
                                                       "pg": {"command": "pg-mcp", "env": {"PGPASSWORD": "${PGPASSWORD}"}}}}, indent=2))
    return home, proj
