"""Integration exercise against a fresh local demo deployment."""
import json
from pathlib import Path
from urllib.request import Request, urlopen

env = dict(line.split('=', 1) for line in Path('.env').read_text().splitlines() if '=' in line)


def post(path, payload, token=None):
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    request = Request('http://localhost:8080/api/v1/' + path, json.dumps(payload).encode(), headers)
    with urlopen(request, timeout=10) as response:
        return json.load(response)


auth = post('auth/login', {'email': env['BOOTSTRAP_ADMIN_EMAIL'],
                           'password': env['BOOTSTRAP_ADMIN_PASSWORD']})
for question in ['monthly revenue', 'revenue by region', 'top products',
                 'customer segments', 'total revenue']:
    result = post('query', {'question': question}, auth['access_token'])
    assert result['row_count'] > 0, question
    print(result['query_key'], result['row_count'])
