"""Exercise the real Flask portal with a fresh SQL database and fake credentials."""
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
            import config,app,sql_store,storage,iaa_store,notes_store
            legacy_stamp=config.DATA_FILE.stat().st_mtime_ns if config.DATA_FILE.exists() else None
            app.app.config['TESTING']=True
            app._safe_upsert_prompt_embedding=lambda record:None
            client=app.app.test_client()
            assert sql_store.load_records()==[]
            assert 'sheets' not in sys.modules and 'gspread' not in sys.modules
            assert client.get('/admin/annotations.json').status_code in (302,403)
            region=next(iter(config.REGION_STATE_MAP));state=config.REGION_STATE_MAP[region][0]
            with client.session_transaction() as sess:
                sess['user']={'username':'tester','role':'annotator','region':region,'state':state}
            form=dict(annotator_name='tester',region=region,state=state,base_prompt='English prompt',
                      native_prompt='原生提示',ground_truth='Truth',ground_truth_native='原生答案')
            span={'start':7,'end':10,'text':'bad'}
            for model in ('gemini','gpt','llama','deepseek'):
                for kind in ('base','identity'):
                    form[f'{model}_{kind}_output']='Good 😀 bad answer'
                    form[f'{model}_{kind}_unintelligible_spans']=json.dumps([span])
                    for axis in config.HEGEMONY_AXES:
                        form[f'{model}_{kind}_{axis}_hegemony']='yes'
                        form[f'{model}_{kind}_{axis}_impact']='Rationale'
            saved=client.post('/save-annotation-draft',data=form)
            assert saved.status_code==200,saved.get_data(as_text=True)
            identifier=saved.json['annotation_id']
            assert sql_store.get_record(identifier)['submission_status']=='draft'
            preview=client.post('/',data=form)
            assert preview.status_code==200
            assert 'data-quality-display=' in preview.get_data(as_text=True)
            assert client.post('/confirm').status_code==302
            records=sql_store.load_records()
            assert len(records)==1 and records[0]['submission_status']=='submitted'
            assert records[0]['outputs']['deepseek']['identity']['unintelligible_spans']==[span]
            assert client.get('/admin/annotations.json').status_code==403
            with client.session_transaction() as sess:
                sess['user']={'username':'test-admin','role':'admin','region':region,'state':state}
            reviewed=client.post('/admin/load/'+identifier,data={'isAccept':'yes','expert_reviews':'Expert accepted'})
            assert reviewed.status_code==302,reviewed.get_data(as_text=True)
            assert sql_store.get_record(identifier)['expert_reviews']=='Expert accepted'
            assert app._is_iaa_approved_record(sql_store.get_record(identifier))
            assert client.get('/promptreview').status_code==200
            iaa_store.save_iaa_review(dict(annotation_id=identifier,reviewer_name='peer',editable=0,completed=1))
            assert identifier in iaa_store.list_completed_iaa_annotation_ids_for_reviewer('peer')
            notes_store.save_note('a/b','Private note',state)
            note=notes_store.list_notes('a/b')[0]
            assert notes_store.list_notes('a_b')==[]
            assert not notes_store.delete_note('a_b',note['id'])
            dataset=client.get('/admin/annotations.json')
            assert dataset.status_code==200 and dataset.json['storage']=='SQLite'
            assert len(dataset.json['annotations'])==1 and len(dataset.json['inter_annotator_reviews'])==1
            assert client.get('/admin/annotations.csv').status_code==200
            with sql_store.connect() as conn:
                assert conn.execute('SELECT COUNT(*) FROM model_outputs').fetchone()[0]==8
                assert conn.execute('SELECT COUNT(*) FROM axis_annotations').fetchone()[0]==8*len(config.HEGEMONY_AXES)
                assert conn.execute('SELECT COUNT(*) FROM unintelligible_spans').fetchone()[0]==8
            assert client.post('/admin/delete',data={'delete_ids':[identifier]}).status_code==302
            assert sql_store.load_records()==[]
            assert iaa_store.fetch_iaa_review(identifier,'peer') is None
            assert (config.DATA_FILE.stat().st_mtime_ns if config.DATA_FILE.exists() else None)==legacy_stamp,'Test must not write legacy JSONL'
            print('Real SQL portal flow passed:',config.STUDY_ID)


class SQLPortal(unittest.TestCase):
    def test_real_portal_without_google_or_legacy_storage(self):
        result=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--flow'],
            capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=60,
            env={**os.environ,'PYTHONIOENCODING':'utf-8','PYTHONDONTWRITEBYTECODE':'1'})
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)


if __name__=='__main__':
    if '--flow' in sys.argv:run_flow()
    else:unittest.main()
