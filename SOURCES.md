# Sources

Every format `move.py` reads or writes comes from the official docs below, read on 20 December 2026. Text in quotation marks is copied word for word. Choices that are our own are marked OURS.

## Codex (OpenAI)

- Import from other agents. The table of what Codex's own `/import` moves, and "Importing doesn't change or delete your existing agent setup.": https://learn.chatgpt.com/docs/import
- AGENTS.md. The global file in `~/.codex` (or `AGENTS.override.md` when it is not empty), the walk from the project root, and "then any fallback names in `project_doc_fallback_filenames`", which is how your repos' CLAUDE.md files are read as they are; the 32 KiB `project_doc_max_bytes` limit: https://learn.chatgpt.com/docs/agent-configuration/agents-md
- Skills. User skills live in `$HOME/.agents/skills`, repo skills in `.agents/skills`; `agents/openai.yaml` with `allow_implicit_invocation`: "When `false`, Codex won't implicitly invoke the skill based on user prompt; explicit `$skill` invocation still works.": https://learn.chatgpt.com/docs/build-skills
- Subagents. "add standalone TOML files under `~/.codex/agents/`", the required `name`, `description` and `developer_instructions`, `model_reasoning_effort`, and `features.shell_tool` to take the shell away: https://learn.chatgpt.com/docs/agent-configuration/subagents
- Hooks. `$CODEX_HOME/hooks.json` and `.codex/hooks.json`, the same event names as Claude Code, `tool_input.command` for `Bash` and `apply_patch`, `Edit` and `Write` as matcher aliases ("For `apply_patch`, `matcher` values can also use `Edit` or `Write`."), `permissionDecision` and exit code 2 to block, `command` and `mcp_tool` handlers only, and "Codex requires you to review and trust the exact hook definition": https://learn.chatgpt.com/docs/hooks
- MCP. `[mcp_servers.<name>]` with `command`, `args`, `env`, `env_vars`, `cwd`, or `url` with `bearer_token_env_var`, `http_headers` and `env_http_headers`. STDIO and Streamable HTTP only: https://learn.chatgpt.com/docs/extend/mcp

## Antigravity (Google, Gemini)

- Migrate from Claude Code. What `/migrate-agent-settings` moves, the subagent tool table we reuse, "Placeholders such as `$ARGUMENTS` and `$1` are rewritten into natural-language instructions.", and what it skips: "Claude Code’s tool names and allow-list syntax differ from Antigravity’s.": https://antigravity.google/docs/migration/claude-code
- Plugins. `~/.gemini/config/plugins/<name>/` with `plugin.json`, `skills/`, `agents/`, `rules/`, `hooks.json` and `mcp_config.json`; MCP `variables` that keep a plugin off until you fill them in: https://antigravity.google/docs/build-plugins
- Rules. "Every `.md` file inside `rules/` must start with YAML frontmatter" with a `trigger` (`always_on`, `glob` with `globs`, `model_decision`, `manual`); `@[label](path)` "Inlines the target file’s contents directly into the rule before prompt evaluation and size-limit checks."; the 24,000-byte limit per file: https://antigravity.google/docs/rules
- Skills. `name`, `description` and `disable-slash-command`: https://antigravity.google/docs/skills
- Subagents. `name`, `description`, `tools`, `subagent`, `mainAgent`; built-in agents `self`, `browser` and `research`: https://antigravity.google/docs/subagents
- Hooks. Named hook groups, events `PreToolUse`, `PostToolUse`, `PreInvocation`, `PostInvocation`, `SessionStart` and `Stop`, camelCase input with `toolCall.name` and `toolCall.args`, decisions `allow`, `auto_approve`, `deny`, `ask`, `overwrite`, `overwriteResult`, `injectSteps`, Stop's `continue`, and "Safety gates must exit `0` with `{"decision": "deny"}`.": https://antigravity.google/docs/hooks
- MCP. `command`, `args`, `env`, `cwd`, `serverUrl`, `headers`. "Remote MCP servers must use the Streamable HTTP transport.": https://antigravity.google/docs/mcp
- Permissions. `permissions` with `allow`, `ask` and `deny` in `~/.gemini/antigravity-cli/settings.json`, the `command(...)`, `read_file(...)`, `write_file(...)`, `read_url(...)` and `mcp(...)` rules, and "On Windows shells (`PowerShell`, `pwsh`, and Command Prompt), all commands require a full-line exact match by default": https://antigravity.google/docs/permissions

## Grok Bot (SpaceXSI, xAI)

Grok Bot keeps no setup files you could write to. It saves skills, lasting rules and apps when you ask it in chat, so `move.py grokbot` writes one file you attach, with the steps for the Bot at the top.

- Skills. Save one by asking, for example "Save the process we just used as a skill called"; "Private skills are one library shared by all your Bots": https://docs.grok.com/grok-bot/skills-routines-and-automations
- Lasting rules and memory. "When you discover a durable preference, boundary, or responsibility that should shape future work, tell the Bot and ask it to remember", "The Bot keeps lasting rules in its memory", and the memory import under Settings > General > Import: https://docs.grok.com/grok-bot/bots
- Files. "The computer has a shared workspace at `/workspace`. Keep durable project files there in clear project folders.": https://docs.grok.com/grok-bot/computer-and-apps
- Keys. "enter it in the secure secret card when the Bot asks": https://docs.grok.com/grok-bot/approvals-security-and-privacy
- Custom rules. Under When Grok Bot wants to, Allow automatically or Ask first, and "You can have up to 20 Allow automatically rules and up to 20 Ask first rules, and each rule can be up to 1,000 characters": https://docs.grok.com/grok-bot/approvals-security-and-privacy
- MCP. Streamable HTTP, legacy HTTP+SSE and stdio; for stdio, "Runs on the Bot's cloud computer and is available to every Bot on your account"; MCP prompts are not exposed: "Package reusable instructions as plugin skills instead": https://docs.grok.com/grok-bot/mcp
- Hooks. Grok Bot has no hooks you can add. Inference hooks are an Enterprise setting that sends model requests to a security service, not a place for your scripts: https://docs.grok.com/grok-bot/inference-hooks

## Claude Code (Anthropic), what we read

- Memory: CLAUDE.md locations, `@path` imports up to five hops, `.claude/rules/` with `paths`: https://code.claude.com/docs/en/memory
- Skills and commands: frontmatter, `$ARGUMENTS`, "`$N` | Shorthand for `$ARGUMENTS[N]`, such as `$0` for the first argument or `$1` for the second.", `${CLAUDE_SKILL_DIR}`, and `` !`command` `` lines: https://code.claude.com/docs/en/skills
- Subagents: https://code.claude.com/docs/en/sub-agents
- Hooks: events, matchers, exit code 2, JSON decisions, exec form and shell form ("`sh -c` on macOS and Linux, Git Bash on Windows, or PowerShell when Git Bash isn't installed"), `onFailure`: https://code.claude.com/docs/en/hooks
- MCP: `~/.claude.json`, `.mcp.json`, scopes and `${VAR}` expansion: https://code.claude.com/docs/en/mcp
- Permissions and settings: https://code.claude.com/docs/en/permissions, https://code.claude.com/docs/en/settings

## Our own choices (OURS)

- Commands move with `allow_implicit_invocation: false` on Codex, because in Claude Code you typed them.
- A subagent whose tools leave out `Bash` gets `shell_tool = false` on Codex.
- Claude-only frontmatter stays in the file as a `# claude-code:` comment instead of being deleted.
- On Antigravity, MCP servers that need keys go into a second plugin, `claude-code-mcp`, so your skills, rules and hooks load right away while that one waits for the keys.
- On macOS and Linux, Antigravity matches a command rule by prefix, so an exact `allow` rule like `Bash(npm run test)` would allow more than you meant. We leave those out and list them. Exact `deny` rules move as prefixes, which blocks a little more, never less.
- The hook bridge, which lets your Claude Code hooks run in Antigravity.
- The `$CLAUDE_PROJECT_DIR` rewrite on Codex follows Codex's own advice for repo hooks: "prefer resolving from the git root".

- For Grok Bot, the pack is plain Markdown with one fenced block per file, and the Bot asks you once before it saves anything. Skills, commands and agents keep their files under `/workspace/claude-code/`, and lasting rules point the Bot at them.
- For Grok Bot, a value typed straight into your Claude Code MCP config never goes into the pack. The Bot asks for it in the secure secret card.
- For Grok Bot, `deny` and `ask` permissions become plain-words lasting rules (for example: Never run commands that start with `rm -rf`) plus the same list as Ask first rules for you to add in Settings. `allow` rules don't move: Auto Review decides what runs.

## Where the official imports and this repo differ

- Codex's `/import` also moves project memories and recent chats. We don't, and the plan says so.
- Antigravity's `/migrate-agent-settings` skips hooks, permissions, a repo's `.claude/` folders and its CLAUDE.md. We move them.
- Antigravity's import puts a repo's `.mcp.json` into the global plugin. We put it in that repo's `.agents/mcp_config.json`, so it stays with the repo.
