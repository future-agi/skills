#!/usr/bin/env python3
"""Count what Claude Code and Codex did, from the session files on this machine.

Read-only, no network, standard library only (Python 3.9+). It prints names and numbers: tools,
programs with their subcommand or package script, skills, MCP servers, rule files. It never prints
prompt, answer, code or argument text, or a value from a settings file (a malformed command can
in rare cases show one stray word). Only --show prints text.

  session_audit.py                         this repository and its git worktrees, last 30 days
  session_audit.py --json > before.json    keep the numbers: Claude Code deletes its files after 30 days
  session_audit.py --examples              also where each failure is written (file:line, no text)
  session_audit.py --show FILE:LINE        one failed call: input, error, next steps. This IS private text
  session_audit.py --split 2026-12-20      before and after a change, with a chance test
  session_audit.py --all-projects          every repository on this machine

Checked with files of Claude Code 2.1.358 and Codex 0.180.0. The formats are not public contracts.
"""
import argparse
import collections
import datetime as dt
import glob
import hashlib
import json
import os
import random
import re
import statistics
import subprocess
import sys

HOME = os.path.expanduser("~")
CLAUDE = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(HOME, ".claude")
CODEX = os.environ.get("CODEX_HOME") or os.path.join(HOME, ".codex")
# API list prices in $ per million tokens: input, cache read, output. A cache write costs 1.25 x input (2 x for one hour).
# https://platform.claude.com/docs/en/build-with-claude/prompt-caching and https://developers.openai.com/api/docs/pricing
PRICES_OF = "2026-12-31"
PRICES = {
    "claude-fable-5-2": (8, 0.2, 40), "claude-mythos-5-2": (8, 0.2, 40), "claude-fable-5-1": (10, 0.25, 50), "claude-mythos-5-1": (10, 0.25, 50),
    "claude-fable-5": (10, 1, 50), "claude-mythos-5": (10, 1, 50), "claude-opus-5-6": (4, 0.2, 20), "claude-opus-5-5": (4, 0.2, 20),
    "claude-opus-5": (5, 0.5, 25), "claude-opus-4-8": (5, 0.5, 25), "claude-opus-4-7": (5, 0.5, 25), "claude-opus-4-6": (5, 0.5, 25),
    "claude-opus-4-5": (5, 0.5, 25), "claude-sonnet-5-6": (2, 0.1, 10), "claude-sonnet-5-5": (2, 0.1, 10), "claude-sonnet-5": (2, 0.2, 10),
    "claude-sonnet-4-6": (3, 0.3, 15), "claude-sonnet-4-5": (3, 0.3, 15), "claude-haiku-5-5": (0.1, 0.01, 0.5), "claude-haiku-4-5": (1, 0.1, 5),
    "gpt-6.3-astra": (8, 0.4, 40), "gpt-6.2-astra": (8, 0.4, 40), "gpt-6-astra": (10, 1, 50), "gpt-6.2-sol": (2, 0.1, 10), "gpt-6.1-sol": (2, 0.1, 10),
    "gpt-6-sol": (2, 0.2, 10), "gpt-6.1-terra": (1, 0.05, 5), "gpt-6-luna": (0.1, 0.01, 0.5), "gpt-5.6-sol": (5, 0.5, 30), "gpt-5.6-terra": (2, 0.2, 12),
    "gpt-5.6-luna": (0.2, 0.02, 1.2), "gpt-5.5": (5, 0.5, 30), "gpt-5.4": (2.5, 0.25, 15), "gpt-5.4-mini": (0.75, 0.075, 4.5)}
# The Future AGI Claude Code exporter loses a prompt above either limit (@traceai/claude-code 0.1.0).
EXPORT_STEPS, EXPORT_BYTES = 240, 6 << 20
NO_MATCH_IS_EXIT_1 = {"grep", "rg", "egrep", "diff", "test", "[", "[[", "cmp", "pgrep", "which"}
SUBCOMMANDS = {"git", "npm", "pnpm", "yarn", "bun", "npx", "uv", "uvx", "pip", "poetry", "cargo", "go", "gh", "docker",
               "kubectl", "helm", "make", "terraform", "gcloud", "aws", "claude", "codex", "python -m", "python3 -m"}
RUNNERS = {"npm run", "pnpm run", "yarn run", "bun run", "uv run", "poetry run", "docker compose"}
KEYWORDS = {"if", "then", "else", "elif", "while", "until", "do", "!", "{", "sudo", "env", "nohup", "exec", "time", "command"}
SHELL_WORDS = {"cd", "set", "source", ".", "echo", "printf", "sleep", "true", "false", "for", "fi", "done", "export", "wait", "exit", "trap", "local", "unset",
               "function", "return", "eval", "shift", "declare", "readonly", "break", "continue", "in", "select", "kill", ":", "pushd", "popd", "ulimit", "}", "type",
               "const", "let", "var", "def", "class", "import", "from", "async"}
PLUMBING = {"cat", "ls", "head", "tail", "sed", "awk", "sort", "uniq", "wc", "cut", "tr", "tee", "xargs", "mkdir", "cp", "mv", "rm", "touch", "chmod", "date", "pwd",
            "find", "jq", "ln", "stat", "file", "basename", "dirname", "seq", "read"} | NO_MATCH_IS_EXIT_1
BLOCKED = "blocked by permissions"
# Codex writes no "item_completed" row for a call that it refused to start. Only the answer to the model shows it.
REFUSED = re.compile(r"\A(exec_command failed|apply_patch verification failed|failed to parse function arguments|unsupported call)")
ERRORS = [  # first match wins
    ("rejected by the user", r"doesn't want to proceed|\[Request interrupted by user|user rejected"),
    ("blocked by a hook", r"\A\W*PreToolUse:\S+ hook error"),
    (BLOCKED, r"\A\W*(Permission to use |This (Bash )?command (requires approval|contains multiple)|A (variable|test) in |Claude Code('s| can't)|Command denied by sandbox|exec_command failed.*Rejected\(|.{0,16}MCP tool call cancelled)"),
    ("edit before read", r"has not been read yet"),
    ("edit text not found", r"String to replace not found|Failed to find expected lines"),
    ("edit text not unique", r"Found \d+ matches of the string"),
    ("file changed since read", r"modified since (it was )?read"),
    ("no such tool", r"No such tool|\Aunsupported call"),
    ("bad tool arguments", r"InputValidationError|[Ii]nput validation error|invalid arguments|failed to parse function arguments"),
    ("bad search pattern", r"regex parse error|without searching"),
    ("result too large", r"exceeds (the )?maximum allowed"),
    ("command not found", r"command not found|not recognized as an internal"),
    ("module not found", r"ModuleNotFoundError|Cannot find module|ERR_MODULE_NOT_FOUND"),
    ("path not found", r"No such file or directory|File does not exist|ENOENT|Path does not exist"),
    ("permission denied", r"[Pp]ermission denied|Read-only file system|EACCES|Operation not permitted"),
    ("timed out", r"timed out|ETIMEDOUT|deadline exceeded"),
    ("sign-in or key refused", r"\b401\b|Unauthorized|authentication (failed|required)"),
    ("rate limited", r"\b429\b|rate limit"),
]


def when(text):
    return dt.datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()


def program(command):
    """Main program of a shell line, plus its subcommand. Never an argument. Steps such as cat or cd only count when alone."""
    if isinstance(command, list):
        command = command[-1] if command else ""
    line = str(command)[:20000]
    inner = re.match(r"\s*(?:\S*/)?(?:ba|z|da)?sh\s+-[a-z]*c\s+(['\"])(.*)\1\s*$", line, re.S)
    if inner:
        line = inner.group(2)
    # Take out everything that can hold the user's text before looking for a program name.
    line = re.sub(r"(?<!<)<<-?\s*(['\"\\]?)(\w+)\1([^\n]*)\n.*?^\s*\2\b", r"\3", line, flags=re.S | re.M)  # here-documents
    line = re.split(r"(?<!<)<<-?\s*['\"\\]?\w", line)[0]  # one that never ends
    line = re.sub(r"(?m)(?:^|(?<=\s))#[^\n]*|'[^']*'|\"(?:\\.|[^\"\\])*\"|\\.", lambda m: "" if m.group(0)[0] == "#" else "'" if m.group(0).count("$(") > m.group(0).count(")") else "\0", line, flags=re.S)  # ' = quotes inside "$( )": stop there
    line = re.split(r"['\"]|\bcase\s", line)[0]
    line = re.sub(r"\[\[.*?\]\]|\(\([^()]*\)\)|\w+\+?=\([^()]*\)|(?:\bfunction\s+)?[\w-]+\s*\(\s*\)|&?\d*[<>]{1,3}&?\s*[^\s;|&()]*", " ", line, flags=re.S)
    first = None
    for part in re.split(r"[;|&\n()`]+", line):
        words = part.split()
        while words and (re.match(r"^\w+\+?=", words[0]) or words[0] in KEYWORDS):
            words = words[1:]
        if words and words[0] in ("timeout", "gtimeout", "nice", "caffeinate"):
            words = words[1:]
            while words and re.match(r"^(-.*|\d[\d.]*[smhd]?|[A-Z]+)$", words[0]):
                words = words[1:]
        name = os.path.basename(words[0]) if words else ""
        if not name or name in SHELL_WORDS or not re.match(r"^(\[|[A-Za-z_][\w.-]{0,39}\+{0,2})$", name) or (len(name) > 1 and name.isupper()):
            continue
        if name in PLUMBING:
            first = first or name
            continue
        if name.startswith("python") and len(words) > 2 and words[1] == "-m":
            name, words = name + " -m", words[1:]
        while name == "git" and len(words) > 2 and words[1] in ("-C", "-c", "--no-pager"):
            words = words[:1] + words[2 if words[1] == "--no-pager" else 3:]
        for step in (1, 2):
            if (name in SUBCOMMANDS if step == 1 else name in RUNNERS) and len(words) > step and re.match(r"^[a-z][a-z0-9:_-]{1,40}$", words[step]):
                name += " " + words[step]
        return name
    return first or "script"


def error_class(text, code=None):
    """Kind of failure. Looks at the start and the end only: a long test log can hold any word in the middle."""
    text = text or ""
    short = text if len(text) < 1200 else text[:400] + "\n" + text[-800:]
    for name, pattern in ERRORS:
        if re.search(pattern, short):
            return name
    found = re.match(r"\s*Exit code:? (\d+)", text)
    code = code if code is not None else (found and found.group(1))
    return "exit %s" % code if code is not None else "other error"


def digest(value):
    return hashlib.sha1(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()[:12]


class Log:
    """One flat list each of model calls, tool calls and prompts. `turn` = one prompt and all work it caused."""

    def __init__(self):
        self.calls, self.tools, self.prompts, self.compactions = {}, {}, {}, []
        self.raw_rows, self.bad_lines, self.files = 0, 0, 0
        self.interrupts, self.where, self.versions = 0, "", {}
        self.size, self.bytes, self.own = 0, collections.Counter(), {}  # own = the cost per model that Claude Code wrote itself
        self.models = set()  # (session, model) of every row, also outside the window

    def rows(self, path, marks):
        """Rows of a JSON-lines file that hold one of the marks. The other rows can be huge, so they are not parsed."""
        self.files, self.size = self.files + 1, 0
        with open(path, errors="replace") as handle:
            for number, line in enumerate(handle, 1):
                self.size += len(line)
                if not any(mark in line for mark in marks):
                    continue
                self.where = "%s:%d" % (path, number)
                try:
                    row = json.loads(line)
                except ValueError:
                    self.bad_lines += 1
                    continue
                if isinstance(row, dict):
                    yield row

    def model(self, key, **call):
        old = self.calls.get(key)
        self.raw_rows += 1
        if old:  # the same request is written once per content block: count it once
            old["out"] = max(old["out"], call["out"])
        else:
            self.calls[key] = call


def inside(path, roots):
    return roots is None or any(path == root or str(path).startswith(root + os.sep) for root in roots)


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text") or "" for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def checkouts(folder):
    """The folder, plus the other worktrees of the repository when the folder is its root."""
    roots = {os.path.abspath(folder), os.path.realpath(folder)}
    git = lambda *args: subprocess.run(("git", "-C", folder) + args, capture_output=True, text=True, timeout=20).stdout
    try:
        if os.path.realpath(git("rev-parse", "--show-toplevel").strip() or os.sep) == os.path.realpath(folder):
            roots |= {line[9:] for line in git("worktree", "list", "--porcelain").splitlines() if line.startswith("worktree ")}
    except (OSError, subprocess.SubprocessError):
        pass
    return sorted(roots)


def claude_files(roots, start):
    slug = lambda p: re.sub(r"[^A-Za-z0-9]", "-", p)
    wanted = None if roots is None else [slug(r) for r in roots]
    for folder in glob.glob(os.path.join(CLAUDE, "projects", "*")):
        name = os.path.basename(folder)
        if wanted is not None and not any(name == w or name.startswith(w + "-") for w in wanted):
            continue
        for path in glob.glob(os.path.join(folder, "**", "*.jsonl"), recursive=True):
            if os.path.getmtime(path) >= start:
                yield path, folder


def codex_files(roots, start):
    for path in glob.glob(os.path.join(CODEX, "sessions", "**", "*.jsonl"), recursive=True) + \
            glob.glob(os.path.join(CODEX, "archived_sessions", "*.jsonl")):
        if os.path.getmtime(path) < start:
            continue
        try:
            with open(path, errors="replace") as handle:
                cwd = json.loads(handle.readline())["payload"].get("cwd") or ""
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if inside(cwd, roots):
            yield path


def read_claude(log, files, roots, start, end):
    known = set()  # a forked session starts with a copy of the old rows, with the same uuid
    for path, folder in sorted(files, key=lambda f: os.path.getmtime(f[0])):
        sub = os.sep + "subagents" + os.sep in path
        session = os.path.relpath(path, folder).split(os.sep)[0].replace(".jsonl", "")
        turn, open_tools, skill = None, {}, None
        for row in log.rows(path, ('"user"', '"assistant"', "compact_boundary", "call-started", '"cost-state"')):
            if not sub:
                log.bytes[turn] += log.size
                log.size = 0
            kind = row.get("type")
            if kind == "cost-state" and not sub and isinstance(row.get("modelUsage"), dict):
                log.own[session] = {m: u.get("costUSD") or 0 for m, u in row["modelUsage"].items() if isinstance(u, dict)}
            if kind == "call-started" and row.get("toolUseId") in open_tools:
                open_tools[row["toolUseId"]]["t0"] = when(row["timestamp"])  # after any wait for approval
            if kind == "system" and row.get("subtype") == "compact_boundary" and start <= when(row["timestamp"]) < end:
                log.compactions.append((when(row["timestamp"]), session))
            if kind not in ("user", "assistant") or not row.get("timestamp"):
                continue
            at, message = when(row["timestamp"]), row.get("message") or {}
            log.models.add((session, message.get("model")))
            if row.get("uuid") in known or not start <= at < end or not inside(row.get("cwd") or "", roots):
                continue
            known.add(row.get("uuid") or log.where)
            if sub:  # only the user rows carry the prompt that started the subagent; both follow the skill of the parent
                turn = (session, row["promptId"]) if row.get("promptId") else turn
                skill = skill or str(row.get("attributionSkill") or "").split(":")[-1] or None
            log.versions[session] = "Claude Code %s" % row.get("version")
            blocks = message.get("content")
            blocks = blocks if isinstance(blocks, list) else [{"type": "text", "text": blocks}]
            if kind == "user":
                results = [b for b in blocks if isinstance(b, dict) and b.get("type") == "tool_result"]
                words = text_of(message.get("content"))
                if "[Request interrupted by user" in words[:60]:
                    log.interrupts += 1
                elif not results and not row.get("isMeta") and not row.get("isCompactSummary") and not sub and row.get("promptSource") != "system" \
                        and row.get("turnOrigin") != "task_notification":
                    turn, skill = (session, row.get("promptId") or row.get("uuid")), None
                    log.prompts[turn] = at
                    typed = re.search(r"<command-name>/?([\w:.-]+)</command-name>", words[:2000])
                    if typed:
                        skill = typed.group(1).split(":")[-1]
                        log.tools[(session, row.get("uuid"))] = dict(tool="(typed command)", at=at, session=session, turn=turn,
                                                                     skill=skill, by="user", failed=False, sub=sub)
                for block in results:
                    tool = open_tools.pop(block.get("tool_use_id"), None)
                    if not tool:
                        continue
                    body = text_of(block.get("content"))
                    tool.update(ms=(at - tool["t0"]) * 1000, out=len(body) // 4, failed=bool(block.get("is_error")))
                    if tool["failed"]:
                        tool.update(error=error_class(body), where=log.where)
                continue
            usage = message.get("usage") or {}
            if usage and message.get("id") and message.get("model") != "<synthetic>" and not row.get("isApiErrorMessage"):
                write = usage.get("cache_creation_input_tokens") or 0
                hour = (usage.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
                log.model(message["id"], at=at, session=session, turn=turn, model=message.get("model") or "?", sub=sub, agent="claude",
                          fresh=usage.get("input_tokens") or 0, read=usage.get("cache_read_input_tokens") or 0,
                          write=write, hour=min(hour, write), out=usage.get("output_tokens") or 0,
                          skill=str(row.get("attributionSkill") or "").split(":")[-1])  # Claude Code's own attribution
            for block in blocks:
                if not isinstance(block, dict) or block.get("type") != "tool_use":
                    continue
                name, given = block.get("name") or "?", block.get("input") if isinstance(block.get("input"), dict) else {}
                tool = dict(tool=name, at=at, t0=at, session=session, turn=turn, failed=False, sub=sub, input=digest([name, given]), after=skill)
                if name == "Bash":
                    tool["tool"] = "Bash: " + program(given.get("command"))
                elif name == "Skill":
                    skill = tool["skill"] = str(given.get("skill") or given.get("name") or "?").split(":")[-1]
                    tool["by"] = "model"
                elif name == "Read":
                    target = str(given.get("file_path"))
                    found = re.search(r"/skills/([\w.-]+)/SKILL\.md$", target)
                    if found:
                        skill = tool["skill"] = found.group(1)
                        tool["by"] = "file read"
                open_tools[block.get("id")] = log.tools.setdefault((session, block.get("id")), tool)


def read_codex(log, files, start, end):
    for path in files:
        session, sub, skill, turn, asked = os.path.basename(path), False, None, None, {}
        for row in log.rows(path, ('"session_meta"', '"token_usage_record"', '"turn_aborted"', '"item_completed"', '_call"', '"output":"', '<skill>\\n<name>')):
            body = row.get("payload") if isinstance(row.get("payload"), dict) else {}
            if row.get("type") == "session_meta":
                version = body.get("cli_version")
                session = body.get("session_id") or body.get("id") or session
                sub = "subagent" in str(body.get("thread_source") or body.get("source"))
                log.versions[session] = "Codex %s" % version
            if not row.get("timestamp") or not start <= when(row["timestamp"]) < end:
                continue
            at = when(row["timestamp"])
            root = body.get("root_turn_id") or body.get("turn_id")
            turn = (session, root) if root else turn
            if row.get("type") == "token_usage_record":
                usage = body.get("usage") or {}
                read, write = usage.get("cached_input_tokens") or 0, usage.get("cache_write_input_tokens") or 0
                log.versions.setdefault(session, "Codex")
                log.model(body.get("response_id") or (path, at), at=at, session=session, turn=turn, model=body.get("model") or "?", sub=sub,
                          agent="codex", fresh=max((usage.get("input_tokens") or 0) - read - write, 0), read=read, write=write, hour=0,
                          out=usage.get("output_tokens") or 0)
            if body.get("type") == "turn_aborted":
                log.interrupts += 1
            if body.get("type") in ("function_call", "custom_tool_call"):
                asked[body.get("call_id")] = body
            typed = re.match(r"<skill>\n<name>([\w:.-]+)</name>", " ".join(str(b.get("text")) for b in body["content"][:1] if isinstance(b, dict))) if body.get("role") == "user" and isinstance(body.get("content"), list) else None
            if typed:  # the user wrote $name; Codex then adds the text of the skill itself
                skill = typed.group(1).split(":")[-1]
                log.tools[(session, row.get("ordinal") or log.where)] = dict(tool="(typed command)", at=at, session=session, turn=turn, skill=skill, by="user", failed=False, sub=sub)
            reply = body.get("output") if str(body.get("type")).endswith("_call_output") else None
            given = asked.pop(body.get("call_id"), None) if reply is not None else None
            if given and isinstance(reply, str) and REFUSED.match(reply) and (session, body["call_id"]) not in log.tools:
                name, words = str(given.get("name")), given.get("arguments") or given.get("input") or ""
                if name == "exec_command":
                    try:
                        name = "shell: " + program(json.loads(words)["cmd"])
                    except (ValueError, KeyError, TypeError):
                        name = "shell"
                log.tools[(session, body["call_id"])] = dict(tool=name, at=at, session=session, turn=turn, sub=sub, after=skill, failed=True, ms=0,
                                                             where=log.where, out=len(reply) // 4, input=digest(words), error=error_class(reply))
            item = body.get("item") if body.get("type") == "item_completed" else None
            if not isinstance(item, dict):
                continue
            if item.get("type") == "UserMessage" and not sub:
                log.prompts.setdefault(turn, at)
                skill = None
            answer = item.get("aggregated_output") or json.dumps(item.get("error") or (item.get("result") or {}).get("content") or "", ensure_ascii=False)
            spent = item.get("duration") if isinstance(item.get("duration"), dict) else {}
            tool = dict(at=at, session=session, turn=turn, sub=sub, after=skill, failed=item.get("status") in ("failed", "declined"), where=log.where, out=len(answer) // 4,
                        ms=spent.get("secs", 0) * 1000 + spent.get("nanos", 0) / 1e6)
            if item.get("type") == "CommandExecution":
                line = item.get("command")
                line = line[-1] if isinstance(line, list) and line else str(line)
                tool.update(tool="shell: " + program(line), input=digest(line))
                found = re.search(r"/skills/(?:\.system/)?([\w.-]+)/SKILL\.md", line)
                if found:
                    skill = tool["skill"] = found.group(1)
                    tool["by"] = "file read"
                if tool["failed"]:
                    tool["error"] = "rejected by the user" if item["status"] == "declined" else error_class(answer, item.get("exit_code"))
            elif item.get("type") == "McpToolCall":
                tool.update(tool="mcp__%s__%s" % (item.get("server"), item.get("tool")), input=digest(item.get("arguments")))
                if tool["failed"]:
                    tool["error"] = error_class(answer)
            elif item.get("type") == "FileChange":
                tool.update(tool="apply_patch", input=item.get("id"), error="patch refused")
            else:
                continue
            log.tools.setdefault((session, item.get("id")), tool)


def load_json(path):
    try:
        with open(path) as handle:
            value = json.load(handle)
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


SECRETS = [(r"(?s)-----BEGIN[^-]*PRIVATE KEY-----.*?(-----END[^-]*-----|\Z)", "***"),
           (r"\b(sk|pk|rk|gh[a-z]|github_pat|glpat|xox[a-z]|AKIA|ASIA|AIza|ya29|npm|hf|eyJ)[\w./+=-]{12,}", "***"), (r"(://[^/\s:@]+:)[^@\s]+@", r"\1***@"),
           (r"(?i)([\w.-]*(?:key|token|secret|passw|credential|authorization|cookie)[\w.-]*[\\\"']*\s*[:=]\s*[\\\"']*(?:bearer |basic )?)[^\s\"',;&\\]{6,}", r"\1***")]


def show(place):
    """Print one failed call as text: what the agent sent, the error, and its next three steps."""
    path, _, number = place.rpartition(":")
    path, number = os.path.realpath(os.path.expanduser(path)), int(number)
    if not any(path.startswith(os.path.realpath(base) + os.sep) for base in (CLAUDE, CODEX)):
        raise SystemExit("%s is not a session file" % path)

    def text(value, first, last):
        value = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        for pattern, mask in SECRETS:
            value = re.sub(pattern, mask, value)
        return value if len(value) <= first + last else "%s\n[... %d characters left out ...]\n%s" % (value[:first], len(value) - first - last, value[-last:])

    calls, case, then = {}, None, []
    with open(path, errors="replace") as handle:
        for at, line in enumerate(handle, 1):
            if at != number and '"tool_use"' not in line and '"item_completed"' not in line and '_call"' not in line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            body = row.get("payload") if isinstance(row.get("payload"), dict) else {}
            item = body.get("item")
            if body.get("type") in ("function_call", "custom_tool_call"):
                calls[body.get("call_id")] = (body.get("name"), body.get("arguments") or body.get("input") or "")
            blocks = (row.get("message") or {}).get("content") if isinstance(row.get("message"), dict) else None
            blocks = [b for b in blocks if isinstance(b, dict)] if isinstance(blocks, list) else []
            if at == number and isinstance(item, dict):
                case = (item.get("tool") or item.get("type"), item.get("command") or item.get("arguments"), item.get("aggregated_output") or item.get("error") or item.get("result") or "")
            elif at == number and body:  # a call that Codex refused to start
                case = calls.get(body.get("call_id"), ("?", "")) + (body.get("output") or "",)
            elif at == number:
                bad = next((b for b in blocks if b.get("type") == "tool_result" and b.get("is_error")), {})
                case = calls.get(bad.get("tool_use_id"), ("?", "")) + (text_of(bad.get("content")),)
            elif case and isinstance(item, dict) and item.get("type") in ("CommandExecution", "McpToolCall", "FileChange"):
                then.append("shell: " + program(item.get("command")) if item["type"] == "CommandExecution" else item.get("tool") or item["type"])
            for block in blocks:
                if block.get("type") == "tool_use":
                    given = block.get("input") if isinstance(block.get("input"), dict) else {}
                    calls[block.get("id")] = (block.get("name"), given)
                    if case:
                        then.append("Bash: " + program(given.get("command")) if block.get("name") == "Bash" else str(block.get("name")))
            if len(then) >= 3:
                break
    if not case:
        raise SystemExit("No failed call at %s" % place)
    print("tool: %s\ninput: %s\nerror: %s\nnext steps: %s" % (case[0], text(case[1], 1200, 300), text(case[2], 500, 1000), ", ".join(then[:3]) or "none"))
    print("\nKeys of known shapes are masked. Other secrets and customer data are not.")
    return 0


def installed(roots, agents):
    """Skills and MCP servers with the place they come from, and sizes of rule files. Values are never kept."""
    skills, servers, rules = {}, {}, []
    safe = lambda name: re.sub(r"[^A-Za-z0-9_-]", "_", name)
    bases = [(os.path.join(root, d), "project") for root in roots or [] for d in ([".claude"] if "claude" in agents else []) + ([".agents", ".codex"] if "codex" in agents else [])]
    bases += [(p, "user") for p in ([CLAUDE] if "claude" in agents else []) + ([os.path.join(HOME, ".agents"), CODEX] if "codex" in agents else [])]
    plugins = [(key.split("@")[0], entry.get("installPath") or "") for key, entries in (load_json(os.path.join(CLAUDE, "plugins", "installed_plugins.json"))
               .get("plugins") or {}).items() for entry in entries if isinstance(entry, dict)] if "claude" in agents else []
    enabled = load_json(os.path.join(CLAUDE, "settings.json")).get("enabledPlugins") or {}
    plugins = [(name, path) for name, path in plugins if any(k.split("@")[0] == name and v for k, v in enabled.items())]
    for base, scope in bases + [(path, "plugin") for _, path in plugins]:
        for path in glob.glob(os.path.join(base, "skills", "*", "SKILL.md")):
            with open(path, errors="replace") as handle:
                body = handle.read()
            head = body.split("\n---", 1)[0] if body.startswith("---") else ""
            skills.setdefault(os.path.basename(os.path.dirname(path)), dict(listed=len(head) // 4, body=len(body) // 4, scope=scope))
    if "claude" in agents:
        state, off = load_json(os.path.join(HOME, ".claude.json")), set()
        add = lambda names, scope: [servers.setdefault(safe(n), scope) for n in names if n not in off]
        for root in roots or []:
            project = (state.get("projects") or {}).get(root) or {}
            off |= set((project.get("disabledMcpServers") or []) + (project.get("disabledMcpjsonServers") or []))
            add(list(project.get("mcpServers") or {}) + list(load_json(os.path.join(root, ".mcp.json")).get("mcpServers") or {}), "project")
        add(state.get("mcpServers") or {}, "user")
        for name, path in plugins:
            manifest = load_json(os.path.join(path, ".mcp.json"))
            add(["plugin_%s_%s" % (name, s) for s in (manifest.get("mcpServers") or manifest)], "plugin")
    if "codex" in agents:
        for path in [os.path.join(CODEX, "config.toml")] + [os.path.join(r, ".codex", "config.toml") for r in roots or []]:
            try:
                with open(path, errors="replace") as handle:
                    found = re.findall(r'^\[mcp_servers\.(?:"([^"]+)"|([\w-]+))\]', handle.read(), re.M)
            except OSError:
                continue
            servers.update({safe(a or b): "user" if path.startswith(CODEX) else "project" for a, b in found if safe(a or b) not in servers})
    for base in [CLAUDE, CODEX] + [r for r in roots or []] + [os.path.join(r, ".claude") for r in roots or []]:
        for name in ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "AGENTS.override.md", "GEMINI.md"):
            path = os.path.join(base, name)
            if os.path.isfile(path):
                with open(path, errors="replace") as handle:
                    body = handle.read()
                rules.append(dict(file=path.replace(HOME, "~"), lines=body.count("\n") + 1, tokens=len(body) // 4))
    return skills, servers, rules


def agents_md_ignored(folder):
    """The files that stop Claude Code from reading AGENTS.md in this folder. Empty when there is no such problem."""
    chain, here = [], os.path.realpath(folder)
    while here not in chain:
        chain, here = chain + [here], os.path.dirname(here)
    pick = lambda names: [p for d in chain for p in (os.path.join(d, n) for n in names) if os.path.isfile(p) and os.path.dirname(p) != os.path.realpath(CLAUDE)]
    theirs, mine = pick(("AGENTS.md", os.path.join(".claude", "AGENTS.md"))), pick(("CLAUDE.md", "CLAUDE.local.md", os.path.join(".claude", "CLAUDE.md")))
    choice = json.dumps(load_json(os.path.join(CLAUDE, "settings.json")).get("pluginConfigs") or {})
    if not theirs or "claude-md-and-agents-md" in choice:
        return []
    for path in mine:
        with open(path, errors="replace") as handle:
            if os.path.realpath(path) in {os.path.realpath(p) for p in theirs} or re.search(r"@\S*AGENTS\.md", handle.read()):
                return []
    return mine


def price_row(model):
    name = re.sub(r"\[.*?\]$|-v\d+(:\d+)?$|[-@]\d{8}$", "", re.sub(r"-v\d+(:\d+)?$|\[.*?\]$", "", str(model).lower().split("/")[-1].split("anthropic.")[-1]))
    return PRICES.get(name)


def usd(call):
    """API list price of one model call. On a subscription this is not the bill, but it still ranks waste."""
    row = price_row(call["model"])
    if not row:
        return 0.0
    fresh, read, out = row
    if "haiku-5-5" in call["model"] and call["fresh"] + call["read"] + call["write"] > 100000:
        fresh, read, out = fresh * 5, read * 5, out * 5  # the long-prompt price
    if "gpt-6" in call["model"] and call["fresh"] + call["read"] + call["write"] > 272000:
        fresh, read, out = fresh * 2, read * 2, out * 1.5  # the long-prompt price
    return (call["fresh"] * fresh + call["read"] * read + (1.25 * (call["write"] - call["hour"]) + 2 * call["hour"]) * fresh + call["out"] * out) / 1e6


def middle(values):
    return statistics.median(values) if values else 0


def tail(values):
    values = sorted(values)
    return values[min(len(values) - 1, int(0.95 * len(values)))] if values else 0


def by_chance(before, after, value):
    """Percent of random splits of the same sessions that differ at least as much as the real split (permutation test)."""
    if min(len(before), len(after)) < 4:
        return None
    pool, size, dice = before + after, len(before), random.Random(0)
    real, rounds, hits = abs(value(before) - value(after)), max(200, min(1000, 400000 // len(before + after))), 0
    for _ in range(rounds):
        dice.shuffle(pool)
        hits += abs(value(pool[:size]) - value(pool[size:])) >= real - 1e-9
    return round(100 * hits / rounds, 1)


def benign(tool):
    return tool.get("error") == "exit 1" and tool["tool"].split(": ")[-1] in NO_MATCH_IS_EXIT_1


def summarize(log, start, end, skills, servers, leave_out=()):
    calls = [c for c in log.calls.values() if start <= c["at"] < end and c["session"] not in leave_out]
    tools = [t for t in log.tools.values() if start <= t["at"] < end and t["session"] not in leave_out]
    prompts = {turn for turn, at in log.prompts.items() if start <= at < end and turn[0] not in leave_out}
    per_turn, steps, contexts, first = collections.Counter(), collections.Counter(), collections.defaultdict(list), {}
    for call in sorted(calls, key=lambda c: c["at"]):
        per_turn[call["turn"]] += usd(call)
        steps[call["turn"]] += 1
        if not call["sub"]:
            size = call["fresh"] + call["read"] + call["write"]
            contexts[call["session"]].append(size)
            first.setdefault(call["session"], size)
    real = [t for t in tools if t["tool"] != "(typed command)"]
    for tool in real:
        steps[tool["turn"]] += 1
    total = sum(per_turn.values()) or 1
    lost = {t for t, n in steps.items() if t in prompts and (n > EXPORT_STEPS or log.bytes[t] > EXPORT_BYTES)}
    bad = [t for t in real if t["failed"] and not benign(t)]
    groups, kinds, same = collections.defaultdict(list), collections.defaultdict(list), collections.Counter()
    group = lambda tool: ("(all tools)" if tool.get("error") == BLOCKED else tool["tool"], tool.get("error") or "other error")
    for tool in bad:
        groups[group(tool)].append(tool)
        kinds[tool.get("error") or "other error"].append(tool)
        same[(tool["session"], tool.get("input"))] += 1
    each = {s: dict(prompts=0, tools=0, usd=[], fails=collections.Counter()) for s in {c["session"] for c in calls}}
    for turn in (t for t in prompts if t[0] in each):
        each[turn[0]]["prompts"] += 1
        each[turn[0]]["usd"] += [per_turn[turn]] if per_turn[turn] else []
    for tool in real:
        if tool["session"] in each:
            each[tool["session"]]["tools"] += 1
    for tool in bad:
        if tool["session"] in each:
            each[tool["session"]]["fails"][group(tool)] += 1
    failures = [dict(tool=k[0], error=k[1], fails=len(v), sessions=len({t["session"] for t in v}),
                     same_call_again=sum(same[key] - 1 for key in {(t["session"], t.get("input")) for t in v}),
                     per_100_prompts=round(100 * len(v) / max(len(prompts), 1), 1),
                     where=[t["where"] for t in sorted(v, key=lambda t: -t["at"])[:3]]) for k, v in groups.items()]
    by_tool, by_server, by_skill = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
    for tool in real:
        by_tool[tool["tool"]].append(tool)
        if tool["tool"].startswith("mcp__"):
            by_server[tool["tool"].split("__")[1]].append(tool)
    for tool in tools:
        if tool.get("skill") and (tool["tool"] != "(typed command)" or tool["skill"] in skills):
            by_skill[tool["skill"]].append(tool)
    spent = collections.Counter()
    for call in calls:
        spent[call.get("skill")] += usd(call)
    after = collections.defaultdict(list)
    for tool in real:
        after[tool.get("after")].append(tool["failed"] and not benign(tool))
    rate = lambda flags: round(100 * sum(flags) / len(flags), 1) if flags else None
    tool_rows = [dict(tool=n, calls=len(v), failed_pct=rate([t["failed"] and not benign(t) for t in v]), p50_ms=round(middle([t["ms"] for t in v if "ms" in t])),
                      p95_ms=round(tail([t["ms"] for t in v if "ms" in t])), total_min=round(sum(t.get("ms", 0) for t in v) / 60000, 1),
                      result_tokens=sum(t.get("out", 0) for t in v)) for n, v in by_tool.items()]
    models = collections.defaultdict(lambda: collections.Counter())
    for call in calls:
        models[call["model"]].update(calls=1, fresh=call["fresh"], cache_write=call["write"], cache_read=call["read"], output=call["out"], usd=usd(call))
    heavy = collections.Counter()
    for call in calls:
        heavy[call["session"]] += usd(call)
    mine = [per_turn[t] for t in prompts if per_turn[t]]
    versions = collections.Counter(log.versions.get(s, "?") for s in {c["session"] for c in calls})
    return dict(
        headline=dict(sessions=len({c["session"] for c in calls}), prompts=len(prompts), model_calls=len(calls), tool_calls=len(real),
                      usd=round(sum(per_turn.values()), 2), usd_per_prompt=round(middle(mine), 3), steps_per_prompt=round(middle([steps[t] for t in prompts if steps[t]]), 1),
                      failed_tools_per_100=round(100 * len(bad) / max(len(real), 1), 1),
                      same_failed_call_again=sum(n - 1 for n in same.values()),
                      start_context=round(middle(list(first.values()))), peak_context=round(middle([max(v) for v in contexts.values()])),
                      subagent_share_pct=round(100 * sum(usd(c) for c in calls if c["sub"]) / total, 1),
                      compactions=sum(start <= at < end for at, _ in log.compactions),
                      prompts_over_export_limit=len(lost),
                      their_usd_share_pct=round(100 * sum(per_turn[t] for t in lost) / total, 1)),
        models={k: {a: round(b, 2) for a, b in v.items()} for k, v in models.items()},
        versions=[v for v, _ in versions.most_common(3)],
        heaviest_sessions=[dict(session=s[:8] if not s.startswith("rollout") else s[-41:-33], usd=round(w, 2), share_pct=round(100 * w / total, 1), prompts=sum(t[0] == s for t in prompts), peak_context=max(contexts.get(s) or [0]))
                           for s, w in heavy.most_common(5)],
        failure_kinds=sorted((dict(error=k, fails=len(v), sessions=len({t["session"] for t in v}), mostly=", ".join(
            "%s (%d)" % n for n in collections.Counter(t["tool"] for t in v).most_common(4))) for k, v in kinds.items()), key=lambda f: (-f["sessions"], -f["fails"])),
        failures=sorted(failures, key=lambda f: (-f["sessions"], -f["fails"])),
        tools=sorted(tool_rows, key=lambda t: -t["calls"]),
        skills_used=sorted((dict(skill=n, loads=len(v), sessions=len({t["session"] for t in v}), by_user=sum(t.get("by") == "user" for t in v), usd=round(spent[n], 2),
                                 tool_calls_after=len(after.get(n) or []), failed_pct_after=rate(after.get(n)), body_tokens=(skills.get(n) or {}).get("body")) for n, v in by_skill.items()), key=lambda s: -s["loads"]),
        failed_pct_without_skill=rate(after.get(None)),
        skills_unused=[dict(name=n, scope=skills[n]["scope"], listed_tokens=skills[n]["listed"]) for n in sorted(set(skills) - set(by_skill))],
        mcp_used=sorted((dict(server=n, calls=len(v), sessions=len({t["session"] for t in v}), failed_pct=rate([t["failed"] for t in v]),
                              p95_ms=round(tail([t["ms"] for t in v if "ms" in t]))) for n, v in by_server.items()), key=lambda s: -s["calls"]),
        mcp_unused=[dict(name=n, scope=servers[n]) for n in sorted(set(servers) - set(by_server))],
        sessions=each)


def table(title, rows, limit):
    rows = list(rows)
    print("\n## %s" % title)
    if not rows:
        return print("none")
    keys = list(rows[0])
    print("| " + " | ".join(keys) + " |\n|" + " --- |" * len(keys))
    for row in rows[:limit]:
        print("| " + " | ".join("-" if row[k] is None else "{:,}".format(row[k]) if isinstance(row[k], (int, float)) else str(row[k]) for k in keys) + " |")
    if len(rows) > limit:
        print("(%d more)" % (len(rows) - limit))


def compare(a, b):
    """Before and after. `chance_pct`: how often a random split of the same sessions differs this much."""
    old, new = a["sessions"], b["sessions"]
    left, right = list(old.values()), list(new.values())
    failed = lambda group: sum(sum(s["fails"].values()) for s in group) / max(sum(s["tools"] for s in group), 1)
    cost = lambda group: middle([u for s in group for u in s["usd"]])
    chance = {"failed_tools_per_100": by_chance(left, right, failed), "usd_per_prompt": by_chance(left, right, cost)}
    headline = [dict(metric=k, before=v, after=b["headline"][k], chance_pct=chance.get(k)) for k, v in a["headline"].items()]
    mine, yours = [{(f["tool"], f["error"]): f for f in side["failures"]} for side in (a, b)]
    rows = []
    for key in set(mine) | set(yours):
        rate = lambda group, key=key: sum(s["fails"][key] for s in group) / max(sum(s["prompts"] for s in group), 1)
        one, two = mine.get(key) or {}, yours.get(key) or {}
        rows.append(dict(tool=key[0], error=key[1], before_per_100_prompts=one.get("per_100_prompts", 0), after_per_100_prompts=two.get("per_100_prompts", 0),
                         before=one.get("fails", 0), after=two.get("fails", 0), test=rate))
    rows.sort(key=lambda r: -(r["before"] + r["after"]))
    for place, row in enumerate(rows):
        rate = row.pop("test")
        row["chance_pct"] = by_chance(left, right, rate) if place < 40 else None
    return headline, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agent", choices=["claude", "codex", "all"], default="all")
    parser.add_argument("--project", default=os.getcwd(), help="repository to audit (default: current folder)")
    parser.add_argument("--all-projects", action="store_true")
    parser.add_argument("--days", type=float, default=30)
    parser.add_argument("--since", help="ISO date or time; replaces --days")
    parser.add_argument("--until", help="ISO date or time (default: now)")
    parser.add_argument("--split", help="ISO date or time of a change: print before and after")
    parser.add_argument("--only", help="with --split: show only failures whose tool contains this text")
    parser.add_argument("--top", type=int, default=10)
    parser.add_argument("--examples", action="store_true", help="also print file:line of the latest failures, without their text")
    parser.add_argument("--show", metavar="FILE:LINE", help="print one failed call as text; ask the user first")
    parser.add_argument("--price", action="append", default=[], metavar="MODEL=IN,CACHE_READ,OUT", help="$ per million tokens for a model that has no price here")
    parser.add_argument("--max-gb", type=float, default=4, help="stop before reading more than this (default 4)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.show:
        return show(args.show)
    for entry in args.price:
        model, _, numbers = entry.partition("=")
        PRICES[model.lower()] = tuple(float(n) for n in numbers.split(","))
        if len(PRICES[model.lower()]) != 3:
            parser.error("--price needs three numbers: model=input,cache_read,output")

    local = lambda text: dt.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()  # no zone = this machine's zone
    end = local(args.until) if args.until else dt.datetime.now().timestamp()
    start = local(args.since) if args.since else end - args.days * 86400
    if args.split == "":
        parser.error("--split is empty: that file has no commit yet. Give a date.")
    split = local(args.split) if args.split else None
    if split and not start < split < end:
        parser.error("--split must be inside the window; widen it with --days or --since")
    project = os.path.expanduser(args.project)
    roots = None if args.all_projects else checkouts(project)
    here = None if args.all_projects else sorted({os.path.abspath(project), os.path.realpath(project)})
    agents = ["claude", "codex"] if args.agent == "all" else [args.agent]
    claude = list(claude_files(roots, start)) if "claude" in agents else []
    codex = list(codex_files(roots, start)) if "codex" in agents else []
    size = sum(os.path.getsize(p) for p in [p for p, _ in claude] + codex) / 1e9
    if size > args.max_gb:
        print("%.1f GB of session files in this window, about %d minutes. Use a shorter --days, one --project or one --agent, or allow it with --max-gb %d."
              % (size, size / 6 + 1, size + 1), file=sys.stderr)
        return 2
    log = Log()
    read_claude(log, claude, roots, start, end)
    read_codex(log, codex, start, end)
    if not log.calls:
        print("No model calls found for %s in this window. Try --all-projects, a longer --days, or check that the agent keeps session files."
              % ("any project" if roots is None else project + ("" if os.path.isdir(project) else " (no such folder)")), file=sys.stderr)
        return 1
    skills, servers, rules = installed(here, agents)
    parts = {"all": (start, end)} if not split else {"before": (start, split), "after": (split, end)}
    spans = collections.defaultdict(list)
    for call in log.calls.values():
        spans[call["session"]].append(call["at"])
    both = {s for s, at in spans.items() if split and min(at) < split <= max(at)}  # started with the old rules, ended with the new
    result = {name: summarize(log, a, b, skills, servers, both) for name, (a, b) in parts.items()}
    headline, changed = compare(result["before"], result["after"]) if split else ([], [])
    changed = [r for r in changed if not args.only or args.only.lower() in r["tool"].lower()]
    hidden = collections.Counter()
    for session, models in log.own.items():
        hidden.update({m: cost for m, cost in models.items() if session in spans and cost and (session, m) not in log.models})
    unpriced = collections.Counter(c["model"] for c in log.calls.values() if not price_row(c["model"]))
    result["coverage"] = dict(files=log.files, unreadable_lines=log.bad_lines, usage_rows=log.raw_rows, model_calls=len(log.calls), interrupted_prompts=log.interrupts,
                              models_without_price=dict(unpriced), usd_not_in_rows={m: round(v, 2) for m, v in hidden.items()}, prices_of=PRICES_OF, first_call=dt.datetime.fromtimestamp(min(c["at"] for c in log.calls.values())).isoformat())
    result["rule_files"] = rules
    result["agents_md_not_read_because_of"] = [p.replace(HOME, "~") for p in agents_md_ignored(project)] if "claude" in agents and roots is not None else []
    for name in parts:
        result[name].pop("sessions")
        for f in result[name]["failures"] if not args.examples else []:
            f.pop("where")
    if args.json:
        if split:
            result["compared"] = dict(headline=headline, failures=changed, sessions_on_both_sides=len(both))
        print(json.dumps(result, indent=1))
        return 0

    day = lambda t: dt.datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M")
    print("# Coding agent audit: %s to %s, %s" % (day(start), day(end), "all projects" if roots is None else "this project"))
    print("Read %(files)d files, %(unreadable_lines)d unreadable lines. %(usage_rows)d usage rows are %(model_calls)d model calls. %(interrupted_prompts)d prompts interrupted." % result["coverage"])
    print("First model call found: %s. usd = API list prices of %s; not the bill on a subscription." % (result["coverage"]["first_call"][:16].replace("T", " "), PRICES_OF))
    if sum(hidden.values()) >= 0.01:
        print("Not in the numbers below: %s for helper calls that Claude Code counted but did not write as rows." % ", ".join("$%.2f %s" % (v, m) for m, v in hidden.most_common(3)))
    if unpriced:
        print("WARNING: no price for %s, so usd counts these calls as 0. Add --price MODEL=INPUT,CACHE_READ,OUTPUT." % ", ".join("%s (%d calls)" % m for m in unpriced.most_common()))
    if split:
        a, b = result["before"], result["after"]
        table("Before and after %s" % day(split), headline, 50)
        table("Failures", changed, args.top)
        print("\nchance_pct: how often a random split of the same sessions differs this much. Under 5: probably not luck, but another model or other work can still be the reason. Judge the one number you named before the change, not the best row.")
        print("Left out %d sessions that ran on both sides of the change." % len(both))
        for name, side in (("Before", a), ("After", b)):
            count = sum(m["calls"] for m in side["models"].values()) or 1
            mix = ", ".join("%s %d%%" % (m, 100 * v["calls"] / count) for m, v in sorted(side["models"].items(), key=lambda m: -m[1]["calls"])[:3])
            print("%s ran on: %s; %s" % (name, mix or "nothing", ", ".join(side["versions"])))
        small = min(a["headline"]["sessions"], b["headline"]["sessions"])
        if small < 10:
            print("Only %d sessions on one side. Treat every difference as noise until both sides have 10 or more." % small)
        return 0
    r = result["all"]
    table("Headline", [dict(metric=k, value=v) for k, v in r["headline"].items()], 50)
    table("Models", [dict(model=k, **v) for k, v in sorted(r["models"].items(), key=lambda m: -m[1]["usd"])], args.top)
    table("Heaviest sessions", r["heaviest_sessions"], 5)
    table("Kinds of failure", r["failure_kinds"], args.top)
    table("Failures, by number of sessions", [{k: v for k, v in f.items() if k != "where"} for f in r["failures"]], args.top)
    if args.examples:
        print("\nLatest places of each failure. The lines hold private text: open one with --show only when the user agrees.")
        for f in r["failures"][:args.top]:
            print("- %s, %s: %s" % (f["tool"], f["error"], "  ".join(w.replace(HOME, "~") for w in f["where"])))
    table("Tools with the largest results", sorted(r["tools"], key=lambda t: -t["result_tokens"]), args.top)
    table("Tools with the longest total time", sorted(r["tools"], key=lambda t: -t["total_min"]), args.top)
    table("Skills used", r["skills_used"], args.top)
    print("Tool calls that failed with no skill loaded: %s%%." % r["failed_pct_without_skill"])
    named = lambda rows: "; ".join("%s: %s" % (scope, ", ".join(x["name"] for x in rows if x["scope"] == scope)) for scope in ("project", "user", "plugin") if any(x["scope"] == scope for x in rows)) or "none"
    print("\nSkills never loaded (%d, about %d tokens of names and descriptions). %s" % (len(r["skills_unused"]), sum(x["listed_tokens"] for x in r["skills_unused"]), named(r["skills_unused"])))
    table("MCP servers used", r["mcp_used"], args.top)
    print("\nMCP servers configured and never called. %s" % named(r["mcp_unused"]))
    if roots is not None and any(x["scope"] != "project" for x in r["skills_unused"] + r["mcp_unused"]):
        print("Those under user and plugin may be in use in other repositories. Check with --all-projects before you remove one.")
    table("Rule files", rules, 20)
    if result["agents_md_not_read_because_of"]:
        print("Claude Code does not read AGENTS.md here, because of: %s" % ", ".join(result["agents_md_not_read_because_of"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
