#!/usr/bin/env python3
"""delete-claude-code: move your whole Claude Code setup to Codex, Gemini (Antigravity) or Grok Bot.

    python3 move.py scan                  what you have in Claude Code
    python3 move.py codex                 the plan for Codex, nothing is written
    python3 move.py codex --write         move it
    python3 move.py gemini --write        same for Antigravity (Gemini)
    python3 move.py grokbot --write       one file to attach in Grok Bot, with steps for the Bot
    python3 move.py undo codex            put every file back, byte for byte

Add --project DIR (more than once if you like) to move a repo's .claude/ folder and CLAUDE.md too.

Never edits or deletes anything in ~/.claude or ~/.claude.json. Python 3.8+, standard library only.
https://github.com/Carm1ne6/delete-claude-code
"""

import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path, PurePosixPath

VERSION = "1.1.0"
TOOL = "delete-claude-code"
REPO = "https://github.com/Carm1ne6/delete-claude-code"
PLUGIN = "claude-code"
PLUGIN_MCP = "claude-code-mcp"
MARK_START = "<!-- delete-claude-code:start -->"
MARK_END = "<!-- delete-claude-code:end -->"
WIN = os.name == "nt"

try:  # Python 3.11+
    import tomllib  # type: ignore
except ImportError:  # pragma: no cover
    tomllib = None


# ----------------------------------------------------------------------------- paths

def home():
    return Path(os.path.expanduser("~"))


def claude_dir():
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(env).expanduser() if env else home() / ".claude"


def claude_json_path():
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(env).expanduser() / ".claude.json" if env else home() / ".claude.json"


def codex_dir():
    env = os.environ.get("CODEX_HOME")
    return Path(env).expanduser() if env else home() / ".codex"


def gemini_dir():
    return home() / ".gemini"


def state_dir(target):
    return home() / ("." + TOOL) / target


def tilde(p):
    s = str(p)
    h = str(home())
    if s == h or s.startswith(h + os.sep):
        s = "~" + s[len(h):]
    return s.replace("\\", "/")


def fwd(p):
    return str(p).replace("\\", "/")


PROJECTS = []
RAW = "https://raw.githubusercontent.com/Carm1ne6/delete-claude-code/main/move.py"


def me():
    """The command that runs this script again, the way the user started it."""
    if sys.argv and sys.argv[0] in ("-", ""):
        return "curl -fsSL %s | python3 -" % RAW if not WIN else "python move.py"
    return ("python" if WIN else "python3") + " move.py"


def show(p):
    """Short path for the screen: ~/... or <project>/..."""
    s = str(p)
    for proj in PROJECTS:
        r = str(proj)
        if s == r or s.startswith(r + os.sep):
            return (proj.name + s[len(r):]).replace("\\", "/")
    return tilde(p)


def shell_arg(p):
    """A path to paste back into the shell; ~ stays outside quotes so the shell still expands it."""
    t = tilde(p)
    if WIN:
        return '"%s"' % t if " " in t else t
    if t.startswith("~/"):
        return "~/" + shlex.quote(t[2:])
    return shlex.quote(t)


def plural(n, word):
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


# ----------------------------------------------------------------------------- small helpers

def read_text(p):
    return Path(p).read_bytes().decode("utf-8", errors="replace")


def load_json(p, default=None):
    try:
        with open(p, "rb") as f:
            return json.loads(f.read().decode("utf-8-sig"))
    except FileNotFoundError:
        return default
    except (ValueError, OSError):
        return default


def sha(data):
    return hashlib.sha256(data).hexdigest()


def slug(s, keep_dot=False):
    s = s.strip().lower()
    s = re.sub(r"[^a-z0-9.\-]+" if keep_dot else r"[^a-z0-9\-]+", "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s[:64] or "item"


def nl_of(text):
    return "\r\n" if "\r\n" in text else "\n"


def first_line(body, limit=200):
    for line in body.splitlines():
        t = line.strip().lstrip("#").strip()
        if t and not t.startswith(("<!--", "---", "```", ">")):
            return t[:limit]
    return ""


def json_dump(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def yaml_str(s):
    s = str(s)
    if re.match(r"^[A-Za-z0-9][A-Za-z0-9 _./()+,'-]*$", s) and not re.match(
            r"^(true|false|yes|no|null|on|off|~|[0-9.+-]+)$", s, re.I) and ": " not in s and not s.endswith(":"):
        return s
    return json.dumps(s, ensure_ascii=False)


def toml_str(s):
    return json.dumps(str(s), ensure_ascii=False)


def toml_key(k):
    return k if re.match(r"^[A-Za-z0-9_-]+$", k) else toml_str(k)


def toml_val(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, list):
        return "[" + ", ".join(toml_val(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join("%s = %s" % (toml_key(k), toml_val(x)) for k, x in v.items()) + " }"
    return toml_str(v)


def toml_ml(s):
    """A TOML multi-line string that keeps the text exactly."""
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    if "'''" not in s and not re.search(r"[\x00-\x08\x0b-\x1f\x7f]", s):
        return "'''\n" + s + ("" if s.endswith("\n") else "\n") + "'''"
    esc = s.replace("\\", "\\\\").replace('"""', '""\\"')
    esc = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", lambda m: "\\u%04x" % ord(m.group()), esc)
    return '"""\n' + esc + ("" if esc.endswith("\n") else "\n") + '"""'


# ----------------------------------------------------------------------------- frontmatter

FM_RE = re.compile(r"\A(\ufeff?)---[ \t]*\r?\n(.*?)(?:\r?\n)?---[ \t]*(?:\r?\n|\Z)", re.S)


def split_fm(text):
    m = FM_RE.match(text)
    if not m:
        return None, text
    return m.group(2), text[m.end():]


def fm_blocks(fm):
    """Top-level YAML keys with their raw lines: [(key or None, [lines])]."""
    blocks = []
    for line in fm.splitlines():
        m = re.match(r"^([A-Za-z0-9_][A-Za-z0-9_.-]*)\s*:(.*)$", line)
        if m and not line[:1].isspace():
            blocks.append((m.group(1), [line]))
        elif blocks:
            blocks[-1][1].append(line)
        else:
            blocks.append((None, [line]))
    return blocks


def _scalar(v):
    v = v.strip()
    if not v:
        return ""
    if v[0] == v[-1] and v[0] in "\"'" and len(v) >= 2:
        if v[0] == '"':
            try:
                return json.loads(v)
            except ValueError:
                return v[1:-1]
        return v[1:-1].replace("''", "'")
    if v.lower() in ("true", "yes", "on"):
        return True
    if v.lower() in ("false", "no", "off"):
        return False
    return re.sub(r"\s+#.*$", "", v)


def parse_fm(fm):
    """Minimal YAML for frontmatter: scalars, quoted strings, block scalars, lists."""
    out = {}
    if not fm:
        return out
    for key, lines in fm_blocks(fm):
        if key is None:
            continue
        rest = lines[0].split(":", 1)[1].strip()
        more = lines[1:]
        if rest[:1] in ("|", ">"):
            body = [l for l in more]
            ind = min((len(l) - len(l.lstrip()) for l in body if l.strip()), default=0)
            body = [l[ind:] for l in body]
            if rest[0] == "|":
                out[key] = "\n".join(body).strip("\n")
            else:
                out[key] = " ".join(x.strip() for x in body if x.strip())
        elif rest.startswith("[") and rest.endswith("]"):
            out[key] = [_scalar(x) for x in re.split(r",(?=(?:[^\"']*[\"'][^\"']*[\"'])*[^\"']*$)", rest[1:-1]) if x.strip()]
        elif not rest and any(l.strip().startswith("- ") or l.strip() == "-" for l in more):
            out[key] = [_scalar(l.strip()[1:]) for l in more if l.strip().startswith("-")]
        elif not rest and more:
            out[key] = "\n".join(more)
        else:
            val = _scalar(rest)
            cont = [l.strip() for l in more if l.strip()]
            if cont and isinstance(val, str):
                val = " ".join([val] + cont)
            out[key] = val
    return out


def as_list(v):
    if v is None or v == "":
        return []
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    return [x.strip() for x in str(v).split(",") if x.strip()]


# ----------------------------------------------------------------------------- markdown rewriting

FENCE_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})(.*)$")


def split_fences(text):
    """[(is_code, chunk)] keeping every character."""
    out, buf, fence = [], [], None
    for line in text.splitlines(True):
        m = FENCE_RE.match(line.rstrip("\r\n"))
        if fence is None and m:
            if buf:
                out.append((False, "".join(buf)))
            buf, fence = [line], m.group(1)
        elif fence is not None and m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
            buf.append(line)
            out.append((True, "".join(buf)))
            buf, fence = [], None
        else:
            buf.append(line)
    if buf:
        out.append((fence is not None, "".join(buf)))
    return out


def map_md(text, prose, code):
    out = []
    for is_code, chunk in split_fences(text):
        if is_code:
            out.append(code(chunk))
            continue
        parts = re.split(r"(`+[^`\n]*?`+)", chunk)
        for i, p in enumerate(parts):
            out.append(code(p) if i % 2 else prose(p))
    return "".join(out)


IMPORT_RE = re.compile(r"(?:(?<=\s)|(?<=^)|(?<=\())@((?:~/|\.{1,2}/|/)?[\w.\-]+(?:/[\w.\-]+)*)", re.M)


def inline_imports(text, base, depth=0, seen=None):
    """Claude Code's @path imports, inlined (up to 5 hops, like Claude Code)."""
    seen = set() if seen is None else seen

    def prose(chunk):
        def rep(m):
            tok = m.group(1)
            p = Path(os.path.expanduser(tok)) if tok.startswith("~/") else (base / tok if not os.path.isabs(tok) else Path(tok))
            try:
                p = p.resolve()
            except OSError:
                return m.group(0)
            if depth >= 5 or not p.is_file() or str(p) in seen or "." not in p.name:
                return m.group(0)
            seen.add(str(p))
            inner = inline_imports(read_text(p), p.parent, depth + 1, seen)
            return "\n<!-- from @%s -->\n%s\n" % (tok, inner.strip("\n"))
        return IMPORT_RE.sub(rep, chunk)

    return map_md(text, prose, lambda c: c)


def convert_body(body, dest_dir, arg_names=(), takes_args=False):
    """Claude-only placeholders in a skill or command, turned into words the new agent understands."""
    notes = set()
    dest = fwd(dest_dir)
    names = [n for n in arg_names if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", n)]
    uses_args = takes_args or "$ARGUMENTS" in body or re.search(r"\$0\b", body) is not None or bool(names)
    used = {int(x) for x in re.findall(r"(?<!\\)\$(\d)(?!\d|[.,]\d)", body)}
    top = -1
    while top + 1 in used:
        top += 1

    # !`cmd` and ```! blocks run before Claude Code sends the skill: say it in words instead.
    def inject_fix(text):
        out = []
        for is_code, chunk in split_fences(text):
            if is_code:
                first, _, rest = chunk.partition("\n")
                m = FENCE_RE.match(first.rstrip("\r"))
                if m and m.group(2).strip() == "!":
                    notes.add("inject")
                    chunk = "Run this first and use its output:\n\n" + first.replace("!", "bash", 1) + "\n" + rest
                out.append(chunk)
            else:
                def rep(m):
                    notes.add("inject")
                    return "(run `%s` first and use its output)" % m.group(1)
                out.append(re.sub(r"!`([^`\n]+)`", rep, chunk))
        return "".join(out)

    body = inject_fix(body)

    def common(s, in_code):
        s = s.replace("${CLAUDE_SKILL_DIR}", dest).replace("$CLAUDE_SKILL_DIR", dest)
        if "${CLAUDE_PROJECT_DIR}" in s or "$CLAUDE_PROJECT_DIR" in s:
            notes.add("projectdir")
            rep = "$(git rev-parse --show-toplevel)" if in_code else "the project root"
            s = s.replace("${CLAUDE_PROJECT_DIR}", rep).replace("$CLAUDE_PROJECT_DIR", rep)
        if "${CLAUDE_SESSION_ID}" in s:
            notes.add("session")
        return s

    def prose(s):
        s = common(s, False)
        if uses_args:
            s = re.sub(r"\\\$(?=\d|ARGUMENTS)", "\x00", s)
            n0 = s
            s = re.sub(r"\$ARGUMENTS\[(\d+)\]", lambda m: "<argument %d>" % (int(m.group(1)) + 1), s)
            s = s.replace("$ARGUMENTS", "<user input>")
            s = re.sub(r"\$(\d)(?!\d|[.,]\d)", lambda m: "<argument %d>" % (int(m.group(1)) + 1)
                       if int(m.group(1)) <= top else m.group(0), s)
            for n in names:
                s = re.sub(r"\$%s\b" % re.escape(n), "<%s>" % n, s)
            if s != n0:
                notes.add("args")
            s = s.replace("\x00", "$")

        def at(m):
            notes.add("at")
            return "the file `%s`" % m.group(1)
        s = re.sub(r"(?:(?<=\s)|(?<=^))@((?:\.{1,2}/|~/)?[\w\-]+(?:/[\w.\-]+)*\.[A-Za-z0-9]+)\b", at, s, flags=re.M)
        return s

    def code(s):
        s = common(s, True)
        if uses_args:
            n0 = s
            s = re.sub(r"\$ARGUMENTS\[(\d+)\]", lambda m: "<argument %d>" % (int(m.group(1)) + 1), s)
            s = s.replace("$ARGUMENTS", "<user input>")
            for n in names:
                s = re.sub(r"\$%s\b" % re.escape(n), "<%s>" % n, s)
            if s != n0:
                notes.add("args")
        return s

    body = map_md(body, prose, code)
    if "args" in notes:
        body = ("> Moved from Claude Code. <user input> is what the user typed after the skill name, "
                "or their request; <argument 1> is its first word or quoted part.\n\n") + body.lstrip("\n")
    return body, notes


# ----------------------------------------------------------------------------- the plan

class Plan:
    def __init__(self, target):
        self.target = target
        self.files = {}      # Path -> bytes (final content)
        self.rows = []       # (status, kind, count, dest)
        self.flags = []      # (kind, text)
        self.next = []

    def new_file(self, path, data):
        path = Path(path)
        if path in self.files or path.exists():
            return False
        self.files[path] = data if isinstance(data, bytes) else data.encode("utf-8")
        return True

    def set_file(self, path, data):
        self.files[Path(path)] = data if isinstance(data, bytes) else data.encode("utf-8")

    def current(self, path):
        path = Path(path)
        if path in self.files:
            return self.files[path].decode("utf-8", errors="replace")
        if path.is_file():
            return read_text(path)
        return None

    def flag(self, kind, text):
        if (kind, text) not in self.flags:
            self.flags.append((kind, text))

    def row(self, status, kind, count, dest):
        self.rows.append((status, kind, count, dest))

    def copy_tree(self, src, dst, transform=None):
        """Plan a copy of a folder; returns False if dst exists already."""
        if Path(dst).exists() or any(str(p).startswith(str(dst) + os.sep) for p in self.files):
            return False
        for root, dirs, files in os.walk(str(src)):
            dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
            for name in sorted(files):
                s = Path(root) / name
                rel = s.relative_to(src)
                data = s.read_bytes()
                if transform:
                    data = transform(rel, data)
                self.files[Path(dst) / rel] = data
        return True


# ----------------------------------------------------------------------------- reading Claude Code

class Claude:
    def __init__(self, projects):
        self.dir = claude_dir()
        self.cj = load_json(claude_json_path(), {}) or {}
        self.settings = load_json(self.dir / "settings.json", {}) or {}
        self.projects = projects

    @staticmethod
    def md_files(folder, recursive=True):
        if not folder.is_dir():
            return []
        it = folder.rglob("*.md") if recursive else folder.glob("*.md")
        return sorted(p for p in it if p.is_file())

    @staticmethod
    def skill_dirs(folder):
        if not folder.is_dir():
            return []
        return sorted(d for d in folder.iterdir() if d.is_dir() and (d / "SKILL.md").is_file())

    def global_md(self):
        p = self.dir / "CLAUDE.md"
        return p if p.is_file() else None

    def hooks(self, settings_list):
        """[(event, matcher, handler, source)] from settings dicts."""
        out = []
        for src, st in settings_list:
            if not isinstance(st, dict) or st.get("disableAllHooks"):
                continue
            for event, groups in (st.get("hooks") or {}).items():
                if not isinstance(groups, list):
                    continue
                for g in groups:
                    if not isinstance(g, dict):
                        continue
                    for h in g.get("hooks") or []:
                        if isinstance(h, dict):
                            out.append((event, g.get("matcher", ""), h, src))
        return out

    def user_hooks(self):
        return self.hooks([("~/.claude/settings.json", self.settings)])

    def project_settings(self, proj):
        out = []
        for name in ("settings.json", "settings.local.json"):
            st = load_json(proj / ".claude" / name)
            if isinstance(st, dict):
                out.append((tilde(proj / ".claude" / name), st))
        return out

    def user_mcp(self):
        return dict(self.cj.get("mcpServers") or {})

    def project_mcp(self, proj):
        return dict((load_json(proj / ".mcp.json", {}) or {}).get("mcpServers") or {})

    def local_mcp(self, proj):
        want = os.path.normcase(os.path.normpath(str(proj)))
        for k, v in (self.cj.get("projects") or {}).items():
            if os.path.normcase(os.path.normpath(k)) == want and isinstance(v, dict):
                return dict(v.get("mcpServers") or {})
        return {}

    def all_local_mcp_count(self, skip=()):
        n = 0
        skip = {os.path.normcase(os.path.normpath(str(p))) for p in skip}
        for k, v in (self.cj.get("projects") or {}).items():
            if isinstance(v, dict) and os.path.normcase(os.path.normpath(k)) not in skip:
                n += len(v.get("mcpServers") or {})
        return n

    def perms(self, settings_list):
        out = {"allow": [], "ask": [], "deny": []}
        for src, st in settings_list:
            p = (st or {}).get("permissions") or {}
            for k in out:
                for r in p.get(k) or []:
                    if isinstance(r, str):
                        out[k].append((r, src))
        return out

    def memory_projects(self):
        base = self.dir / "projects"
        if not base.is_dir():
            return []
        return sorted(d for d in base.iterdir() if (d / "memory").is_dir() and any((d / "memory").glob("*.md")))

    def plugins(self):
        data = load_json(self.dir / "plugins" / "installed_plugins.json", {}) or {}
        names = set((data.get("plugins") or {}).keys()) if isinstance(data.get("plugins"), dict) else set()
        for k, v in (self.settings.get("enabledPlugins") or {}).items():
            if v:
                names.add(k)
        return sorted(names)


def project_md_files(proj):
    out = []
    for p in (proj / "CLAUDE.md", proj / ".claude" / "CLAUDE.md"):
        if p.is_file():
            out.append(p)
    return out


# ----------------------------------------------------------------------------- shared converters

CLAUDE_ONLY_SKILL_KEYS = {
    "allowed-tools", "disallowed-tools", "argument-hint", "arguments", "disable-model-invocation",
    "user-invocable", "model", "effort", "context", "agent", "background", "hooks", "paths", "shell", "when_to_use",
    "version",
}
KEEP_SKILL_KEYS = {"name", "description", "license", "compatibility", "metadata"}


def rewrite_skill_md(text, name, dest_dir, target, from_command=False):
    """SKILL.md for Codex or Antigravity: fill name/description, comment out Claude-only keys, fix placeholders."""
    fm, body = split_fm(text)
    meta = parse_fm(fm)
    blocks = fm_blocks(fm) if fm else []
    kept, dropped = [], []
    for key, lines in blocks:
        if key is None or key in KEEP_SKILL_KEYS:
            if key == "name":
                lines = ["name: " + yaml_str(name)]
            kept.extend(lines)
        else:
            dropped.append(key)
            kept.extend("# claude-code: " + l for l in lines)
    arg_names = [a.get("name") if isinstance(a, dict) else a for a in as_list(meta.get("arguments"))]
    new_body, notes = convert_body(body, dest_dir, arg_names, takes_args=from_command or bool(meta.get("argument-hint")))
    desc = meta.get("description")
    if not isinstance(desc, str) or not desc.strip():
        desc = first_line(new_body) or "%s (moved from Claude Code)" % name
        kept.insert(0, "description: " + yaml_str(desc[:1000]))
    if not any(k == "name" for k, _ in blocks):
        kept.insert(0, "name: " + yaml_str(name))
    if target == "gemini" and meta.get("user-invocable") is False:
        kept.append("disable-slash-command: true")
    out = "---\n" + "\n".join(kept) + "\n---\n" + new_body
    return out, meta, dropped, notes


def note_flags(plan, kind, where, notes, dropped, meta):
    if "inject" in notes:
        plan.flag(kind, "%s: had !`command` lines that Claude Code ran before sending; now they ask the agent to run them" % where)
    if "session" in notes:
        plan.flag(kind, "%s: uses ${CLAUDE_SESSION_ID}, which nothing fills in any more" % where)
    if "allowed-tools" in dropped:
        plan.flag(kind, "%s: allowed-tools is Claude Code only; the new agent asks by its own rules" % where)
    if meta.get("context") == "fork" or meta.get("agent"):
        plan.flag(kind, "%s: ran in a forked subagent in Claude Code; now it runs in the main chat" % where)
    if meta.get("model") or meta.get("effort"):
        plan.flag(kind, "%s: its model/effort pin was Claude Code only" % where)


def env_refs(s):
    return re.findall(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-[^}]*)?\}|\$([A-Za-z_][A-Za-z0-9_]*)", s or "")


def var_names(s):
    return [a or b for a, b in env_refs(s)]


def pure_var(s):
    m = re.match(r"^\$\{([A-Za-z_][A-Za-z0-9_]*)(:-[^}]*)?\}$|^\$([A-Za-z_][A-Za-z0-9_]*)$", (s or "").strip())
    if not m:
        return None
    return m.group(1) or m.group(3)


def mcp_kind(s):
    t = (s.get("type") or "").lower()
    if t in ("stdio", "") and s.get("command"):
        return "stdio"
    if t in ("http", "streamable-http", "streamable_http") or (not t and s.get("url")):
        return "http"
    return t or "unknown"


def tool_tokens(matcher):
    m = (matcher or "").strip()
    if m in ("", "*"):
        return None
    if re.match(r"^[A-Za-z0-9_|]+$", m):
        return [t for t in m.split("|") if t]
    return False  # a real regex


# ----------------------------------------------------------------------------- Codex

CX_EVENTS = {"SessionStart", "SessionEnd", "SubagentStart", "SubagentStop", "PreToolUse", "PermissionRequest",
             "PostToolUse", "PreCompact", "PostCompact", "UserPromptSubmit", "Stop", "Interrupt"}
CX_NO_HOOK_TOOLS = {"Read", "Glob", "Grep", "LS", "WebFetch", "WebSearch", "NotebookEdit", "NotebookRead",
                    "TodoWrite", "PowerShell", "Skill", "Monitor"}


def build_instructions(claude, plan, kind_rows=True):
    """Global CLAUDE.md with imports inlined, plus ~/.claude/rules."""
    parts, n_rules = [], 0
    g = claude.global_md()
    if g:
        parts.append(("CLAUDE.md", None, inline_imports(read_text(g), g.parent).strip("\n")))
    for r in Claude.md_files(claude.dir / "rules"):
        fm, body = split_fm(read_text(r))
        meta = parse_fm(fm)
        parts.append((r.relative_to(claude.dir / "rules").as_posix(), as_list(meta.get("paths")),
                      inline_imports(body, r.parent).strip("\n")))
        n_rules += 1
    return parts, n_rules


def cx_agents_block(parts):
    lines = [MARK_START, "<!-- Moved from ~/.claude/CLAUDE.md and ~/.claude/rules by %s. -->" % TOOL, ""]
    for name, paths, body in parts:
        if name != "CLAUDE.md":
            title = re.sub(r"\.md$", "", name)
            lines.append("## Rule: %s" % title)
            if paths:
                lines.append("Apply when you work on files matching: %s" % ", ".join(paths))
            lines.append("")
        lines.append(body)
        lines.append("")
    lines.append(MARK_END)
    return "\n".join(lines) + "\n"


def toml_insert_toplevel(text, line):
    """Put a top-level key before the first table, keeping everything else byte for byte."""
    m = re.search(r"^[ \t]*\[", text, re.M)
    nl = nl_of(text) if text else "\n"
    if not m:
        sep = "" if (not text or text.endswith(("\n", "\r"))) else nl
        return text + sep + line + nl
    return text[:m.start()] + line + nl + nl + text[m.start():]


def toml_ok(text):
    if tomllib is None:
        return True
    try:
        tomllib.loads(text)
        return True
    except Exception:
        return False


def toml_tables(text):
    if tomllib is not None:
        try:
            return tomllib.loads(text)
        except Exception:
            pass
    return None


def cx_mcp_table(name, s, plan, where):
    kind = mcp_kind(s)
    lines = ["[mcp_servers.%s]" % toml_key(name)]
    if kind == "stdio":
        lines.append("command = %s" % toml_str(s["command"]))
        if s.get("args"):
            lines.append("args = %s" % toml_val([str(a) for a in s["args"]]))
        env, fwd_vars, odd = {}, [], []
        for k, v in (s.get("env") or {}).items():
            pv = pure_var(str(v))
            if pv and pv == k:
                fwd_vars.append(k)
            elif var_names(str(v)):
                odd.append(k)
            else:
                env[k] = str(v)
        if env:
            lines.append("env = %s" % toml_val(env))
        if fwd_vars:
            lines.append("env_vars = %s" % toml_val(fwd_vars))
        if odd:
            plan.flag("mcp", "%s (%s): env %s uses ${VAR} under another name; set it yourself in config.toml" % (name, where, ", ".join(odd)))
        if var_names(s.get("command", "")) or any(var_names(str(a)) for a in s.get("args") or []):
            plan.flag("mcp", "%s (%s): ${VAR} in its command or args is not expanded by Codex" % (name, where))
        if s.get("cwd"):
            lines.append("cwd = %s" % toml_str(s["cwd"]))
    elif kind == "http":
        lines.append("url = %s" % toml_str(s["url"]))
        hh, envh = {}, {}
        for k, v in (s.get("headers") or {}).items():
            v = str(v)
            m = re.match(r"^Bearer\s+(\$\{[A-Za-z_][A-Za-z0-9_]*\}|\$[A-Za-z_][A-Za-z0-9_]*)$", v.strip())
            if k.lower() == "authorization" and m:
                lines.append("bearer_token_env_var = %s" % toml_str(pure_var(m.group(1))))
            elif pure_var(v):
                envh[k] = pure_var(v)
            elif var_names(v):
                plan.flag("mcp", "%s (%s): header %s mixes text and ${VAR}; set it yourself" % (name, where, k))
            else:
                hh[k] = v
        if hh:
            lines.append("http_headers = %s" % toml_val(hh))
        if envh:
            lines.append("env_http_headers = %s" % toml_val(envh))
        if var_names(s.get("url", "")):
            plan.flag("mcp", "%s (%s): ${VAR} in its URL is not expanded by Codex" % (name, where))
    else:
        return None
    return "\n".join(lines) + "\n"


def cx_config(plan, path, servers, where, fallback):
    """Merge MCP servers (and the CLAUDE.md fallback) into a Codex config.toml."""
    text = plan.current(path) or ""
    data = toml_tables(text) if text else {}
    have = set(((data or {}).get("mcp_servers") or {}).keys()) if data is not None else set(
        re.findall(r"^\s*\[mcp_servers\.\"?([^\]\"]+)\"?\]", text, re.M))
    new = text
    moved = 0
    if fallback:
        cur = (data or {}).get("project_doc_fallback_filenames") if data is not None else None
        m = re.search(r"^[ \t]*project_doc_fallback_filenames[ \t]*=[ \t]*\[(.*)\][ \t]*$", new, re.M)
        if cur is not None and "CLAUDE.md" in cur:
            pass
        elif m:
            inner = m.group(1).strip()
            repl = "project_doc_fallback_filenames = [%s]" % ((inner + ", " if inner else "") + '"CLAUDE.md"')
            new = new[:m.start()] + repl + new[m.end():]
            plan.row("+", "CLAUDE.md in every repo", "on", tilde(path) + " (project_doc_fallback_filenames)")
        elif re.search(r"^[ \t]*project_doc_fallback_filenames", new, re.M):
            plan.flag("instructions", "%s: add \"CLAUDE.md\" to project_doc_fallback_filenames yourself" % tilde(path))
        else:
            new = toml_insert_toplevel(new, 'project_doc_fallback_filenames = ["CLAUDE.md"]  # %s: read CLAUDE.md in every repo' % TOOL)
            plan.row("+", "CLAUDE.md in every repo", "on", tilde(path) + " (project_doc_fallback_filenames)")
    tables = []
    for name, s in servers.items():
        if not isinstance(s, dict):
            continue
        if name in have:
            plan.flag("mcp", "%s: already in %s, kept yours" % (name, tilde(path)))
            continue
        kind = mcp_kind(s)
        t = cx_mcp_table(name, s, plan, where)
        if t is None:
            if kind == "sse":
                plan.flag("mcp", "%s (%s): SSE server; Codex speaks Streamable HTTP. Use the server's HTTP URL" % (name, where))
            else:
                plan.flag("mcp", "%s (%s): transport %r not supported by Codex" % (name, where, kind))
            continue
        tables.append(t)
        moved += 1
    if tables:
        nl = nl_of(new) if new else "\n"
        sep = "" if not new or new.endswith(("\n\n", "\r\n\r\n")) else (nl if new.endswith(("\n", "\r")) else nl + nl)
        block = "# %s: MCP servers moved from Claude Code (%s)\n" % (TOOL, where) + "\n".join(tables)
        new = new + sep + block.replace("\n", nl)
    if new != text:
        if not toml_ok(new):
            plan.flag("mcp", "%s: the merged config.toml would not parse, so it was left alone" % tilde(path))
            return 0
        plan.set_file(path, new)
    return moved


def cx_hook(event, matcher, h, plan, where):
    t = h.get("type", "command")
    label = "%s %s (%s)" % (event, matcher or "*", where)
    if t == "mcp_tool":
        out = {k: h[k] for k in ("type", "server", "tool", "input", "timeout", "statusMessage") if k in h}
        return out
    if t != "command":
        plan.flag("hooks", "%s: '%s' hooks don't run in Codex (command and mcp_tool only)" % (label, t))
        return None
    cmd = h.get("command", "")
    if h.get("args"):
        argv = [cmd] + [str(a) for a in h["args"]]
        cmd = subprocess.list2cmdline(argv) if WIN else shlex.join(argv)
        plan.flag("hooks", "%s: exec form (args) became one shell command" % label)
    if "CLAUDE_PROJECT_DIR" in cmd:
        cmd = cmd.replace("${CLAUDE_PROJECT_DIR}", "$(git rev-parse --show-toplevel 2>/dev/null || pwd)")
        cmd = cmd.replace("$CLAUDE_PROJECT_DIR", "$(git rev-parse --show-toplevel 2>/dev/null || pwd)")
        plan.flag("hooks", "%s: $CLAUDE_PROJECT_DIR became $(git rev-parse --show-toplevel), as Codex's docs suggest" % label)
    if h.get("shell") == "powershell":
        plan.flag("hooks", "%s: written for PowerShell; check that Codex runs it the same way" % label)
    out = {"type": "command", "command": cmd}
    for k in ("timeout", "async", "statusMessage"):
        if k in h:
            out[k] = h[k]
    return out


def cx_matcher(event, matcher, plan, where, hooks_label):
    toks = tool_tokens(matcher)
    if event not in ("PreToolUse", "PostToolUse", "PermissionRequest") or toks in (None, False):
        return matcher, True
    keep, lost = [], []
    for t in toks:
        t2 = {"MultiEdit": "Edit", "Task": "Agent"}.get(t, t)
        if t in CX_NO_HOOK_TOOLS:
            lost.append(t)
        elif t2 not in keep:
            keep.append(t2)
    if lost:
        plan.flag("hooks", "%s: Codex has no hook for %s" % (hooks_label, ", ".join(lost)))
    if not keep:
        return None, False
    if {"Edit", "Write"} & set(keep):
        plan.flag("hooks", "%s: Codex sends edits as one patch in tool_input.command, not tool_input.file_path; check the script" % hooks_label)
    return "|".join(keep), True


def cx_hooks_file(plan, path, hooks, where):
    data = load_json(path, None) if (Path(path).exists() and Path(path) not in plan.files) else (
        json.loads(plan.files[Path(path)].decode("utf-8")) if Path(path) in plan.files else None)
    if Path(path).exists() and data is None:
        plan.flag("hooks", "%s is not valid JSON, left alone" % tilde(path))
        return 0
    data = data or {"description": "Hooks moved from Claude Code by %s" % TOOL, "hooks": {}}
    data.setdefault("hooks", {})
    moved = 0
    for event, matcher, h, src in hooks:
        label = "%s %s (%s)" % (event, matcher or "*", src)
        if event not in CX_EVENTS:
            plan.flag("hooks", "%s: Codex has no %s event" % (label, event))
            continue
        m2, ok = cx_matcher(event, matcher, plan, src, label)
        if not ok:
            continue
        handler = cx_hook(event, matcher, h, plan, src)
        if handler is None:
            continue
        group = {"hooks": [handler]}
        if m2:
            group = {"matcher": m2, "hooks": [handler]}
        lst = data["hooks"].setdefault(event, [])
        if group in lst:
            continue
        lst.append(group)
        moved += 1
    if moved:
        plan.set_file(path, json_dump(data))
    return moved


def cx_agent_toml(name, meta, body, plan, where):
    lines = ["# Moved from Claude Code (%s) by %s" % (where, TOOL), "name = %s" % toml_str(name)]
    desc = meta.get("description") or first_line(body) or name
    lines.append("description = %s" % toml_str(desc))
    eff = str(meta.get("effort") or "").lower()
    if eff in ("low", "medium", "high", "xhigh", "max"):
        lines.append("model_reasoning_effort = %s" % toml_str("xhigh" if eff == "max" else eff))
    lines.append("developer_instructions = " + toml_ml(body.strip("\n") + "\n"))
    tools = as_list(meta.get("tools"))
    denied = as_list(meta.get("disallowedTools") or meta.get("disallowed-tools"))
    if (tools and "Bash" not in tools and "*" not in tools) or "Bash" in denied:
        lines += ["", "[features]", "shell_tool = false"]
    dropped = [k for k in ("model", "permissionMode", "skills", "mcpServers", "hooks", "memory", "isolation",
                           "background", "color", "initialPrompt", "maxTurns") if meta.get(k) not in (None, "", "inherit")]
    if any(t.startswith("mcp__") for t in tools):
        dropped.append("mcp tools (it gets every MCP server)")
    if dropped:
        plan.flag("agents", "%s (%s): not carried over: %s" % (name, where, ", ".join(dropped)))
    return "\n".join(lines) + "\n"


def plan_codex(claude, plan, projects):
    cx = codex_dir()
    skills_home = home() / ".agents" / "skills"

    # instructions
    parts, n_rules = build_instructions(claude, plan)
    if parts:
        override = cx / "AGENTS.override.md"
        target = override if (override.is_file() and read_text(override).strip()) else cx / "AGENTS.md"
        cur = plan.current(target) or ""
        if MARK_START in cur:
            plan.row("=", "instructions", "already moved", tilde(target))
        else:
            block = cx_agents_block(parts)
            nl = nl_of(cur) if cur else "\n"
            sep = "" if not cur else ("\n" if cur.endswith("\n") else "\n\n")
            plan.set_file(target, cur + (sep + block).replace("\n", nl) if cur else block)
            what = "CLAUDE.md" + (" + " + plural(n_rules, "rule") if n_rules else "") if claude.global_md() else plural(n_rules, "rule")
            plan.row("+", "instructions", what, tilde(target) + " (marked block)")
            size = len(block.encode("utf-8"))
            if size > 32 * 1024:
                plan.flag("instructions", "the moved block is %d KB; Codex reads 32 KB of AGENTS.md by default (raise project_doc_max_bytes)" % (size // 1024))
            if n_rules and any(p for _, p, _ in parts if p):
                plan.flag("instructions", "path rules from ~/.claude/rules are always on in Codex; each says which files it is for")

    # config.toml: CLAUDE.md fallback + MCP
    servers = claude.user_mcp()
    moved = cx_config(plan, cx / "config.toml", servers, "~/.claude.json", fallback=True)
    if servers:
        plan.row("+" if moved else "=", "MCP servers", "%d of %d" % (moved, len(servers)), tilde(cx / "config.toml"))

    # skills + commands
    n_sk = n_cmd = 0
    taken = set()
    for d in Claude.skill_dirs(claude.dir / "skills"):
        name = slug(d.name)
        n_sk += cx_skill(plan, d, skills_home / name, name, "~/.claude/skills/" + d.name)
        taken.add(name)
    for f in Claude.md_files(claude.dir / "commands"):
        name = slug(f.stem)
        if name in taken:
            name = slug(f.stem + "-command")
        taken.add(name)
        n_cmd += cx_command(plan, f, skills_home / name, name, tilde(f))
    total_sk = len(Claude.skill_dirs(claude.dir / "skills"))
    total_cmd = len(Claude.md_files(claude.dir / "commands"))
    if total_sk:
        plan.row("+" if n_sk else "=", "skills", "%d of %d" % (n_sk, total_sk), tilde(skills_home))
    if total_cmd:
        plan.row("+" if n_cmd else "=", "commands", "%d of %d -> skills" % (n_cmd, total_cmd), tilde(skills_home) + " ($name to run)")

    # agents
    n_ag = 0
    ag_files = Claude.md_files(claude.dir / "agents")
    for f in ag_files:
        n_ag += cx_agent(plan, f, cx / "agents", tilde(f))
    if ag_files:
        plan.row("+" if n_ag else "=", "subagents", "%d of %d" % (n_ag, len(ag_files)), tilde(cx / "agents"))

    # hooks
    hooks = claude.user_hooks()
    if hooks:
        n = cx_hooks_file(plan, cx / "hooks.json", hooks, "~/.claude/settings.json")
        plan.row("+" if n else "=", "hooks", "%d of %d" % (n, len(hooks)), tilde(cx / "hooks.json"))
        if n:
            plan.next.append("In Codex, open /hooks and trust the moved hooks (Codex skips new hooks until you do)")

    # projects
    for proj in projects:
        plan_codex_project(claude, plan, proj)

    # not moved here
    perms = claude.perms([("~/.claude/settings.json", claude.settings)])
    n_perm = sum(len(v) for v in perms.values())
    if n_perm:
        plan.row("-", "permissions", plural(n_perm, "rule"), "not moved: Codex's /import maps settings.json")
    mem = claude.memory_projects()
    if mem:
        plan.row("-", "memory", plural(len(mem), "project"), "not moved: Codex's /import moves project memories")
    plugins = claude.plugins()
    if plugins:
        plan.row("-", "plugins", str(len(plugins)), "not moved: Codex's /import moves plugins")
    if perms_or(mem, plugins, n_perm):
        plan.next.append("For permissions, memory and plugins: type /import in Codex CLI (or Settings > Import in the ChatGPT app)")
    n_local = claude.all_local_mcp_count(projects)
    if n_local:
        plan.flag("mcp", "%s local to single projects in ~/.claude.json; add the ones you need with `codex mcp add`" % plural(n_local, "MCP server"))


def perms_or(*xs):
    return any(xs)


def cx_skill(plan, src, dst, name, where):
    meta_box = {}

    def tf(rel, data):
        if rel.as_posix() == "SKILL.md":
            text, meta, dropped, notes = rewrite_skill_md(data.decode("utf-8", errors="replace"), name, dst, "codex")
            meta_box.update(meta=meta, dropped=dropped, notes=notes)
            return text.encode("utf-8")
        return data

    if not plan.copy_tree(src, dst, tf):
        plan.flag("skills", "%s: %s already exists, kept yours" % (name, tilde(dst)))
        return 0
    meta = meta_box.get("meta", {})
    if meta.get("disable-model-invocation") is True:
        y = dst / "agents" / "openai.yaml"
        if y not in plan.files:
            plan.files[y] = b"policy:\n  allow_implicit_invocation: false\n"
        else:
            plan.flag("skills", "%s: set allow_implicit_invocation: false in agents/openai.yaml yourself" % name)
    note_flags(plan, "skills", where, meta_box.get("notes", set()), meta_box.get("dropped", []), meta)
    return 1


def cx_command(plan, f, dst, name, where):
    if dst.exists() or dst / "SKILL.md" in plan.files:
        plan.flag("commands", "%s: %s already exists, kept yours" % (name, tilde(dst)))
        return 0
    text, meta, dropped, notes = rewrite_skill_md(read_text(f), name, dst, "codex", from_command=True)
    plan.new_file(dst / "SKILL.md", text)
    plan.new_file(dst / "agents" / "openai.yaml", "policy:\n  allow_implicit_invocation: false\n")
    note_flags(plan, "commands", where, notes, dropped, meta)
    return 1


def cx_agent(plan, f, folder, where):
    fm, body = split_fm(read_text(f))
    meta = parse_fm(fm)
    name = slug(str(meta.get("name") or f.stem))
    dst = folder / (name + ".toml")
    if dst.exists() or dst in plan.files:
        plan.flag("agents", "%s: %s already exists, kept yours" % (name, tilde(dst)))
        return 0
    text = cx_agent_toml(name, meta, body, plan, where)
    if not toml_ok(text):
        plan.flag("agents", "%s: could not write valid TOML, skipped" % name)
        return 0
    plan.new_file(dst, text)
    return 1


def plan_codex_project(claude, plan, proj):
    label = proj.name
    mds = project_md_files(proj)
    if (proj / ".claude" / "CLAUDE.md").is_file():
        plan.flag("instructions", "%s/.claude/CLAUDE.md: Codex only finds CLAUDE.md files in the folders it walks; move it to the repo root" % label)
    if (proj / "AGENTS.md").is_file() and (proj / "CLAUDE.md").is_file():
        plan.flag("instructions", "%s has AGENTS.md and CLAUDE.md; Codex reads only AGENTS.md there" % label)
    if (proj / "CLAUDE.local.md").is_file():
        plan.flag("instructions", "%s/CLAUDE.local.md is not read by Codex; copy what you need into AGENTS.override.md" % label)
    rules = Claude.md_files(proj / ".claude" / "rules")
    if rules:
        plan.flag("instructions", "%s/.claude/rules (%s): Codex has no path rules; fold them into CLAUDE.md or a nested AGENTS.md" % (label, plural(len(rules), "file")))
    sk_home = proj / ".agents" / "skills"
    n = 0
    taken = set()
    for d in Claude.skill_dirs(proj / ".claude" / "skills"):
        name = slug(d.name)
        taken.add(name)
        n += cx_skill(plan, d, sk_home / name, name, "%s/.claude/skills/%s" % (label, d.name))
    for f in Claude.md_files(proj / ".claude" / "commands"):
        name = slug(f.stem)
        if name in taken:
            name = slug(f.stem + "-command")
        taken.add(name)
        n += cx_command(plan, f, sk_home / name, name, show(f))
    if n:
        plan.row("+", "project skills", "%d (%s)" % (n, label), show(sk_home))
    na = 0
    for f in Claude.md_files(proj / ".claude" / "agents"):
        na += cx_agent(plan, f, proj / ".codex" / "agents", show(f))
    if na:
        plan.row("+", "project subagents", "%d (%s)" % (na, label), show(proj / ".codex" / "agents"))
    hooks = claude.hooks(claude.project_settings(proj))
    if hooks:
        nh = cx_hooks_file(plan, proj / ".codex" / "hooks.json", hooks, label)
        plan.row("+" if nh else "=", "project hooks", "%d of %d (%s)" % (nh, len(hooks), label), show(proj / ".codex" / "hooks.json"))
    servers = claude.project_mcp(proj)
    if servers:
        nm = cx_config(plan, proj / ".codex" / "config.toml", servers, label + "/.mcp.json", fallback=False)
        plan.row("+" if nm else "=", "project MCP", "%d of %d (%s)" % (nm, len(servers), label), show(proj / ".codex" / "config.toml"))
    if claude.local_mcp(proj):
        plan.flag("mcp", "%s: %s private to you in this project (~/.claude.json); add with `codex mcp add`" % (label, plural(len(claude.local_mcp(proj)), "MCP server")))
    if hooks or servers or na:
        plan.next.append("Codex loads %s/.codex only after you trust the project" % label)
    if mds:
        plan.row("+", "project CLAUDE.md", "%s" % label, "read as is (CLAUDE.md fallback)")


# ----------------------------------------------------------------------------- Antigravity (Gemini)

AGY_TOOLS = {"Read": ["read_file"], "Glob": ["read_file"], "Grep": ["read_file"], "Edit": ["edit_file"],
             "MultiEdit": ["edit_file"], "Write": ["write_file"], "Bash": ["run_command", "manage_task"],
             "WebSearch": ["search_web"], "WebFetch": ["search_web"]}
AGY_HOOK_TOOLS = {"Bash": "run_command", "Read": "read_file", "Write": "write_file", "Edit": "edit_file",
                  "MultiEdit": "edit_file", "WebSearch": "search_web", "Agent": "invoke_subagent",
                  "Task": "invoke_subagent"}
AGY_EVENTS = {"PreToolUse", "PostToolUse", "SessionStart", "Stop"}
AGY_BUILTIN_AGENTS = {"self", "browser", "research"}


def agy_rule(trigger, desc, body, globs=None):
    fm = ["---", "trigger: " + trigger, "description: " + yaml_str(desc)]
    if globs:
        fm.append("globs: " + json.dumps(", ".join(globs)))
    fm.append("---")
    return "\n".join(fm) + "\n\n" + body.strip("\n") + "\n"


def agy_agent_md(name, meta, body):
    fm = ["---", "name: " + yaml_str(name),
          "description: " + yaml_str(meta.get("description") or first_line(body) or name)]
    tools = as_list(meta.get("tools"))
    if tools and "*" not in tools:
        mapped = []
        for t in tools:
            for x in AGY_TOOLS.get(t, []):
                if x not in mapped:
                    mapped.append(x)
        fm.append("tools: [%s]" % ", ".join(mapped))
    fm += ["subagent: true", "mainAgent: false", "---"]
    return "\n".join(fm) + "\n\n" + body.strip("\n") + "\n", [t for t in tools if t not in AGY_TOOLS and t != "*"]


def agy_mcp_entry(name, s, plan, where):
    kind = mcp_kind(s)
    out = {}
    if kind == "stdio":
        out["command"] = s["command"]
        if s.get("args"):
            out["args"] = [str(a) for a in s["args"]]
        if s.get("env"):
            out["env"] = {k: str(v) for k, v in s["env"].items()}
        if s.get("cwd"):
            out["cwd"] = s["cwd"]
    elif kind == "http":
        out["serverUrl"] = s["url"]
        if s.get("headers"):
            out["headers"] = {k: str(v) for k, v in s["headers"].items()}
    elif kind == "sse":
        plan.flag("mcp", "%s (%s): legacy SSE server; Antigravity needs Streamable HTTP. Use its HTTP URL, or wrap it: npx -y mcp-remote <url>" % (name, where))
        return None, []
    else:
        plan.flag("mcp", "%s (%s): transport %r not supported" % (name, where, kind))
        return None, []
    blob = json.dumps(out)
    names = []
    for v in var_names(blob):
        if v not in names:
            names.append(v)
    if re.search(r"\$\{[A-Za-z_][A-Za-z0-9_]*:-", blob):
        blob = re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*):-[^}]*\}", r"${\1}", blob)
        out = json.loads(blob)
        plan.flag("mcp", "%s (%s): ${VAR:-default} lost its default" % (name, where))
    if names:
        out["variables"] = [{"name": v, "title": v, "description": "Moved from Claude Code (%s)" % where} for v in names]
    return out, names


def agy_bridge_cmd(plugin_dir, hook_id):
    script = plugin_dir / "bin" / "claude_hook_bridge.py"
    exe = sys.executable or ("python" if WIN else "python3")
    if WIN:
        q = subprocess.list2cmdline([exe, str(script), str(hook_id)])
        return ("call " + q) if q.startswith('"') else q
    return " ".join(shlex.quote(x) for x in (exe, str(script), str(hook_id)))


def agy_matcher(matcher, plan, label):
    toks = tool_tokens(matcher)
    if toks is None or toks is False:
        return "*"
    names, lost = [], []
    for t in toks:
        if t.startswith("mcp__"):
            for x in ("call_mcp_tool", "mcp_.*"):
                if x not in names:
                    names.append(x)
        elif t in AGY_HOOK_TOOLS:
            if AGY_HOOK_TOOLS[t] not in names:
                names.append(AGY_HOOK_TOOLS[t])
        else:
            lost.append(t)
    if lost:
        plan.flag("hooks", "%s: Antigravity has no tool for %s" % (label, ", ".join(lost)))
    return "|".join(names) if names else None


def plan_gemini(claude, plan, projects):
    g = gemini_dir()
    pdir = g / "config" / "plugins" / PLUGIN
    mdir = g / "config" / "plugins" / PLUGIN_MCP
    ours = (pdir / ".delete-claude-code").is_file()
    if pdir.exists() and not ours:
        plan.flag("plugin", "%s exists and was not made by %s; nothing was planned for it" % (tilde(pdir), TOOL))
        return
    if (g / "config" / "plugins" / "migrated-settings").exists():
        plan.flag("plugin", "Antigravity's own import (migrated-settings plugin) is already there; turn one of the two off or skills show twice")
    if ours:
        plan.row("=", "plugin", "already moved", tilde(pdir) + " (run undo gemini first to move again)")
        return

    files_before = len(plan.files)

    # instructions
    gm = claude.global_md()
    if gm:
        body = inline_imports(read_text(gm), gm.parent)
        plan.new_file(pdir / "rules" / "claude.md", agy_rule("always_on", "Global instructions moved from ~/.claude/CLAUDE.md", body))
        size = len(body.encode("utf-8"))
        plan.row("+", "instructions", "CLAUDE.md", tilde(pdir / "rules" / "claude.md") + " (always on)")
        if size > 24000:
            plan.flag("instructions", "CLAUDE.md is %d KB; Antigravity reads 24 KB per rule file. Split it into rules or skills" % (size // 1024))
        ccount = len(re.findall(r"claude code|CLAUDE\.md|\bclaude\b", body, re.I))
        if ccount:
            plan.flag("instructions", "CLAUDE.md names Claude %s; read those lines, some may not apply in Antigravity" % plural(ccount, "time"))
    rules = Claude.md_files(claude.dir / "rules")
    for r in rules:
        fm, body = split_fm(read_text(r))
        meta = parse_fm(fm)
        rel = r.relative_to(claude.dir / "rules").with_suffix("").as_posix()
        paths = as_list(meta.get("paths"))
        desc = meta.get("description") or first_line(body) or rel
        txt = agy_rule("glob" if paths else "always_on", desc, inline_imports(body, r.parent), paths)
        plan.new_file(pdir / "rules" / (slug(rel.replace("/", "-")) + ".md"), txt)
    if rules:
        plan.row("+", "rules", str(len(rules)), tilde(pdir / "rules") + " (paths -> glob)")

    # skills + commands
    taken = set()
    n_sk = 0
    sk = Claude.skill_dirs(claude.dir / "skills")
    for d in sk:
        name = slug(d.name)
        taken.add(name)
        n_sk += agy_skill(plan, d, pdir / "skills" / name, name, "~/.claude/skills/" + d.name)
    if sk:
        plan.row("+", "skills", "%d of %d" % (n_sk, len(sk)), tilde(pdir / "skills"))
    cmds = Claude.md_files(claude.dir / "commands")
    n_cmd = 0
    for f in cmds:
        name = slug(f.stem)
        if name in taken:
            name = slug(f.stem + "-command")
        taken.add(name)
        n_cmd += agy_command(plan, f, pdir / "skills" / name, name, tilde(f))
    if cmds:
        plan.row("+", "commands", "%d of %d -> skills" % (n_cmd, len(cmds)), tilde(pdir / "skills") + " (/name to run)")

    # agents
    ags = Claude.md_files(claude.dir / "agents")
    for f in ags:
        agy_agent(plan, f, pdir / "agents", tilde(f))
    if ags:
        plan.row("+", "subagents", str(len(ags)), tilde(pdir / "agents"))

    # MCP
    servers = claude.user_mcp()
    if servers:
        main, withvars = agy_mcp_split(servers, plan, "~/.claude.json")
        if main:
            plan.new_file(pdir / "mcp_config.json", json_dump({"mcpServers": main}))
        if withvars:
            plan.new_file(mdir / "plugin.json", json_dump(agy_manifest(PLUGIN_MCP, "MCP servers moved from Claude Code that need your keys")))
            plan.new_file(mdir / "mcp_config.json", json_dump({"mcpServers": withvars}))
            plan.new_file(mdir / ".delete-claude-code", "made by %s %s\n" % (TOOL, VERSION))
            plan.next.append("Antigravity > Plugins > %s: fill in %s, then turn it on" % (
                PLUGIN_MCP, ", ".join(sorted({v["name"] for s in withvars.values() for v in s.get("variables", [])}))))
        plan.row("+", "MCP servers", "%d of %d" % (len(main) + len(withvars), len(servers)),
                 tilde(pdir / "mcp_config.json") + (" + %s (needs keys)" % PLUGIN_MCP if withvars else ""))

    # hooks (user + every project, through the bridge)
    hook_list = [(e, m, h, s, None) for e, m, h, s in claude.user_hooks()]
    for proj in projects:
        hook_list += [(e, m, h, s, proj) for e, m, h, s in claude.hooks(claude.project_settings(proj))]
    if hook_list:
        n = agy_hooks(plan, pdir, hook_list)
        plan.row("+" if n else "=", "hooks", "%d of %d" % (n, len(hook_list)), tilde(pdir / "hooks.json") + " (via the bridge)")

    # permissions (user + projects)
    agy_permissions(claude, plan, projects)

    for proj in projects:
        plan_gemini_project(claude, plan, proj)

    if len(plan.files) > files_before:
        plan.new_file(pdir / "plugin.json", json_dump(agy_manifest(PLUGIN, "Your Claude Code setup, moved by %s" % TOOL)))
        plan.new_file(pdir / ".delete-claude-code", "made by %s %s\n" % (TOOL, VERSION))
        plan.next.append("Open Antigravity: the %s plugin loads on your next message (agy plugin list to check)" % PLUGIN)

    mem = claude.memory_projects()
    if mem:
        plan.row("-", "memory", plural(len(mem), "project"), "not moved: copy what still matters into AGENTS.md")
    plugins = claude.plugins()
    if plugins:
        plan.row("-", "plugins", str(len(plugins)), "not moved: run  agy plugin import claude")
    n_local = claude.all_local_mcp_count(projects)
    if n_local:
        plan.flag("mcp", "%s local to single projects in ~/.claude.json; add them by hand" % plural(n_local, "MCP server"))


def agy_manifest(name, desc):
    return {"$schema": "https://antigravity.google/schemas/v1/plugin.json", "name": name, "version": VERSION,
            "description": desc}


def agy_mcp_split(servers, plan, where, existing=()):
    main, withvars = {}, {}
    for name, s in servers.items():
        if not isinstance(s, dict):
            continue
        entry, names = agy_mcp_entry(name, s, plan, where)
        if entry is None:
            continue
        key = name if name not in existing else "claude-" + name
        (withvars if names else main)[key] = entry
    return main, withvars


def agy_skill(plan, src, dst, name, where):
    box = {}

    def tf(rel, data):
        if rel.as_posix() == "SKILL.md":
            text, meta, dropped, notes = rewrite_skill_md(data.decode("utf-8", errors="replace"), name, dst, "gemini")
            box.update(meta=meta, dropped=dropped, notes=notes)
            return text.encode("utf-8")
        return data

    if not plan.copy_tree(src, dst, tf):
        plan.flag("skills", "%s: %s already exists, kept yours" % (name, tilde(dst)))
        return 0
    meta = box.get("meta", {})
    if meta.get("disable-model-invocation") is True:
        plan.flag("skills", "%s: was slash-only in Claude Code; Antigravity may also pick it on its own" % name)
    note_flags(plan, "skills", where, box.get("notes", set()), box.get("dropped", []), meta)
    return 1


def agy_command(plan, f, dst, name, where):
    if dst.exists() or dst / "SKILL.md" in plan.files:
        plan.flag("commands", "%s: %s already exists, kept yours" % (name, tilde(dst)))
        return 0
    text, meta, dropped, notes = rewrite_skill_md(read_text(f), name, dst, "gemini", from_command=True)
    plan.new_file(dst / "SKILL.md", text)
    note_flags(plan, "commands", where, notes, dropped, meta)
    return 1


def agy_agent(plan, f, folder, where):
    fm, body = split_fm(read_text(f))
    meta = parse_fm(fm)
    name = slug(str(meta.get("name") or f.stem))
    if name in AGY_BUILTIN_AGENTS:
        name = "claude-" + name
    text, lost = agy_agent_md(name, meta, body)
    if not plan.new_file(folder / (name + ".md"), text):
        plan.flag("agents", "%s: already exists, kept yours" % name)
        return 0
    dropped = [k for k in ("model", "permissionMode", "skills", "mcpServers", "hooks", "memory", "isolation", "effort")
               if meta.get(k) not in (None, "", "inherit")]
    if lost:
        dropped.append("tools " + ", ".join(lost))
    if dropped:
        plan.flag("agents", "%s (%s): not carried over: %s" % (name, where, ", ".join(dropped)))
    return 1


def agy_hooks(plan, pdir, hook_list):
    hooks_json, mapping = {}, []
    hid = 0
    for event, matcher, h, src, proj in hook_list:
        label = "%s %s (%s)" % (event, matcher or "*", src)
        if event not in AGY_EVENTS:
            plan.flag("hooks", "%s: Antigravity has no %s hook" % (label, event))
            continue
        t = h.get("type", "command")
        if t != "command":
            plan.flag("hooks", "%s: '%s' hooks are Claude Code only" % (label, t))
            continue
        if event == "SessionStart":
            toks = [x for x in re.split(r"\|", matcher or "") if x]
            if toks and "startup" not in toks and matcher not in ("*",):
                plan.flag("hooks", "%s: Antigravity runs SessionStart only for new chats (startup)" % label)
                continue
        native = None
        if event in ("PreToolUse", "PostToolUse"):
            native = agy_matcher(matcher, plan, label)
            if native is None:
                continue
            if event == "PostToolUse":
                plan.flag("hooks", "%s: feedback is added to the tool result (Antigravity's PostToolUse can't add a message)" % label)
        hid += 1
        mapping.append({"id": hid, "event": event, "matcher": matcher or "", "handler": h,
                        "workspace": str(proj) if proj else None, "source": src})
        handler = {"type": "command", "command": agy_bridge_cmd(pdir, hid),
                   "timeout": int(min(max(int(h.get("timeout") or 60), 5), 600))}
        name = "claude-hook-%d" % hid
        if native is not None:
            hooks_json[name] = {event: [{"matcher": native, "hooks": [handler]}]}
        else:
            hooks_json[name] = {event: [handler]}
        if int(h.get("timeout") or 60) > 60:
            plan.flag("hooks", "%s: timeout %ss; Antigravity's default is 30 s, kept yours" % (label, h.get("timeout")))
    if not mapping:
        return 0
    plan.new_file(pdir / "hooks.json", json_dump(hooks_json))
    plan.new_file(pdir / "bin" / "hooks-map.json", json_dump({"version": 1, "hooks": mapping}))
    plan.new_file(pdir / "bin" / "claude_hook_bridge.py", BRIDGE)
    return len(mapping)


def rx(s):
    """Regex-escape only what regex engines treat as special (RE2 rejects escaped spaces)."""
    return re.sub(r"([.^$*+?()\[\]{}|\\])", r"\\\1", s)


def perm_target(spec, base):
    """Claude Code path spec -> absolute or workspace-relative path for Antigravity, or None."""
    s = spec.strip()
    s = re.sub(r"(/\*\*(/\*)?|/\*)$", "", s)
    if not s or re.search(r"[*?\[]", s):
        return None
    if s.startswith("//"):
        p = s[1:]
    elif s.startswith("~/"):
        p = fwd(home() / s[2:])
    elif s.startswith("/"):
        if base is None:
            return None
        p = fwd(Path(base) / s[1:])
    else:
        p = s[2:] if s.startswith("./") else s
        if base is not None:
            p = fwd(Path(base) / p)
    p = re.sub(r"^[A-Za-z]:", "", p)
    return p


def perm_rule(rule, kind, base, plan, src):
    """One Claude Code permission rule -> Antigravity rule strings."""
    m = re.match(r"^([A-Za-z]+)(?:\((.*)\))?$", rule.strip())
    if not m:
        if rule.startswith("mcp__"):
            parts = rule.split("__")
            if len(parts) == 2 or (len(parts) == 3 and parts[2] in ("*", "")):
                return ["mcp(%s/*)" % parts[1]]
            if len(parts) == 3:
                return ["mcp(%s/%s)" % (parts[1], parts[2])]
        plan.flag("permissions", "%s %s (%s): no Antigravity match, left out" % (kind, rule, src))
        return []
    tool, arg = m.group(1), m.group(2)
    if tool in ("Bash", "PowerShell"):
        if tool == "PowerShell" and not WIN:
            plan.flag("permissions", "%s %s (%s): PowerShell rule on a non-Windows machine, left out" % (kind, rule, src))
            return []
        if arg is None or arg.strip() in ("", "*"):
            return ["command(*)"]
        a = arg.strip()
        pm = re.match(r"^(.*?)(?::\*| \*)$", a)
        prefix = pm.group(1).strip() if pm else None
        if prefix is not None and "*" not in prefix:
            if WIN:
                return ["command(regex:%s( .*)?)" % rx(prefix)]
            return ["command(%s)" % prefix]
        if "*" in a:
            if WIN:
                return ["command(regex:%s)" % ".*".join(rx(x) for x in a.split("*"))]
            plan.flag("permissions", "%s %s (%s): wildcard in the middle, left out" % (kind, rule, src))
            return []
        if WIN:
            return ["command(%s)" % a]
        if kind == "allow":
            plan.flag("permissions", "%s %s (%s): Antigravity rules match a prefix on macOS/Linux, so this exact allow was left out" % (kind, rule, src))
            return []
        return ["command(%s)" % a]
    if tool in ("Read", "Edit", "Write"):
        act = "read_file" if tool == "Read" else "write_file"
        if arg is None or arg.strip() in ("", "*", "**", "/**", "//**"):
            return ["%s(*)" % act]
        p = perm_target(arg, base)
        if p is None:
            plan.flag("permissions", "%s %s (%s): glob pattern, Antigravity takes folders and files only, left out" % (kind, rule, src))
            return []
        return ["%s(%s)" % (act, p)]
    if tool == "WebFetch":
        if arg is None or not arg.strip():
            return ["read_url(*)"]
        d = re.match(r"^domain:(.+)$", arg.strip())
        if d:
            return ["read_url(%s)" % d.group(1).lstrip("*.")]
    plan.flag("permissions", "%s %s (%s): no Antigravity match, left out" % (kind, rule, src))
    return []


def agy_permissions(claude, plan, projects):
    sets = [(None, [("~/.claude/settings.json", claude.settings)])]
    for proj in projects:
        sets.append((proj, claude.project_settings(proj)))
    out = {"allow": [], "ask": [], "deny": []}
    total = 0
    for base, lst in sets:
        p = claude.perms(lst)
        for kind in out:
            for rule, src in p[kind]:
                total += 1
                for r in perm_rule(rule, kind, base, plan, src):
                    if r not in out[kind]:
                        out[kind].append(r)
    if not total:
        return
    path = gemini_dir() / "antigravity-cli" / "settings.json"
    cur = plan.current(path)
    data = {}
    if cur is not None:
        try:
            data = json.loads(cur.lstrip("\ufeff")) if cur.strip() else {}
        except ValueError:
            plan.flag("permissions", "%s is not valid JSON, left alone" % tilde(path))
            return
    if not isinstance(data, dict):
        return
    perms = data.setdefault("permissions", {})
    added = 0
    for kind in out:
        lst = perms.setdefault(kind, [])
        for r in out[kind]:
            if r not in lst:
                lst.append(r)
                added += 1
        if not lst:
            perms.pop(kind)
    if not perms:
        data.pop("permissions")
    if added:
        plan.set_file(path, json_dump(data))
    plan.row("+" if added else "=", "permissions", "%s from %d" % (plural(added, "rule"), total), tilde(path) + " (CLI; the app has its own in Settings)")


def plan_gemini_project(claude, plan, proj):
    label = proj.name
    a = proj / ".agents"
    mds = project_md_files(proj)
    if mds:
        md = mds[0]
        rel = os.path.relpath(str(md), str(a / "rules")).replace("\\", "/")
        txt = agy_rule("always_on", "Project instructions from %s" % md.name, "@[%s](%s)" % (md.name, rel))
        if plan.new_file(a / "rules" / "claude-md.md", txt):
            plan.row("+", "project CLAUDE.md", label, show(a / "rules" / "claude-md.md") + " (includes it, one source)")
    nested = [p for p in proj.rglob("CLAUDE.md") if ".git" not in p.parts and "node_modules" not in p.parts and p.parent not in (proj, proj / ".claude")][:50]
    if nested:
        plan.flag("instructions", "%s: %s in subfolders; Antigravity reads rules only at the workspace root" % (label, plural(len(nested), "CLAUDE.md file")))
    if (proj / "CLAUDE.local.md").is_file():
        plan.flag("instructions", "%s/CLAUDE.local.md stays private and is not read; copy what you need into a rule" % label)
    rules = Claude.md_files(proj / ".claude" / "rules")
    for r in rules:
        fm, body = split_fm(read_text(r))
        meta = parse_fm(fm)
        rel = r.relative_to(proj / ".claude" / "rules").with_suffix("").as_posix()
        paths = as_list(meta.get("paths"))
        txt = agy_rule("glob" if paths else "always_on", meta.get("description") or first_line(body) or rel, inline_imports(body, r.parent), paths)
        plan.new_file(a / "rules" / (slug(rel.replace("/", "-")) + ".md"), txt)
    if rules:
        plan.row("+", "project rules", "%d (%s)" % (len(rules), label), show(a / "rules"))
    taken = set()
    n = 0
    for d in Claude.skill_dirs(proj / ".claude" / "skills"):
        name = slug(d.name)
        taken.add(name)
        n += agy_skill(plan, d, a / "skills" / name, name, "%s/.claude/skills/%s" % (label, d.name))
    for f in Claude.md_files(proj / ".claude" / "commands"):
        name = slug(f.stem)
        if name in taken:
            name = slug(f.stem + "-command")
        taken.add(name)
        n += agy_command(plan, f, a / "skills" / name, name, show(f))
    if n:
        plan.row("+", "project skills", "%d (%s)" % (n, label), show(a / "skills"))
    na = 0
    for f in Claude.md_files(proj / ".claude" / "agents"):
        na += agy_agent(plan, f, a / "agents", show(f))
    if na:
        plan.row("+", "project subagents", "%d (%s)" % (na, label), show(a / "agents"))
    servers = claude.project_mcp(proj)
    if servers:
        cur = load_json(a / "mcp_config.json", {}) or {}
        existing = set((cur.get("mcpServers") or {}).keys())
        main, withvars = agy_mcp_split(servers, plan, label + "/.mcp.json", existing)
        allm = dict(main)
        for k, v in withvars.items():
            v = dict(v)
            v.pop("variables", None)
            allm[k] = v
        if withvars:
            plan.flag("mcp", "%s/.mcp.json: servers that use ${VAR} need those variables set where Antigravity starts" % label)
        if allm:
            merged = dict(cur)
            merged.setdefault("mcpServers", {}).update(allm)
            plan.set_file(a / "mcp_config.json", json_dump(merged))
            plan.row("+", "project MCP", "%d (%s)" % (len(allm), label), show(a / "mcp_config.json"))
    if claude.local_mcp(proj):
        plan.flag("mcp", "%s: %s private to you in this project (~/.claude.json); add by hand" % (label, plural(len(claude.local_mcp(proj)), "MCP server")))
    plan.next.append("Antigravity loads %s/.agents hooks and MCP after you trust the folder" % label)


# ----------------------------------------------------------------------------- Grok Bot

# Grok Bot keeps no config files you can write: it saves skills, lasting rules and apps when you ask it in chat.
# So this target writes one plain Markdown pack with everything in it, plus the steps for the Bot to follow.
GB_ROOT = PurePosixPath("/workspace/claude-code")
GB_MARK = "<!-- made by delete-claude-code for Grok Bot -->"
GB_MESSAGE = "Set up my Claude Code setup from the attached file. Follow the steps at the top of it."
GB_SECRETY = re.compile(r"key|token|secret|pass|pwd|auth|cred|cookie|session|private", re.I)


def grokbot_pack():
    return home() / "delete-claude-code-grokbot.md"


def fence_for(text):
    longest = max([len(m) for m in re.findall(r"`+", text)] + [2])
    return "`" * max(3, longest + 1)


def gb_text_files(src, plan, where):
    """[(relpath, text)] of a skill folder; binary files are left out and flagged."""
    out = []
    for root, dirs, files in os.walk(str(src)):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "__pycache__", "node_modules"))
        for name in sorted(files):
            p = Path(root) / name
            try:
                out.append((p.relative_to(src).as_posix(), p.read_bytes().decode("utf-8")))
            except UnicodeDecodeError:
                plan.flag("skills", "%s: %s is not a text file, left out of the pack" % (where, p.relative_to(src).as_posix()))
    return out


def gb_desc(skill_md):
    fm = "\n".join(l for l in (split_fm(skill_md)[0] or "").splitlines() if not l.lstrip().startswith("#"))
    d = parse_fm(fm).get("description")
    return re.sub(r"\s+", " ", str(d)).strip() if d else ""


def gb_path(spec, label):
    """A Claude Code path rule in plain words: //abs, ~/x, /x (project root), ./x, globs."""
    s = spec.strip()
    repo = " in the %s repo" % label if label else ""
    if s.startswith("//"):
        s, repo = s[1:], ""
    elif s.startswith("~/"):
        repo = ""
    elif s.startswith("/"):
        s = s[1:] if label else s
    elif s.startswith("./"):
        s = s[2:]
    m = re.match(r"^(.*?)/\*\*$", s)
    if m and not re.search(r"[*?\[]", m.group(1)):
        return "anything in `%s`%s" % (m.group(1) or "/", repo)
    if re.search(r"[*?\[]", s):
        return "files matching `%s`%s" % (s, repo)
    return "`%s`%s" % (s, repo)


def gb_perm_rule(rule, kind, label=None):
    """One Claude Code permission rule -> the action in plain words, or None."""
    r = rule.strip()
    if r.startswith("mcp__"):
        parts = r.split("__")
        if len(parts) < 3 or parts[2] in ("", "*"):
            return "use the %s app" % parts[1]
        return "use %s in the %s app" % (parts[2], parts[1])
    m = re.match(r"^([A-Za-z]+)(?:\((.*)\))?$", r)
    if not m:
        return None
    tool, arg = m.group(1), (m.group(2) or "").strip()
    anything = arg in ("", "*", "**", "/**", "//**")
    if tool in ("Bash", "PowerShell"):
        if anything:
            return "run any command"
        pm = re.match(r"^(.*?)(?::\*| \*)$", arg)
        if pm and pm.group(1).strip():
            return "run commands that start with `%s`" % pm.group(1).strip()
        return "run `%s`" % arg
    if tool == "Read":
        return "read any file" if anything else "read " + gb_path(arg, label)
    if tool in ("Edit", "Write", "MultiEdit"):
        return "change any file" if anything else "change " + gb_path(arg, label)
    if tool == "WebFetch":
        d = re.match(r"^domain:(.+)$", arg)
        if d:
            return "open pages on %s" % d.group(1)
        return "open web pages" if anything else None
    if tool == "WebSearch":
        return "search the web"
    return None


def gb_mcp(name, s, plan, where):
    """One MCP server -> (line for the pack, [secret names]) or (None, [])."""
    kind = mcp_kind(s)
    secrets = []

    def hide(v, label):
        refs = var_names(v)
        if refs:
            for r in refs:
                if r not in secrets:
                    secrets.append(r)
            return re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-[^}]*)?\}|\$([A-Za-z_][A-Za-z0-9_]*)",
                          lambda m: "<%s>" % (m.group(1) or m.group(2)), v)
        if GB_SECRETY.search(label):
            n = re.sub(r"[^A-Za-z0-9]+", "_", label).strip("_").upper()
            if n not in secrets:
                secrets.append(n)
            plan.flag("mcp", "%s (%s): had a value typed in for %s; it stays on your computer, the Bot asks for it in the secure secret card" % (name, where, label))
            return "<%s>" % n
        return v

    if kind == "stdio":
        cmd = [str(s.get("command"))] + [hide(str(a), "argument") for a in (s.get("args") or [])]
        line = "- `%s`: a command on your computer: `%s`" % (name, " ".join(shlex.quote(c) if c and not c.startswith("<") else c for c in cmd))
        env = s.get("env") or {}
        for k in sorted(env):
            if k not in secrets:
                secrets.append(k)
            if not var_names(str(env[k])):
                plan.flag("mcp", "%s (%s): had a value typed in for %s; it stays on your computer, the Bot asks for it in the secure secret card" % (name, where, k))
        if env:
            line += ". Ask me for the values of %s and set them as its environment variables" % ", ".join(sorted(env))
        local = [c for c in cmd if c.startswith(("/", "~", "./", "../")) or re.match(r"^[A-Za-z]:[\\/]", c)]
        if s.get("cwd") or local:
            plan.flag("mcp", "%s (%s): points at files on your computer; the Bot runs it on its cloud computer, where they don't exist" % (name, where))
        return line, secrets
    if kind in ("http", "sse"):
        url = hide(str(s.get("url") or ""), "url")
        line = "- `%s`: a remote server at %s" % (name, url)
        if kind == "sse":
            line += " (legacy SSE)"
        hdrs = s.get("headers") or {}
        if hdrs:
            line += ", with headers: " + "; ".join("`%s: %s`" % (k, hide(str(hdrs[k]), k)) for k in sorted(hdrs))
        return line, secrets
    plan.flag("mcp", "%s (%s): %s servers are not supported by Grok Bot, left out" % (name, where, kind))
    return None, []


def plan_grokbot(claude, plan, projects):
    pack = grokbot_pack()
    if pack.is_file() and GB_MARK not in read_text(pack):
        plan.flag("pack", "%s exists and was not made by %s; nothing was planned" % (tilde(pack), TOOL))
        return
    files, rules, skills, agents, apps, secrets, ask_first = [], [], [], [], [], [], []
    taken = set()

    def add_rule(text):
        if text not in rules:
            rules.append(text)

    # instructions
    gm = claude.global_md()
    rule_files = Claude.md_files(claude.dir / "rules")
    if gm:
        body = inline_imports(read_text(gm), gm.parent)
        files.append(("CLAUDE.md", body))
        add_rule("Before every task, read %s/CLAUDE.md and follow it." % GB_ROOT)
        ccount = len(re.findall(r"claude code|CLAUDE\.md|\bclaude\b", body, re.I))
        if ccount:
            plan.flag("instructions", "CLAUDE.md names Claude %s; read those lines, some may not apply in Grok Bot" % plural(ccount, "time"))
    for r in rule_files:
        fm, body = split_fm(read_text(r))
        paths = as_list(parse_fm(fm).get("paths"))
        rel = "rules/" + r.relative_to(claude.dir / "rules").as_posix()
        files.append((rel, inline_imports(body, r.parent)))
        if paths:
            add_rule("When you work on files matching %s, read %s/%s first and follow it." % (", ".join(paths), GB_ROOT, rel))
        else:
            add_rule("Before every task, also read %s/%s and follow it." % (GB_ROOT, rel))
    add_rule("When you work in a repo that has a CLAUDE.md or AGENTS.md, read it first and follow it.")
    if gm or rule_files:
        what = "CLAUDE.md" + (" + " + plural(len(rule_files), "rule") if rule_files else "") if gm else plural(len(rule_files), "rule")
        plan.row("+", "instructions", what, "pack: files in %s + lasting rules" % GB_ROOT)

    # skills and commands, user first, then each project
    def add_skill(src_dir, name, where, suffix=""):
        if name in taken:
            return 0
        taken.add(name)
        dest = GB_ROOT / "skills" / name
        for rel, text in gb_text_files(src_dir, plan, where):
            if rel == "SKILL.md":
                text, meta, dropped, notes = rewrite_skill_md(text, name, dest, "grokbot")
                note_flags(plan, "skills", where, notes, dropped, meta)
                desc = gb_desc(text).rstrip(".") + suffix
                only = meta.get("disable-model-invocation") is True
                skills.append((name, desc, only))
            files.append(("skills/%s/%s" % (name, rel), text))
        return 1

    def add_command(f, name, where, suffix=""):
        if name in taken:
            return 0
        taken.add(name)
        text, meta, dropped, notes = rewrite_skill_md(read_text(f), name, GB_ROOT / "skills" / name, "grokbot", from_command=True)
        note_flags(plan, "commands", where, notes, dropped, meta)
        skills.append((name, gb_desc(text).rstrip(".") + suffix, True))
        files.append(("skills/%s/SKILL.md" % name, text))
        return 1

    def add_agent(f, where, prefix="", suffix=""):
        fm, body = split_fm(read_text(f))
        meta = parse_fm(fm)
        name = slug(prefix + str(meta.get("name") or f.stem))
        if name in [a[0] for a in agents]:
            return 0
        new_body, _ = convert_body(body, GB_ROOT / "agents", ())
        desc = re.sub(r"\s+", " ", str(meta.get("description") or first_line(new_body) or name)).strip()
        agents.append((name, desc.rstrip(".") + suffix))
        files.append(("agents/%s.md" % name, "# %s\n\n%s\n\n%s" % (name, desc, new_body.lstrip("\n"))))
        dropped = [k for k in ("tools", "model", "permissionMode", "skills", "mcpServers", "hooks", "memory", "effort")
                   if meta.get(k) not in (None, "", "inherit")]
        if dropped:
            plan.flag("agents", "%s (%s): not carried over: %s" % (name, where, ", ".join(dropped)))
        return 1

    n_sk = sum(add_skill(d, slug(d.name), "~/.claude/skills/" + d.name) for d in Claude.skill_dirs(claude.dir / "skills"))
    n_cmd = 0
    for f in Claude.md_files(claude.dir / "commands"):
        name = slug(f.stem) if slug(f.stem) not in taken else slug(f.stem + "-command")
        n_cmd += add_command(f, name, tilde(f))
    n_ag = sum(add_agent(f, tilde(f)) for f in Claude.md_files(claude.dir / "agents"))
    if n_sk:
        plan.row("+", "skills", str(n_sk), "pack: private skills, shared by all your Bots")
    if n_cmd:
        plan.row("+", "commands", "%d -> skills" % n_cmd, "pack: private skills (ask for them by name)")
    if n_ag:
        plan.row("+", "subagents", str(n_ag), "pack: a skill or a focused Bot each, the Bot asks you")

    # MCP
    def add_servers(servers, where, suffix=""):
        n = 0
        for name, s in sorted(servers.items()):
            if not isinstance(s, dict):
                continue
            line, sec = gb_mcp(name, s, plan, where)
            if line is None:
                continue
            rest = [x for x in sec if x not in (s.get("env") or {})]
            if rest:
                line += ". Ask me for: %s" % ", ".join(rest)
            apps.append(line + suffix)
            for x in sec:
                if x not in secrets:
                    secrets.append(x)
            n += 1
        return n

    servers = claude.user_mcp()
    if servers:
        n = add_servers(servers, "~/.claude.json")
        plan.row("+", "MCP servers", "%d of %d" % (n, len(servers)), "pack: apps, keys through the secure secret card")

    # permissions -> lasting rules for the Bot, and Ask first rules for the user
    def add_perms(settings_list, label=None):
        p = claude.perms(settings_list)
        n_allow, used = len(p["allow"]), 0
        for kind in ("deny", "ask"):
            for rule, src in p[kind]:
                what = gb_perm_rule(rule, kind, label)
                if not what:
                    plan.flag("permissions", "%s %s (%s): no plain-words match, left out" % (kind, rule, src))
                    continue
                add_rule(("Never %s." if kind == "deny" else "Ask me before you %s.") % what)
                if what not in ask_first:
                    ask_first.append(what)
                used += 1
        return n_allow, used, sum(len(v) for v in p.values())

    n_allow, used, total = add_perms([("~/.claude/settings.json", claude.settings)])

    # projects
    hooks_total = len(claude.user_hooks())
    for proj in projects:
        label = proj.name
        suffix = " (for the %s repo)" % label
        n = 0
        for d in Claude.skill_dirs(proj / ".claude" / "skills"):
            name = slug(d.name) if slug(d.name) not in taken else slug(label + "-" + d.name)
            n += add_skill(d, name, "%s/.claude/skills/%s" % (label, d.name), suffix)
        for f in Claude.md_files(proj / ".claude" / "commands"):
            name = slug(f.stem) if slug(f.stem) not in taken else slug(label + "-" + f.stem)
            n += add_command(f, name, show(f), suffix)
        if n:
            plan.row("+", "project skills", "%d (%s)" % (n, label), "pack: private skills")
        na = sum(add_agent(f, show(f), label + "-" if (slug(f.stem) in [a[0] for a in agents]) else "", suffix)
                 for f in Claude.md_files(proj / ".claude" / "agents"))
        if na:
            plan.row("+", "project subagents", "%d (%s)" % (na, label), "pack: a skill or a focused Bot each")
        ps = claude.project_mcp(proj)
        if ps:
            nm = add_servers(ps, label + "/.mcp.json", suffix)
            plan.row("+", "project MCP", "%d of %d (%s)" % (nm, len(ps), label), "pack: apps")
        a, u, t = add_perms(claude.project_settings(proj), label)
        n_allow, used, total = n_allow + a, used + u, total + t
        hooks_total += len(claude.hooks(claude.project_settings(proj)))
        if project_md_files(proj):
            plan.row("+", "project CLAUDE.md", label, "read in the repo (lasting rule)")
        prules = Claude.md_files(proj / ".claude" / "rules")
        for r in prules:
            fm, body = split_fm(read_text(r))
            paths = as_list(parse_fm(fm).get("paths"))
            rel = "projects/%s/rules/%s" % (slug(label), r.relative_to(proj / ".claude" / "rules").as_posix())
            files.append((rel, inline_imports(body, r.parent)))
            add_rule("When you work on the %s repo%s, read %s/%s first and follow it." % (
                label, " and on files matching " + ", ".join(paths) if paths else "", GB_ROOT, rel))
        if prules:
            plan.row("+", "project rules", "%d (%s)" % (len(prules), label), "pack: files + lasting rules")
        if claude.local_mcp(proj):
            plan.flag("mcp", "%s: %s private to you in this project (~/.claude.json); ask the Bot to add them" % (label, plural(len(claude.local_mcp(proj)), "MCP server")))

    if total:
        plan.row("+" if used else "=", "permissions", "%d of %d -> rules" % (used, total), "pack: lasting rules + Ask first rules for Settings")
    if n_allow:
        plan.flag("permissions", "%s not moved: Grok Bot's Auto Review decides what runs; add narrow Allow automatically rules in Settings > General > Custom rules if you want" % plural(n_allow, "allow rule"))
    if len(ask_first) > 20:
        plan.flag("permissions", "%d Ask first rules; Grok Bot keeps up to 20, pick the ones that matter" % len(ask_first))
    if hooks_total:
        plan.row("-", "hooks", str(hooks_total), "not moved: Grok Bot has no hooks you can add (inference hooks are for Enterprise admins)")
    mem = claude.memory_projects()
    if mem:
        plan.row("-", "memory", plural(len(mem), "project"), "not moved: Grok Bot Settings > General > Import brings over what an assistant knows about you")
    plugins = claude.plugins()
    if plugins:
        plan.row("-", "plugins", str(len(plugins)), "not moved: add the same apps from Connect apps")
    n_local = claude.all_local_mcp_count(projects)
    if n_local:
        plan.flag("mcp", "%s local to single projects in ~/.claude.json; ask the Bot to add the ones you need" % plural(n_local, "MCP server"))

    if not (files or apps or len(rules) > 1):
        return
    plan.set_file(pack, gb_pack_text(files, rules, skills, agents, apps, secrets, ask_first))
    plan.row("+", "pack", "1 file", tilde(pack) + " (attach it in Grok Bot)")
    plan.next.append("Open Grok Bot, attach %s and send:  %s" % (tilde(pack), GB_MESSAGE))
    if ask_first:
        plan.next.append("Then add the Ask first rules listed in the file under Settings > General > Custom rules")


def gb_pack_text(files, rules, skills, agents, apps, secrets, ask_first):
    out = [GB_MARK, "# My Claude Code setup, for Grok Bot", "",
           "Made by %s %s from ~/.claude. %s" % (TOOL, VERSION, REPO), "",
           "## Steps for you, Grok Bot", "",
           "Read the whole file first. Then tell me in a few lines what you will save, and wait for my OK.", ""]
    steps = []
    if files:
        steps.append("Write each file under \"Files\" to %s/<its path>, exactly as written. Make files in scripts/ folders executable." % GB_ROOT)
    if rules:
        steps.append("Remember each line under \"Lasting rules\" as a lasting rule.")
    if skills:
        steps.append("Save each skill under \"Skills\" as a private skill with that name and description. Its steps are its SKILL.md file. If I already have a skill with that name, ask me first.")
    if agents:
        steps.append("For each agent under \"Agents\", ask me once whether to save it as a skill or to create a focused Bot with those instructions.")
    if apps:
        steps.append("Add each app under \"Apps (MCP)\" as an MCP server. When one needs a key, ask me for it in the secure secret card, never in chat.")
    steps.append("Tell me what you saved and what did not work.")
    out += ["%d. %s" % (i + 1, s) for i, s in enumerate(steps)] + [""]
    if rules:
        out += ["## Lasting rules", ""] + ["- " + r for r in rules] + [""]
    if skills:
        out += ["## Skills", ""]
        for name, desc, only in skills:
            out.append("- `%s`: %s%s File: skills/%s/SKILL.md" % (
                name, desc.rstrip(".") + "." if desc else "", " Use it only when I ask for it by name." if only else "", name))
        out.append("")
    if agents:
        out += ["## Agents", ""] + ["- `%s`: %s File: agents/%s.md" % (n, d.rstrip(".") + ".", n) for n, d in agents] + [""]
    if apps:
        out += ["## Apps (MCP)", ""] + apps + [""]
    if ask_first:
        out += ["## For me: Ask first rules", "",
                "Grok Bot: skip this part, it is for me. Me: add each line in Settings > General > Custom rules "
                "(Auto-review on), under \"When Grok Bot wants to\", with \"It should: Ask first\".", ""]
        out += ["- " + a for a in ask_first] + [""]
    if files:
        out += ["## Files", ""]
        for rel, text in files:
            f = fence_for(text)
            lang = "markdown" if rel.endswith(".md") else ""
            out += ["### " + rel, "", f + lang, text.rstrip("\n"), f, ""]
    return "\n".join(out)


# ----------------------------------------------------------------------------- apply / undo

def mkdirs(path):
    created = []
    p = Path(path)
    chain = []
    while not p.exists():
        chain.append(p)
        p = p.parent
    for d in reversed(chain):
        d.mkdir()
        created.append(str(d))
    return created


def apply(plan):
    st = state_dir(plan.target)
    mpath = st / "manifest.json"
    manifest = load_json(mpath, None) or {"tool": TOOL, "target": plan.target, "runs": []}
    run = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "version": VERSION, "files": [], "dirs": []}
    pending = []
    for path, data in sorted(plan.files.items(), key=lambda kv: str(kv[0])):
        old = path.read_bytes() if path.is_file() else None
        if old == data:
            continue
        pending.append((path, data, old))
    if not pending:
        return 0
    run["dirs"] += mkdirs(st / "backups")
    n_backup = sum(len(r["files"]) for r in manifest["runs"])
    for path, data, old in pending:
        run["dirs"] += mkdirs(path.parent)
        before = None
        if old is not None:
            n_backup += 1
            before = "%04d-%s" % (n_backup, sha(old)[:12])
            (st / "backups" / before).write_bytes(old)
        tmp = path.with_name(path.name + ".dcc-tmp")
        tmp.write_bytes(data)
        os.replace(str(tmp), str(path))
        run["files"].append({"path": str(path), "before": before, "sha256": sha(data)})
        manifest["runs"].append(run) if run not in manifest["runs"] else None
        mpath.write_bytes(json_dump(manifest).encode("utf-8"))
    return len(pending)


def undo(target, force=False):
    st = state_dir(target)
    mpath = st / "manifest.json"
    manifest = load_json(mpath, None)
    if not manifest or not manifest.get("runs"):
        print("Nothing to undo for %s." % target)
        return 0
    kept, restored, removed = [], 0, 0
    for run in reversed(manifest["runs"]):
        for f in reversed(run["files"]):
            p = Path(f["path"])
            if p.exists() and sha(p.read_bytes()) != f["sha256"] and not force:
                kept.append(p)
                continue
            if f["before"] is None:
                if p.exists():
                    p.unlink()
                    removed += 1
            else:
                p.write_bytes((st / "backups" / f["before"]).read_bytes())
                restored += 1
        if not kept:
            for d in reversed(run["dirs"]):
                try:
                    Path(d).rmdir()
                except OSError:
                    pass
    if kept:
        print("Changed since the move, so kept (run again with --force to undo them too):")
        for p in kept:
            print("  " + tilde(p))
        return 1
    if st.exists():
        for p in sorted(st.rglob("*"), key=lambda x: -len(x.parts)):
            if p.is_file():
                p.unlink()
            else:
                p.rmdir()
        st.rmdir()
        try:
            st.parent.rmdir()
        except OSError:
            pass
    print("Undone: %s removed, %d restored byte for byte. Claude Code was never touched." % (plural(removed, "file"), restored))
    if target == "grokbot":
        print("What Grok Bot already saved from the pack stays there: ask it to remove those skills, rules and apps.")
    return 0


# ----------------------------------------------------------------------------- output

def print_plan(plan, write):
    name = {"codex": "Codex", "gemini": "Gemini (Antigravity)", "grokbot": "Grok Bot"}[plan.target]
    print("%s %s: %s, %s" % (TOOL, VERSION, name, "moving now" if write else "plan only, nothing written yet"))
    print("from %s\n" % tilde(claude_dir()))
    if not plan.rows:
        print("  Nothing to move: no CLAUDE.md, skills, commands, agents, hooks or MCP servers found.")
    w = max([len(r[1]) for r in plan.rows] + [10])
    c = max([len(str(r[2])) for r in plan.rows] + [6])
    for st, kind, count, dest in plan.rows:
        print("  %s %s  %s  -> %s" % (st, kind.ljust(w), str(count).ljust(c), dest))
    if plan.flags:
        print("\nNEEDS YOUR EYES (%d)" % len(plan.flags))
        for kind, text in plan.flags:
            print("  %-12s %s" % (kind, text))
    print("\n  + moves   = already there   - not moved here")


def cmd_scan(projects):
    cl = Claude(projects)
    hooks = cl.user_hooks()
    perms = cl.perms([("~", cl.settings)])
    gm = cl.global_md()
    print("%s %s: your Claude Code setup in %s\n" % (TOOL, VERSION, tilde(cl.dir)))
    rows = [
        ("CLAUDE.md", ("%.1f KB" % (gm.stat().st_size / 1024.0)) if gm else "none"),
        ("rules", len(Claude.md_files(cl.dir / "rules"))),
        ("skills", len(Claude.skill_dirs(cl.dir / "skills"))),
        ("commands", len(Claude.md_files(cl.dir / "commands"))),
        ("subagents", len(Claude.md_files(cl.dir / "agents"))),
        ("hooks", "%d in %d events" % (len(hooks), len({h[0] for h in hooks}))),
        ("MCP servers", "%d (+%d local to projects)" % (len(cl.user_mcp()), cl.all_local_mcp_count())),
        ("permissions", "%d allow, %d ask, %d deny" % tuple(len(perms[k]) for k in ("allow", "ask", "deny"))),
        ("memory", plural(len(cl.memory_projects()), "project")),
        ("plugins", len(cl.plugins())),
    ]
    for proj in projects:
        rows.append(("project " + proj.name, "%d skills, %d commands, %d agents, %d hooks, %d MCP, %s" % (
            len(Claude.skill_dirs(proj / ".claude" / "skills")), len(Claude.md_files(proj / ".claude" / "commands")),
            len(Claude.md_files(proj / ".claude" / "agents")), len(cl.hooks(cl.project_settings(proj))),
            len(cl.project_mcp(proj)), "CLAUDE.md" if project_md_files(proj) else "no CLAUDE.md")))
    w = max(len(r[0]) for r in rows)
    for k, v in rows:
        print("  %s  %s" % (k.ljust(w), v))
    print("\nNext:  %s codex   or   %s gemini   or   %s grokbot" % (me(), me(), me()))
    return 0


def cmd_move(target, projects, write, list_files=False):
    cl = Claude(projects)
    if not cl.dir.exists() and not claude_json_path().exists():
        print("No Claude Code setup found at %s." % tilde(cl.dir))
        return 1
    plan = Plan(target)
    if target == "codex":
        plan_codex(cl, plan, projects)
    elif target == "grokbot":
        plan_grokbot(cl, plan, projects)
    else:
        plan_gemini(cl, plan, projects)
    print_plan(plan, write)
    if list_files and plan.files:
        print("\nFILES")
        for path in sorted(plan.files, key=str):
            print("  %s %s" % ("~" if path.exists() else "+", show(path)))
    if not write:
        n = len(plan.files)
        print("\n%s would be written (--list shows them). Nothing in ~/.claude is touched." % plural(n, "file"))
        if n:
            print("Move it:   %s %s --write%s" % (me(), target, "".join(" --project %s" % shell_arg(p) for p in projects)))
        here = Path.cwd()
        if not projects and ((here / ".claude").is_dir() or (here / "CLAUDE.md").is_file()) and here != home():
            print("This folder has its own Claude Code setup: add  --project .")
        return 0
    n = apply(plan)
    print("\nDone: %s written. Undo any time:  %s undo %s" % (plural(n, "file"), me(), target))
    for line in plan.next:
        print("Next: " + line)
    if n:
        print("Then delete Claude Code whenever you like. Your ~/.claude folder was not touched.")
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(prog="move.py", description="Move your Claude Code setup to Codex, Gemini (Antigravity) or Grok Bot.")
    ap.add_argument("command", choices=["scan", "codex", "gemini", "antigravity", "grokbot", "undo", "version"])
    ap.add_argument("target", nargs="?", choices=["codex", "gemini", "antigravity", "grokbot"], help="for undo")
    ap.add_argument("--write", action="store_true", help="write the files (without it you only see the plan)")
    ap.add_argument("--project", action="append", default=[], metavar="DIR", help="also move this repo's .claude/ and CLAUDE.md")
    ap.add_argument("--force", action="store_true", help="undo files you changed after the move too")
    ap.add_argument("--list", action="store_true", help="show every file the move writes (+ new, ~ changed)")
    a = ap.parse_args(argv)
    projects = []
    for p in a.project:
        d = Path(os.path.expanduser(p)).resolve()
        if not d.is_dir():
            ap.error("--project %s is not a folder" % p)
        projects.append(d)
    PROJECTS[:] = projects
    if a.command == "version":
        print("%s %s" % (TOOL, VERSION))
        return 0
    if a.command == "scan":
        return cmd_scan(projects)
    if a.command == "undo":
        if not a.target:
            ap.error("undo needs a target: undo codex, undo gemini or undo grokbot")
        return undo("gemini" if a.target == "antigravity" else a.target, a.force)
    return cmd_move("gemini" if a.command == "antigravity" else a.command, projects, a.write, a.list)


# ----------------------------------------------------------------------------- the hook bridge (written into the plugin)

BRIDGE = r'''#!/usr/bin/env python3
# delete-claude-code hook bridge: runs your Claude Code hooks inside Antigravity.
# Antigravity calls:  python claude_hook_bridge.py <id>
# It turns Antigravity's hook input into Claude Code's, runs your original command,
# and turns Claude Code's answer (exit 2, JSON decisions) back into Antigravity's.
# Always exits 0: Antigravity reads decisions from stdout.
import json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TO_CLAUDE = {"run_command": "Bash", "read_file": "Read", "write_file": "Write", "edit_file": "Edit",
             "search_web": "WebSearch", "invoke_subagent": "Agent"}


def claude_tool(call):
    name = call.get("name") or ""
    a = call.get("args") or {}
    if name == "call_mcp_tool":
        return "mcp__%s__%s" % (a.get("ServerName", ""), a.get("ToolName", "")), a.get("Arguments") or {}
    if name.startswith("mcp_"):
        return "mcp__" + name[4:], a
    t = TO_CLAUDE.get(name, name)
    if name == "run_command":
        ti = {"command": a.get("CommandLine", "")}
        if a.get("toolSummary"):
            ti["description"] = a["toolSummary"]
    elif name == "read_file":
        ti = {"file_path": a.get("Path", "")}
    elif name == "write_file":
        ti = {"file_path": a.get("Path", ""), "content": a.get("Content", "")}
    elif name == "edit_file":
        ti = {"file_path": a.get("Path", ""), "old_string": a.get("Target", ""), "new_string": a.get("Replacement", "")}
    elif name == "search_web":
        ti = {"query": a.get("query", "")}
    else:
        ti = a
    return t, ti


BACK = {"command": "CommandLine", "file_path": "Path", "content": "Content", "old_string": "Target",
        "new_string": "Replacement", "query": "query"}


def matches(matcher, name):
    m = (matcher or "").strip()
    if m in ("", "*"):
        return True
    if re.match(r"^[A-Za-z0-9_|]+$", m):
        return name in m.split("|")
    try:
        return re.search(m, name) is not None
    except re.error:
        return m == name


def inside(path, root):
    try:
        p = os.path.normcase(os.path.abspath(path))
        r = os.path.normcase(os.path.abspath(root))
        return p == r or p.startswith(r.rstrip("\\/") + os.sep)
    except Exception:
        return False


def git_bash():
    env = os.environ.get("CLAUDE_CODE_GIT_BASH_PATH")
    if env and os.path.isfile(env):
        return env
    for p in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files (x86)\Git\bin\bash.exe"):
        if os.path.isfile(p):
            return p
    w = shutil.which("bash")
    if w and "system32" not in w.lower() and "windowsapps" not in w.lower():
        return w
    return None


def run(h, stdin, cwd, env):
    cmd = h.get("command", "")
    timeout = float(h.get("timeout") or 600)
    if h.get("args") is not None:
        pd = env.get("CLAUDE_PROJECT_DIR", "")
        argv = [cmd.replace("${CLAUDE_PROJECT_DIR}", pd)] + [str(x).replace("${CLAUDE_PROJECT_DIR}", pd) for x in h["args"]]
    elif os.name == "nt":
        bash = git_bash() if h.get("shell") != "powershell" else None
        if bash:
            argv = [bash, "-c", cmd]
        else:
            ps = shutil.which("pwsh") or shutil.which("powershell") or "powershell"
            argv = [ps, "-NoProfile", "-Command", cmd]
    else:
        argv = ["pwsh", "-NoProfile", "-Command", cmd] if h.get("shell") == "powershell" else ["sh", "-c", cmd]
    p = subprocess.run(argv, input=stdin.encode("utf-8"), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       cwd=cwd if cwd and os.path.isdir(cwd) else None, env=env, timeout=timeout)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def as_json(s):
    s = (s or "").strip()
    if s.startswith("{"):
        try:
            return json.loads(s)
        except ValueError:
            return None
    return None


def translate(event, data, h, code, out, err):
    j = as_json(out) or {}
    hso = j.get("hookSpecificOutput") or {}
    if event == "PreToolUse":
        if code == 2:
            return {"decision": "deny", "reason": err.strip() or "Blocked by a Claude Code hook"}
        if code != 0:
            return {"decision": "deny", "reason": "Claude Code hook failed"} if h.get("onFailure") == "block" else {}
        reason = hso.get("permissionDecisionReason") or j.get("reason") or j.get("stopReason")
        pd = hso.get("permissionDecision")
        if j.get("continue") is False or j.get("decision") in ("block", "deny") or pd == "deny":
            return {"decision": "deny", "reason": reason or "Blocked by a Claude Code hook"}
        res = {}
        if pd == "ask":
            res["decision"] = "ask"
        elif pd == "allow" or j.get("decision") == "approve":
            res["decision"] = "auto_approve"
        upd = hso.get("updatedInput")
        if isinstance(upd, dict):
            res["overwrite"] = {BACK.get(k, k): v for k, v in upd.items()}
        if reason and res:
            res["reason"] = reason
        return res
    if event == "PostToolUse":
        note = None
        if code == 2:
            note = err.strip()
        elif code == 0:
            note = j.get("reason") if j.get("decision") == "block" else None
            note = note or hso.get("additionalContext")
        if note:
            return {"overwriteResult": (data.get("result") or "") + "\n\n[Claude Code hook] " + note}
        return {}
    if event == "SessionStart":
        ctx = hso.get("additionalContext") if j else (out.strip() if code == 0 else "")
        if ctx:
            return {"injectSteps": [{"systemMessage": {"systemMessage": ctx}}]}
        return {}
    if event == "Stop":
        if code == 2 and err.strip():
            return {"decision": "continue", "reason": err.strip()}
        if code == 0 and j.get("decision") == "block":
            return {"decision": "continue", "reason": j.get("reason") or "Keep going"}
        return {"decision": "stop"}
    return {}


def main():
    try:
        hid = int(sys.argv[1])
        with open(os.path.join(HERE, "hooks-map.json"), "rb") as f:
            entry = [x for x in json.loads(f.read().decode("utf-8"))["hooks"] if x["id"] == hid][0]
        raw = sys.stdin.buffer.read().decode("utf-8", "replace")
        data = json.loads(raw) if raw.strip() else {}
        event = entry["event"]
        ws = entry.get("workspace")
        roots = data.get("workspacePaths") or ([data["cwd"]] if data.get("cwd") else [])
        if ws and not any(inside(r, ws) for r in roots):
            print("{}" if event != "Stop" else '{"decision": "stop"}')
            return
        cwd = data.get("cwd") or (roots[0] if roots else ws) or os.getcwd()
        inp = {"session_id": data.get("rootConversationId") or data.get("conversationId") or "",
               "transcript_path": data.get("transcriptPath") or "", "cwd": cwd,
               "hook_event_name": event, "permission_mode": "default"}
        if event in ("PreToolUse", "PostToolUse"):
            name, ti = claude_tool(data.get("toolCall") or {})
            if not matches(entry.get("matcher"), name):
                print("{}")
                return
            inp["tool_name"] = name
            inp["tool_input"] = ti
            inp["tool_use_id"] = (data.get("toolCall") or {}).get("id", "")
            if event == "PostToolUse":
                inp["tool_response"] = {"output": data.get("result") or "", "stdout": data.get("result") or "",
                                        "stderr": data.get("error") or ""}
        elif event == "SessionStart":
            inp["source"] = "startup"
        elif event == "Stop":
            inp["stop_hook_active"] = bool(data.get("continuationActive"))
        env = dict(os.environ)
        env["CLAUDE_PROJECT_DIR"] = ws or (roots[0] if roots else cwd)
        try:
            code, out, err = run(entry["handler"], json.dumps(inp), cwd, env)
        except Exception as e:
            code, out, err = 1, "", str(e)
        print(json.dumps(translate(event, data, entry["handler"], code, out, err)))
    except Exception:
        print("{}")


if __name__ == "__main__":
    main()
'''

if __name__ == "__main__":
    sys.exit(main())
