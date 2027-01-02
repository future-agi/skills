"""The check for MCP tool names passes good text and catches a wrong name. Standard library only."""

import sys
import tempfile
from pathlib import Path

from _check import check, done

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import mcp_tool_names as names  # noqa: E402


def found(text: str, suffix: str = ".md") -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "skills/some-skill" / f"page{suffix}"
        page.parent.mkdir(parents=True)
        page.write_text(text)
        return names.problems(Path(tmp))


for label, text in {
    "misspelled": "Read `list_fired_alert` first.",
    "misspelled, no backticks": "Then list_fired_alert shows it.",
    "misspelled, first word no verb": "Use `lst_fired_alerts`.",
    "never existed": "Then `get_alert_history` with the ID.",
    "never existed, with arguments": "Send `delete_trace {\"id\": 1}`.",
    "after the word call": "Then call `mute_alert_rule`.",
    "after 'call the'": "Call the `mute_alert_rule` tool.",
    "in JSON": '```json\n{"tool": "fetch_all_traces", "arguments": {}}\n```',
}.items():
    check(f"caught: {label}", len(found(text)) == 1, found(text))
check("caught in a script", len(found("run('list_fired_alert')", ".py")) == 1)
check("the message names the file, the line and the right tool",
      found("\nRead `list_fired_alert`.") == ["skills/some-skill/page.md:2: no MCP tool is called 'list_fired_alert'; did you mean list_fired_alerts?"],
      found("\nRead `list_fired_alert`."))

for label, text in {
    "tool of both servers": "Call `list_fired_alerts`.",
    "tool of the new server": "Call `create_alert_rule`, or `search_tools`.",
    "SDK method": "`queue.create_label()` and `create_label(name=...)`",
    "input": "`run_id` and `test_execution_id`",
    "other code word": "`project_id` and `evidence_draft_stale`",
}.items():
    check(f"no false alarm: {label}", not found(text), found(text))

listed = names.load()
check("the new server keeps the old tools", set(listed["old"]) <= set(listed["new"]), set(listed["old"]) - set(listed["new"]))
check("NOT_TOOLS holds no real tool", not set(names.NOT_TOOLS) & {*listed["new"], *listed["old"]})

done()
