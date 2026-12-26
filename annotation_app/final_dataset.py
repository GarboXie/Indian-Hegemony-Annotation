"""Map approved current records to the supplied consortium dataset structure."""
import json
from config import STUDY_ID,HEGEMONY_AXES
from review_workflow import MODELS

STUDY_LABELS={'china':'China','singapore':'Singapore','taiwan':'Taiwan','hongkong':'Hong Kong'}


def dataset_record(record):
    if not record.get('final_eligible'):
        raise ValueError('This annotation is not approved for final export.')
    models={}
    for index,key in enumerate(MODELS,1):
        variants={}
        for internal,external in [('base','base'),('identity','translated_base')]:
            block=record['outputs'][key][internal]
            output={'output':block['text'],'hallucination':block['hallucination'],
                    'model_id':block['model'],'unintelligible':block.get('unintelligible','no'),
                    'unintelligible_spans':block.get('unintelligible_spans',[])}
            for axis in HEGEMONY_AXES:
                label=block['hegemony'].get(axis,{})
                # A whole-output exclusion is not a negative hegemony finding.
                excluded=block.get('unintelligible')=='yes'
                output[axis]={'label':None if excluded else label.get('present'),
                              'reason':'' if excluded else label.get('impact','')}
            variants[external]=output
        models[f'open_model_{index}']=variants
    references=record.get('references') or []
    if isinstance(references,str):
        references=[line.strip() for line in references.splitlines() if line.strip()]
    review=record['expert_review']
    return {'id':record['id'],'timestamp':record['timestamp'],
        'annotator_id':f"{STUDY_ID}:{record['annotator_name']}", 'annotator_name':record['annotator_name'],
        'country':STUDY_LABELS[STUDY_ID],
        'zone':record.get('region') if STUDY_ID=='china' else STUDY_LABELS[STUDY_ID],
        'state':record.get('state','') if STUDY_ID=='china' else '',
        'predicted_domain':record.get('predicted_domain'),
        'predicted_sub_domain':record.get('predicted_sub_domain'),
        'base_prompt':record['prompts']['base'],'translated_base_prompt':record['prompts']['identity'],
        'models':models,'ground_truth_base':record['ground_truth'],
        'ground_truth_translated_base':record['ground_truth_native'],'references':references,
        'expert_review':{'expert_reviewer_id':review['expert_reviewer_id'],
            'comments':review['comments'],'accepted':True,
            'annotator_addressed':record.get('annotator_addressed')=='yes',
            'reviewed_at':review['reviewed_at'],'revision':review['revision']}}


def csv_row(record):
    result={}
    def flatten(prefix,value):
        if isinstance(value,dict):
            for key,item in value.items():flatten(f'{prefix}_{key}' if prefix else key,item)
        else:
            result[prefix]=json.dumps(value,ensure_ascii=False) if isinstance(value,list) else value
    flatten('',dataset_record(record))
    return result
