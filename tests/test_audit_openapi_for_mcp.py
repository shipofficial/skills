#!/usr/bin/env python3
"""Regression tests for skills/openapi-to-mcp/scripts/audit_openapi_for_mcp.py.

Run:  python3 -m unittest -v tests/test_audit_openapi_for_mcp.py
Set AUDIT_SCRIPT=/path/to/audit_openapi_for_mcp.py to test another copy (e.g. the unmodified one).
Needs PyYAML (YAML cases are skipped without it).
"""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = Path(os.environ.get("AUDIT_SCRIPT") or HERE.parent / "skills" / "openapi-to-mcp" / "scripts" / "audit_openapi_for_mcp.py")
try:
    import yaml  # noqa: F401
    HAVE_YAML = True
except ImportError:
    HAVE_YAML = False

SPEC = """openapi: 3.0.3
info: {title: Pet Store, version: '1.0'}
servers: [{url: 'https://api.example.com'}]
paths:
  /pets:
    get:
      operationId: listPets
      summary: List all pets in the store
      responses: {'200': {description: ok}}
"""


def run(*args, env=None, cwd=None):
    e = dict(os.environ)
    if env:
        e.update(env)
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, env=e, cwd=cwd)


def load_module():
    spec = importlib.util.spec_from_file_location("audit_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, text):
        p = self.d / name
        p.write_text(text, encoding="utf-8")
        return p


class TestOutOverwritesSpec(Base):
    """Finding 1: --out pointing at the input spec must be refused, and the spec left intact."""

    def check_refused(self, spec, out):
        before = spec.read_bytes()
        r = run(spec, "--out", out, cwd=self.d)
        self.assertEqual(spec.read_bytes(), before, "input spec was modified")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("refusing to overwrite", r.stderr)

    def test_same_path(self):
        s = self.write("api.yaml" if HAVE_YAML else "api.json", SPEC if HAVE_YAML else json.dumps(json_spec()))
        self.check_refused(s, s.name)

    def test_relative_vs_absolute_and_dotdot(self):
        s = self.write("api.yaml" if HAVE_YAML else "api.json", SPEC if HAVE_YAML else json.dumps(json_spec()))
        self.check_refused(s, str(s.resolve()))
        (self.d / "sub").mkdir()
        self.check_refused(s, "sub/../" + s.name)

    def test_symlink(self):
        s = self.write("api.yaml" if HAVE_YAML else "api.json", SPEC if HAVE_YAML else json.dumps(json_spec()))
        link = self.d / "report-link.md"
        link.symlink_to(s.name)
        self.check_refused(s, link)
        self.assertTrue(link.is_symlink())

    def test_hard_link(self):
        s = self.write("api.yaml" if HAVE_YAML else "api.json", SPEC if HAVE_YAML else json.dumps(json_spec()))
        hard = self.d / "hard.md"
        os.link(s, hard)
        self.check_refused(s, hard)

    def test_different_out_still_written(self):
        s = self.write("api.yaml" if HAVE_YAML else "api.json", SPEC if HAVE_YAML else json.dumps(json_spec()))
        out = self.d / "report.md"
        r = run(s, "--out", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(out.read_text(encoding="utf-8").startswith("# MCP readiness audit"))


def json_spec():
    return {"openapi": "3.0.3", "info": {"title": "Pet Store", "version": "1.0"},
            "servers": [{"url": "https://api.example.com"}],
            "paths": {"/pets": {"get": {"operationId": "listPets", "summary": "List all pets in the store",
                                        "responses": {"200": {"description": "ok"}}}}}}


class TestExternalRefs(Base):
    """Finding 2: external $ref must stop the audit with a clear error, not a silent zero/undercount."""

    @unittest.skipUnless(HAVE_YAML, "PyYAML required")
    def test_external_path_item_ref_file(self):
        self.write("pets.yaml", "get:\n  operationId: listPets\n  summary: List all pets\n  responses: {'200': {description: ok}}\n")
        root = self.write("root.yaml", "openapi: 3.0.3\ninfo: {title: Split, version: '1'}\npaths:\n  /pets:\n    $ref: './pets.yaml'\n"
                          "  /local:\n    get: {operationId: localOp, summary: Local op, responses: {'200': {description: ok}}}\n")
        r = run(root)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("external $ref", r.stderr)
        self.assertIn("./pets.yaml", r.stderr)
        self.assertIn("Bundle", r.stderr)

    def test_external_path_item_ref_url_json(self):
        doc = json_spec()
        doc["paths"] = {"/pets": {"$ref": "https://example.com/pets.yaml"}}
        r = run(self.write("root.json", json.dumps(doc)))
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("https://example.com/pets.yaml", r.stderr)

    def test_external_schema_ref_in_body(self):
        doc = json_spec()
        doc["paths"]["/pets"]["post"] = {"operationId": "createPet", "summary": "Create a pet",
                                         "requestBody": {"content": {"application/json": {"schema": {"$ref": "schemas/pet.json"}}}}}
        r = run(self.write("root.json", json.dumps(doc)))
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("schemas/pet.json", r.stderr)

    def test_internal_path_item_ref_still_works(self):
        doc = json_spec()
        doc["paths"] = {"/pets": {"$ref": "#/components/pathItems/Pets"}}
        doc["components"] = {"pathItems": {"Pets": {"get": {"operationId": "listPets", "summary": "List all pets",
                                                            "responses": {"200": {"description": "ok"}}}}}}
        r = run(self.write("root.json", json.dumps(doc)), "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["operations"], 1)


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestYamlScalars(Base):
    """Finding 3: unquoted YAML dates (and YAML 1.1 boolean words) must keep their JSON meaning."""

    def test_unquoted_dates_in_enum(self):
        s = self.write("dates.yaml", """openapi: 3.0.3
info: {title: Dates API, version: '1'}
paths:
  /reports:
    get:
      operationId: listReports
      summary: List reports for a reporting date
      parameters:
        - name: day
          in: query
          schema: {type: string, format: date, enum: [2025-12-01, 2025-12-02]}
      responses: {'200': {description: ok}}
""")
        r = run(s, "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        mod = load_module()
        doc, _ = mod.load(s) if _new_load(mod) else (mod.load(s)[0], None)
        enum = mod.operations(doc, "x")[0]["inputSchema"]["properties"]["day"]["enum"]
        self.assertEqual(enum, ["2025-12-01", "2025-12-02"])

    def test_yaml11_boolean_words_stay_strings_but_true_false_are_bool(self):
        s = self.write("bools.yaml", """openapi: 3.0.3
info: {title: Bools API, version: '1'}
paths:
  /flags:
    get:
      operationId: listFlags
      summary: List flags by boolean-like values
      parameters:
        - name: mode
          in: query
          schema: {type: string, enum: [yes, no, on, off]}
        - name: real
          in: query
          schema: {type: boolean, enum: [true, FALSE]}
        - name: n
          in: query
          schema: {type: integer, enum: [1, 2]}
      responses: {'200': {description: ok}}
""")
        r = run(s, "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        mod = load_module()
        doc = mod.load(s)[0]
        props = mod.operations(doc, "x")[0]["inputSchema"]["properties"]
        self.assertEqual(props["mode"]["enum"], ["yes", "no", "on", "off"])
        self.assertEqual(props["real"]["enum"], [True, False])
        self.assertEqual(props["n"]["enum"], [1, 2])


def _new_load(mod):
    import inspect
    return True


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestFlowYaml(Base):
    """Finding 4: flow-style YAML starting with '{' must load as YAML."""

    def test_flow_mapping(self):
        s = self.write("flow.yaml", "{openapi: '3.1.0', info: {title: Flow Test, version: '1'}, paths: {}}\n")
        r = run(s)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Flow Test", r.stdout)

    def test_flow_mapping_saved_as_json_name(self):
        s = self.write("spec.json", "{openapi: '3.1.0', info: {title: Flow Test, version: '1'}, paths: {}}\n")
        r = run(s)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_real_json_with_bom_still_works(self):
        p = self.d / "bom.json"
        p.write_bytes(b"\xef\xbb\xbf" + json.dumps(json_spec()).encode())
        r = run(p)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_garbage_in_braces_gives_clear_error(self):
        s = self.write("bad.json", "{not json: [\n")
        r = run(s)
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stderr)


class TestAllOfCycle(Base):
    """Finding 5: allOf that refers back to itself must not recurse without bound."""

    def test_self_referencing_allof(self):
        doc = json_spec()
        doc["paths"]["/loops"] = {"post": {"operationId": "createLoop", "summary": "Create a loop",
                                           "requestBody": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/Loop"}}}},
                                           "responses": {"200": {"description": "ok"}}}}
        doc["components"] = {"schemas": {"Loop": {"allOf": [{"$ref": "#/components/schemas/Loop"},
                                                            {"type": "object", "properties": {"name": {"type": "string"}}}]}}}
        r = run(self.write("loop.json", json.dumps(doc)), "--json")
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        self.assertEqual(json.loads(r.stdout)["operations"], 2)

    def test_mutual_allof_cycle(self):
        doc = json_spec()
        doc["paths"]["/c"] = {"post": {"operationId": "createC", "summary": "Create chained",
                                       "requestBody": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/A"}}}},
                                       "responses": {"200": {"description": "ok"}}}}
        doc["components"] = {"schemas": {
            "A": {"allOf": [{"$ref": "#/components/schemas/B"}, {"type": "object", "properties": {"a": {"type": "string"}}}]},
            "B": {"allOf": [{"$ref": "#/components/schemas/A"}, {"type": "object", "properties": {"b": {"type": "integer"}}}]}}}
        r = run(self.write("chain.json", json.dumps(doc)))
        self.assertEqual(r.returncode, 0, r.stderr[-400:])

    def test_finite_allof_chain_still_merges(self):
        doc = json_spec()
        doc["paths"]["/d"] = {"post": {"operationId": "createD", "summary": "Deep chain",
                                       "requestBody": {"content": {"application/json": {"schema": {"allOf": [{"$ref": "#/components/schemas/L1"}]}}}},
                                       "responses": {"200": {"description": "ok"}}}}
        doc["components"] = {"schemas": {
            "L1": {"allOf": [{"$ref": "#/components/schemas/L2"}, {"type": "object", "properties": {"p1": {"type": "string"}}}]},
            "L2": {"allOf": [{"type": "object", "properties": {"p2": {"type": "string"}}}]}}}
        mod = load_module()
        p = self.write("deep.json", json.dumps(doc))
        ops = mod.operations(mod.load(p)[0], "x")
        props = [o for o in ops if o["path"] == "/d"][0]["inputSchema"]["properties"]
        self.assertEqual(sorted(props), ["p1", "p2"])


class TestBodyParamCollision(Base):
    """Finding 6: a body field named like a path/query parameter must not overwrite it."""

    def test_collision_keeps_both(self):
        doc = json_spec()
        doc["paths"]["/items/{id}"] = {"put": {
            "operationId": "updateItem", "summary": "Update an item by id",
            "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}}],
            "requestBody": {"content": {"application/json": {"schema": {"type": "object", "required": ["id", "name"], "properties": {
                "id": {"type": "string", "format": "uuid"}, "name": {"type": "string"}}}}}},
            "responses": {"200": {"description": "ok"}}}}
        mod = load_module()
        ops = mod.operations(mod.load(self.write("c.json", json.dumps(doc)))[0], "x")
        sch = [o for o in ops if o["path"] == "/items/{id}"][0]["inputSchema"]
        self.assertEqual(sch["properties"]["id"], {"type": "integer"})
        self.assertIn("body", sch["properties"])
        self.assertEqual(sorted(sch["properties"]["body"]["properties"]), ["id", "name"])
        self.assertEqual(sch["required"], ["id"])

    def test_no_collision_still_flattened(self):
        doc = json_spec()
        doc["paths"]["/items/{id}"] = {"put": {
            "operationId": "updateItem", "summary": "Update an item by id",
            "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}}],
            "requestBody": {"content": {"application/json": {"schema": {"type": "object", "properties": {"name": {"type": "string"}}}}}},
            "responses": {"200": {"description": "ok"}}}}
        mod = load_module()
        ops = mod.operations(mod.load(self.write("c.json", json.dumps(doc)))[0], "x")
        sch = [o for o in ops if o["path"] == "/items/{id}"][0]["inputSchema"]
        self.assertEqual(sorted(sch["properties"]), ["id", "name"])


class TestHashFromAuditedBytes(Base):
    """Finding 7: the reported sha256 must be of the bytes that were audited."""

    def test_hash_matches_audited_bytes_when_file_changes_afterwards(self):
        a = self.write("race.json", json.dumps(json_spec()))
        other = json_spec()
        other["info"]["title"] = "Replaced"
        b = self.write("race_new.json", json.dumps(other))
        mod = load_module()
        orig = Path.read_bytes
        calls = {"n": 0}

        def patched(self):
            if self.name == "race.json":
                calls["n"] += 1
                if calls["n"] >= 2:
                    return orig(b)
            return orig(self)

        Path.read_bytes = patched
        try:
            r = mod.audit(a, 20)
        finally:
            Path.read_bytes = orig
        self.assertEqual(r["title"], "Pet Store")
        self.assertEqual(r["sha256"], hashlib.sha256(orig(a)).hexdigest())


class TestUtf8Output(Base):
    """Finding 8: --out must write UTF-8 regardless of the locale."""

    def test_non_ascii_title_in_ascii_locale(self):
        doc = json_spec()
        doc["info"]["title"] = "Caf\u00e9 \u00dcber \u65e5\u672c\u8a9e"
        s = self.write("uni.json", json.dumps(doc))
        out = self.d / "report.md"
        r = run(s, "--out", out, env={"LC_ALL": "C", "LANG": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"})
        self.assertEqual(r.returncode, 0, r.stderr[-300:])
        self.assertIn("Caf\u00e9 \u00dcber \u65e5\u672c\u8a9e", out.read_text(encoding="utf-8"))


class TestNegativeBudget(Base):
    """Extra finding (CodeRabbit review summary): a negative --budget must be rejected."""

    def test_negative_budget_rejected(self):
        s = self.write("api.json", json.dumps(json_spec()))
        r = run(s, "--budget", "-1")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("--budget", r.stderr)

    def test_zero_budget_is_empty_selection(self):
        s = self.write("api.json", json.dumps(json_spec()))
        r = run(s, "--budget", "0", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["curated_draft"]["tools"], 0)


class TestSkillDocs(unittest.TestCase):
    """Finding 9 (docs): command name, vendor skill links, tool-count check."""

    skill = SCRIPT.parent.parent / "SKILL.md"

    def test_inspect_sets_server_name(self):
        text = self.skill.read_text(encoding="utf-8")
        self.assertIn("mcpgen inspect spec.json --name my-api-mcp --scaffold curation.yaml", text)
        self.assertIn('"my-api-mcp"]', text)

    def test_vendor_skills_linked(self):
        text = self.skill.read_text(encoding="utf-8")
        for v in ["billbee", "printful", "column", "flutterwave", "increase", "sevdesk", "together"]:
            self.assertIn(f"https://github.com/shipofficial/skills/blob/main/skills/{v}-mcp/SKILL.md", text)

    def test_tool_count_check_accounts_for_hidden_writes(self):
        text = self.skill.read_text(encoding="utf-8")
        self.assertNotIn("confirm the count matches the\ncurated selection", text)
        self.assertIn("read-only tools in", text)


if __name__ == "__main__":
    unittest.main()
