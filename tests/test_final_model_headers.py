"""Final sheet names must never swap Model 2 Gemma and Model 3 GPT-OSS."""
import ast
import copy
import importlib.util
import json
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "annotation_app"))
from quality_spans import normalize_spans
import sys
import tempfile
import unittest
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1] / 'annotation_app'
sys.path.insert(0, str(ROOT))
from final_model_sheet_schema import final_header_plan


class FinalModelHeaders(unittest.TestCase):
    def setUp(self):
        self.s = {'normalize_spans': normalize_spans, 'json': json}
        names = {'HEADERS','GEMMA_ONLY_HEADERS','GEMMA_HEADERS','PRE_GEMMA_HEADERS',
                 'EXPANDED_GEMMA_HEADERS','LEGACY_HEADERS','NEUTRAL_HEADERS',
                 'HEGEMONY_AXES','MODEL_COLUMN_KEYS','NEUTRAL_MODEL_COLUMN_KEYS'}
        for filename in ('config.py','sheets.py','storage.py'):
            nodes=[]
            for n in ast.parse((ROOT/filename).read_text(encoding='utf-8')).body:
                if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets):
                    nodes.append(n)
                elif isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id=='_model':
                    nodes.append(n)
                elif isinstance(n,ast.Expr) and ast.unparse(n).startswith('HEADERS.extend('):
                    nodes.append(n)
                elif isinstance(n,ast.FunctionDef) and n.name in {'_row_map_to_record','_normalize_yes_no','json_to_row'}:
                    nodes.append(n)
            exec(compile(ast.Module(body=nodes,type_ignores=[]),filename,'exec'),self.s)

    def test_final_names_and_distinct_model_slots_roundtrip(self):
        headers=self.s['HEADERS']
        self.assertEqual(len(headers),len(set(headers)))
        self.assertFalse(any(h.startswith(('llama_','gemini_')) for h in headers))
        row={h:'cell-'+str(i) for i,h in enumerate(headers)}
        for prefix in ('qwen','gemma','gpt_oss','deepseek'):
            for kind in ('base','native'):
                row[f'{prefix}_{kind}_hallucination']='yes'
                for axis in self.s['HEGEMONY_AXES']:row[f'{prefix}_{kind}_{axis}']='yes'
        row['model2_model']=json.dumps({'base':'google/gemma-4-31b-it','identity':'google/gemma-4-31b-it'})
        row['second_prompt_type']='native'
        for h in headers:
            if h.endswith('_unintelligible'):row[h]='no'
            if h.endswith('_unintelligible_spans'):row[h]='[]'
        record=self.s['_row_map_to_record'](row)
        for internal,public in [('gemini','qwen'),('gpt','gemma'),('llama','gpt_oss'),('deepseek','deepseek')]:
            for kind,visible in [('base','base'),('identity','native')]:
                self.assertEqual(record['outputs'][internal][kind]['text'],row[f'{public}_{visible}_output'])
                for axis in self.s['HEGEMONY_AXES']:
                    self.assertEqual(record['outputs'][internal][kind]['hegemony'][axis]['impact'],row[f'{public}_{visible}_{axis}_impact'])
        exported=dict(zip(headers,self.s['json_to_row'](record)))
        for h in headers:self.assertEqual(exported[h],row[h],h)
        # Same cells under the preceding schema must decode to the same record.
        old=dict(zip(self.s['GEMMA_ONLY_HEADERS'],[row[h] for h in headers]))
        self.assertEqual(self.s['_row_map_to_record'](old),record)

    def test_header_only_plan_preserves_every_data_cell(self):
        target=self.s['HEADERS'];old=self.s['GEMMA_ONLY_HEADERS']
        values=[old, ['=SUM(1,2)']+['unchanged-'+str(i) for i in range(len(old)-1)],['short row']]
        before=copy.deepcopy(values)
        requests=final_header_plan(SimpleNamespace(id=7,title='testing'),values,target)
        self.assertEqual(values,before)
        self.assertEqual(len(requests),2)
        update=requests[-1]['updateCells']
        self.assertEqual(update['start'],{'sheetId':7,'rowIndex':0,'columnIndex':0})
        self.assertEqual(update['fields'],'userEnteredValue')
        self.assertEqual(len(update['rows']),1)
        self.assertEqual([c['userEnteredValue']['stringValue'] for c in update['rows'][0]['values']],target)
        self.assertEqual(final_header_plan(SimpleNamespace(id=7,title='testing'),[target]+values[1:],target),[])

    def test_unrecognized_schema_is_rejected(self):
        target=self.s['HEADERS'];ws=SimpleNamespace(id=7,title='testing')
        for values in ([],[target[:-1]],[['unknown']+target[1:]],[target,['x']*(len(target)+1)]):
            with self.assertRaises(ValueError):final_header_plan(ws,values,target)

    def test_migration_backup_preflight_idempotence_and_verification(self):
        spec=importlib.util.spec_from_file_location('final_migrator',ROOT/'scripts/migrate_final_model_headers.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        class Sheet:
            def __init__(self,name,i,values):self.title=name;self.id=i;self.values=values
            def get_all_values(self,**kwargs):return copy.deepcopy(self.values)
        class Book:
            id='test-sheet'
            def __init__(self,old):
                self.tabs={name:Sheet(name,i,[old.copy(),['=SUM(1,2)','kept']]) for i,name in enumerate(('testing','testing2'))}
                self.requests=[]
            def worksheet(self,name):return self.tabs[name]
            def batch_update(self,body):
                self.requests.extend(body['requests'])
                for request in body['requests']:
                    if 'appendDimension' in request:continue
                    update=request['updateCells'];sheet=next(s for s in self.tabs.values() if s.id==update['start']['sheetId'])
                    sheet.values[0]=[c['userEnteredValue']['stringValue'] for c in update['rows'][0]['values']]
        with tempfile.TemporaryDirectory() as tmp:
            book=Book(self.s['GEMMA_ONLY_HEADERS']);target=self.s['HEADERS'];folder=Path(tmp)/'backup'
            before={n:copy.deepcopy(s.values) for n,s in book.tabs.items()}
            module.migrate(book,target,folder,False)
            self.assertFalse(folder.exists());self.assertEqual(book.requests,[])
            book.tabs['testing2'].values[0][0]='wrong'
            with self.assertRaises(ValueError):module.migrate(book,target,folder,True)
            self.assertEqual(book.requests,[]);self.assertFalse(folder.exists())
            book.tabs['testing2'].values=copy.deepcopy(before['testing2'])
            backup=module.migrate(book,target,folder,True)
            self.assertEqual(json.loads(backup.read_text(encoding='utf-8'))['worksheets'],before)
            self.assertEqual(len(book.requests),4)
            for n,s in book.tabs.items():self.assertEqual(s.values[1:],before[n][1:])
            self.assertIsNone(module.migrate(book,target,folder,True))
            self.assertEqual(len(book.requests),4)
