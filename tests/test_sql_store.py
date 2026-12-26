"""Real temporary SQLite databases; no Google credentials, network or legacy data."""
import copy
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / 'annotation_app'
sys.path.insert(0,str(ROOT))


class SQLStorage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.config = types.ModuleType('config')
        self.config.DATABASE_PATH = self.folder/'china'/'sql_v1'/'portal.sqlite3'
        self.config.STUDY_ID = 'china'; self.config.NATIVE_LANGUAGE_CODE = 'Mandarin'
        spec = importlib.util.spec_from_file_location('isolated_sql_store',ROOT/'sql_store.py')
        self.db = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{'config':self.config}): spec.loader.exec_module(self.db)

    def record(self, identifier='a'):
        return {'id':identifier,'timestamp':'2026-12-01T00:00:00','annotator_name':'tester',
            'region':'North China','state':'Beijing','second_prompt_type':'native',
            'prompts':{'base':'English prompt','identity':'原生提示'},
            'ground_truth':'Ground truth','ground_truth_native':'原生答案',
            'model_mapping':{'gemini':{'model':'qwen/qwen3.5-122b-a10b'}},
            'outputs':{'gemini':{'base':{'text':'Good 😀 bad answer', 'hallucination':'yes',
                'unintelligible':'no','unintelligible_spans':[{'start':7,'end':10,'text':'bad'}],
                'hegemony':{'social':{'present':'yes','impact':'Reason'}}}}}}

    def test_fresh_is_private_and_never_reads_legacy(self):
        (self.folder/'annotations.jsonl').write_text(json.dumps(self.record()),encoding='utf-8')
        self.assertEqual(self.db.initialize_database(),'ok')
        self.assertEqual(self.db.load_records(),[])
        self.assertFalse('static' in self.config.DATABASE_PATH.parts)
        with self.db.connect() as conn:
            self.assertEqual(conn.execute('PRAGMA foreign_keys').fetchone()[0],1)

    def test_labels_models_native_spans_queries_and_backup(self):
        record = self.record()
        self.assertEqual(self.db.persist_record(record),('a','created'))
        self.assertEqual(self.db.get_record('a')['submission_status'],'draft')
        self.db.persist_record(record,editing_id='a')
        with self.assertRaises(PermissionError):
            self.db.patch_record_fields('a',{'isAccept':'yes','expert_reviews':'Accepted'})
        with self.db.connect() as conn:
            row = conn.execute('''SELECT o.model_id,a.axis,a.label,a.rationale,s.selected_text
                FROM model_outputs o JOIN axis_annotations a ON a.output_id=o.id
                JOIN unintelligible_spans s ON s.output_id=o.id''').fetchone()
            self.assertEqual(tuple(row),('unverified','social','yes','Reason','bad'))
            self.assertEqual(conn.execute('SELECT native_prompt,ground_truth_native,status FROM annotations').fetchone()[:],('原生提示','原生答案','draft'))
        edited = self.record();edited['expert_reviews']='tamper'
        self.db.persist_record(edited,editing_id='a')
        self.assertEqual(self.db.get_record('a')['expert_reviews'],'')
        backup = self.folder/'backup.sqlite3'; self.db.backup_database(backup)
        with closing(sqlite3.connect(backup)) as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM annotations').fetchone()[0],1)
            self.assertEqual(conn.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        with self.assertRaises(FileExistsError): self.db.backup_database(backup)

    def test_failed_update_rolls_back_and_threads_do_not_lose_rows(self):
        self.db.persist_record(self.record())
        bad=self.record();bad['ground_truth']='must roll back'
        bad['outputs']['gemini']['base']['unintelligible_spans'][0]['text']='wrong'
        with self.assertRaises(ValueError): self.db.persist_record(bad,editing_id='a')
        self.assertEqual(self.db.get_record('a')['ground_truth'],'Ground truth')
        bad=self.record();bad['ground_truth']='must roll back after SQL update'
        bad['outputs']['gemini']['base']['hegemony']['social']['present']='invalid'
        with self.assertRaises(sqlite3.IntegrityError):self.db.persist_record(bad,editing_id='a')
        self.assertEqual(self.db.get_record('a')['ground_truth'],'Ground truth')
        with self.db.connect() as conn:
            self.assertEqual(conn.execute('SELECT COUNT(*) FROM unintelligible_spans').fetchone()[0],1)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda i:self.db.persist_record(self.record(str(i))),range(12)))
        self.assertEqual(len(self.db.load_records()),13)

    def test_drafts_embeddings_deletion_and_zone_isolation(self):
        draft=self.db.save_draft(self.record())
        self.assertEqual(self.db.load_draft(draft),self.record())
        self.db.delete_draft(draft);self.assertIsNone(self.db.load_draft(draft))
        self.db.persist_record(self.record())
        self.db.upsert_embedding('a','Beijing','English prompt',[1,0])
        self.assertIn('a',self.db.load_embeddings()['items'])
        changed=self.record();changed['prompts']['base']='Updated'
        self.db.persist_record(changed,editing_id='a')
        self.db.upsert_embedding('a','Beijing','English prompt',[1,0])
        self.assertEqual(self.db.load_embeddings()['items'],{})
        self.db.delete_records(['a'])
        with self.db.connect() as conn:
            for table in ('annotations','model_outputs','axis_annotations','unintelligible_spans'):
                self.assertEqual(conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0],0)
        self.db.STUDY_ID='singapore'
        with self.assertRaisesRegex(RuntimeError,'mismatch'):self.db.load_records()
