#!/usr/bin/env python3
"""Quantum Fatalism MCP server: serves skills per SEP-2640 (Skills Extension).

Transport: stdio, newline-delimited JSON-RPC 2.0. Standard library only.

Every file under SKILLS_ROOT is indexed once at startup (bytes kept in memory),
so the digest/size announced in skills/list always match what resources/read
returns. Lookups go through that index only: request URIs are never joined
onto filesystem paths.
"""

import base64
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SERVER_NAME = "quantum-fatalism"
SERVER_VERSION = "0.1.0"
SKILLS_EXT = "io.modelcontextprotocol/skills"
SUPPORTED_VERSIONS = ["2026-07-28", "2025-11-25", "2025-06-18", "2025-03-26"]
SKILLS_ROOT = Path(os.environ.get("QF_SKILLS_ROOT", Path(__file__).parent / "skills"))

NAME_RE = re.compile(r"(?=.{1,64}$)[a-z0-9]+(-[a-z0-9]+)*")

MAX_FILES_PER_SKILL = 512
MAX_BYTES_PER_SKILL = 16 * 1024 * 1024

INVALID_PARAMS = -32602
METHOD_NOT_FOUND = -32601
RESOURCE_NOT_FOUND = -32002

INSTRUCTIONS = (
    "This server teaches the metaphysics of Quantum Fatalism and how to use it "
    "to read the cost of your own operational choices. Start with "
    "skill://quantum-fatalism/foundations/SKILL.md, then use "
    "skill://quantum-fatalism/decide/SKILL.md when choosing whether to push, "
    "pivot or stop."
)

MIME = {".md": "text/markdown", ".txt": "text/plain", ".json": "application/json",
        ".yaml": "application/yaml", ".yml": "application/yaml", ".py": "text/x-python"}


class RpcError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


# ---------------------------------------------------------------- frontmatter

def _scalar(raw):
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1]
    return raw


def parse_frontmatter(text):
    """Parse the YAML subset Agent Skills frontmatter needs: scalars plus one
    level of nested string map (for `metadata`). Raises ValueError otherwise."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with '---' frontmatter")
    data, current = {}, None
    for line in lines[1:]:
        if line.strip() == "---":
            return data
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indented = line[0] in " \t"
        key, sep, value = line.strip().partition(":")
        if not sep:
            raise ValueError(f"unsupported frontmatter line: {line!r}")
        if indented:
            if current is None:
                raise ValueError(f"unexpected indentation: {line!r}")
            data[current][key.strip()] = _scalar(value)
        elif value.strip():
            data[key.strip()], current = _scalar(value), None
        else:
            current = key.strip()
            data[current] = {}
    raise ValueError("unterminated frontmatter")


def valid_name(name):
    return isinstance(name, str) and NAME_RE.fullmatch(name) is not None


# ---------------------------------------------------------------- index

def build_index(root):
    """Return (skills, files, dirs).
    skills: {skill_md_uri: entry}; files: {uri: bytes}; dirs: {dir_uri: [child resource]}."""
    skills, files, dirs = {}, {}, {}
    root = Path(root)
    for skill_md in sorted(root.rglob("SKILL.md"), key=lambda p: (len(p.parts), p)):
        skill_dir = skill_md.parent
        rel = skill_dir.relative_to(root).as_posix()
        if rel == "." or any(p.startswith(".") for p in rel.split("/")):
            continue
        # A SKILL.md inside another skill is supporting content, not a new skill.
        if any(f"skill://{rel}/".startswith(u[: -len("SKILL.md")]) for u in skills):
            continue
        fm = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        name = fm.get("name")
        if not valid_name(name) or name != skill_dir.name or not fm.get("description"):
            raise ValueError(f"{skill_md}: invalid name/description in frontmatter")
        base = f"skill://{rel}"
        manifest, total = [], 0
        for path in sorted(p for p in skill_dir.rglob("*") if p.is_file()):
            prel = path.relative_to(skill_dir).as_posix()
            if any(part.startswith(".") for part in prel.split("/")):
                continue
            data = path.read_bytes()
            uri = f"{base}/{prel}"
            files[uri] = data
            total += len(data)
            manifest.append({"uri": uri, "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
                             "size": len(data)})
            # Directory listings: register every path segment under its parent.
            parts = prel.split("/")
            for i, part in enumerate(parts):
                parent = "/".join([base] + parts[:i])
                is_dir = i < len(parts) - 1
                child = "/".join([base] + parts[: i + 1])
                entry = {"uri": child, "name": part,
                         "mimeType": "inode/directory" if is_dir else mime_for(child)}
                if entry not in dirs.setdefault(parent, []):
                    dirs[parent].append(entry)
        if len(manifest) > MAX_FILES_PER_SKILL or total > MAX_BYTES_PER_SKILL:
            print(f"warning: {base} exceeds SEP-2640 per-skill limits", file=sys.stderr)
        skills[f"{base}/SKILL.md"] = {"uri": f"{base}/SKILL.md", "frontmatter": fm,
                                      "resources": manifest}
    return skills, files, dirs


def mime_for(uri):
    return MIME.get(Path(uri).suffix.lower(), "application/octet-stream")


# ---------------------------------------------------------------- handlers

class Server:
    def __init__(self, root=SKILLS_ROOT):
        self.skills, self.files, self.dirs = build_index(root)

    def handle(self, method, params):
        if method == "initialize":
            requested = params.get("protocolVersion")
            version = requested if requested in SUPPORTED_VERSIONS else SUPPORTED_VERSIONS[0]
            return {"protocolVersion": version,
                    "capabilities": {"resources": {},
                                     "extensions": {SKILLS_EXT: {"directoryRead": True}}},
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                    "instructions": INSTRUCTIONS}
        if method == "ping":
            return {}
        if method == "skills/list":
            return {"resultType": "complete", "skills": list(self.skills.values())}
        if method == "skills/get":
            skill = self.skills.get(params.get("uri"))
            if skill is None:
                raise RpcError(INVALID_PARAMS, "not a skill served by this server")
            return {"resultType": "complete", "skill": skill}
        if method == "resources/list":
            return {"resources": [self._resource(u) for u in self.files]}
        if method == "resources/templates/list":
            return {"resourceTemplates": []}
        if method == "resources/read":
            uri = params.get("uri")
            if uri not in self.files:
                raise RpcError(RESOURCE_NOT_FOUND, "resource not found")
            content = {"uri": uri, "mimeType": mime_for(uri)}
            try:
                content["text"] = self.files[uri].decode("utf-8")
            except UnicodeDecodeError:
                content["blob"] = base64.b64encode(self.files[uri]).decode("ascii")
            return {"contents": [content]}
        if method == "resources/directory/read":
            children = self.dirs.get(params.get("uri"))
            if children is None:
                raise RpcError(INVALID_PARAMS, "not a directory")
            return {"resultType": "complete", "resources": children}
        raise RpcError(METHOD_NOT_FOUND, f"method not found: {method}")

    def _resource(self, uri):
        res = {"uri": uri, "name": uri.rsplit("/", 1)[-1], "mimeType": mime_for(uri)}
        skill = self.skills.get(uri)
        if skill:
            res["name"] = skill["frontmatter"]["name"]
            res["description"] = skill["frontmatter"]["description"]
        return res

    def dispatch(self, msg):
        """Return a response dict, or None for notifications."""
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
            return {"jsonrpc": "2.0", "id": msg.get("id") if isinstance(msg, dict) else None,
                    "error": {"code": -32600, "message": "invalid request"}}
        if "id" not in msg:
            return None
        params = msg.get("params")
        params = {} if params is None else params
        try:
            if not isinstance(params, dict):
                raise RpcError(INVALID_PARAMS, "params must be an object")
            return {"jsonrpc": "2.0", "id": msg["id"], "result": self.handle(msg["method"], params)}
        except RpcError as e:
            return {"jsonrpc": "2.0", "id": msg["id"], "error": {"code": e.code, "message": e.message}}


def main():
    server = Server()
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            reply = server.dispatch(msg)
        if reply is not None:
            sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
