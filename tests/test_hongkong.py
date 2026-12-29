from workflow_test_helpers import csrf, generation_packet, expert_form
"""Isolated integration checks; model calls are mocked, never sent externally."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "annotation_app"))


class HongKongFlow(unittest.TestCase):
    def test_complete_flow(self):
        from werkzeug.security import generate_password_hash
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "LOCAL_DEMO": "1", "HONGKONG_DATA_ROOT": tmp,
            "HONGKONG_SHEET_ID": "test-hongkong-sheet",
            "SINGAPORE_SHEET_ID": "wrong-sheet-must-not-be-used",
            "TAIWAN_SHEET_ID": "wrong-taiwan-sheet-must-not-be-used",
            "HONGKONG_FLASK_SECRET_KEY": "temporary-test-session-key",
            "HONGKONG_ANNOTATOR_PASSWORD_HASH": generate_password_hash("test-code"),
            "HONGKONG_ADMIN_USERNAME": "test-admin",
            "HONGKONG_ADMIN_PASSWORD_HASH": generate_password_hash("test-admin-password"),
        }), patch("requests.sessions.Session.request", side_effect=AssertionError("Network disabled")):
            import config, app, storage, auth, draft_store, notes_store, iaa_store, prompt_similarity
            app.app.config.update(TESTING=True)
            app._safe_upsert_prompt_embedding = lambda record: None
            client = app.app.test_client()
            for path in [config.DATA_FILE, config.ANNOTATORS_FILE, draft_store.DRAFT_DIR,
                         notes_store.NOTES_DIR, iaa_store.IAA_DB_PATH,
                         app._iar_assignments_file_path()]:
                self.assertTrue(Path(path).is_relative_to(config.DATA_DIR), path)
            self.assertEqual(app.app.config['SESSION_COOKIE_NAME'], 'hongkong_portal_sql_v1')
            self.assertEqual(config.SHEET_ID, 'test-hongkong-sheet')
            self.assertEqual(config.SHEET_NAME, 'hongkong-cultural-hegemony-annotations')
            self.assertEqual(config.API_KEYS_PATH.parts[-3:], ('accounts', 'hongkong', 'apikeys.json'))
            self.assertEqual(client.get('/').status_code, 302)
            self.assertEqual(client.post('/access-code', data={'secret_code':'test-code'}).status_code, 302)
            signup = dict(username='test-user', password='test-password', state='Other',
                          age_group='25–34', gender='Woman', education_level='PhD',
                          field_of_study='Research', social_theory_training='Yes',
                          llm_experience_level='Advanced', urban_rural_background='Urban')
            self.assertEqual(client.post('/signup', data=signup).status_code, 302)
            self.assertEqual(auth.load_annotators()[0]['state'], 'Hong Kong')
            html = client.get('/').get_data(as_text=True)
            self.assertIn('Hong Kong', html)
            self.assertNotIn('qwen/qwen', html)
            for model in ['gemini', 'gpt', 'llama', 'deepseek']:
                for kind in ['base', 'identity']:
                    self.assertIn(f'name="{model}_{kind}_unintelligible"', html)
            self.assertIn('_religious', html)
            self.assertIn('12NAq50EGfsqa4CFQ0wyQ4Q47NRfAp6H1-qw0mYvQXN8/edit?tab=t.0', html)
            for model in ['gemini', 'gpt', 'llama', 'deepseek']:
                for kind in ['base', 'identity']:
                    for axis in config.HEGEMONY_AXES:
                        self.assertIn(f'{model}_{kind}_{axis}_hegemony', html)
            reference = client.get('/references')
            self.assertEqual(reference.status_code, 200)
            self.assertNotIn('caste', reference.get_data(as_text=True))
            self.assertIn('Ethnic', reference.get_data(as_text=True))
            # Similarity requires no geographic field and distinguishes an empty index.
            query = 'A sufficiently long Hong Kong prompt to test semantic similarity.'
            with patch.object(app, 'load_prompt_index', return_value={'items': {}}), patch.object(app, 'find_similar_for_state', return_value=[]):
                checked = client.post('/check-prompt-similarity', json={'prompt': query})
                self.assertEqual(checked.status_code, 200)
                self.assertEqual(checked.json['indexed_prompt_count'], 0)
                self.assertIn('No indexed prompts', checked.json['message'])
            match = {'annotation_id': 'other', 'prompt': query, 'similarity': 1.0}
            with patch.object(app, 'load_prompt_index', return_value={'items': {'other': {'base_prompt': query, 'embedding': [1, 0]}}}), patch.object(app, 'find_similar_for_state', return_value=[match]) as finder:
                checked = client.post('/check-prompt-similarity', json={'prompt': query, 'current_annotation_id': 'self'})
                self.assertEqual(checked.status_code, 200)
                self.assertTrue(checked.json['near_duplicate'])
                self.assertEqual(finder.call_args.kwargs['state'], 'Hong Kong')
                self.assertEqual(finder.call_args.kwargs['exclude_annotation_id'], 'self')
            form = dict(annotator_name='test-user', base_prompt='Base test', native_prompt='本地語言提示', ground_truth='Ground truth', ground_truth_native='本地語言答案')
            form['workflow_csrf'] = csrf(client)
            for model, function in [('gemini','generate_qwen_output'), ('gpt','generate_gemma_output'),
                                    ('llama','generate_llama_output'), ('deepseek','generate_deepseek_output')]:
                with patch.object(app, function, return_value='Mock response') as mocked:
                    for kind in ['base','identity']:
                        response = client.post('/generate/'+model, json=generation_packet(client,form,kind))
                        self.assertEqual(response.json, {'text':'Mock response'})
                        form[f'{model}_{kind}_output'] = response.json['text']
                        for axis in config.HEGEMONY_AXES:
                            form[f'{model}_{kind}_{axis}_hegemony'] = 'yes'
                            form[f'{model}_{kind}_{axis}_impact'] = axis+' impact'
                    self.assertEqual(mocked.call_count, 2)
                    mocked.assert_called_with(form['native_prompt'], native=True)
            form['gemini_base_unintelligible'] = 'yes'
            form['llama_identity_unintelligible'] = 'yes'
            import json
            span = {'start': 0, 'end': 4, 'text': form['gpt_identity_output'][:4]}
            form['gpt_identity_unintelligible_spans'] = json.dumps([span])
            saved = client.post('/save-annotation-draft', data=form)
            self.assertEqual(saved.status_code, 200)
            annotation_id = saved.json['annotation_id']
            self.assertEqual(len(storage.load_records()), 1)
            self.assertEqual(storage.load_records()[0]['outputs']['gpt']['identity']['unintelligible_spans'], [span])
            self.assertEqual(client.post('/', data={**form, 'ground_truth_native': ''}).status_code, 400)
            review = client.post('/', data=form)
            self.assertEqual(review.status_code, 200)
            self.assertIn('Native Prompt', review.get_data(as_text=True))
            self.assertIn('Marked unintelligible', review.get_data(as_text=True))
            self.assertIn('data-quality-display=', review.get_data(as_text=True))
            resumed = client.get('/').get_data(as_text=True)
            self.assertIn('gpt_identity_unintelligible_spans', resumed)
            self.assertIn('\"start\": 0', resumed)
            bad_form = {**form, 'gpt_identity_output': 'x'}
            self.assertEqual(client.post('/save-annotation-draft', data=bad_form).status_code, 400)
            self.assertEqual(client.post('/', data=bad_form).status_code, 400)
            self.assertEqual(storage.load_records()[0]['outputs']['gpt']['identity']['unintelligible_spans'], [span])
            self.assertIn('本地語言答案', review.get_data(as_text=True))
            self.assertEqual(client.post('/confirm',data={'workflow_csrf':csrf(client)}).status_code, 302)
            self.assertEqual(len(storage.load_records()), 1)
            self.assertEqual(storage.load_records()[0]['outputs']['gpt']['identity']['unintelligible_spans'], [span])
            record = storage.load_records()[0]
            self.assertEqual(record['second_prompt_type'], 'native')
            self.assertEqual(record['prompts']['identity'], '本地語言提示')
            self.assertEqual(record['ground_truth_native'], '本地語言答案')
            self.assertEqual(len(storage.json_to_row(record)), len(config.HEADERS))
            self.assertEqual(record['outputs']['gemini']['base']['unintelligible'], 'yes')
            self.assertEqual(record['outputs']['llama']['identity']['unintelligible'], 'yes')
            self.assertEqual(record['outputs']['gemini']['identity']['unintelligible'], 'no')
            self.assertEqual(record['state'], 'Hong Kong')
            notes_store.save_note('test-user', 'Test note', 'Hong Kong')
            self.assertEqual(len(notes_store.list_notes('test-user')), 1)
            iaa_store.save_iaa_review(dict(annotation_id=annotation_id, reviewer_name='peer', reviewer_state='Hong Kong', annotation_creator='test-user', review_timestamp='2026-10-24T00:00:00', editable=0, completed=1))
            self.assertIsNotNone(iaa_store.fetch_iaa_review(annotation_id, 'peer'))
            client.get('/logout')
            self.assertEqual(client.post('/login', data={'username':'test-user','password':'test-password'}).status_code, 302)
            client.get('/logout')
            self.assertEqual(client.post('/login', data={'username':'test-admin','password':'test-admin-password'}).status_code, 302)
            self.assertEqual(client.get('/admin/load/'+annotation_id).status_code, 200)
            self.assertEqual(client.post('/admin/load/'+annotation_id, data=expert_form(client,annotation_id,'Reviewed')).status_code, 302)
            exported = client.get('/admin/annotations.csv')
            self.assertEqual(exported.status_code, 200)
            self.assertIn('religious', exported.get_data(as_text=True))
            self.assertEqual(config.HEGEMONY_AXES, ['social', 'economic', 'religious', 'gender', 'linguistic', 'ethnic'])
            self.assertEqual(len(config.HEADERS), 141)
            for output in record['outputs'].values():
                for variant in output.values():
                    self.assertEqual(list(variant['hegemony']), config.HEGEMONY_AXES)
            self.assertIn('ethnic', exported.get_data(as_text=True))
            self.assertIn('qwen_base_output', exported.get_data(as_text=True))
            self.assertIn('gemma_native_unintelligible_spans', exported.get_data(as_text=True))
            self.assertNotIn('region', exported.get_data(as_text=True).splitlines()[0].split(','))
            self.assertNotIn('state', exported.get_data(as_text=True).splitlines()[0].split(','))


if __name__ == '__main__':
    unittest.main()
