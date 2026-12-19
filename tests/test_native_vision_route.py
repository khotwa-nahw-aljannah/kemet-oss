"""المسار الأصلي لقراءة الصور: سؤال بالإنجليزي، وصف إنجليزي، إجابة عربية.

قياس حي ١٨ ديسمبر ٢٠٢٦ على الإنتاج: Moondream عبر Workers AI بيرد صح
وبسرعة على سؤال إنجليزي ("red" في ٣٧٥ مللي، "The red shape is a circle."
في ٣٤٠ مللي)، وبيكرّر السؤال العربي كأنه إجابة. فالاختبارات دي بتثبت إن
السؤال اللي بيروح للموديل إنجليزي، والإجابة اللي بتوصل للطالب عربية، وإن
المسار بيتخطى بأمان لما الترجمة تقع.
"""

import base64
import io
import json

import httpx
from PIL import Image, ImageDraw

from app import model_registry, vision, vision_language


def _fixture(kind):
    image = Image.new('RGB', (320, 240), 'white')
    pen = ImageDraw.Draw(image)
    if kind == 'graph':
        pen.line((35, 195, 285, 195), fill='black', width=3)
        pen.rectangle((65, 120, 110, 192), fill='blue')
        pen.rectangle((180, 30, 225, 192), fill='red')
    else:
        pen.ellipse((30, 55, 130, 170), fill='red')
        pen.rectangle((185, 55, 280, 170), fill='blue')
    out = io.BytesIO()
    image.save(out, format='PNG')
    return out.getvalue()


def _cloudflare_only(monkeypatch):
    from app import providers

    monkeypatch.setattr(providers, 'cloudflare_account_id', lambda: 'test-account')
    monkeypatch.setenv('CLOUDFLARE_API_TOKEN', 'fake-test-only')
    cloudflare = next(entry for entry in model_registry.ENTRIES if entry.key == 'cloudflare')
    monkeypatch.setattr(model_registry, 'ENTRIES', [cloudflare])
    return cloudflare


def _mock_native(monkeypatch, handler):
    _cloudflare_only(monkeypatch)
    build = vision.build_client_for_route
    monkeypatch.setattr(vision, 'build_client_for_route',
                        lambda route: build(route, transport=httpx.MockTransport(handler)))


async def test_the_native_route_asks_in_english_and_answers_in_arabic(monkeypatch):
    seen = {}

    def handler(request):
        assert request.method == 'POST'
        assert request.url.path == (
            '/client/v4/accounts/test-account/ai/run/@cf/moondream/moondream3.1-9B-A2B')
        payload = json.loads(request.content)
        seen['question'] = payload['question']
        assert payload['task'] == 'query' and payload['stream'] is False
        assert payload['reasoning'] is False
        assert 0 < payload['max_tokens'] <= 400
        assert payload['image'].startswith('data:image/png;base64,')
        return httpx.Response(200, json={
            'success': True,
            'result': {'result': {'answer': 'red', 'finish_reason': 'stop'},
                       'usage': {'prompt_tokens': 12}},
        })

    async def _english(question, **kw):
        return 'Which bar in this chart is the tallest? Answer with its colour.'

    async def _arabic(question, observation, **kw):
        assert observation == 'red'
        assert question == 'أنهي عمود أطول؟ قولي لونه.'
        return 'العمود الأحمر هو الأطول.'

    monkeypatch.setattr(vision_language, 'english_question', _english)
    monkeypatch.setattr(vision_language, 'arabic_answer', _arabic)
    _mock_native(monkeypatch, handler)

    value, errors = await vision.read_text('أنهي عمود أطول؟ قولي لونه.',
                                           [('image/png', _fixture('graph'))])

    assert value == 'العمود الأحمر هو الأطول.' and not errors, errors
    assert seen['question'].startswith('Which bar'), seen


async def test_a_failed_translation_skips_the_native_route_and_uses_the_next_one(monkeypatch):
    """مفيش سؤال إنجليزي؟ مابنطلبش من موديل الرؤية عربي، بنروح للمسار اللي بعده."""
    from app.model_registry import Entry

    cloudflare = _cloudflare_only(monkeypatch)
    gemini = Entry('gemini', 'Gemini', 'مجاني', needs_key=True, verified=True,
                   env='KEMET_GEMINI_KEY',
                   base_url='https://example.invalid/v1beta/openai/',
                   model='gemini-4-hydrogen')
    monkeypatch.setenv('KEMET_GEMINI_KEY', 'k')
    monkeypatch.setattr(model_registry, 'ENTRIES', [cloudflare, gemini])

    calls = []

    def handler(request):
        calls.append(request.url.path)
        raise AssertionError('مايصحش نكلم موديل الرؤية من غير سؤال إنجليزي')

    build = vision.build_client_for_route
    monkeypatch.setattr(vision, 'build_client_for_route',
                        lambda route: build(route, transport=httpx.MockTransport(handler)))

    async def _no_english(question, **kw):
        return ''

    class _Chat:
        async def stream(self, messages):
            yield 'الشكل الأحمر دايرة.'

    original = vision.build_client_for_route

    def _router(route):
        if route.get('protocol') == 'workers-ai-image':
            return original(route)
        return _Chat()

    monkeypatch.setattr(vision_language, 'english_question', _no_english)
    monkeypatch.setattr(vision, 'build_client_for_route', _router)

    value, errors = await vision.read_text('الشكل الأحمر دايرة ولا مربع؟',
                                           [('image/png', _fixture('diagram'))])

    assert value == 'الشكل الأحمر دايرة.' and not errors, errors
    assert not calls, 'المسار الأصلي اتنادى من غير ترجمة'


async def test_native_vision_does_not_read_text_generation_fields(monkeypatch):
    """`response` حقل موديلات النص، مش Moondream: مانقراهوش، وبنسمّي اللي لقيناه."""

    def handler(request):
        return httpx.Response(200, json={'success': True,
                                         'result': {'response': 'red'}})

    async def _english(question, **kw):
        return 'Which bar is tallest?'

    monkeypatch.setattr(vision_language, 'english_question', _english)
    _mock_native(monkeypatch, handler)

    value, errors = await vision.read_text('أنهي عمود أطول؟',
                                           [('image/png', _fixture('graph'))])

    assert not value
    assert any('response' in error for error in errors), errors


async def test_a_cut_off_native_answer_is_not_an_answer(monkeypatch):
    def handler(request):
        return httpx.Response(200, json={'success': True, 'result': {'result': {
            'answer': 'العمود', 'finish_reason': 'length'}}})

    async def _english(question, **kw):
        return 'Which bar is tallest?'

    monkeypatch.setattr(vision_language, 'english_question', _english)
    _mock_native(monkeypatch, handler)

    value, errors = await vision.read_text('أنهي عمود أطول؟',
                                           [('image/png', _fixture('graph'))])

    assert not value and any('incomplete' in error for error in errors), errors


def test_an_image_with_no_text_says_the_image_itself_goes_to_the_model(monkeypatch):
    from app import api

    monkeypatch.setattr(model_registry, 'ENTRIES', [])
    assert 'مش هبعت' in api._unreadable_note('graph.png', 'image')

    entry = model_registry.Entry('gemini', 'Gemini', 'مجاني', needs_key=True,
                                 verified=True, env='KEMET_GEMINI_KEY',
                                 base_url='https://example.invalid/v1beta/openai/',
                                 model='gemini-4-hydrogen')
    monkeypatch.setattr(model_registry, 'ENTRIES', [entry])
    monkeypatch.setenv('KEMET_GEMINI_KEY', 'k')
    note = api._unreadable_note('graph.png', 'image')

    assert 'هبعت الصورة نفسها' in note and 'مش هبعت' not in note
    # ملف مش صورة يفضل يقول الحقيقة: مفيش حاجة بتتبعت.
    assert 'مش هبعت' in api._unreadable_note('sheet.xlsx', 'xlsx')
