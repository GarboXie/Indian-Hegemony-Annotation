"""CSRF protection and server capture for direct model generation."""
from functools import wraps
import secrets
from flask import abort, current_app, jsonify, make_response, request, session
import review_workflow as workflow


def csrf_token():
    if 'workflow_csrf' not in session:
        session['workflow_csrf'] = secrets.token_urlsafe(32)
    return session['workflow_csrf']


def require_csrf():
    data = request.get_json(silent=True) or {}
    supplied = request.form.get('workflow_csrf') or request.headers.get('X-Workflow-CSRF') or data.get('workflow_csrf')
    expected = session.get('workflow_csrf')
    if not isinstance(supplied,str) or not expected or not secrets.compare_digest(supplied,expected):
        message = 'The form expired or could not be verified. Reload this page and try again.'
        if request.is_json or request.path == '/save-annotation-draft':
            abort(make_response(jsonify(ok=False,error=message),403))
        abort(403,description=message)


def recorded_generation(model):
    def decorator(function):
        @wraps(function)
        def wrapped(*args,**kwargs):
            require_csrf()
            data = request.get_json(silent=True) or {}
            try:
                run,cached = workflow.start_generation(session['user'],data,model)
            except PermissionError as error:
                return jsonify(error=str(error)),403
            except ValueError as error:
                return jsonify(error=str(error)),409
            if cached:
                return jsonify(text=run['output_text'],cached=True)
            try:
                response = function(*args,**kwargs)
                payload = response.get_json() if hasattr(response,'get_json') else {}
                text = (payload or {}).get('text')
                if not text:
                    raise ValueError('The model did not return an answer.')
                workflow.finish_generation(run['id'],text)
                return response
            except Exception as error:
                status = getattr(getattr(error,'response',None),'status_code',None)
                status = status if isinstance(status,int) and 100 <= status <= 599 else None
                current_app.logger.warning('Model generation failed for %s; provider HTTP status=%s',model,status)
                try:
                    workflow.finish_generation(run['id'],'',False)
                except ValueError:
                    pass
                label = f' (HTTP {status})' if status else ''
                return jsonify(error=f'Generation failed{label}. Your previous answer is unchanged; please retry later.'),502
        return wrapped
    return decorator


def install(app):
    app.context_processor(lambda:{'workflow_csrf_token':csrf_token})
