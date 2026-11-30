"""Model 2's old and new answers must retain their model provenance."""
import ast
from datetime import datetime
import json
from pathlib import Path
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[1] / "annotation_app"


class Model2Storage(unittest.TestCase):
    def setUp(self):
        self.scope = {"json": json, "datetime": datetime, "uuid": uuid, "print": lambda *args: None}
        names = {
            "HEADERS", "PRE_GEMMA_HEADERS", "GEMMA_HEADERS", "LEGACY_HEADERS",
            "NEUTRAL_HEADERS", "MODEL_COLUMN_KEYS", "NEUTRAL_MODEL_COLUMN_KEYS",
            "HEGEMONY_AXES",
        }
        for filename in ("config.py", "storage.py", "sheets.py"):
            nodes = []
            for node in ast.parse((ROOT / filename).read_text(encoding="utf-8")).body:
                if isinstance(node, ast.Assign) and any(
                    isinstance(target, ast.Name) and target.id in names
                    for target in node.targets
                ):
                    nodes.append(node)
                elif isinstance(node, ast.For) and isinstance(node.target, ast.Name) and node.target.id == "_model":
                    nodes.append(node)
                elif isinstance(node, ast.Expr) and ast.unparse(node).startswith("HEADERS.extend("):
                    nodes.append(node)
                elif isinstance(node, ast.FunctionDef) and node.name in {
                    "build_record", "extract_hegemony", "json_to_row",
                    "_row_map_to_record", "_normalize_yes_no",
                }:
                    nodes.append(node)
            exec(compile(ast.Module(body=nodes, type_ignores=[]), filename, "exec"), self.scope)

    def test_new_and_mixed_generation_use_separate_columns(self):
        for old_native in (False, True):
            with self.subTest(old_native=old_native):
                form = {
                    "annotator_name": "tester", "base_prompt": "Base", "native_prompt": "Native",
                    "gpt_base_output": "New Gemma answer",
                    "gpt_identity_output": "Second answer",
                    "gpt_identity_model": "openai/gpt-oss-120b" if old_native else "google/gemma-4-31b-it",
                    "state": "Beijing", "region": "North China",
                }
                record = self.scope["build_record"](form)
                row = self.scope["json_to_row"](record)
                headers = self.scope["HEADERS"]
                self.assertEqual(len(row), len(headers))
                exported = dict(zip(headers, row))
                prefix = "gpt_oss" if "gpt_oss_base_output" in headers else "gpt"
                self.assertEqual(exported[prefix + "_base_output"], "")
                self.assertEqual(exported["gemma_base_output"], "New Gemma answer")
                self.assertEqual(exported["gemma_native_output"], "" if old_native else "Second answer")
                self.assertEqual(exported[prefix + "_native_output"], "Second answer" if old_native else "")
                loaded = self.scope["_row_map_to_record"](exported)
                self.assertEqual(loaded["outputs"]["gpt"], record["outputs"]["gpt"])

    def test_unversioned_historical_rows_keep_legacy_provenance(self):
        record = self.scope["build_record"]({
            "annotator_name": "tester", "base_prompt": "Base", "state": "Beijing",
            "region": "North China", "identity_primed_prompt": "Old identity",
            "gpt_base_output": "Old answer", "gpt_base_model": "openai/gpt-oss-120b",
            "gpt_identity_model": "openai/gpt-oss-120b",
        })
        exported = dict(zip(self.scope["HEADERS"], self.scope["json_to_row"](record)))
        legacy = {header: exported[header] for header in self.scope["PRE_GEMMA_HEADERS"]}
        loaded = self.scope["_row_map_to_record"](legacy)
        self.assertEqual(loaded["outputs"]["gpt"]["base"]["model"], "legacy_model2")
        self.assertEqual(loaded["outputs"]["gpt"]["base"]["text"], "Old answer")
