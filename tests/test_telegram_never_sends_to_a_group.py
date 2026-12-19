"""أي بوت مسموح، بس رسالة ماتروحش لجروب أو قناة.

قرار الوالد ١٩ ديسمبر ٢٠٢٦. في تيليجرام: شات الشخص رقم موجب، والجروب/السوبر
جروب/القناة رقم سالب بيبدأ بـ«-»، والقناة العامة ممكن تتكتب «@اسم». الحارس
بيرفض الاتنين قبل أي نداء للشبكة.
"""

import pytest

from app.adapters.telegram import TelegramAdapter, _person_only


class _Response:
    status_code = 200
    content = b"{}"

    def json(self):
        return {"ok": True, "result": {"message_id": 1}}


class _Client:
    def __init__(self):
        self.urls = []

    async def post(self, url, data=None, files=None, json=None):
        self.urls.append(url)
        return _Response()


@pytest.mark.parametrize("destination", ["-1001234567890", "-987654", "@my_channel"])
def test_a_group_or_channel_is_refused(destination):
    with pytest.raises(ValueError):
        _person_only(destination)


@pytest.mark.parametrize("destination", ["0000000000", "12345"])
def test_a_private_chat_passes(destination):
    _person_only(destination)


async def test_a_text_message_to_a_group_never_reaches_the_network():
    client = _Client()
    adapter = TelegramAdapter(credential="123456:TESTTOKEN", client=client)
    with pytest.raises(ValueError):
        await adapter.send_text(recipient_id="-1001234567890", text="أهلا")
    assert client.urls == []


async def test_a_document_to_a_group_never_reaches_the_network():
    client = _Client()
    adapter = TelegramAdapter(credential="123456:TESTTOKEN", client=client)
    with pytest.raises(ValueError):
        await adapter.send_media(
            recipient_id="@channel", kind="document", data=b"<html></html>",
            filename="app.html", mime_type="text/html", caption=None,
        )
    assert client.urls == []


async def test_a_document_to_the_owner_still_goes_out():
    client = _Client()
    adapter = TelegramAdapter(credential="123456:TESTTOKEN", client=client)
    await adapter.send_media(
        recipient_id="0000000000", kind="document", data=b"<html></html>",
        filename="app.html", mime_type="text/html", caption=None,
    )
    assert client.urls and client.urls[0].endswith("/sendDocument")
