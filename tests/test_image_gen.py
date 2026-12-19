"""Free image generation: detection, prompt writing, and the fallback chain.

No network and no database here. Every provider call goes through an
httpx.MockTransport, so the tests say what happens when a provider is
refused, full or unreachable, which is the part that actually breaks.
"""

import base64
import json
import logging

import httpx
import pytest

from app import image_gen

from tests.test_brain_drafting import (  # noqa: F401  (fixtures)
    brain_settings,
    db_session,
    identities,
)

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 32
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in (
        image_gen.ENV_SWITCH,
        image_gen.ENV_PROVIDER,
        image_gen.ENV_CF_ACCOUNT,
        image_gen.ENV_CF_TOKEN,
        image_gen.ENV_CF_MODEL,
        image_gen.ENV_GEMINI_KEY,
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(image_gen, "POLLINATIONS_RETRY_SECONDS", 0)


class FakeBrain:
    def __init__(self, answer: str):
        self.answer = answer
        self.calls = 0

    async def complete(self, messages):
        self.calls += 1
        return self.answer


def test_a_request_for_a_picture_is_recognised():
    assert image_gen.looks_like_image_request("اعملي صورة مسجد على النيل")
    assert image_gen.looks_like_image_request("ارسملي بوستر للقناة")
    assert image_gen.looks_like_image_request("ولّد خلفية هادئة")
    assert image_gen.looks_like_image_request("generate an image of a red bicycle")


def test_a_picture_that_already_exists_is_not_a_request():
    assert not image_gen.looks_like_image_request("بعتلك صورة")
    assert not image_gen.looks_like_image_request("شفت الصورة اللي بعتها؟")
    assert not image_gen.looks_like_image_request("تمام")
    assert not image_gen.looks_like_image_request("")


def test_the_switch_is_off_until_it_is_turned_on(monkeypatch):
    assert not image_gen.enabled()
    monkeypatch.setenv(image_gen.ENV_SWITCH, "on")
    assert image_gen.enabled()


def test_a_spec_survives_code_fences_and_extra_text():
    answer = (
        "Sure:\n```json\n"
        '{"prompt_en": "A small white mosque on the Nile at night, crescent '
        'moon, warm lantern light reflecting on still water, 35mm, f/2.8", '
        '"caption_ar": "مسجد صغير على النيل بالليل"}\n```'
    )
    spec = image_gen._parse_spec(answer)
    assert spec is not None
    assert spec.source == "model"
    assert spec.prompt_en.startswith("A small white mosque")
    assert spec.caption_ar == "مسجد صغير على النيل بالليل"


def test_a_broken_spec_is_refused_instead_of_guessed():
    assert image_gen._parse_spec("") is None
    assert image_gen._parse_spec("I cannot help with that.") is None
    assert image_gen._parse_spec('{"prompt_en": "cat"}') is None


@pytest.mark.asyncio
async def test_without_a_brain_the_owners_own_words_still_work():
    """Measured: raw Arabic to an English model drew the wrong picture 11
    times out of 12. The glossary is the fallback that fixes that."""
    spec = await image_gen.build_spec("صورة قطة نايمة في الشمس")
    assert spec.source == "glossary"
    assert "cat" in spec.prompt_en
    assert "قطة" in spec.caption_ar


@pytest.mark.asyncio
async def test_a_request_nobody_understood_asks_instead_of_guessing():
    """Raw Arabic measured 1 right picture in 12. A guess on a religious
    channel is worse than a question, so it asks for two clear words."""
    with pytest.raises(image_gen.ImageRefused) as caught:
        await image_gen.build_spec("حاجة غريبة خالص مش موجودة")
    assert "اكتبلي" in caught.value.reason_ar


def test_short_words_only_match_whole_words():
    """سماء must not read as ماء, سعيد must not read as عيد."""
    assert image_gen._glossary_prompt("صورة سماء فيها نجوم")[1] == ["نجوم", "سماء"]
    assert "عيد" not in image_gen._glossary_prompt("واحد سعيد في الشارع")[1]
    assert image_gen._glossary_prompt("صورة وزير")[1] == []


def test_the_definite_article_still_matches_a_short_word():
    """الشمس is still شمس, while سماء stays sky and never water."""
    assert "شمس" in image_gen._glossary_prompt("صورة قطة نايمة في الشمس")[1]
    assert "ماء" not in image_gen._glossary_prompt("صورة سماء فيها نجوم")[1]


def test_the_channel_vocabulary_is_understood():
    prompt, matched = image_gen._glossary_prompt(
        "اعمل خلفية للريلز فيها جنة فيها أنهار وفواكه"
    )
    assert "garden" in prompt and "rivers" in prompt and "fruit" in prompt
    assert "جنة" in matched


def test_reel_words_ask_for_a_vertical_picture():
    assert image_gen.vertical_requested("اعمل صورة مسجد للريلز")
    assert not image_gen.vertical_requested("اعمل صورة مسجد")


@pytest.mark.asyncio
async def test_a_prophet_is_never_drawn():
    with pytest.raises(image_gen.ImageRefused) as caught:
        await image_gen.build_spec("ارسملي صورة النبي")
    assert "الأنبياء" in caught.value.reason_ar


def test_the_glossary_reads_the_owner_vocabulary():
    prompt, matched = image_gen._glossary_prompt(
        "اعمل صورة كوباية شاي بالنعناع على ترابيزة خشب"
    )
    assert "tea" in prompt
    assert "wooden table" in prompt
    assert "شاي" in matched


def test_the_glossary_says_nothing_when_it_recognises_nothing():
    prompt, matched = image_gen._glossary_prompt("كلام مش مفهوم")
    assert prompt == ""
    assert matched == []


@pytest.mark.asyncio
async def test_a_request_for_written_arabic_says_the_letters_are_missing():
    spec = await image_gen.build_spec("اعمل صورة مسجد واكتب عليها آية")
    assert "بعرف أكتب عربي" in spec.caption_ar


@pytest.mark.asyncio
async def test_the_brain_writes_the_english_prompt():
    brain = FakeBrain(
        json.dumps(
            {
                "prompt_en": (
                    "A tabby cat asleep on a red prayer rug in a sunlit room, "
                    "warm afternoon light through a window, dust in the air, "
                    "35mm lens, shallow depth of field, fine fur detail"
                ),
                "caption_ar": "قطة نايمة على سجادة حمرا",
            }
        )
    )
    spec = await image_gen.build_spec("صورة قطة نايمة على سجادة حمرا", client=brain)
    assert brain.calls == 1
    assert spec.source == "model"
    assert "prayer rug" in spec.prompt_en


def test_the_chain_prefers_workers_ai_when_it_has_a_token(monkeypatch):
    assert image_gen.providers() == ["pollinations"]
    monkeypatch.setenv(image_gen.ENV_CF_ACCOUNT, "abc123")
    monkeypatch.setenv(image_gen.ENV_CF_TOKEN, "token")
    assert image_gen.providers() == ["workers_ai", "pollinations"]


@pytest.mark.asyncio
async def test_asking_for_gemini_without_a_key_gives_nothing(monkeypatch):
    monkeypatch.setenv(image_gen.ENV_PROVIDER, "gemini")
    assert image_gen.providers() == []
    with pytest.raises(image_gen.ImageUnavailable):
        await image_gen.generate("a cat")


@pytest.mark.asyncio
async def test_a_reel_request_is_drawn_at_a_reel_shape(monkeypatch):
    """flux-1-schnell only draws square; the reel model takes a canvas,
    so a reel request must reach it with a real width and height."""
    monkeypatch.setenv(image_gen.ENV_CF_ACCOUNT, "abc123")
    monkeypatch.setenv(image_gen.ENV_CF_TOKEN, "token")
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["body"] = request.content
        return httpx.Response(
            200,
            json={
                "success": True,
                "result": {"image": __import__("base64").b64encode(JPEG).decode()},
            },
            headers={"content-type": "application/json"},
        )

    image, spec = await image_gen.generate_for_text(
        "اعمل خلفية طولية للريلز فيها فانوس",
        transport=httpx.MockTransport(handler),
    )
    assert "flux-2-klein-4b" in seen["path"]
    assert b"width" in seen["body"] and b"1344" in seen["body"]
    assert image.provider == "workers_ai_reel"
    assert image.width < image.height
    assert "للريلز" in spec.caption_ar


@pytest.mark.asyncio
async def test_a_square_request_never_asks_the_reel_model(monkeypatch):
    monkeypatch.setenv(image_gen.ENV_CF_ACCOUNT, "abc123")
    monkeypatch.setenv(image_gen.ENV_CF_TOKEN, "token")
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        return httpx.Response(
            200,
            json={
                "success": True,
                "result": {"image": __import__("base64").b64encode(JPEG).decode()},
            },
            headers={"content-type": "application/json"},
        )

    image, _ = await image_gen.generate_for_text(
        "صورة قطة نايمة في الشمس",
        transport=httpx.MockTransport(handler),
    )
    assert all("klein" not in path for path in seen)
    assert image.provider == "workers_ai"


@pytest.mark.asyncio
async def test_a_reel_falls_back_to_a_framed_square(monkeypatch):
    """If the reel model refuses, the square draw still becomes a reel."""
    monkeypatch.setenv(image_gen.ENV_CF_ACCOUNT, "abc123")
    monkeypatch.setenv(image_gen.ENV_CF_TOKEN, "token")

    def handler(request: httpx.Request) -> httpx.Response:
        if "klein" in request.url.path:
            return httpx.Response(400, text='{"success":false}')
        return httpx.Response(
            200,
            json={
                "success": True,
                "result": {"image": __import__("base64").b64encode(JPEG).decode()},
            },
            headers={"content-type": "application/json"},
        )

    monkeypatch.setattr(image_gen, "make_vertical", lambda data, mime: (data, mime))
    image, _ = await image_gen.generate_for_text(
        "اعمل صورة مسجد للريلز", transport=httpx.MockTransport(handler)
    )
    assert image.provider == "workers_ai"
    assert image.height >= image.width


@pytest.mark.asyncio
async def test_workers_ai_reads_the_base64_answer(monkeypatch):
    monkeypatch.setenv(image_gen.ENV_CF_ACCOUNT, "abc123")
    monkeypatch.setenv(image_gen.ENV_CF_TOKEN, "token")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith(
            "/ai/run/@cf/black-forest-labs/flux-1-schnell"
        )
        body = json.loads(request.content)
        assert body["prompt"] == "a small mosque on the Nile"
        return httpx.Response(
            200,
            json={
                "success": True,
                "result": {"image": __import__("base64").b64encode(JPEG).decode()},
            },
            headers={"content-type": "application/json"},
        )

    image = await image_gen._workers_ai(
        "a small mosque on the Nile",
        size=1024,
        transport=httpx.MockTransport(handler),
    )
    assert image.provider == "workers_ai"
    assert image.mime_type == "image/jpeg"
    assert image.data == JPEG


@pytest.mark.asyncio
async def test_a_refused_workers_ai_falls_through_to_pollinations(monkeypatch):
    monkeypatch.setenv(image_gen.ENV_CF_ACCOUNT, "abc123")
    monkeypatch.setenv(image_gen.ENV_CF_TOKEN, "token")

    def handler(request: httpx.Request) -> httpx.Response:
        if "api.cloudflare.com" in request.url.host:
            return httpx.Response(403, text='{"success":false}')
        return httpx.Response(200, content=JPEG, headers={"content-type": "image/jpeg"})

    image = await image_gen.generate(
        "a small mosque on the Nile", transport=httpx.MockTransport(handler)
    )
    assert image.provider == "pollinations"
    assert image.width <= image_gen.POLLINATIONS_MAX_SIDE


@pytest.mark.asyncio
async def test_the_free_path_waits_once_when_it_is_asked_to_slow_down():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        if len(seen) == 1:
            return httpx.Response(402, json={"error": {"code": "FREE_LIMIT"}})
        return httpx.Response(200, content=JPEG, headers={"content-type": "image/jpeg"})

    image = await image_gen.generate(
        "a small mosque on the Nile", transport=httpx.MockTransport(handler)
    )
    assert len(seen) == 2
    assert image.provider == "pollinations"


@pytest.mark.asyncio
async def test_when_every_provider_refuses_the_error_says_which_and_why():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="The Classic API is at its limit")

    with pytest.raises(image_gen.ImageUnavailable) as caught:
        await image_gen.generate(
            "a small mosque", transport=httpx.MockTransport(handler)
        )
    message = str(caught.value)
    assert "pollinations" in message
    assert "503" in message


def test_status_says_what_free_means_without_leaking_a_secret(monkeypatch):
    monkeypatch.setenv(image_gen.ENV_CF_ACCOUNT, "abc123")
    monkeypatch.setenv(image_gen.ENV_CF_TOKEN, "super-secret-token")
    described = image_gen.status()
    assert described["workers_ai_configured"] is True
    assert "super-secret-token" not in json.dumps(described)
    assert "Arabic text inside the image" in described["cannot"]


async def test_the_image_draft_hands_the_prompt_writer_a_real_client(
    db_session, identities, monkeypatch
):
    """The draft path once passed the bound method, so the caption was blind.

    A stub that records what it was given, because "the picture came back"
    hides a prompt writer that never ran.
    """
    from app.brain.drafting import BrainService

    seen = {}

    class _Client:
        async def complete(self, messages):  # pragma: no cover - shape only
            return "{}"

    class _Generated:
        data = b"\xff\xd8\xff\xd9"
        mime_type = "image/jpeg"
        provider = "pollinations"
        width = 768
        height = 768

    async def fake_generate_for_text(text, *, client=None, **_kwargs):
        seen["client"] = client
        return _Generated(), image_gen.ImageSpec(
            prompt_en="a mosque", caption_ar="\u062c\u0627\u0645\u0639", source="model"
        )

    monkeypatch.setattr(image_gen, "generate_for_text", fake_generate_for_text)

    service = BrainService(db_session, settings=brain_settings(), client=_Client())
    await service._image_draft(
        owner_id=identities["owner_id"],
        connector_account_id=identities["account_id"],
        recipient_id=identities["recipient_id"],
        provider="telegram",
        text_body="\u0627\u0631\u0633\u0645 \u062c\u0627\u0645\u0639 \u0635\u063a\u064a\u0631 \u0639\u0644\u0649 \u0627\u0644\u0646\u064a\u0644 \u0628\u0627\u0644\u0644\u064a\u0644",
        idempotency_key="image:test:1",
    )

    assert hasattr(seen["client"], "complete")
    assert not callable(getattr(seen["client"], "__self__", None))


@pytest.mark.asyncio
async def test_workers_ai_is_sent_only_the_fields_its_model_declares(monkeypatch):
    """flux-1-schnell refuses any field it does not declare.

    The live deployment answered 400 "Additional or unevaluated properties
    '/seed' at '/'" and fell through to the watermarked free path, so the
    picture he got was not the one Workers AI would have drawn.
    """
    monkeypatch.setenv(image_gen.ENV_CF_ACCOUNT, "abc123")
    monkeypatch.setenv(image_gen.ENV_CF_TOKEN, "token")
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={"success": True, "result": {"image": base64.b64encode(JPEG).decode()}},
            headers={"content-type": "application/json"},
        )

    image = await image_gen._workers_ai(
        "a flamingo at dawn", size=1024, transport=httpx.MockTransport(handler)
    )

    assert set(seen) == {"prompt", "steps"}
    assert image.provider == "workers_ai"


@pytest.mark.asyncio
async def test_the_provider_that_served_is_logged(monkeypatch, caplog):
    """Without this line nobody can tell which provider drew the image."""
    monkeypatch.setenv(image_gen.ENV_CF_ACCOUNT, "abc123")
    monkeypatch.setenv(image_gen.ENV_CF_TOKEN, "token")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"success": True, "result": {"image": base64.b64encode(JPEG).decode()}},
            headers={"content-type": "application/json"},
        )

    with caplog.at_level(logging.INFO, logger="app.image_gen"):
        image = await image_gen.generate(
            "a flamingo at dawn", transport=httpx.MockTransport(handler)
        )

    assert image.provider == "workers_ai"
    assert "image drawn by workers_ai" in caplog.text


@pytest.mark.asyncio
async def test_a_schema_that_refuses_steps_is_retried_with_the_prompt_alone(monkeypatch):
    """The 400 names the property it refused; the draw is not lost to it."""
    monkeypatch.setenv(image_gen.ENV_CF_ACCOUNT, "abc123")
    monkeypatch.setenv(image_gen.ENV_CF_TOKEN, "token")
    bodies: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        bodies.append(body)
        if "steps" in body:
            return httpx.Response(
                400,
                text="Additional or unevaluated properties '/steps' at '/' not allowed",
            )
        return httpx.Response(
            200,
            json={"success": True, "result": {"image": base64.b64encode(JPEG).decode()}},
            headers={"content-type": "application/json"},
        )

    image = await image_gen._workers_ai(
        "a flamingo at dawn", size=1024, transport=httpx.MockTransport(handler)
    )

    assert [set(body) for body in bodies] == [{"prompt", "steps"}, {"prompt"}]
    assert image.provider == "workers_ai"


@pytest.mark.asyncio
async def test_the_refusal_wording_is_matched_without_regard_to_case(monkeypatch):
    monkeypatch.setenv(image_gen.ENV_CF_ACCOUNT, "abc123")
    monkeypatch.setenv(image_gen.ENV_CF_TOKEN, "token")
    bodies: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        bodies.append(body)
        if "steps" in body:
            return httpx.Response(400, text="Unevaluated Properties '/steps'")
        return httpx.Response(
            200,
            json={"success": True, "result": {"image": base64.b64encode(JPEG).decode()}},
            headers={"content-type": "application/json"},
        )

    await image_gen._workers_ai(
        "a flamingo at dawn", size=1024, transport=httpx.MockTransport(handler)
    )
    assert [set(body) for body in bodies] == [{"prompt", "steps"}, {"prompt"}]


@pytest.mark.asyncio
async def test_any_other_refusal_is_not_retried(monkeypatch):
    monkeypatch.setenv(image_gen.ENV_CF_ACCOUNT, "abc123")
    monkeypatch.setenv(image_gen.ENV_CF_TOKEN, "token")
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(401, text="bad token")

    with pytest.raises(image_gen.ImageUnavailable):
        await image_gen._workers_ai(
            "a flamingo", size=1024, transport=httpx.MockTransport(handler)
        )
    assert len(calls) == 1


def test_the_selftest_script_exists_and_forces_the_provider_it_is_given():
    """The draw from the container is how we learn which provider served."""
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "scripts" / "image_selftest.py"
    assert path.exists()
    spec = importlib.util.spec_from_file_location("image_selftest", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert callable(module.main)
    assert "--provider" in path.read_text(encoding="utf-8")
