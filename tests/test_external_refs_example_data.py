#!/usr/bin/env python3
"""Tests for external_refs(): literal example data must not count as external $refs, real refs must.

Run:  python3 -m unittest -v tests/test_external_refs_example_data.py
Set AUDIT_SCRIPT=/path/to/audit_openapi_for_mcp.py to test another copy.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = Path(os.environ.get("AUDIT_SCRIPT") or HERE.parent / "skills" / "openapi-to-mcp" / "scripts" / "audit_openapi_for_mcp.py")


def base():
    return {"openapi": "3.0.3", "info": {"title": "Example Data API", "version": "1"},
            "paths": {"/pets": {"get": {"operationId": "listPets", "summary": "List all pets in the store",
                      "responses": {"200": {"description": "ok", "content": {"application/json": {"schema": {"type": "object"}}}}}}}}}


def media(doc):
    return doc["paths"]["/pets"]["get"]["responses"]["200"]["content"]["application/json"]


class ExampleDataCase(unittest.TestCase):
    def run_doc(self, doc):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "spec.json"
            p.write_text(json.dumps(doc), encoding="utf-8")
            return subprocess.run([sys.executable, str(SCRIPT), str(p)], capture_output=True, text=True)

    def assertAccepted(self, doc):
        r = self.run_doc(doc)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("# MCP readiness audit", r.stdout)

    def assertRefused(self, doc, ref):
        r = self.run_doc(doc)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("external $ref", r.stderr)
        self.assertIn(ref, r.stderr)


class TestLiteralDataIgnored(ExampleDataCase):
    def test_media_type_example(self):
        c = base(); media(c)["example"] = {"$ref": "pets/1", "name": "Rex"}; self.assertAccepted(c)

    def test_media_type_examples_value(self):
        c = base(); media(c)["examples"] = {"sample": {"summary": "s", "value": {"$ref": "pets/1"}}}; self.assertAccepted(c)

    def test_schema_example(self):
        c = base(); media(c)["schema"] = {"type": "object", "example": {"$ref": "x.yaml"}}; self.assertAccepted(c)

    def test_schema_examples_list(self):
        c = base(); media(c)["schema"] = {"type": "object", "examples": [{"$ref": "x.yaml"}]}; self.assertAccepted(c)

    def test_default(self):
        c = base(); media(c)["schema"] = {"type": "object", "default": {"$ref": "x.yaml"}}; self.assertAccepted(c)

    def test_enum(self):
        c = base(); media(c)["schema"] = {"type": "object", "enum": [{"$ref": "x.yaml"}]}; self.assertAccepted(c)

    def test_const(self):
        c = base(); media(c)["schema"] = {"type": "object", "const": {"$ref": "x.yaml"}}; self.assertAccepted(c)

    def test_x_extension(self):
        c = base(); c["info"]["x-samples"] = {"nested": [{"$ref": "x.yaml"}]}; self.assertAccepted(c)

    def test_parameter_example(self):
        c = base()
        c["paths"]["/pets"]["get"]["parameters"] = [{"name": "filter", "in": "query", "schema": {"type": "object"},
                                                     "examples": {"a": {"value": {"$ref": "x.yaml"}}}}]
        self.assertAccepted(c)


class TestRealRefsStillRefused(ExampleDataCase):
    def test_property_named_example(self):
        c = base(); media(c)["schema"] = {"type": "object", "properties": {"example": {"$ref": "./example-schema.json"}}}
        self.assertRefused(c, "./example-schema.json")

    def test_properties_named_default_enum_and_x(self):
        c = base(); media(c)["schema"] = {"type": "object", "properties": {
            "default": {"$ref": "./d.json"}, "enum": {"$ref": "./e.json"}, "x-foo": {"$ref": "./x.json"}}}
        self.assertRefused(c, "./d.json")

    def test_defs_named_example(self):
        c = base(); c["components"] = {"schemas": {"A": {"$defs": {"example": {"$ref": "./s.json"}}}}}
        self.assertRefused(c, "./s.json")

    def test_media_type_examples_entry_ref(self):
        c = base(); media(c)["examples"] = {"sample": {"$ref": "./examples/pet.json"}}
        self.assertRefused(c, "./examples/pet.json")

    def test_components_examples_entry_ref(self):
        c = base(); c["components"] = {"examples": {"Pet": {"$ref": "./examples/pet.json"}}}
        self.assertRefused(c, "./examples/pet.json")

    def test_real_external_path_ref(self):
        c = base(); c["paths"]["/dogs"] = {"$ref": "./dogs.yaml"}; self.assertRefused(c, "./dogs.yaml")

    def test_external_ref_next_to_example_data(self):
        c = base(); media(c)["example"] = {"$ref": "pets/1"}
        media(c)["schema"] = {"$ref": "./pet.json"}
        self.assertRefused(c, "./pet.json")


if __name__ == "__main__":
    unittest.main()
