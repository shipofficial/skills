#!/usr/bin/env python3
"""Regression tests: cyclic YAML aliases must end promptly with a clear error, shared aliases must stay fast,
and an empty $ref ('') or '#' must count as a reference to the current document.

Run:  python3 -m unittest -v tests/test_cycles_and_empty_refs.py
Set AUDIT_SCRIPT=/path/to/audit_openapi_for_mcp.py to test another copy.
Every subprocess call has a timeout, so a regression fails instead of hanging the test run.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = Path(os.environ.get("AUDIT_SCRIPT") or HERE.parent / "skills" / "openapi-to-mcp" / "scripts" / "audit_openapi_for_mcp.py")
try:
    import yaml  # noqa: F401
    HAVE_YAML = True
except ImportError:
    HAVE_YAML = False
TIMEOUT = 10

CYCLES = {
    "x_extension": """openapi: 3.0.3
info: {title: Cyclic Alias API, version: '1'}
x-example: &node {next: *node}
paths:
  /a:
    get: {operationId: getA, summary: Get the thing called a, responses: {'200': {description: ok}}}
""",
    "schema_properties": """openapi: 3.0.3
info: {title: Cyclic Schema Alias API, version: '1'}
paths:
  /a:
    get:
      operationId: getA
      summary: Get the thing called a
      parameters:
        - name: q
          in: query
          schema: &s {type: object, properties: {child: *s}}
      responses: {'200': {description: ok}}
""",
    "paths_map": """openapi: 3.0.3
info: {title: Cyclic Paths, version: '1'}
paths: &p
  /a:
    get: {operationId: getA, summary: Get the thing called a, responses: {'200': {description: ok}}}
  /loop: *p
""",
    "parameter_list": """openapi: 3.0.3
info: {title: Cyclic List, version: '1'}
paths:
  /a:
    get:
      operationId: getA
      summary: Get the thing called a
      parameters: &l
        - name: q
          in: query
          schema: {type: string}
        - *l
      responses: {'200': {description: ok}}
""",
    "enum_list": """openapi: 3.0.3
info: {title: Cyclic Enum, version: '1'}
paths:
  /a:
    get:
      operationId: getA
      summary: Get the thing called a
      parameters:
        - name: q
          in: query
          schema: {type: string, enum: &e [a, *e]}
      responses: {'200': {description: ok}}
""",
    "allof_alias": """openapi: 3.0.3
info: {title: Cyclic allOf alias, version: '1'}
paths:
  /a:
    post:
      operationId: postA
      summary: Post the thing called a
      requestBody:
        content:
          application/json:
            schema: &a {allOf: [*a, {type: object, properties: {x: {type: string}}}]}
      responses: {'200': {description: ok}}
""",
    "root_level": """openapi: 3.0.3
info: {title: Root cycle, version: '1'}
self: &root
  back: *root
paths:
  /a:
    get: {operationId: getA, summary: Get the thing called a, responses: {'200': {description: ok}}}
""",
}

SHARED = """openapi: 3.0.3
info: {title: Shared Alias API, version: '1'}
paths:
  /a:
    get:
      operationId: getA
      summary: Get the thing called a
      parameters:
        - {name: q, in: query, schema: &id {type: string, description: An identifier}}
        - {name: r, in: query, schema: *id}
      responses: {'200': {description: ok}}
"""


def billion_laughs(levels=30, fanout=2):
    lines = ["openapi: 3.0.3", "info: {title: Shared, version: '1'}", "components:", "  x-shared:", "    l0: &l0 [x, x]"]
    for i in range(1, levels + 1):
        lines.append(f"    l{i}: &l{i} [{', '.join([f'*l{i-1}'] * fanout)}]")
    lines += ["paths:", "  /a:", "    get: {operationId: getA, summary: Get the thing called a, responses: {'200': {description: ok}}}"]
    return "\n".join(lines) + "\n"


class Base(unittest.TestCase):
    def run_text(self, text, suffix=".yaml", *args):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ("spec" + suffix)
            p.write_text(text, encoding="utf-8")
            t = time.time()
            try:
                r = subprocess.run([sys.executable, str(SCRIPT), str(p), *args], capture_output=True, text=True, timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                self.fail(f"audit did not finish within {TIMEOUT}s")
            return r, time.time() - t


@unittest.skipUnless(HAVE_YAML, "PyYAML required")
class TestCyclicAliases(Base):
    def check_cycle(self, text):
        r, _ = self.run_text(text)
        self.assertEqual(r.returncode, 1, r.stderr[-500:])
        self.assertIn("circular reference", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_cycle_in_x_extension(self):
        self.check_cycle(CYCLES["x_extension"])

    def test_cycle_in_schema_properties(self):
        self.check_cycle(CYCLES["schema_properties"])

    def test_cycle_in_paths_map(self):
        self.check_cycle(CYCLES["paths_map"])

    def test_cycle_in_parameter_list(self):
        self.check_cycle(CYCLES["parameter_list"])

    def test_cycle_in_enum_list(self):
        self.check_cycle(CYCLES["enum_list"])

    def test_cycle_in_allof_alias(self):
        self.check_cycle(CYCLES["allof_alias"])

    def test_cycle_at_root_level(self):
        self.check_cycle(CYCLES["root_level"])

    def test_cycle_json_output_mode(self):
        r, _ = self.run_text(CYCLES["schema_properties"], ".yaml", "--json")
        self.assertEqual(r.returncode, 1)
        self.assertIn("circular reference", r.stderr)

    def test_shared_non_cyclic_alias_still_works(self):
        r, _ = self.run_text(SHARED)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Operations: **1**", r.stdout)

    def test_billion_laughs_shared_aliases_stay_fast(self):
        r, dt = self.run_text(billion_laughs(30))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLess(dt, TIMEOUT)


class TestEmptyRef(Base):
    def doc(self, ref):
        return {"openapi": "3.1.0", "info": {"title": "Empty Ref API", "version": "1"},
                "paths": {"/a": {"get": {"operationId": "getA", "summary": "Get the thing called a",
                          "responses": {"200": {"description": "ok", "content": {"application/json": {"schema": {
                              "$id": "https://example.com/s", "type": "object",
                              "properties": {"self": {"$ref": ref}, "name": {"type": "string"}}}}}}}}}}}

    def test_empty_ref_is_internal(self):
        r, _ = self.run_text(json.dumps(self.doc("")), ".json", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["operations"], 1)

    def test_hash_ref_is_internal(self):
        r, _ = self.run_text(json.dumps(self.doc("#")), ".json", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_empty_ref_yaml(self):
        if not HAVE_YAML:
            self.skipTest("PyYAML required")
        r, _ = self.run_text("openapi: 3.1.0\ninfo: {title: E, version: '1'}\npaths:\n  /a:\n    get:\n      operationId: getA\n      summary: Get the thing called a\n      responses:\n        '200':\n          description: ok\n          content:\n            application/json:\n              schema: {type: object, properties: {self: {$ref: ''}}}\n", ".yaml")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_real_external_ref_still_refused(self):
        r, _ = self.run_text(json.dumps(self.doc("other.json")), ".json")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("external $ref", r.stderr)


if __name__ == "__main__":
    unittest.main()
