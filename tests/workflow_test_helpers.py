"""Use the same direct-generation and expert forms as the real portal."""


def csrf(client):
    with client.session_transaction() as session:
        token=session.get('workflow_csrf')
    if not token:
        client.get('/')
        with client.session_transaction() as session:token=session['workflow_csrf']
    return token


def generation_packet(client,form,kind):
    with client.session_transaction() as session:actor=session['user']
    return {'prompt':form['base_prompt'] if kind=='base' else form['native_prompt'],
        'native':kind!='base','workflow_csrf':csrf(client),
        'region':form.get('region',actor.get('region')),'state':form.get('state',actor.get('state'))}


def expert_form(client,identifier,comments='Expert checked the annotation',decision='yes'):
    from review_workflow import CHECKS
    from sql_store import get_record
    return {'isAccept':decision,'expert_reviews':comments,'workflow_csrf':csrf(client),
        'content_revision':str(get_record(identifier)['content_revision']),
        **{key:'yes' for key in CHECKS}}
