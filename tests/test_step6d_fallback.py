"""Focused controlled Step 6D routing checks; no hosted or Ollama calls."""
import json
import threading

import httpx
from fastapi.testclient import TestClient

from services.scorer.base import create_base_app
from services.scorer.ollama import OllamaQwen, OllamaSettings, TRIAL_TAG
from services.tool_layer.hosted import GroqFallback, delay_seconds
from shared.hosted_scoring import HostedCompletionRequest, HostedCompletionResponse
from tests.test_step5_model import request


class Local(OllamaQwen):
    def __init__(self, outputs):
        super().__init__(OllamaSettings())
        self.model = object()
        self.metadata['revision'] = 'ollama:test'
        self.outputs = list(outputs)
        self.calls = 0
        self.schemas = []

    def generate(self, system, payload, cancelled: threading.Event | None = None, *, output_schema=None):
        self.calls += 1
        assert isinstance(output_schema, dict) and 'has_support' in output_schema['properties']
        self.schemas.append(output_schema)
        return self.outputs.pop(0)


class MeasuredLocal(Local):
    def generate(self, system, payload, cancelled=None, *, output_schema=None):
        raw = super().generate(system, payload, cancelled, output_schema=output_schema)
        self.last_metrics = {'prompt_eval_count': 120, 'eval_count': 35}
        return raw


class Hosted:
    enabled = True
    def __init__(self, raw):
        self.raw = raw
        self.calls = 0

    async def complete(self, system, payload):
        self.calls += 1
        assert 'correction' in payload
        return HostedCompletionResponse(raw=self.raw, model='qwen/qwen3.8-27b',
            prompt_tokens=100, completion_tokens=40, latency_ms=20)


def supported():
    return json.dumps({'has_support': True, 'reason': 'E1 reports a specific user pain.',
                       'sources': ['E1'], 'quote': request().evidence[0].quote[:100],
                       'score': 2, 'confidence': .5})


def test_local_success_does_not_call_hosted(monkeypatch):
    monkeypatch.setenv('MODEL_LOAD', 'false')
    local, hosted = Local([supported()]), Hosted(supported())
    with TestClient(create_base_app(local, hosted)) as client:
        response = client.post('/score', json=request().model_dump(mode='json'))
    assert response.status_code == 200 and response.json()['score'] == 2
    assert local.calls == 1 and hosted.calls == 0


def test_corrective_local_retry_does_not_call_hosted(monkeypatch):
    monkeypatch.setenv('MODEL_LOAD', 'false')
    local, hosted = Local(['invalid', supported()]), Hosted(supported())
    with TestClient(create_base_app(local, hosted)) as client:
        response = client.post('/score', json=request().model_dump(mode='json'))
    assert response.status_code == 200 and local.calls == 2 and hosted.calls == 0


def test_local_schema_limits_sources_to_supplied_evidence_without_weakening_validation(monkeypatch):
    monkeypatch.setenv('MODEL_LOAD', 'false')
    local = Local([json.dumps({'has_support': True, 'reason': 'Unknown source.',
        'sources': ['E4'], 'quote': None, 'score': 2, 'confidence': .5}), supported()])
    hosted = Hosted(supported())
    with TestClient(create_base_app(local, hosted)) as client:
        response = client.post('/score', json=request().model_dump(mode='json'))
    assert response.status_code == 200
    assert response.json()['score'] == 2
    assert [item['valid_output'] for item in response.json()['model_attempts']] == [False, True]
    assert all(schema['properties']['sources']['items']['enum'] == ['E1', 'E2', 'E3']
               for schema in local.schemas)
    assert hosted.calls == 0


def test_repeated_unsupported_competition_level_abstains_with_attempts(monkeypatch):
    monkeypatch.setenv('MODEL_LOAD', 'false')
    body = request()
    direct = body.evidence[0].model_copy(update={
        'quote': 'Dictate is an iPhone dictation keyboard that cleans up text on-device.'
    })
    body = body.model_copy(update={
        'dimension': 'competition', 'rubric_version': 'competition@step5.v1',
        'evidence': [direct],
    })
    invalid = json.dumps({'has_support': True, 'reason': 'E1 names a matching keyboard.',
        'sources': ['E1'], 'quote': None, 'score': 3, 'confidence': .5})
    local = Local([invalid, invalid])
    hosted = Hosted(supported())
    with TestClient(create_base_app(local, hosted)) as client:
        response = client.post('/score', json=body.model_dump(mode='json'))
    assert response.status_code == 200
    result = response.json()
    assert result['score'] is None and result['abstained'] is True
    assert result['evidence_ids'] == [] and result['confidence'] == 0
    assert [item['valid_output'] for item in result['model_attempts']] == [False, False]
    assert hosted.calls == 0


def test_local_attempts_include_retry_and_measured_usage(monkeypatch):
    monkeypatch.setenv('MODEL_LOAD', 'false')
    monkeypatch.setenv('M10_INPUT_USD_PER_MILLION', '1')
    monkeypatch.setenv('M10_OUTPUT_USD_PER_MILLION', '2')
    local = MeasuredLocal(['invalid', supported()])
    with TestClient(create_base_app(local, Hosted(supported()))) as client:
        response = client.post('/score', json=request().model_dump(mode='json'))
    assert response.status_code == 200
    attempts = response.json()['model_attempts']
    assert len(attempts) == 2
    assert [item['retry'] for item in attempts] == [False, True]
    assert [item['valid_output'] for item in attempts] == [False, True]
    assert all((item['provider'], item['input_tokens'], item['output_tokens']) ==
               ('ollama', 120, 35) for item in attempts)
    assert all(item['cost_usd'] == .00019 for item in attempts)


def test_two_invalid_local_outputs_use_validated_hosted_result(monkeypatch):
    monkeypatch.setenv('MODEL_LOAD', 'false')
    monkeypatch.setenv('M5_INPUT_USD_PER_MILLION', '2')
    monkeypatch.setenv('M5_OUTPUT_USD_PER_MILLION', '4')
    local, hosted = Local(['invalid', '{}']), Hosted(supported())
    with TestClient(create_base_app(local, hosted)) as client:
        response = client.post('/score', json=request().model_dump(mode='json'))
    assert response.status_code == 200 and local.calls == 2 and hosted.calls == 1
    assert response.json()['model'] == 'qwen/qwen3.8-27b:groq-via-m5'
    attempts = response.json()['model_attempts']
    assert len(attempts) == 3 and attempts[-1]['fallback']
    assert (attempts[-1]['input_tokens'], attempts[-1]['output_tokens']) == (100, 40)
    assert attempts[-1]['cost_usd'] == .00036


def test_unavailable_or_invalid_hosted_fails_closed(monkeypatch):
    monkeypatch.setenv('MODEL_LOAD', 'false')
    for hosted in (Hosted('{}'), None):
        local = Local(['invalid', '{}'])
        if hosted is None:
            monkeypatch.setenv('HOSTED_FALLBACK_ENABLED', 'false')
        with TestClient(create_base_app(local, hosted)) as client:
            response = client.post('/score', json=request().model_dump(mode='json'))
        assert response.status_code == 502 and 'score' not in response.json()


def test_trial_is_opt_in_and_base_default(monkeypatch):
    monkeypatch.delenv('OLLAMA_MODEL_TAG', raising=False)
    monkeypatch.delenv('SCORER_MODEL_VARIANT', raising=False)
    assert OllamaSettings.from_env().tag != TRIAL_TAG
    monkeypatch.setenv('SCORER_MODEL_VARIANT', 'trial')
    assert OllamaSettings.from_env().tag == TRIAL_TAG


def test_m5_paces_after_one_request_and_records_tokens():
    async def respond(request: httpx.Request):
        assert request.url.host == 'api.groq.com'
        body = json.loads(request.content)
        assert body['response_format'] == {'type': 'json_object'}
        return httpx.Response(200, json={'choices':[{'message':{'content':supported()}}],
                                          'usage':{'prompt_tokens':120,'completion_tokens':42}})
    import asyncio
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            provider = GroqFallback(client, enabled=True, key='fixture', max_calls=1)
            req = HostedCompletionRequest(system='Score this supported example carefully.', payload={'dimension':'demand_pain'})
            result = await provider.complete(req)
            assert (result.prompt_tokens,result.completion_tokens) == (120,42)
            try:
                await provider.complete(req)
                assert False
            except Exception as error:
                assert getattr(error,'status_code',None) == 503
    asyncio.run(run())


def test_m5_missing_usage_stays_unavailable():
    import asyncio

    async def respond(_request: httpx.Request):
        return httpx.Response(200, json={'choices': [{'message': {'content': supported()}}]})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            provider = GroqFallback(client, enabled=True, key='fixture', max_calls=1)
            result = await provider.complete(HostedCompletionRequest(
                system='Score this supported example carefully.', payload={}))
            assert result.prompt_tokens is None and result.completion_tokens is None

    asyncio.run(run())


def test_m5_429_daily_quota_is_not_retried():
    import asyncio
    from fastapi import HTTPException

    calls = 0

    async def respond(request: httpx.Request):
        nonlocal calls
        calls += 1
        return httpx.Response(429, text='Tokens per day exhausted',
                              headers={'Retry-After': '36',
                                       'x-ratelimit-reset-requests': '2h19m40.8s'})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            provider = GroqFallback(client, enabled=True, key='fixture', max_calls=2)
            req = HostedCompletionRequest(system='Score this supported example carefully.',
                                          payload={'dimension': 'demand_pain'})
            try:
                await provider.complete(req)
                assert False
            except HTTPException as error:
                assert error.status_code == 503 and error.detail == 'hosted_daily_quota_exhausted'
            assert calls == 1 and provider.daily_exhausted
            assert delay_seconds('2h19m40.8s') == 8380.8

    asyncio.run(run())
