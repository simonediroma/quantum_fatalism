"""Tests for the SEP-2640 skills server. Run: python3 -m unittest discover mcp/tests"""

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MCP_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MCP_DIR))

import server  # noqa: E402


def call(srv, method, params=None, id_=1):
    return srv.dispatch({"jsonrpc": "2.0", "id": id_, "method": method, "params": params or {}})


def write_skill(root, rel, name, extra=None):
    d = Path(root, rel)
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: test skill\n---\nbody\n")
    for path, text in (extra or {}).items():
        (d / path).parent.mkdir(parents=True, exist_ok=True)
        (d / path).write_text(text)


class RealSkillsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = server.Server()
        cls.skills = call(cls.srv, "skills/list")["result"]["skills"]

    def test_initialize_declares_extension_and_resources(self):
        res = call(self.srv, "initialize", {"protocolVersion": "2025-11-25"})["result"]
        self.assertEqual(res["protocolVersion"], "2025-11-25")
        self.assertEqual(res["capabilities"]["extensions"][server.SKILLS_EXT], {"directoryRead": True})
        self.assertIn("resources", res["capabilities"])

    def test_unknown_protocol_version_gets_server_latest(self):
        res = call(self.srv, "initialize", {"protocolVersion": "1999-01-01"})["result"]
        self.assertEqual(res["protocolVersion"], server.SUPPORTED_VERSIONS[0])

    def test_three_skills_listed(self):
        self.assertEqual(sorted(s["uri"] for s in self.skills), [
            "skill://quantum-fatalism/decide/SKILL.md",
            "skill://quantum-fatalism/epiphany-test/SKILL.md",
            "skill://quantum-fatalism/foundations/SKILL.md",
        ])

    def test_name_matches_last_path_segment_and_spec_rules(self):
        for s in self.skills:
            fm = s["frontmatter"]
            self.assertEqual(fm["name"], s["uri"].split("/")[-2])
            self.assertTrue(server.valid_name(fm["name"]))
            self.assertTrue(1 <= len(fm["description"]) <= 1024)

    def test_manifest_digest_and_size_match_reads(self):
        for s in self.skills:
            uris = [r["uri"] for r in s["resources"]]
            self.assertIn(s["uri"], uris)
            self.assertEqual(len(uris), len(set(uris)))
            for r in s["resources"]:
                content = call(self.srv, "resources/read", {"uri": r["uri"]})["result"]["contents"][0]
                data = content["text"].encode("utf-8")
                self.assertEqual(r["size"], len(data))
                self.assertEqual(r["digest"], "sha256:" + hashlib.sha256(data).hexdigest())

    def test_listed_frontmatter_matches_fetched_skill_md(self):
        for s in self.skills:
            text = call(self.srv, "resources/read", {"uri": s["uri"]})["result"]["contents"][0]["text"]
            self.assertEqual(server.parse_frontmatter(text), s["frontmatter"])

    def test_relative_links_resolve_to_listed_files(self):
        for s in self.skills:
            root = s["uri"][: -len("SKILL.md")]
            listed = {r["uri"] for r in s["resources"]}
            text = call(self.srv, "resources/read", {"uri": s["uri"]})["result"]["contents"][0]["text"]
            for link in re.findall(r"\]\((?!https?:|skill:)([^)]+)\)", text):
                self.assertIn(root + link, listed, link)

    def test_skill_uri_references_point_to_served_skills(self):
        served = {s["uri"] for s in self.skills}
        for s in self.skills:
            text = call(self.srv, "resources/read", {"uri": s["uri"]})["result"]["contents"][0]["text"]
            for ref in re.findall(r"skill://[\w/-]+/SKILL\.md", text):
                self.assertIn(ref, served)

    def test_skills_get(self):
        uri = "skill://quantum-fatalism/decide/SKILL.md"
        res = call(self.srv, "skills/get", {"uri": uri})["result"]
        self.assertEqual(res["resultType"], "complete")
        self.assertEqual(res["skill"]["uri"], uri)
        for bad in ["skill://quantum-fatalism/decide", "skill://x/SKILL.md",
                    "skill://quantum-fatalism/foundations/references/01-introduction-light-the-sphere-and.md"]:
            self.assertEqual(call(self.srv, "skills/get", {"uri": bad})["error"]["code"], -32602)

    def test_directory_read(self):
        res = call(self.srv, "resources/directory/read",
                   {"uri": "skill://quantum-fatalism/foundations"})["result"]
        by_name = {r["name"]: r for r in res["resources"]}
        self.assertEqual(by_name["references"]["mimeType"], "inode/directory")
        self.assertEqual(by_name["SKILL.md"]["mimeType"], "text/markdown")
        refs = call(self.srv, "resources/directory/read",
                    {"uri": "skill://quantum-fatalism/foundations/references"})["result"]["resources"]
        self.assertEqual(len(refs), 10)
        for bad in ["skill://quantum-fatalism/foundations/SKILL.md",
                    "skill://quantum-fatalism/foundations/", "skill://nowhere"]:
            err = call(self.srv, "resources/directory/read", {"uri": bad})["error"]
            self.assertEqual(err["code"], -32602)

    def test_errors(self):
        self.assertEqual(call(self.srv, "resources/read", {"uri": "skill://../../etc/passwd"})["error"]["code"], -32002)
        self.assertEqual(call(self.srv, "tools/call")["error"]["code"], -32601)
        self.assertIsNone(self.srv.dispatch({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        self.assertEqual(self.srv.dispatch({"jsonrpc": "2.0", "id": 1, "method": "ping", "params": []})["error"]["code"], -32602)

    def test_references_in_sync_with_essay(self):
        r = subprocess.run([sys.executable, str(MCP_DIR / "build_references.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


class IndexRulesTest(unittest.TestCase):
    def test_nested_skill_md_is_supporting_content(self):
        with tempfile.TemporaryDirectory() as root:
            write_skill(root, "outer", "outer", {"inner/SKILL.md": "---\nname: inner\ndescription: x\n---\n"})
            skills, files, _ = server.build_index(root)
            self.assertEqual(list(skills), ["skill://outer/SKILL.md"])
            self.assertIn("skill://outer/inner/SKILL.md", files)

    def test_name_must_match_directory(self):
        with tempfile.TemporaryDirectory() as root:
            write_skill(root, "a/right", "wrong")
            with self.assertRaises(ValueError):
                server.build_index(root)

    def test_hidden_files_are_not_served(self):
        with tempfile.TemporaryDirectory() as root:
            write_skill(root, "s", "s", {".secret": "x", "notes/.env": "y"})
            _, files, _ = server.build_index(root)
            self.assertEqual(list(files), ["skill://s/SKILL.md"])

    def test_valid_name(self):
        for ok in ["a", "decide", "epiphany-test", "a1-b2"]:
            self.assertTrue(server.valid_name(ok), ok)
        for bad in ["", "-a", "a-", "a--b", "A", "a_b", "a" * 65, None]:
            self.assertFalse(server.valid_name(bad), bad)

    def test_frontmatter_parser(self):
        fm = server.parse_frontmatter('---\nname: x\ndescription: "a: b"\nmetadata:\n  version: "1"\n---\n')
        self.assertEqual(fm, {"name": "x", "description": "a: b", "metadata": {"version": "1"}})
        for bad in ["no frontmatter", "---\nname: x\n", "---\njust text\n---\n"]:
            with self.assertRaises(ValueError):
                server.parse_frontmatter(bad)


class StdioTest(unittest.TestCase):
    def test_end_to_end_over_stdio(self):
        msgs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "skills/list", "params": {}},
        ]
        stdin = "\n".join(json.dumps(m) for m in msgs) + "\nnot json\n"
        out = subprocess.run([sys.executable, str(MCP_DIR / "server.py")], input=stdin,
                             capture_output=True, text=True, check=True).stdout.splitlines()
        replies = [json.loads(l) for l in out]
        self.assertEqual([r["id"] for r in replies], [1, 2, None])
        self.assertEqual(len(replies[1]["result"]["skills"]), 3)
        self.assertEqual(replies[2]["error"]["code"], -32700)


if __name__ == "__main__":
    unittest.main()
