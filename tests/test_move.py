"""Tests for move.py. Run:  python3 -m unittest discover -s tests -v

Every test builds a made-up Claude Code setup in a throwaway home folder (tests/fixture.py),
so your real ~/.claude, ~/.codex and ~/.gemini are never read or written.
"""

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MOVE = ROOT / "move.py"
sys.path.insert(0, str(HERE))
import fixture  # noqa: E402

try:
    import tomllib  # type: ignore
except ImportError:  # Python < 3.11
    tomllib = None


def load_move():
    spec = importlib.util.spec_from_file_location("move", str(MOVE))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def tree(root):
    """Every file under root with its bytes hash, and every folder."""
    out = {}
    for dirpath, dirs, files in os.walk(str(root)):
        rel = os.path.relpath(dirpath, str(root))
        out["dir:" + rel] = ""
        for f in files:
            p = os.path.join(dirpath, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, str(root))] = hashlib.sha256(fh.read()).hexdigest()
    return out


def fm_ok(text):
    """Frontmatter is present, closed, and every top-level line is key: value, a list item, indented or a comment."""
    m = re.match(r"\A---\n(.*?)\n---\n", text, re.S)
    if not m:
        return False
    for line in m.group(1).splitlines():
        if not line.strip() or line.startswith((" ", "#", "-")):
            continue
        if not re.match(r"^[A-Za-z0-9_.-]+:( |$)", line):
            return False
    return True


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dcc-"))
        self.home, self.proj = fixture.build(self.tmp)
        self.env = dict(os.environ)
        for k in ("CLAUDE_CONFIG_DIR", "CODEX_HOME"):
            self.env.pop(k, None)
        self.env["HOME"] = str(self.home)
        self.env["USERPROFILE"] = str(self.home)
        self.env["PYTHONIOENCODING"] = "utf-8"

    def tearDown(self):
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def run_move(self, *args, ok=True):
        p = subprocess.run([sys.executable, str(MOVE)] + list(args), cwd=str(self.tmp), env=self.env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out = p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")
        if ok:
            self.assertEqual(p.returncode, 0, out)
        return out


class TestMove(Base):
    def check_round_trip(self, target):
        claude_before = tree(self.home / ".claude")
        cj_before = (self.home / ".claude.json").read_bytes()
        before = tree(self.tmp)

        out = self.run_move(target, "--project", str(self.proj))
        self.assertIn("plan only", out)
        self.assertEqual(tree(self.tmp), before, "the plan must not write anything")

        out = self.run_move(target, "--write", "--project", str(self.proj))
        self.assertIn("Done:", out)
        after = tree(self.tmp)
        self.assertNotEqual(after, before)
        self.assertEqual(tree(self.home / ".claude"), claude_before, "~/.claude must stay untouched")
        self.assertEqual((self.home / ".claude.json").read_bytes(), cj_before)

        again = self.run_move(target, "--write", "--project", str(self.proj))
        self.assertIn("Done: 0 files written", again)
        self.assertEqual(tree(self.tmp), after, "a second --write changes nothing")

        self.run_move("undo", target)
        self.assertEqual(tree(self.tmp), before, "undo must restore every byte and remove every new folder")
        self.assertIn("Nothing to undo", self.run_move("undo", target))

        self.run_move(target, "--write", "--project", str(self.proj))
        state = os.path.join("home", ".delete-claude-code", target, "manifest.json")
        same = {k: v for k, v in tree(self.tmp).items() if k != state}
        self.assertEqual(same, {k: v for k, v in after.items() if k != state},
                         "moving again after undo gives the same files (only the manifest's timestamp differs)")
        self.run_move("undo", target)
        self.assertEqual(tree(self.tmp), before)

    def test_codex_round_trip(self):
        self.check_round_trip("codex")

    def test_gemini_round_trip(self):
        self.check_round_trip("gemini")

    def test_scan(self):
        out = self.run_move("scan", "--project", str(self.proj))
        for word in ("skills", "commands", "subagents", "hooks", "MCP servers", "permissions", "memory", "plugins"):
            self.assertIn(word, out)
        self.assertRegex(out, r"skills\s+3")
        self.assertRegex(out, r"hooks\s+8 in 6 events")

    def test_codex_files(self):
        self.run_move("codex", "--write", "--project", str(self.proj))
        cx = self.home / ".codex"
        cfg = (cx / "config.toml").read_text(encoding="utf-8")
        self.assertTrue(cfg.startswith('model = "gpt-6.3-astra"\n'), "the user's own lines stay first")
        if tomllib:
            data = tomllib.loads(cfg)
            self.assertEqual(data["project_doc_fallback_filenames"], ["CLAUDE.md"])
            self.assertEqual(data["profiles"]["lean"]["model_reasoning_effort"], "medium")
            self.assertEqual(data["mcp_servers"]["github"]["env_vars"], ["GITHUB_TOKEN"])
            self.assertEqual(data["mcp_servers"]["docs"]["bearer_token_env_var"], "DOCS_KEY")
            self.assertNotIn("legacy", data["mcp_servers"])
            for f in list(cx.glob("agents/*.toml")) + list(self.proj.glob(".codex/*.toml")) + list(self.proj.glob(".codex/agents/*.toml")):
                tomllib.loads(f.read_text(encoding="utf-8"))
            research = tomllib.loads((cx / "agents" / "research.toml").read_text(encoding="utf-8"))
            self.assertIn("'''triple'''", research["developer_instructions"])
            self.assertEqual(research["model_reasoning_effort"], "xhigh")
            reviewer = tomllib.loads((cx / "agents" / "reviewer.toml").read_text(encoding="utf-8"))
            self.assertFalse(reviewer["features"]["shell_tool"])
        agents_md = (cx / "AGENTS.md").read_bytes()
        self.assertTrue(agents_md.startswith(b"# Mine\r\n"), "the user's AGENTS.md keeps its CRLF lines")
        self.assertIn(b"<!-- delete-claude-code:start -->\r\n", agents_md)
        self.assertIn(b"Use plain words.", agents_md, "@imports are inlined")
        self.assertIn(b"@not-an-import.md", agents_md, "code blocks are left alone")
        hooks = json.loads((cx / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(hooks["PostToolUse"][0]["matcher"], "Edit|Write")
        self.assertNotIn("Notification", hooks)
        self.assertNotIn("UserPromptSubmit", hooks)
        self.assertNotIn("CLAUDE_PROJECT_DIR", json.dumps(hooks))
        sk = self.home / ".agents" / "skills"
        self.assertEqual((sk / "notes" / "SKILL.md").read_text(encoding="utf-8"), "---\nname: notes\ndescription: mine\n---\nMine.\n",
                         "a skill the user already has is kept")
        review = (sk / "review" / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(fm_ok(review))
        self.assertIn("# claude-code: allowed-tools", review)
        self.assertIn("(run `git diff HEAD` first and use its output)", review)
        self.assertIn("git log -1 -- <user input>", review)
        self.assertIn(str(sk / "review").replace("\\", "/") + "/scripts/lint.sh", review)
        self.assertTrue((sk / "review" / "scripts" / "lint.sh").is_file())
        deploy = (sk / "deploy" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Deploy <argument 1> to <argument 2>. It costs $5 a month.", deploy)
        self.assertIn("allow_implicit_invocation: false", (sk / "deploy" / "agents" / "openai.yaml").read_text(encoding="utf-8"))
        fix = (sk / "fix-issue" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Fix issue #<user input>. Read the file `src/app.ts` first. Mail me at me@example.com.", fix)
        comp = (sk / "component" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('description: "Make a React component named <user input>."', comp)
        self.assertTrue((sk / "review-command" / "SKILL.md").is_file(), "a command named like a skill gets -command")
        self.assertTrue((self.proj / ".agents" / "skills" / "ship" / "SKILL.md").is_file())

    def test_grokbot_round_trip(self):
        self.check_round_trip("grokbot")
        self.run_move("grokbot", "--write")
        self.assertIn("What Grok Bot already saved", self.run_move("undo", "grokbot"))

    def test_grokbot_pack(self):
        cj = json.loads((self.home / ".claude.json").read_text(encoding="utf-8"))
        cj["mcpServers"]["paid"] = {"type": "http", "url": "https://paid.example.com/mcp", "headers": {"X-Api-Key": "sk-live-123"}}
        (self.home / ".claude.json").write_text(json.dumps(cj), encoding="utf-8")
        out = self.run_move("grokbot", "--write", "--project", str(self.proj))
        self.assertIn("attach ~/delete-claude-code-grokbot.md", out)
        pack = (self.home / "delete-claude-code-grokbot.md").read_text(encoding="utf-8")

        # values typed into the Claude Code config never go into the pack; the Bot asks for them in the secret card
        self.assertNotIn("sk-live-123", pack)
        self.assertNotIn("postgres://localhost/dev", pack)
        self.assertIn("`X-Api-Key: <X_API_KEY>`. Ask me for: X_API_KEY", pack)
        self.assertIn("Ask me for the values of DB_URL", pack)
        self.assertIn("Bearer <DOCS_KEY>`. Ask me for: DOCS_KEY", pack)

        for h in ("## Steps for you, Grok Bot", "## Lasting rules", "## Skills", "## Agents", "## Apps (MCP)",
                  "## For me: Ask first rules", "## Files"):
            self.assertIn(h, pack)
        self.assertIn("- Before every task, read /workspace/claude-code/CLAUDE.md and follow it.", pack)
        self.assertIn("read /workspace/claude-code/rules/typescript.md first", pack)
        self.assertIn("read /workspace/claude-code/projects/app/rules/api.md first", pack)
        self.assertIn("- Never run commands that start with `rm -rf`.", pack)
        self.assertIn("- Never read `secrets` in the app repo.", pack)
        self.assertIn("- Never change anything in `/etc`.", pack)
        self.assertIn("/workspace/claude-code/skills/review/scripts/lint.sh", pack)
        self.assertIn("Use it only when I ask for it by name.", pack)
        self.assertIn("`release`: Cut a release (for the app repo).", pack)
        self.assertNotIn("$ARGUMENTS", pack)
        head = pack.split("\n## Files\n")[0]
        self.assertNotIn("# claude-code:", head, "descriptions carry no frontmatter comments")
        self.assertNotIn("git status", head, "allow rules are not turned into rules")

        blocks = re.findall(r"^### (\S+)\n\n(`{3,})[a-z]*\n(.*?)\n\2\n", pack, re.S | re.M)
        names = [b[0] for b in blocks]
        self.assertEqual(len(names), len(re.findall(r"^### ", pack, re.M)), "every file block is fenced and closed")
        for want in ("CLAUDE.md", "rules/git/commits.md", "skills/review/scripts/lint.sh", "agents/tester.md"):
            self.assertIn(want, names)
        for name in re.findall(r"^- `([a-z0-9-]+)`: .*File: skills/", pack, re.M):
            self.assertIn("skills/%s/SKILL.md" % name, names)
        for name, _, body in blocks:
            if name.endswith("SKILL.md"):
                self.assertTrue(fm_ok(body + "\n"), name)
        self.assertIn("Write commit messages in the imperative.", dict((b[0], b[2]) for b in blocks)["rules/git/commits.md"])

    def test_grokbot_leaves_foreign_pack(self):
        f = self.home / "delete-claude-code-grokbot.md"
        f.write_text("my own notes\n", encoding="utf-8")
        out = self.run_move("grokbot", "--write")
        self.assertIn("was not made by delete-claude-code", out)
        self.assertEqual(f.read_text(encoding="utf-8"), "my own notes\n")

    def test_gemini_files(self):
        self.run_move("gemini", "--write", "--project", str(self.proj))
        p = self.home / ".gemini" / "config" / "plugins" / "claude-code"
        man = json.loads((p / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(man["name"], "claude-code")
        for f in p.rglob("*.json"):
            json.loads(f.read_text(encoding="utf-8"))
        for f in list(p.rglob("*.md")) + list((self.proj / ".agents").rglob("*.md")):
            self.assertTrue(fm_ok(f.read_text(encoding="utf-8")), str(f))
        ts = (p / "rules" / "typescript.md").read_text(encoding="utf-8")
        self.assertIn("trigger: glob", ts)
        self.assertIn('globs: "src/**/*.ts, src/**/*.tsx"', ts)
        self.assertIn("trigger: always_on", (p / "rules" / "claude.md").read_text(encoding="utf-8"))
        self.assertIn("tools: [read_file]", (p / "agents" / "reviewer.md").read_text(encoding="utf-8"))
        self.assertTrue((p / "agents" / "claude-research.md").is_file(), "built-in agent names get claude-")
        mcp = json.loads((p / "mcp_config.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(list(mcp), ["local-db"])
        keyed = json.loads((p.parent / "claude-code-mcp" / "mcp_config.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(sorted(keyed), ["docs", "github"])
        self.assertEqual(keyed["docs"]["serverUrl"], "https://docs.example.com/mcp")
        self.assertEqual(keyed["github"]["variables"][0]["name"], "GITHUB_TOKEN")
        hooks = json.loads((p / "hooks.json").read_text(encoding="utf-8"))
        events = sorted({e for h in hooks.values() for e in h})
        self.assertEqual(events, ["PostToolUse", "PreToolUse", "SessionStart", "Stop"])
        st = json.loads((self.home / ".gemini" / "antigravity-cli" / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(st["model"], "Gemini Neon")
        allow = st["permissions"]["allow"]
        self.assertEqual(allow[0], "command(git)", "the user's own rules stay first")
        self.assertIn("read_url(github.com)", allow)
        self.assertIn("mcp(github/*)", allow)
        self.assertTrue(any(r.startswith("command(") and "rm -rf" in r for r in st["permissions"]["deny"]))
        self.assertFalse(any("\\ " in r for r in allow + st["permissions"]["deny"]), "no escaped spaces in regexes")
        inc = (self.proj / ".agents" / "rules" / "claude-md.md").read_text(encoding="utf-8")
        self.assertIn("@[CLAUDE.md](../../CLAUDE.md)", inc)

    def test_undo_keeps_files_you_changed(self):
        self.run_move("codex", "--write")
        f = self.home / ".codex" / "agents" / "reviewer.toml"
        f.write_text(f.read_text(encoding="utf-8") + "# my edit\n", encoding="utf-8")
        out = self.run_move("undo", "codex", ok=False)
        self.assertIn("kept", out)
        self.assertTrue(f.is_file())
        self.run_move("undo", "codex", "--force")
        self.assertFalse(f.exists())
        self.assertFalse((self.home / ".delete-claude-code").exists())

    def test_existing_foreign_plugin_is_left_alone(self):
        foreign = self.home / ".gemini" / "config" / "plugins" / "claude-code"
        foreign.mkdir(parents=True)
        (foreign / "plugin.json").write_text('{"name": "claude-code"}', encoding="utf-8")
        out = self.run_move("gemini", "--write")
        self.assertIn("was not made by delete-claude-code", out)
        self.assertEqual([x.name for x in foreign.iterdir()], ["plugin.json"])

    def test_no_claude(self):
        shutil.rmtree(str(self.home / ".claude"))
        os.remove(str(self.home / ".claude.json"))
        out = self.run_move("codex", ok=False)
        self.assertIn("No Claude Code setup found", out)


class TestUnits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = load_move()

    def test_frontmatter(self):
        fm, body = self.m.split_fm("---\nname: x\ndescription: >\n  one\n  two\ntools: [Read, \"Bash\"]\nlist:\n  - a\n  - b\n---\nbody\n")
        meta = self.m.parse_fm(fm)
        self.assertEqual(meta["description"], "one two")
        self.assertEqual(meta["tools"], ["Read", "Bash"])
        self.assertEqual(meta["list"], ["a", "b"])
        self.assertEqual(body, "body\n")

    def test_toml_strings(self):
        if not tomllib:
            self.skipTest("needs Python 3.11+")
        for s in ["plain", "has '''three''' quotes", 'has """ and \\ back', "tab\tand \x01 control"]:
            doc = "x = " + self.m.toml_ml(s)
            self.assertEqual(tomllib.loads(doc)["x"].rstrip("\n"), s)

    def test_toml_insert(self):
        t = self.m.toml_insert_toplevel('a = 1\n\n[t]\nb = 2\n', 'k = ["CLAUDE.md"]')
        self.assertEqual(t, 'a = 1\n\nk = ["CLAUDE.md"]\n\n[t]\nb = 2\n')
        self.assertEqual(self.m.toml_insert_toplevel("", "k = 1"), "k = 1\n")

    def test_args_only_where_used(self):
        body, notes = self.m.convert_body("Costs $5. Use $0.", "/x")
        self.assertEqual(body.splitlines()[-1], "Costs $5. Use <argument 1>.")
        body, notes = self.m.convert_body("Pay $1.50 for awk '{print $1}'", "/x")
        self.assertEqual(body, "Pay $1.50 for awk '{print $1}'")

    def test_permission_rules(self):
        m = self.m
        plan = m.Plan("gemini")
        win = m.WIN
        self.assertEqual(m.perm_rule("Bash", "allow", None, plan, "t"), ["command(*)"])
        r = m.perm_rule("Bash(git push:*)", "allow", None, plan, "t")
        self.assertEqual(r, ["command(regex:git push( .*)?)"] if win else ["command(git push)"])
        self.assertEqual(m.perm_rule("WebFetch(domain:docs.x.com)", "allow", None, plan, "t"), ["read_url(docs.x.com)"])
        self.assertEqual(m.perm_rule("mcp__gh__create_issue", "deny", None, plan, "t"), ["mcp(gh/create_issue)"])
        self.assertEqual(m.perm_rule("Read(**/*.pem)", "deny", None, plan, "t"), [])
        self.assertEqual(m.perm_rule("Edit(//etc/**)", "deny", None, plan, "t"), ["write_file(/etc)"])


class TestBridge(unittest.TestCase):
    """The hook bridge: Antigravity input in, your Claude Code hook runs, Antigravity output back."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="dcc-bridge-"))
        (cls.tmp / "claude_hook_bridge.py").write_text(load_move().BRIDGE, encoding="utf-8")
        cls.ws = cls.tmp / "ws"
        cls.ws.mkdir()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(str(cls.tmp), ignore_errors=True)

    def call(self, event, code, payload, matcher="", workspace=None, extra=None):
        h = {"type": "command", "command": sys.executable, "args": ["-c", code]}
        h.update(extra or {})
        entry = {"id": 1, "event": event, "matcher": matcher, "handler": h, "workspace": workspace, "source": "t"}
        (self.tmp / "hooks-map.json").write_text(json.dumps({"version": 1, "hooks": [entry]}), encoding="utf-8")
        payload = dict({"hookEventName": event, "cwd": str(self.ws), "workspacePaths": [str(self.ws)],
                        "conversationId": "c1"}, **payload)
        p = subprocess.run([sys.executable, str(self.tmp / "claude_hook_bridge.py"), "1"],
                           input=json.dumps(payload).encode("utf-8"), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(p.returncode, 0)
        return json.loads(p.stdout.decode("utf-8"))

    BASH = {"toolCall": {"id": "t1", "name": "run_command", "args": {"CommandLine": "rm -rf /"}}}

    def test_exit2_denies(self):
        code = "import sys,json;d=json.load(sys.stdin);sys.stderr.write('no '+d['tool_input']['command']);sys.exit(2)"
        self.assertEqual(self.call("PreToolUse", code, self.BASH, "Bash"), {"decision": "deny", "reason": "no rm -rf /"})

    def test_json_decisions(self):
        mk = "import json;print(json.dumps({'hookSpecificOutput':{'hookEventName':'PreToolUse','permissionDecision':'%s','permissionDecisionReason':'r'}}))"
        self.assertEqual(self.call("PreToolUse", mk % "deny", self.BASH)["decision"], "deny")
        self.assertEqual(self.call("PreToolUse", mk % "ask", self.BASH)["decision"], "ask")
        self.assertEqual(self.call("PreToolUse", mk % "allow", self.BASH)["decision"], "auto_approve")
        self.assertEqual(self.call("PreToolUse", "print('{\"decision\": \"block\", \"reason\": \"x\"}')", self.BASH),
                         {"decision": "deny", "reason": "x"})

    def test_updated_input(self):
        code = ("import json;print(json.dumps({'hookSpecificOutput':{'hookEventName':'PreToolUse',"
                "'permissionDecision':'allow','updatedInput':{'command':'ls'}}}))")
        self.assertEqual(self.call("PreToolUse", code, self.BASH)["overwrite"], {"CommandLine": "ls"})

    def test_matcher_and_workspace(self):
        deny = "import sys;sys.exit(2)"
        self.assertEqual(self.call("PreToolUse", deny, self.BASH, "Edit|Write"), {})
        self.assertEqual(self.call("PreToolUse", deny, self.BASH, "Bash", workspace=str(self.tmp / "other")), {})
        self.assertEqual(self.call("PreToolUse", deny, self.BASH, "Bash", workspace=str(self.ws))["decision"], "deny")
        edit = {"toolCall": {"id": "t2", "name": "edit_file", "args": {"Path": "/a.py", "Target": "x", "Replacement": "y"}}}
        code = "import sys,json;d=json.load(sys.stdin);sys.stderr.write(d['tool_name']+' '+d['tool_input']['file_path']);sys.exit(2)"
        self.assertEqual(self.call("PreToolUse", code, edit, "Edit|MultiEdit")["reason"], "Edit /a.py")
        mcp = {"toolCall": {"id": "t3", "name": "call_mcp_tool", "args": {"ServerName": "gh", "ToolName": "make", "Arguments": {}}}}
        self.assertEqual(self.call("PreToolUse", deny, mcp, "mcp__gh__.*")["decision"], "deny")
        self.assertEqual(self.call("PreToolUse", deny, mcp, "mcp__other__.*"), {})

    def test_project_dir_env(self):
        code = "import os,sys;sys.stderr.write(os.environ['CLAUDE_PROJECT_DIR']);sys.exit(2)"
        self.assertEqual(self.call("PreToolUse", code, self.BASH)["reason"], str(self.ws))

    def test_failures_fail_open_unless_asked(self):
        self.assertEqual(self.call("PreToolUse", "import sys;sys.exit(1)", self.BASH), {})
        self.assertEqual(self.call("PreToolUse", "import sys;sys.exit(1)", self.BASH, extra={"onFailure": "block"})["decision"], "deny")

    def test_post_tool_use(self):
        code = "import sys;sys.stderr.write('lint failed');sys.exit(2)"
        out = self.call("PostToolUse", code, dict(self.BASH, result="ok"))
        self.assertEqual(out, {"overwriteResult": "ok\n\n[Claude Code hook] lint failed"})

    def test_session_start(self):
        out = self.call("SessionStart", "print('remember NOTES.md')", {})
        self.assertEqual(out["injectSteps"][0]["systemMessage"]["systemMessage"], "remember NOTES.md")

    def test_stop(self):
        self.assertEqual(self.call("Stop", "print('{\"decision\": \"block\", \"reason\": \"tests not run\"}')", {}),
                         {"decision": "continue", "reason": "tests not run"})
        self.assertEqual(self.call("Stop", "pass", {}), {"decision": "stop"})
        code = "import sys,json;d=json.load(sys.stdin);sys.exit(0 if d['stop_hook_active'] else 2)"
        self.assertEqual(self.call("Stop", code, {"continuationActive": True}), {"decision": "stop"})

    def test_shell_form(self):
        if os.name == "nt" and not load_move_bridge_bash():
            self.skipTest("no Git Bash")
        h = {"type": "command", "command": "echo blocked 1>&2; exit 2"}
        entry = {"id": 1, "event": "PreToolUse", "matcher": "Bash", "handler": h, "workspace": None, "source": "t"}
        (self.tmp / "hooks-map.json").write_text(json.dumps({"version": 1, "hooks": [entry]}), encoding="utf-8")
        payload = dict(self.BASH, hookEventName="PreToolUse", cwd=str(self.ws), workspacePaths=[str(self.ws)])
        p = subprocess.run([sys.executable, str(self.tmp / "claude_hook_bridge.py"), "1"],
                           input=json.dumps(payload).encode("utf-8"), stdout=subprocess.PIPE)
        self.assertEqual(json.loads(p.stdout.decode("utf-8")), {"decision": "deny", "reason": "blocked"})


def load_move_bridge_bash():
    ns = {"__file__": str(HERE / "bridge.py"), "__name__": "bridge"}
    exec(compile(load_move().BRIDGE, "bridge", "exec"), ns)
    return ns["git_bash"]()


if __name__ == "__main__":
    unittest.main()
