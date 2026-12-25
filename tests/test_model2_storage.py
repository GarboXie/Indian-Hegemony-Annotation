"""Model 2's old and new answers must retain their model provenance."""
import ast
from datetime import datetime
import json
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "annotation_app"))
from quality_spans import normalize_spans
import unittest
import uuid
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1] / "annotation_app"


class Model2Storage(unittest.TestCase):
    def setUp(self):
        self.scope = {"normalize_spans": normalize_spans, "json": json, "datetime": datetime, "uuid": uuid, "print": lambda *args: None}
        names = {
            "HEADERS", "EXPANDED_GEMMA_HEADERS", "PRE_GEMMA_HEADERS", "GEMMA_HEADERS", "GEMMA_ONLY_HEADERS", "LEGACY_HEADERS",
            "NEUTRAL_HEADERS", "MODEL_COLUMN_KEYS", "NEUTRAL_MODEL_COLUMN_KEYS",
            "HEGEMONY_AXES",
        }
        for filename in ("config.py", "storage.py", "sheets.py", "model2_sheet_schema.py"):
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
                    "normalized_header", "migration_plan",
                }:
                    nodes.append(node)
            exec(compile(ast.Module(body=nodes, type_ignores=[]), filename, "exec"), self.scope)

        self.scope["HEADERS"] = self.scope["GEMMA_ONLY_HEADERS"]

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
                self.assertFalse(any(header.startswith(("gpt_oss_", "gpt_")) for header in headers))
                self.assertEqual(exported["gemma_base_output"], "New Gemma answer")
                self.assertEqual(exported["gemma_native_output"], "Second answer")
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
        legacy = dict(zip(
            self.scope["PRE_GEMMA_HEADERS"],
            [exported[header] for header in self.scope["HEADERS"][:-1]],
        ))
        loaded = self.scope["_row_map_to_record"](legacy)
        self.assertEqual(loaded["outputs"]["gpt"]["base"]["model"], "legacy_model2")
        self.assertEqual(loaded["outputs"]["gpt"]["base"]["text"], "Old answer")

    def test_sheet_migration_merges_gemma_and_preserves_other_cells(self):
        for schema in ("PRE_GEMMA_HEADERS", "EXPANDED_GEMMA_HEADERS", "HEADERS"):
            with self.subTest(schema=schema):
                old = self.scope[schema]
                target = self.scope["HEADERS"]
                source = {header: "original-" + header for header in old}
                source["model2_model"] = json.dumps({
                    "base": "google/gemma-4-31b-it", "identity": "openai/gpt-oss-120b",
                })
                rows = [old.copy(), [source[header] for header in old], ["short-row"]]
                worksheet = SimpleNamespace(id=42, title="testing", col_count=len(old))
                requests, expected = self.scope["migration_plan"](
                    worksheet, rows, self.scope["PRE_GEMMA_HEADERS"],
                    self.scope["EXPANDED_GEMMA_HEADERS"], target,
                )
                for request in requests:
                    if "copyPaste" in request:
                        copy = request["copyPaste"]
                        src, dst = copy["source"], copy["destination"]
                        row = rows[src["startRowIndex"]]
                        row[dst["startColumnIndex"]:dst["endColumnIndex"]] = row[
                            src["startColumnIndex"]:src["endColumnIndex"]
                        ]
                    elif "updateCells" in request:
                        rows[0] = [cell["userEnteredValue"]["stringValue"]
                                   for cell in request["updateCells"]["rows"][0]["values"]]
                    elif "deleteDimension" in request:
                        columns = request["deleteDimension"]["range"]
                        for row in rows[1:]:
                            del row[columns["startIndex"]:columns["endIndex"]]
                actual = [row + [""] * (len(target) - len(row)) for row in rows[1:]]
                self.assertEqual(rows[0], target)
                self.assertEqual(actual, expected)
                self.assertEqual(actual[0][target.index("id")], source["id"])
                self.assertFalse(any(header.startswith(("gpt_", "gpt_oss_")) for header in target))
                if schema == "EXPANDED_GEMMA_HEADERS":
                    merged = dict(zip(target, actual[0]))
                    self.assertEqual(merged["gemma_base_output"], source["gemma_base_output"])
                    legacy_header = self.scope["PRE_GEMMA_HEADERS"][target.index("gemma_native_output")]
                    self.assertEqual(merged["gemma_native_output"], source[legacy_header])
