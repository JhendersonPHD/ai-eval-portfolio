"""Wave 195 pins — every MIT tool on oss-tools-hub links to case study + repro command."""
import re
from pathlib import Path

ROOT = Path(__file__).parent
HUB = (ROOT / "site" / "oss-tools-hub.html").read_text(encoding="utf-8")
TOOLS = ["mcp-firewall-scan", "agent-zombie-trace", "rag-injection-fuzz", "kv-slo-bench",
         "cua-ruler-bench", "judge-drift-check", "jepa-occlusion-probe", "h3-video-eval"]

def _row(tool):
    m = re.search(r"<tr[^>]*>(?:(?!</tr>).)*?" + re.escape(tool) + r"(?:(?!</tr>).)*?</tr>", HUB, re.S)
    assert m, tool
    return m.group(0)

def test_every_tool_has_case_study_deep_dive_and_reproduce():
    assert HUB.count('<th scope="col">Reproduce</th>') == 1
    for tool in TOOLS:
        row = _row(tool)
        deep = re.findall(r'href="([^"]+\.html)"', row)
        assert any((ROOT / "site" / h).exists() for h in deep), f"{tool} deep-dive missing: {deep}"
        assert "<td><code>" in row and "--" in row, f"{tool} no repro command"
        assert (ROOT / "site" / "oss-tools" / tool / "README.md").exists()
        assert (ROOT / "site" / "oss-tools" / tool / "LICENSE").exists()

def test_reproduce_commands_are_verbatim_in_readme():
    for tool in TOOLS:
        cmd = re.search(r"<td><code>([^<]+)</code></td>", _row(tool)).group(1)
        readme = (ROOT / "site" / "oss-tools" / tool / "README.md").read_text(encoding="utf-8")
        assert cmd in readme, f"{tool}: {cmd!r} not in README"

def test_no_external_or_l2_links_in_table():
    body = HUB.split('<tbody id="ocm-body">', 1)[1].split("</tbody>", 1)[0]
    assert "http" not in body and "GlassThorn" not in body and "koopa" not in body
