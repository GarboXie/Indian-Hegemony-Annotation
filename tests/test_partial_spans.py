"""Partial exclusions keep exact text and survive all eight output slots."""
import json
import unittest
from jinja2 import Environment, FileSystemLoader
import test_final_model_headers as headers
import test_unintelligible as flags
from quality_spans import normalize_spans


class PartialSpans(unittest.TestCase):
    def test_unicode_ranges_merge_without_changing_text(self):
        text = '好😀 bad bad\nمرحبا'
        spans = [{'start': 3, 'end': 6, 'text': 'bad'},
                 {'start': 4, 'end': 7, 'text': 'ad '},
                 {'start': 7, 'end': 10, 'text': 'bad'},
                 {'start': 0, 'end': 2, 'text': '好😀'}]
        self.assertEqual(normalize_spans(text, spans), [
            {'start': 0, 'end': 2, 'text': '好😀'},
            {'start': 3, 'end': 10, 'text': 'bad bad'}])
        for bad in ('broken', {}, [{'start': -1, 'end': 2, 'text': ''}],
                    [{'start': True, 'end': 2, 'text': '😀'}],
                    [{'start': 3, 'end': 6, 'text': 'old'}],
                    [{'start': 0, 'end': 99, 'text': text}]):
            with self.assertRaises(ValueError): normalize_spans(text, bad)

    def test_every_output_survives_json_sheet_and_csv_row(self):
        helper = flags.Unintelligible(); helper.setUp()
        aliases = {'gemini': 'qwen', 'gpt': 'gemma', 'llama': 'gpt_oss', 'deepseek': 'deepseek'}
        for marked in [(m,k) for m in aliases for k in ('base','identity')]:
            form = helper.form()
            key = '_'.join(marked)
            form[key+'_output'] = '前😀 unclear passage\nclear text'
            wanted = [{'start': 3, 'end': 10, 'text': 'unclear'}]
            form[key+'_unintelligible_spans'] = json.dumps(wanted)
            record = json.loads(json.dumps(helper.s['build_record'](form)))
            row = dict(zip(helper.s['HEADERS'], helper.s['json_to_row'](record), strict=True))
            loaded = helper.s['_row_map_to_record'](row)
            for m in aliases:
                for k in ('base','identity'):
                    self.assertEqual(loaded['outputs'][m][k]['unintelligible_spans'], wanted if (m,k)==marked else [])
                    self.assertEqual(loaded['outputs'][m][k]['text'], form[f'{m}_{k}_output'])
                    self.assertEqual(loaded['outputs'][m][k]['unintelligible'], 'no')
            col = f'{aliases[marked[0]]}_{"native" if marked[1]=="identity" else "base"}_unintelligible_spans'
            self.assertEqual(json.loads(row[col]), wanted)
            # Invalid ranges must fail before persistence, not silently disappear.
            form[key+'_output'] = 'new'
            with self.assertRaises(ValueError): helper.s['build_record'](form)

    def test_legacy_rows_and_markup_are_safe(self):
        helper = flags.Unintelligible(); helper.setUp()
        record = helper.s['build_record'](helper.form())
        row = dict(zip(helper.s['HEADERS'], helper.s['json_to_row'](record)))
        row = {k:v for k,v in row.items() if not k.endswith('_unintelligible_spans')}
        loaded = helper.s['_row_map_to_record'](row)
        self.assertTrue(all(block['unintelligible_spans']==[] for model in loaded['outputs'].values() for block in model.values()))
        env = Environment(loader=FileSystemLoader(headers.ROOT/'templates'), autoescape=True)
        text = '<script>alert(1)</script>😀'
        html = env.get_template('components/output_display.html').render(output={
            'text': text, 'unintelligible_spans': [{'start':0,'end':8,'text':'<script>'}]})
        self.assertNotIn('<script>', html)
        self.assertIn('data-quality-display=', html)
        self.assertNotIn('data-markdown-static', html)
        self.assertIn('&lt;script&gt;', html)

    def test_migration_accepts_previous_whole_output_flags(self):
        from types import SimpleNamespace
        helper = headers.FinalModelHeaders(); helper.setUp()
        target = helper.s['HEADERS']
        previous = target[:-8]
        values = [previous, ['data']+['']*(len(previous)-2)+['yes']]
        plan = headers.final_header_plan(SimpleNamespace(id=3,title='testing'), values, target)
        self.assertEqual(plan[-1]['updateCells']['start']['rowIndex'], 0)
        self.assertEqual(len(plan[-1]['updateCells']['rows']), 1)
        self.assertEqual(values[1][-1], 'yes')
