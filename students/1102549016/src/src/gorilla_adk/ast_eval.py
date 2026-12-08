"""Call parsing, AST-only scoring, SDK registry lookup and TF-IDF retrieval.

Generated calls are parsed, never executed. Client aliases denote preconfigured
kubernetes-client/python v35.0.0 instances; patch aliases select the PATCH
Content-Type. They are not instantiated here and no Kubernetes request is made.
"""
import ast
import copy
import math
import re

CLIENTS = {'CoreV1':'core_v1', 'AppsV1':'apps_v1', 'BatchV1':'batch_v1',
           'ResourceV1':'resource_v1', 'SchedulingV1':'scheduling_v1'}
MEDIA = {'_merge':'application/merge-patch+json',
         '_strategic':'application/strategic-merge-patch+json',
         '_json':'application/json-patch+json'}

def snake(name):
    value = re.sub(r'(.)([A-Z][a-z]+)', r'\1_\2', name)
    value = re.sub(r'([a-z0-9])([A-Z])', r'\1_\2', value).lower()
    return '_continue' if value == 'continue' else value

def sdk_function(api):
    match = re.fullmatch(r'(create|read|list|delete|patch)(CoreV1|AppsV1|BatchV1|ResourceV1|SchedulingV1)(.+)', api['api_name'])
    if not match:
        raise ValueError('Unsupported catalog operation')
    return CLIENTS[match[2]], match[1] + '_' + snake(match[3])

def _literal(node, depth=0):
    if depth > 50:
        raise ValueError('Literal nesting limit')
    if isinstance(node, ast.Constant):
        if type(node.value) not in (str, int, float, bool, type(None)):
            raise ValueError('Unsupported literal')
        if isinstance(node.value, float) and not math.isfinite(node.value):
            raise ValueError('Non-finite number')
        return node.value
    if isinstance(node, ast.List):
        return [_literal(x, depth + 1) for x in node.elts]
    if isinstance(node, ast.Dict):
        keys = [_literal(k, depth + 1) for k in node.keys]
        if not all(isinstance(k, str) for k in keys) or len(set(keys)) != len(keys):
            raise ValueError('Invalid or duplicate dictionary key')
        return {k: _literal(v, depth + 1) for k, v in zip(keys, node.values)}
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant):
        v = _literal(node.operand, depth + 1)
        if type(v) in (int, float):
            return -v
    raise ValueError('Only literal arguments are allowed')

def parse_call(text):
    if not isinstance(text, str) or len(text) > 100000:
        raise ValueError('Output size/type')
    text = text.strip()
    fence = re.fullmatch(r'```(?:python)?\s*\n(.*?)\n```', text, re.S)
    if fence:
        text = fence[1].strip()
    if text == 'NO_MATCHING_API':
        return None
    call = ast.parse(text, mode='eval').body
    if (not isinstance(call, ast.Call) or call.args or not isinstance(call.func, ast.Attribute)
            or not isinstance(call.func.value, ast.Name)):
        raise ValueError('Expected one client.method call with keyword arguments')
    names = [k.arg for k in call.keywords]
    if None in names or len(set(names)) != len(names):
        raise ValueError('Duplicate or expanded keyword arguments')
    return call.func.value.id, call.func.attr, {k.arg: _literal(k.value) for k in call.keywords}

def _differences(expected, actual, path=''):
    # Type-aware: False is not interchangeable with 0. Dictionary order is irrelevant.
    if type(expected) is not type(actual):
        return [path or '/']
    if isinstance(expected, dict):
        diffs = [path + '/' + k for k in sorted(set(expected) ^ set(actual))]
        for k in expected.keys() & actual.keys():
            diffs.extend(_differences(expected[k], actual[k], path + '/' + k))
        return diffs
    if isinstance(expected, list):
        if len(expected) != len(actual):
            return [path]
        return [p for i, (x, y) in enumerate(zip(expected, actual))
                for p in _differences(x, y, path + '/' + str(i))]
    return [] if expected == actual else [path or '/']

def score_call(text, answer, apis, retrieved_ids):
    result = {'status':'INVALID_OUTPUT', 'function_correct':False,
              'arguments_correct':False, 'correct_call':False}
    try:
        parsed = parse_call(text)
    except (ValueError, SyntaxError, TypeError, RecursionError, OverflowError):
        return result
    if parsed is None:
        result['status'] = 'NO_MATCHING_API'
        return result
    client, method, actual = parsed
    media = None
    base = client
    for suffix, content_type in MEDIA.items():
        if client.endswith(suffix):
            base, media = client[:-len(suffix)], content_type
            break
    mapping = {sdk_function(api):api for api in apis}
    called = mapping.get((base, method))
    if called is None:
        result['status'] = 'UNKNOWN_FUNCTION'
        return result
    result['selected_api'] = called['api_name']
    result['function_correct'] = called['api_name'] == answer['correct_api']
    if not result['function_correct']:
        result['status'] = 'WRONG_FUNCTION'
        return result
    if called['api_name'] not in retrieved_ids:
        result['status'] = 'OUT_OF_CONTEXT'
        return result
    ref = answer['reference_request']
    expected = {**ref['path_arguments'], **{snake(k):v for k,v in ref['query_arguments'].items()}}
    if ref['body'] is not None:
        expected['body'] = copy.deepcopy(ref['body'])
    actual = copy.deepcopy(actual)
    # Two documented equivalences, fixed before generation: omitted false watch/follow;
    # redundant body.metadata.namespace omitted when the namespace argument already matches.
    for name in ('watch', 'follow'):
        if expected.get(name) is False and name not in actual:
            actual[name] = False
    metadata = actual.get('body', {}).get('metadata') if isinstance(actual.get('body'), dict) else None
    target_metadata = expected.get('body', {}).get('metadata') if isinstance(expected.get('body'), dict) else None
    if (isinstance(metadata, dict) and isinstance(target_metadata, dict)
            and 'namespace' not in metadata and target_metadata.get('namespace') == actual.get('namespace')
            and actual.get('namespace') is not None):
        metadata['namespace'] = actual['namespace']
    differences = _differences(expected, actual)
    if called['http_method'] == 'PATCH':
        if media != ref['headers'].get('Content-Type'):
            differences.append('/patch_content_type')
    elif media is not None:
        differences.append('/unexpected_patch_client')
    result.update(arguments_correct=not differences, correct_call=not differences,
                  status='WRONG_ARGUMENTS' if differences else 'CORRECT_CALL',
                  differing_argument_paths=sorted(differences))
    return result


def _expression(text):
    if not isinstance(text,str) or len(text)>100000:raise ValueError('Output size/type')
    text=text.strip();fence=re.fullmatch(r'```(?:python)?\s*\n(.*?)\n```',text,re.S)
    return ast.parse(fence[1] if fence else text,mode='eval').body


def api_identity(text,registry):
    """Identify a named API without evaluating the expression or its arguments."""
    try:node=_expression(text)
    except (ValueError,SyntaxError,TypeError,RecursionError):return {'identity':'NO_CALL'}
    if not isinstance(node,ast.Call):return {'identity':'NO_CALL'}
    methods=registry['sdk_methods'];lookup={(r['alias'],r['method']):r for r in methods}
    aliases={r['alias'] for r in methods};classes={r['class']:r['alias'] for r in methods}
    alias=None;method=None;form=None
    if isinstance(node.func,ast.Name):
        name=node.func.id
        if name in registry['rest_operations']:
            return {'identity':'KNOWN','operation_id':name,'form':'canonical_rest_operation_id'}
        matches=[r for r in methods if r['method']==name]
        if len(matches)==1:
            return {'identity':'KNOWN',**matches[0],'form':'bare_sdk_method'}
        return {'identity':'UNRESOLVED' if matches else 'UNKNOWN','function_name':name,
                'known_method_name':bool(matches),'form':'bare_name'}
    if isinstance(node.func,ast.Attribute):
        method=node.func.attr;value=node.func.value
        if isinstance(value,ast.Name):
            alias=value.id;form='client_alias'
        elif isinstance(value,ast.Call):
            constructor=value.func
            classname=constructor.id if isinstance(constructor,ast.Name) else constructor.attr if isinstance(constructor,ast.Attribute) else None
            alias=classes.get(classname);form='sdk_constructor'
        if alias is not None:
            for suffix in MEDIA:
                if alias.endswith(suffix):alias=alias[:-len(suffix)];break
            alias=classes.get(alias,alias)
            method_base=method.removesuffix('_with_http_info')
            match=lookup.get((alias,method_base))
            if match:return {'identity':'KNOWN',**match,'form':form}
            known_name=any(r['method']==method_base for r in methods)
            if alias in aliases:return {'identity':'UNKNOWN','alias':alias,'function_name':method}
            return {'identity':'UNRESOLVED' if known_name else 'UNKNOWN','function_name':method,
                    'known_method_name':known_name,'form':'unknown_receiver'}
    return {'identity':'UNRESOLVED','form':'unsupported_call_interface'}


def retrieve(apis, query_texts):
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    vectorizer=TfidfVectorizer(stop_words='english',ngram_range=(1,2))
    matrix=vectorizer.fit_transform([a['description'] for a in apis])
    scores=cosine_similarity(vectorizer.transform(query_texts),matrix)
    order=np.argsort(-scores,axis=1,kind='stable')
    ids=[a['api_name'] for a in apis]
    rankings=[[{'api_name':ids[int(i)],'score':float(row[int(i)])} for i in indices]
              for row,indices in zip(scores,order)]
    return rankings
