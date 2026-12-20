<div align="center">

<img alt="delete-claude-code. Move your whole Claude Code setup to Codex, Antigravity or Grok Bot in one command." src="assets/banner.png" width="100%">

<br/>

[![Tests](https://img.shields.io/github/actions/workflow/status/Carm1ne6/delete-claude-code/test.yml?branch=main&style=flat-square&label=tests&logo=github)](https://github.com/Carm1ne6/delete-claude-code/actions/workflows/test.yml)
[![Python](https://img.shields.io/badge/python-3.8%2B-0969DA?style=flat-square&logo=python&logoColor=white)](#-move-in-one-command)
[![Codex](https://img.shields.io/badge/to-Codex-1F1E1D?style=flat-square)](#-codex-antigravity-or-grok-bot)
[![Antigravity](https://img.shields.io/badge/to-Antigravity_(Gemini)-1F1E1D?style=flat-square)](#-codex-antigravity-or-grok-bot)
[![Grok Bot](https://img.shields.io/badge/to-Grok_Bot-1F1E1D?style=flat-square)](#-grok-bot-one-file-you-attach)
[![Tested](https://img.shields.io/badge/tested_on-Windows%2C_Linux%2C_macOS-1f883d?style=flat-square)](#-check-the-repo)
[![Sources checked](https://img.shields.io/badge/sources_checked-2026--12--20-1f883d?style=flat-square)](SOURCES.md)
[![Stars](https://img.shields.io/github/stars/Carm1ne6/delete-claude-code?style=flat-square&logo=github&color=0969DA)](https://github.com/Carm1ne6/delete-claude-code/stargazers)
[![License](https://img.shields.io/badge/license-MIT-1F1E1D?style=flat-square)](LICENSE)

[![Move in 1 command](https://img.shields.io/badge/Move-in_1_command-0969DA?style=for-the-badge&logo=github&logoColor=white)](#-move-in-one-command)
[![Follow @0xCarnagee](https://img.shields.io/badge/Follow-@0xCarnagee-000000?style=for-the-badge&logo=x&logoColor=white)](https://x.com/intent/follow?screen_name=0xCarnagee)

**[🚀&nbsp;Move](#-move-in-one-command)** &nbsp;·&nbsp;
**[🧳&nbsp;What moves](#-what-moves)** &nbsp;·&nbsp;
**[📋&nbsp;The plan](#-the-plan)** &nbsp;·&nbsp;
**[🪝&nbsp;Hooks](#-your-hooks-keep-working)** &nbsp;·&nbsp;
**[🤖&nbsp;Grok&nbsp;Bot](#-grok-bot-one-file-you-attach)** &nbsp;·&nbsp;
**[🔍&nbsp;Sources](SOURCES.md)** &nbsp;·&nbsp;
**[🧹&nbsp;Undo](#-undo)**

<sub>⭐ If this saves you a weekend of copying files, star the repo so others can find it, and follow <a href="https://x.com/0xCarnagee">@0xCarnagee</a> for more agent setups.</sub>

</div>

---

## ⚡ What is this?

You built a lot inside Claude Code: a CLAUDE.md, rules, skills, slash commands, subagents, hooks, MCP servers, permissions. **`move.py` moves all of it to Codex, to Gemini (Antigravity) or to Grok Bot in one command**, shows you every change before it writes a byte, and undoes everything byte for byte.

- 🧳 **Everything you built comes with you.** CLAUDE.md and rules, skills, slash commands, subagents, hooks, MCP servers and permissions, plus each repo's own `.claude/` folder with `--project`.
- 🪝 **Your hooks keep working.** On Codex they move as they are, because Codex speaks the same hook protocol. On Antigravity a small bridge translates every call both ways, so your Claude Code hook scripts run unchanged.
- 🤖 **Grok Bot too.** Grok Bot keeps no setup files on your computer, so the tool packs everything into one file. You attach it in Grok Bot, and the Bot saves your skills, lasting rules and apps after your OK.
- 📋 **Plan first.** Without `--write` it only prints what goes where, and what needs your eyes because it can't work the same.
- ↩️ **Undo byte for byte.** `move.py undo codex` deletes every file it made and restores every file it changed.
- 🔒 **Claude Code stays untouched.** It never edits or deletes `~/.claude` or `~/.claude.json`, so you can try both and decide.
- 🧩 **One Python file**, standard library only, Python 3.8+. No network, no telemetry.

> [!TIP]
> **Fastest way in:** run the one-liner from [Move in one command](#-move-in-one-command), read the plan, then add `--write`.

[![Ask ChatGPT which one to move to](https://img.shields.io/badge/Ask_ChatGPT:_Codex%2C_Antigravity_or_Grok_Bot%3F-0969DA?style=for-the-badge&logo=openai&logoColor=white)](https://chatgpt.com/?q=Read%20github.com%2FCarm1ne6%2Fdelete-claude-code%20and%20help%20me%20move%20my%20Claude%20Code%20setup%20to%20Codex%2C%20Antigravity%20or%20Grok%20Bot.%20Ask%20me%202%20short%20questions%2C%20one%20at%20a%20time%20%28what%20I%20built%20in%20Claude%20Code%2C%20and%20which%20one%20I%20pay%20for%29%2C%20then%20give%20me%20the%20exact%20command%20to%20run.)

---

## 🚀 Move in one command

**macOS or Linux.** See the plan first, nothing is written:

```
curl -fsSL https://raw.githubusercontent.com/Carm1ne6/delete-claude-code/main/move.py | python3 - codex
```

Happy with it? Run the same line with `--write` at the end. For Antigravity (Gemini), put `gemini` in place of `codex`. For Grok Bot, put `grokbot`.

**Windows (PowerShell):**

```
irm https://raw.githubusercontent.com/Carm1ne6/delete-claude-code/main/move.py -OutFile move.py
python move.py codex
python move.py codex --write
```

**Let your new agent do it.** Paste this into Codex or Antigravity:

```
Move my Claude Code setup here with github.com/Carm1ne6/delete-claude-code: download move.py to a temporary folder, read it before you run it, then run "python3 move.py codex" (use "gemini" if you are Antigravity, and "python" on Windows) and show me the plan. Write nothing until I say yes, then run it again with --write and tell me what is in NEEDS YOUR EYES.
```

**Grok Bot.** Run it on your computer, then attach the file it makes in Grok Bot ([how it works](#-grok-bot-one-file-you-attach)):

```
curl -fsSL https://raw.githubusercontent.com/Carm1ne6/delete-claude-code/main/move.py | python3 - grokbot --write
```

**A repo's own setup.** Add `--project` for each repo that has a `.claude/` folder or a CLAUDE.md:

```
python3 move.py gemini --write --project ~/code/my-app
```

**Every command:**

| Command | What it does |
| --- | --- |
| `move.py scan` | Counts what you have in Claude Code. Reads only. |
| `move.py codex` / `move.py gemini` / `move.py grokbot` | The plan. Writes nothing. |
| `... --write` | Moves it. |
| `... --list` | Shows every file the move writes. |
| `... --project DIR` | Also moves that repo's `.claude/` folder and CLAUDE.md. Use it more than once for more repos. |
| `move.py undo codex` / `undo gemini` / `undo grokbot` | Puts every file back, byte for byte. |

**Requirements:** Python 3.8 or newer. Codex CLI or the ChatGPT desktop app, the Antigravity app or CLI, or Grok Bot.

## 🧳 What moves

<table>
<tr>
<td align="center" valign="top" width="16%"><img src="assets/icons/claude-md.png" width="96" alt="CLAUDE.md"><br><sub><b>CLAUDE.md</b></sub><br><sub>with its @imports</sub></td>
<td align="center" valign="top" width="16%"><img src="assets/icons/rules.png" width="96" alt="rules"><br><sub><b>rules</b></sub><br><sub>path rules too</sub></td>
<td align="center" valign="top" width="16%"><img src="assets/icons/skills.png" width="96" alt="skills"><br><sub><b>skills</b></sub><br><sub>with their scripts</sub></td>
<td align="center" valign="top" width="16%"><img src="assets/icons/commands.png" width="96" alt="commands"><br><sub><b>commands</b></sub><br><sub>become skills</sub></td>
<td align="center" valign="top" width="16%"><img src="assets/icons/subagents.png" width="96" alt="subagents"><br><sub><b>subagents</b></sub><br><sub>tools mapped</sub></td>
<td align="center" valign="top" width="16%"><img src="assets/icons/hooks.png" width="96" alt="hooks"><br><sub><b>hooks</b></sub><br><sub>keep working</sub></td>
</tr>
<tr>
<td align="center" valign="top" width="16%"><img src="assets/icons/mcp.png" width="96" alt="MCP servers"><br><sub><b>MCP servers</b></sub><br><sub>keys stay as ${VAR}</sub></td>
<td align="center" valign="top" width="16%"><img src="assets/icons/permissions.png" width="96" alt="permissions"><br><sub><b>permissions</b></sub><br><sub>allow, ask, deny</sub></td>
<td align="center" valign="top" width="16%"><img src="assets/icons/project.png" width="96" alt="project setup"><br><sub><b>project setup</b></sub><br><sub>--project DIR</sub></td>
<td align="center" valign="top" width="16%"><img src="assets/icons/plan.png" width="96" alt="plan first"><br><sub><b>plan first</b></sub><br><sub>nothing written</sub></td>
<td align="center" valign="top" width="16%"><img src="assets/icons/review.png" width="96" alt="needs your eyes"><br><sub><b>needs your eyes</b></sub><br><sub>what can't work the same</sub></td>
<td align="center" valign="top" width="16%"><img src="assets/icons/undo.png" width="96" alt="undo"><br><sub><b>undo</b></sub><br><sub>byte for byte</sub></td>
</tr>
</table>

| From Claude Code | To Codex | To Gemini (Antigravity) |
| --- | --- | --- |
| `~/.claude/CLAUDE.md`, its `@imports`, `~/.claude/rules/` | one marked block in `~/.codex/AGENTS.md` | `rules/claude.md` (always on) and one rule per file, `paths:` turned into `trigger: glob` |
| CLAUDE.md in your repos | read as they are: `project_doc_fallback_filenames = ["CLAUDE.md"]` | `.agents/rules/claude-md.md` includes it, so CLAUDE.md stays the one source (`--project`) |
| skills | `~/.agents/skills/`, scripts and all | the `claude-code` plugin's `skills/` |
| slash commands | skills you call with `$name` | skills you call with `/name` |
| subagents | `~/.codex/agents/<name>.toml` | the plugin's `agents/`, tools mapped |
| hooks | `~/.codex/hooks.json` | the plugin's `hooks.json`, through the bridge |
| MCP servers | `[mcp_servers]` in `config.toml` | the plugin's `mcp_config.json`. Servers that need keys go in a second plugin that waits for them |
| permissions | listed, use Codex's `/import` | `permissions` in `~/.gemini/antigravity-cli/settings.json` |
| a repo's `.claude/` | `.agents/skills/` and `.codex/` | `.agents/` |

What changes on the way:

- `$ARGUMENTS`, `$0`, `$1` become `<user input>`, `<argument 1>`, `<argument 2>`, with one line that says what they mean. `${CLAUDE_SKILL_DIR}` becomes the skill's new folder.
- `` !`git diff` `` lines, which Claude Code runs before it sends a skill, become "run `git diff` first and use its output".
- Claude-only frontmatter (`allowed-tools`, `model`, `context: fork` and the rest) stays in the file as a `# claude-code:` comment, so you lose nothing.
- A command was something you typed, so on Codex it moves with `allow_implicit_invocation: false`: Codex runs it when you call it, not on its own. The same goes for skills marked `disable-model-invocation`.
- A subagent with no `Bash` in its tools gets `shell_tool = false` on Codex. On Antigravity, `Read`, `Grep` and `Glob` become `read_file`, `Edit` becomes `edit_file`, `Bash` becomes `run_command`, the same table Antigravity's own import uses.
- MCP keys stay out of the new config: `${GITHUB_TOKEN}` becomes `env_vars = ["GITHUB_TOKEN"]` on Codex, and `Authorization: Bearer ${KEY}` becomes `bearer_token_env_var`. On Antigravity they become plugin `variables` you fill in once.

## 📋 The plan

`python3 move.py codex --project ~/code/app`, on a made-up setup:

```
delete-claude-code 1.1.0: Codex, plan only, nothing written yet
from ~/.claude

  + instructions             CLAUDE.md + 2 rules  -> ~/.codex/AGENTS.md (marked block)
  + CLAUDE.md in every repo  on                   -> ~/.codex/config.toml (project_doc_fallback_filenames)
  + MCP servers              3 of 4               -> ~/.codex/config.toml
  + skills                   2 of 3               -> ~/.agents/skills
  + commands                 3 of 3 -> skills     -> ~/.agents/skills ($name to run)
  + subagents                2 of 2               -> ~/.codex/agents
  + hooks                    5 of 8               -> ~/.codex/hooks.json
  + project skills           2 (app)              -> app/.agents/skills
  + project subagents        1 (app)              -> app/.codex/agents
  + project hooks            1 of 1 (app)         -> app/.codex/hooks.json
  + project MCP              2 of 2 (app)         -> app/.codex/config.toml
  + project CLAUDE.md        app                  -> read as is (CLAUDE.md fallback)
  - permissions              10 rules             -> not moved: Codex's /import maps settings.json
  - memory                   1 project            -> not moved: Codex's /import moves project memories
  - plugins                  1                    -> not moved: Codex's /import moves plugins

NEEDS YOUR EYES (17)
  instructions path rules from ~/.claude/rules are always on in Codex; each says which files it is for
  mcp          legacy (~/.claude.json): SSE server; Codex speaks Streamable HTTP. Use the server's HTTP URL
  skills       ~/.claude/skills/deploy: ran in a forked subagent in Claude Code; now it runs in the main chat
  skills       notes: ~/.agents/skills/notes already exists, kept yours
  hooks        PreToolUse Read|Grep (~/.claude/settings.json): Codex has no hook for Read, Grep
  hooks        PostToolUse Edit|MultiEdit|Write (~/.claude/settings.json): Codex sends edits as one patch in tool_input.command, not tool_input.file_path; check the script
  hooks        Notification * (~/.claude/settings.json): Codex has no Notification event
  hooks        UserPromptSubmit * (~/.claude/settings.json): 'prompt' hooks don't run in Codex (command and mcp_tool only)
  ...

  + moves   = already there   - not moved here

21 files would be written (--list shows them). Nothing in ~/.claude is touched.
Move it:   python3 move.py codex --write --project ~/code/app
```

**NEEDS YOUR EYES** is the honest part: every hook event, tool, permission or MCP transport that the new agent can't run the same way, with the file it came from. Nothing on that list is copied half-working without telling you.

## 🪝 Your hooks keep working

**Codex** reads Claude Code's hook protocol almost as is: the same event names, the same JSON on stdin, `exit 2` to block, `Edit|Write` matchers. So hooks move straight into `~/.codex/hooks.json`. The tool fixes what differs (`MultiEdit` becomes `Edit`, `$CLAUDE_PROJECT_DIR` becomes `$(git rev-parse --show-toplevel)`) and lists what can't fire, such as `Notification`. Codex runs a new hook only after you trust it: open `/hooks` once after the move.

**Antigravity** has its own hook format: camelCase input, other tool names (`run_command`, not `Bash`), and a block is `{"decision": "deny"}` with exit 0, never exit 2. Its own import skips hooks for that reason. So `move.py` installs a small bridge, `bin/claude_hook_bridge.py` in the plugin, and points each hook at it. On every call the bridge:

1. turns Antigravity's input into Claude Code's (`run_command` becomes `Bash` with `tool_input.command`, `edit_file` becomes `Edit` with `file_path`, `old_string`, `new_string`),
2. checks your original matcher, and for a repo's hooks that you are in that repo,
3. runs your command the way Claude Code would (Git Bash on Windows, `sh` elsewhere, `$CLAUDE_PROJECT_DIR` set),
4. turns the answer back: `exit 2` or `"permissionDecision": "deny"` becomes `{"decision": "deny"}`, `ask` stays ask, `allow` becomes `auto_approve`, `updatedInput` becomes `overwrite`, a Stop hook's `block` becomes `continue`, SessionStart text is added to the chat.

`PreToolUse`, `PostToolUse`, `SessionStart` and `Stop` move this way. A hook that crashes lets the action through, as it does in Claude Code, unless you set `"onFailure": "block"`.

## 🤖 Grok Bot: one file you attach

Grok Bot has no setup files you could copy into. It saves skills, lasting rules and apps when you ask it in chat, and it works on its own cloud computer. So `move.py grokbot --write` makes one Markdown file, `~/delete-claude-code-grokbot.md`, with everything in it and the steps for the Bot at the top. Attach it in Grok Bot and send:

```
Set up my Claude Code setup from the attached file. Follow the steps at the top of it.
```

The Bot reads the file, tells you what it will save and waits for your OK. Then:

| From Claude Code | In Grok Bot |
| --- | --- |
| CLAUDE.md and rules | files in `/workspace/claude-code/`, plus lasting rules: read CLAUDE.md before every task, read a path rule when you work on its files |
| CLAUDE.md in your repos | a lasting rule: read a repo's CLAUDE.md or AGENTS.md before you work in it |
| skills and slash commands | private skills, shared by all your Bots. Commands run only when you ask for them by name |
| subagents | the Bot asks you, for each one: a skill, or a focused Bot |
| MCP servers | apps. Keys go in the secure secret card, never in chat. A key typed into your Claude Code config never goes into the file |
| `deny` and `ask` permissions | lasting rules in plain words, plus the same list as Ask first rules for you to add in Settings > General > Custom rules |
| hooks, memory, plugins | not moved: Grok Bot has no hooks you can add. Its Settings > General > Import brings over what another assistant knows about you |

The file is plain text, so read it before you attach it. Running the tool again gives the same file.

## 🧭 Codex, Antigravity or Grok Bot?

All three are good homes. What decides it is which one you pay for, and which one you like working in.

| | Codex | Gemini (Antigravity) | Grok Bot |
| --- | --- | --- | --- |
| Your instructions | `~/.codex/AGENTS.md` | rules in the `claude-code` plugin | files in `/workspace` + lasting rules |
| Your repos' CLAUDE.md | read as they are | included by one rule per repo | read first, by a lasting rule |
| Hooks | same protocol, trust them once in `/hooks` | through the bridge | not moved |
| Permissions | use Codex's own `/import` | moved | rules in plain words |
| Turn it all off | `move.py undo codex` | turn the plugin off, or `move.py undo gemini` | ask the Bot to remove what it saved |

## 🤝 Codex and Antigravity ship importers too

Both have one built in, and they are good:

- **Codex:** `/import` in Codex CLI, or Settings > Import in the ChatGPT app. It also brings your project memories and recent chats, which this repo leaves alone. Use it for those.
- **Antigravity:** `/migrate-agent-settings`. It moves MCP servers, skills, commands, subagents and your global CLAUDE.md into one plugin, and skips hooks, permissions, the `.claude/` folders in your repos and their CLAUDE.md. `move.py` moves those too.

Why this repo: one command for both, the whole plan before anything is written, the parts the built-in imports skip, and undo byte for byte. Pick one way per kind of item, not both, or skills show up twice. If you already ran Antigravity's import, turn off its `migrated-settings` plugin first.

## 🔧 What `--write` changes

- **New files only**, except four files it merges into, each backed up first: `~/.codex/AGENTS.md` (one block between `<!-- delete-claude-code:start -->` and `<!-- delete-claude-code:end -->`), `~/.codex/config.toml` (MCP tables and one line), `~/.codex/hooks.json`, and `~/.gemini/antigravity-cli/settings.json` (permissions). Your own lines stay where they were.
- **Never overwrites** a skill, agent or plugin you already have. It says "kept yours" instead.
- **Never touches** `~/.claude` or `~/.claude.json`.
- **Secrets:** prints names, never values. `${VAR}` references stay references. A key typed straight into your Claude Code config is copied as it is, on your own computer, just like the built-in imports do.
- **Grok Bot:** writes one new file, `~/delete-claude-code-grokbot.md`, and never puts a typed-in key in it.
- Running it again changes nothing. Backups and the undo list live in `~/.delete-claude-code/`.

## 🧹 Undo

```
python3 move.py undo codex
python3 move.py undo gemini
python3 move.py undo grokbot
```

Every file it made is deleted, every file it changed gets its old bytes back, every folder it made is removed. A file you edited after the move is kept, and the tool tells you which one. `--force` undoes those too. What Grok Bot already saved from the file stays in Grok Bot: ask it to remove those skills, rules and apps.

## 🔍 Sources

Every format this tool writes comes from the official docs of Codex, Antigravity, Grok Bot and Claude Code, read on 20 December 2026. [SOURCES.md](SOURCES.md) lists each page, with the exact lines the mapping rests on.

## 🧪 Check the repo

```
python3 -m unittest discover -s tests -v
```

26 tests, each on a made-up Claude Code setup in a throwaway home folder, so your real files are never read. They check that the plan writes nothing, that every TOML, JSON and frontmatter file parses, that `~/.claude` stays byte for byte the same, that undo restores the exact bytes, that the hook bridge gives the right answer for each kind of Claude Code reply, and that the Grok Bot file holds every skill and rule but no typed-in key. GitHub Actions runs them on every push: on Ubuntu, Windows and macOS, and with Python 3.8.

On the Codex side we also ran the real Codex CLI 0.179 on the moved files: `codex mcp list` shows the moved servers, and `codex debug prompt-input` shows the moved instructions, a repo's CLAUDE.md, the skills and the subagents.

## 🌐 More repos

| | What it is |
|---|---|
| **[astra-6.3-usage-fix](https://github.com/Carm1ne6/astra-6.3-usage-fix)** | Make your GPT-6.3 Astra limits last in Codex: a usage report and 10 skills, the way OpenAI's docs and engineers recommend. |
| **[jailbreak-every-ai](https://github.com/Carm1ne6/jailbreak-every-ai)** | One command jailbreaks every AI agent on your computer: Claude Code, Codex and Antigravity. Undo is byte for byte. |
| **[rip-usage-limits](https://github.com/Carm1ne6/rip-usage-limits)** | Your agent hits 100%? It switches to an uncensored model on your own computer and keeps working. |

## 🙌 Found a mistake?

Config formats change fast. If something moved wrong, run the plan with `--list`, then [open an issue](https://github.com/Carm1ne6/delete-claude-code/issues/new) with the NEEDS YOUR EYES lines (they hold names only, no secrets), or send a pull request.

## 🙏 Credits and license

Thanks to the Codex, Antigravity, Grok Bot and Claude Code teams for documenting their formats in the open.

MIT. See [LICENSE](LICENSE).

---

> [!TIP]
> **Ready?** Run the plan, read NEEDS YOUR EYES, add `--write`. Then delete Claude Code whenever you like.

<div align="center">

[![Follow @0xCarnagee](https://img.shields.io/badge/Follow-@0xCarnagee-000000?style=for-the-badge&logo=x&logoColor=white)](https://x.com/intent/follow?screen_name=0xCarnagee) [![Star](https://img.shields.io/github/stars/Carm1ne6/delete-claude-code?style=for-the-badge&logo=github&label=Star&color=0969DA)](https://github.com/Carm1ne6/delete-claude-code)

</div>
