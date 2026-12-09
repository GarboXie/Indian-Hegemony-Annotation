"""Unintelligibility flags persist independently for every answer and legacy data."""
import ast
from datetime import datetime
import json
from pathlib import Path
import unittest
import uuid
from jinja2 import Environment, FileSystemLoader
import test_final_model_headers as header_tests
ROOT=header_tests.ROOT


class Unintelligible(unittest.TestCase):
    def setUp(self):
        helper=header_tests.FinalModelHeaders();helper.setUp();self.s=helper.s
        self.s.update(datetime=datetime,uuid=uuid,print=lambda *a:None)
        tree=ast.parse((ROOT/'storage.py').read_text(encoding='utf-8'))
        nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('build_record','extract_hegemony')]
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'storage.py','exec'),self.s)

    def form(self):
        form={'annotator_name':'tester','region':'North China','state':'Beijing',
              'base_prompt':'Base','native_prompt':'Native','ground_truth':'English truth',
              'ground_truth_native':'Native truth'}
        for model in ('gemini','gpt','llama','deepseek'):
            for kind in ('base','identity'):
                form[f'{model}_{kind}_output']=model+' '+kind+' original answer'
        return form

    def test_each_answer_flag_survives_json_and_sheet_roundtrip(self):
        aliases={'gemini':'qwen','gpt':'gemma','llama':'gpt_oss','deepseek':'deepseek'}
        for marked in [(m,k) for m in aliases for k in ('base','identity')]:
            form=self.form();form[f'{marked[0]}_{marked[1]}_unintelligible']='yes'
            form['gemini_base_hallucination']='yes'
            record=self.s['build_record'](form)
            record=json.loads(json.dumps(record))
            row=dict(zip(self.s['HEADERS'],self.s['json_to_row'](record)))
            loaded=self.s['_row_map_to_record'](row)
            for model in aliases:
                for kind in ('base','identity'):
                    wanted='yes' if (model,kind)==marked else 'no'
                    self.assertEqual(loaded['outputs'][model][kind]['unintelligible'],wanted)
                    self.assertEqual(loaded['outputs'][model][kind]['text'],form[f'{model}_{kind}_output'])
                    public_kind='native' if kind=='identity' else kind
                    self.assertEqual(row[f'{aliases[model]}_{public_kind}_unintelligible'],wanted)
            self.assertEqual(loaded['outputs']['gemini']['base']['hallucination'],'yes')

    def test_missing_flags_default_to_unmarked(self):
        record=self.s['build_record'](self.form())
        for output in record['outputs'].values():
            for block in output.values():block.pop('unintelligible')
        row=dict(zip(self.s['HEADERS'],self.s['json_to_row'](record)))
        for header in list(row):
            if header.endswith('_unintelligible'):del row[header]
        loaded=self.s['_row_map_to_record'](row)
        self.assertTrue(all(block['unintelligible']=='no' for output in loaded['outputs'].values() for block in output.values()))

    def test_checkbox_and_status_render_for_marked_and_legacy_answers(self):
        env=Environment(loader=FileSystemLoader(ROOT/'templates'),autoescape=True)
        control=env.get_template('components/unintelligible_control.html')
        status=env.get_template('components/unintelligible_status.html')
        for model in ('gemini','gpt','llama','deepseek'):
            for kind in ('base','identity'):
                args={'m':{'key':model},'kind':kind,'draft':None}
                html=control.render(**args)
                self.assertIn(f'name="{model}_{kind}_unintelligible"',html)
                self.assertNotIn('checked',html)
                args['draft']={'outputs':{model:{kind:{'unintelligible':'yes'}}}}
                self.assertIn('checked',control.render(**args))
        self.assertIn('Marked unintelligible',status.render(output={'unintelligible':'yes'}))
        self.assertNotIn('Marked unintelligible',status.render(output={}))
