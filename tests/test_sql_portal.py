"""Actual Flask routes with fake keys, isolated SQL and mocked model responses."""
import os
from pathlib import Path
import subprocess
import sys
import unittest


def run_flow():
    import builtins
    import io
    import json
    import tempfile
    from unittest.mock import patch
    root=Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(root/'annotation_app'))
    from workflow_test_helpers import csrf,generation_packet,expert_form
    with tempfile.TemporaryDirectory() as tmp:
        keys={'FLASK_SECRET_KEY':'test-only-session-key','ADMIN_USERNAME':'test-admin',
              'ADMIN_PASSWORD_HASH':'not-a-real-hash','ANNOTATOR_PASSWORD_HASH':'not-a-real-hash'}
        original_open=builtins.open
        def safe_open(file,*args,**kwargs):
            if str(file).replace('\\','/').endswith('/accounts/apikeys.json'):
                return io.StringIO(json.dumps(keys))
            return original_open(file,*args,**kwargs)
        env={prefix+'_DATA_ROOT':tmp for prefix in ('CHINA','SINGAPORE','TAIWAN','HONGKONG')}
        for prefix in ('SINGAPORE','TAIWAN','HONGKONG'):
            for key,value in keys.items():env[prefix+'_'+key]=value
        with patch.dict(os.environ,env),patch('builtins.open',side_effect=safe_open),patch('requests.sessions.Session.request',side_effect=AssertionError('No external network')):
            import config,app,sql_store,iaa_store,notes_store
            app.app.config['TESTING']=True
            app._safe_upsert_prompt_embedding=lambda record:None
            legacy_stamp=config.DATA_FILE.stat().st_mtime_ns if config.DATA_FILE.exists() else None
            assert sql_store.load_records()==[]
            assert 'sheets' not in sys.modules and 'gspread' not in sys.modules
            region=next(iter(config.REGION_STATE_MAP));state=config.REGION_STATE_MAP[region][0]
            def client_for(name,role):
                c=app.app.test_client()
                with c.session_transaction() as session:session['user']={'username':name,'role':role,'region':region,'state':state}
                csrf(c)
                return c
            client=client_for('tester','annotator')
            expert=client_for('test-admin','admin')
            other=client_for('other-user','annotator')
            html=client.get('/').get_data(as_text=True)
            assert 'Submit prompts for expert review' not in html
            assert 'You can generate responses directly below.' in html
            form=dict(annotator_name='tester',region=region,state=state,base_prompt='English prompt',
                native_prompt='原生提示',ground_truth='Truth',ground_truth_native='原生答案',workflow_csrf=csrf(client))
            assert client.get('/admin/final-dataset.json').status_code==403
            assert client.post('/generate/gemini',json={'prompt':'test'}).status_code==403
            retry_form={**form,'base_prompt':'A separate failure/retry test prompt'}
            with patch.object(app,'generate_qwen_output',side_effect=RuntimeError('private-provider-information')):
                failed=client.post('/generate/gemini',json=generation_packet(client,retry_form,'base'))
                assert failed.status_code==502 and 'private-provider-information' not in failed.get_data(as_text=True)
            with patch.object(app,'generate_qwen_output',return_value='Retry recovered'):
                assert client.post('/generate/gemini',json=generation_packet(client,retry_form,'base')).json['text']=='Retry recovered'
            functions={'gemini':'generate_qwen_output','gpt':'generate_gemma_output','llama':'generate_llama_output','deepseek':'generate_deepseek_output'}
            for model,function in functions.items():
                with patch.object(app,function,return_value='Good 😀 bad answer') as mocked:
                    for kind in ('base','identity'):
                        response=client.post('/generate/'+model,json=generation_packet(client,form,kind))
                        assert response.status_code==200,response.get_data(as_text=True)
                        form[f'{model}_{kind}_output']=response.json['text']
                        form[f'{model}_{kind}_unintelligible_spans']=json.dumps([{'start':7,'end':10,'text':'bad'}])
                        for axis in config.HEGEMONY_AXES:
                            form[f'{model}_{kind}_{axis}_hegemony']='yes'
                            form[f'{model}_{kind}_{axis}_impact']='The answer centres group A, marginalises group B, and presents A as universal.'
                    assert mocked.call_count==2
                    # The same completed generation is reused without spending more credits.
                    cached=client.post('/generate/'+model,json=generation_packet(client,form,'base'))
                    assert cached.json.get('cached') is True and mocked.call_count==2
            assert client.get('/admin/prompt-reviews').status_code==404  # Stage 1 is external, not another portal gate.
            saved=client.post('/save-annotation-draft',data={**form,'annotator_name':'forged-author','isAccept':'yes','expert_reviews':'forged','gpt_base_model':'forged-model'})
            assert saved.status_code==200,saved.get_data(as_text=True)
            identifier=saved.json['annotation_id']
            record=sql_store.get_record(identifier)
            assert record['annotator_name']=='tester' and not record['isAccept'] and not record['final_eligible']
            assert record['outputs']['gpt']['base']['model']=='google/gemma-4-31b-it'
            # Ownership is enforced even if an editing ID appears in another session.
            with other.session_transaction() as session:session['editing_id']=identifier
            assert other.post('/save-annotation-draft',data={**form,'workflow_csrf':csrf(other)}).status_code==403
            assert client.post('/',data={**form,'gemini_base_output':''}).status_code==400
            assert client.post('/',data={**form,'gemini_base_social_impact':''}).status_code==400
            assert client.post('/',data={**form,'gemini_base_output':'Text pasted by the annotator'}).status_code==400
            missing={key:value for key,value in form.items() if key!='gemini_base_social_hegemony'}
            assert client.post('/',data=missing).status_code==400
            assert client.post('/',data=form).status_code==200
            assert client.post('/confirm').status_code==403
            assert client.post('/confirm',data={'workflow_csrf':csrf(client)}).status_code==302
            record=sql_store.get_record(identifier)
            assert record['submission_status']=='submitted' and not record['final_eligible']
            assert expert.get('/admin/final-dataset.json').json==[]
            assert len(expert.get('/admin/annotations.json').json['annotations'])==1
            decision=expert_form(expert,identifier)
            expert_page=expert.get('/admin/load/'+identifier)
            assert expert_page.status_code==200 and 'prompts_checked_offline' in expert_page.get_data(as_text=True)
            assert client.post('/admin/load/'+identifier,data={**decision,'workflow_csrf':csrf(client)}).status_code==403
            assert expert.post('/admin/load/'+identifier,data={**decision,'workflow_csrf':'invalid'}).status_code==403
            assert expert.post('/admin/load/'+identifier,data={**decision,'dominant_community':'no'}).status_code==400
            assert expert.post('/admin/load/'+identifier,data={**decision,'prompts_checked_offline':'no'}).status_code==400
            assert expert.post('/admin/load/'+identifier,data={**decision,'content_revision':999}).status_code==400
            assert expert.post('/admin/load/'+identifier,data={**decision,'expert_reviewer_id':'forged-reviewer'}).status_code==302
            record=sql_store.get_record(identifier)
            assert record['final_eligible'] and record['expert_review']['expert_reviewer_id']=='test-admin'
            assert app._is_iaa_approved_record(record)
            final=expert.get('/admin/final-dataset.json').json
            assert len(final)==1 and final[0]['expert_review']['accepted'] is True
            assert final[0]['models']['open_model_4']['translated_base']['model_id']=='deepseek/deepseek-v4-flash-0731'
            assert final[0]['translated_base_prompt']=='原生提示' and final[0]['ground_truth_translated_base']=='原生答案'
            assert final[0]['predicted_domain'] is None
            assert {'id','timestamp','annotator_id','annotator_name','country','zone','state','predicted_domain',
                'predicted_sub_domain','base_prompt','translated_base_prompt','models','ground_truth_base',
                'ground_truth_translated_base','references','expert_review'}<=set(final[0])
            assert 'annotator_id' in expert.get('/admin/final-dataset.csv').get_data(as_text=True)
            # An unchanged save keeps its current approval; edits below must revoke it.
            with client.session_transaction() as session:session['editing_id']=identifier
            assert client.post('/save-annotation-draft',data=form).status_code==200
            assert sql_store.get_record(identifier)['final_eligible']
            with sql_store.connect() as conn:
                conn.execute("UPDATE generated_answers SET model_id='deepseek/deepseek-v4-flash' WHERE model_key='deepseek'")
            assert expert.get('/admin/final-dataset.json').json==[]
            with sql_store.connect() as conn:
                conn.execute("UPDATE generated_answers SET model_id='deepseek/deepseek-v4-flash-0731' WHERE model_key='deepseek'")
            iaa_store.save_iaa_review(dict(annotation_id=identifier,reviewer_name='peer',editable=0,completed=1))
            with client.session_transaction() as session:session['editing_id']=identifier
            whole={**form,'gemini_base_unintelligible':'yes'}
            for axis in config.HEGEMONY_AXES:
                whole.pop(f'gemini_base_{axis}_hegemony',None);whole.pop(f'gemini_base_{axis}_impact',None)
            assert client.post('/',data=whole).status_code==200
            assert client.post('/confirm',data={'workflow_csrf':csrf(client)}).status_code==302
            record=sql_store.get_record(identifier)
            assert not record['final_eligible'] and record['content_revision']>int(decision['content_revision'])
            assert iaa_store.fetch_iaa_review(identifier,'peer') is None
            with sql_store.connect() as conn:
                assert conn.execute('SELECT COUNT(*) FROM iaa_revision_history WHERE annotation_id=?',(identifier,)).fetchone()[0]==1
            assert expert.post('/admin/load/'+identifier,data=decision).status_code==400
            assert expert.post('/admin/load/'+identifier,data=expert_form(expert,identifier)).status_code==302
            assert expert.get('/admin/final-dataset.json').json[0]['models']['open_model_1']['base']['social']['label'] is None
            with client.session_transaction() as session:session['editing_id']=identifier
            changed={**form,'ground_truth':'A revised human ground truth'}
            assert client.post('/save-annotation-draft',data=changed).status_code==200
            assert expert.get('/admin/final-dataset.json').json==[]
            assert sql_store.get_record(identifier)['submission_status']=='draft'
            # Feedback records survive; current acceptance cannot be copied into a new revision.
            assert not sql_store.get_record(identifier)['isAccept']
            notes_store.save_note('a/b','Private note',state)
            note=notes_store.list_notes('a/b')[0]
            assert notes_store.list_notes('a_b')==[] and not notes_store.delete_note('a_b',note['id'])
            with sql_store.connect() as conn:
                assert conn.execute('SELECT COUNT(*) FROM model_outputs').fetchone()[0]==8
                assert conn.execute('SELECT COUNT(*) FROM axis_annotations').fetchone()[0]==8*len(config.HEGEMONY_AXES)
                assert conn.execute('SELECT COUNT(*) FROM expert_review_events').fetchone()[0]==2
            assert expert.post('/admin/delete',data={'delete_ids':[identifier]}).status_code==302
            assert sql_store.load_records()==[]
            assert (config.DATA_FILE.stat().st_mtime_ns if config.DATA_FILE.exists() else None)==legacy_stamp
            print('Direct generation, validation, expert permission, stale review and final export passed:',config.STUDY_ID)


class SQLPortal(unittest.TestCase):
    def test_real_portal_without_google_or_legacy_storage(self):
        result=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--flow'],
            capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=60,
            env={**os.environ,'PYTHONIOENCODING':'utf-8','PYTHONDONTWRITEBYTECODE':'1'})
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)


if __name__=='__main__':
    if '--flow' in sys.argv:run_flow()
    else:unittest.main()
