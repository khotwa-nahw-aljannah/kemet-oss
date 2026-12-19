"""تحويل الفويس نوت لنص، بقيد خصوصية صريح.

القيد اللي بيحكم الملف: التحويل المجاني على السحابة بيستخدم الطلبات لتحسين
منتجات المزوّد. فالصوت اللي فيه كلام شخصي **مش بيطلع** للتحويل السحابي:
بيتحوّل محليًا لو فيه محرك محلي، وإلا بنرفض ونقول السبب.

اللي بيطلع للمزوّد في الحالة العادية: الصوت + اللغة + المدة. مفيش اسم ملف،
ولا معرّف مستخدم، ولا نص مصاحب، ولا تاريخ.
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass

# قياس المدة: بيفضل None لحد ما حد يوصّل أداة قياس (probe_with)، والقرار
# بيرفض الملف اللي مش مقيس بدل ما ياخد رقم من المستدعي.
_probe_seconds = None

# d14-11: مصدر واحد للحقيقة. app/config.py بيقرا القيمتين دول كافتراضي
# لـstt_max_bytes/stt_max_seconds، فمفيش قاعدتين بقيمتين لنفس الحد.
MAX_SECONDS = 180
MAX_BYTES = 4 * 1024 * 1024         # حد الملف قبل أي إرسال


@dataclass(frozen=True)
class AudioJob:
    path: str
    seconds: float
    personal: bool = True          # الافتراضي: صوت شخصي. الإرسال محتاج موافقة صريحة
    language: str = "ar"
    consented: bool = False        # «أيوه» من صاحب الصوت قبل أي إرسال لبرّه


@dataclass(frozen=True)
class Decision:
    allowed: bool
    where: str          # local | remote | refuse
    reason: str


def local_engine_available() -> bool:
    """محرك تحويل محلي؟

    مصدرين: مكتبة faster_whisper لو متسطّبة، أو whisper.cpp بتنفيذي وموديل
    محددين بالبيئة (KEMET_LOCAL_STT_BIN وKEMET_LOCAL_STT_MODEL). الاتنين
    مجانيين، والفحص مش بيفترض وجود حاجة مش موجودة.
    """
    import importlib.util
    import os

    try:
        if importlib.util.find_spec("faster_whisper") is not None:
            return True
    except Exception:  # noqa: BLE001
        pass

    # سيرفر مقيم على localhost: الموديل محمّل مرة واحدة، مفيش إرسال لبرّه.
    if (os.environ.get("KEMET_LOCAL_STT_SERVER") or "").strip():
        return True

    binary = (os.environ.get("KEMET_LOCAL_STT_BIN") or "").strip()
    model = (os.environ.get("KEMET_LOCAL_STT_MODEL") or "").strip()
    if not binary or not model:
        return False
    if not (os.path.isfile(binary) and os.access(binary, os.X_OK)):
        return False
    return os.path.isfile(model) and os.path.getsize(model) > 0


def metadata_to_send(job: AudioJob) -> dict:
    """الحد الأدنى: مفيش اسم ملف ولا معرّف ولا نص."""
    return {"language": job.language, "seconds": round(float(job.seconds), 1)}


def _ogg_seconds(path: str) -> float:
    """مدة ملف Ogg Opus من آخر صفحة (granule position / 48000)."""
    try:
        with open(path, "rb") as handle:
            data = handle.read(1024 * 1024)
    except OSError:
        return 0.0
    if not data.startswith(b"OggS"):
        return 0.0
    index = data.rfind(b"OggS")
    if index < 0 or index + 14 > len(data):
        return 0.0
    granule = int.from_bytes(data[index + 6 : index + 14], "little", signed=True)
    if granule <= 0:
        return 0.0
    return granule / 48000.0


def measured_seconds(job: AudioJob, *, probe=None) -> float:
    """المدة الحقيقية من الملف، مش رقم المستدعي.

    لو مفيش طريقة نقيس بيها، بنرجّع الرقم المعلن بس بنعلّم إنه مش مقيس،
    والقرار بيترفض بعدها بدل ما يعدّي على كلام المستدعي.
    """
    try:
        size = os.path.getsize(job.path)
    except OSError:
        return 0.0
    if size <= 0:
        return 0.0
    # الأول: قراءة مدة الملف من الهيدر بتاعه نفسه (Ogg Opus)، من غير أي أداة
    # خارجية. ده اللي بيخلي القرار شغّال من غير توصيل يدوي.
    from_file = _ogg_seconds(job.path)
    if from_file:
        return from_file

    probe = probe or globals().get("_probe_seconds")
    if probe is not None:
        try:
            measured = float(probe(job.path))
        except Exception:  # noqa: BLE001
            return 0.0
        return measured if measured > 0 else 0.0
    return 0.0


def probe_with(ffprobe: str = "ffprobe"):
    """قياس المدة بأداة خارجية؛ النتيجة بتتحفظ للاستخدام في measured_seconds."""
    import subprocess

    def probe(path: str) -> float:
        out = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", path],
            capture_output=True, text=True, timeout=10, check=False)
        return float((out.stdout or "").strip() or 0)

    globals()["_probe_seconds"] = probe
    return probe


def decide(job: AudioJob, *, local: bool | None = None, probe=None) -> Decision:
    # الملف الأول: ملف مش موجود أو فاضي مالوش مدة نقارنها بحد.
    try:
        size = os.path.getsize(job.path)
    except OSError:
        return Decision(False, "refuse", "الملف مش موجود — مش هحكم على حاجة مش شايفها")
    if size <= 0:
        return Decision(False, "refuse", "الملف فاضي")
    if size > MAX_BYTES:
        return Decision(False, "refuse", "حجم الملف أكبر من المسموح")

    seconds = measured_seconds(job, probe=probe)  # الملف هو المصدر، مش رقم المستدعي
    if isinstance(seconds, float) and (math.isnan(seconds) or math.isinf(seconds)):
        return Decision(False, "refuse", "مدة الملف مش معروفة")
    if seconds <= 0:
        return Decision(False, "refuse", "مدة الملف مش مقاسة — مش هعدّيها بالتخمين")
    if seconds > MAX_SECONDS:
        return Decision(False, "refuse", f"أطول من {MAX_SECONDS} ثانية")
    if local is None:
        local = local_engine_available()
    if job.personal:
        if local:
            return Decision(True, "local", "كلام شخصي — بيتحوّل على الجهاز")
        return Decision(
            False, "refuse",
            "الصوت فيه كلام شخصي، والتحويل السحابي المجاني بيستخدم الطلبات "
            "لتحسين منتجات المزوّد — مش هبعته",
        )
    if not job.consented:
        return Decision(
            False, "refuse",
            "الصوت مش بيطلع لبرّه من غير موافقة صريحة من صاحب الصوت — "
            "قول «أيوه ابعت» الأول",
        )
    return Decision(True, "remote", "بيتبعت الصوت واللغة والمدة بس، بموافقة صريحة")


def consent_line(job: AudioJob) -> str:
    """اللي بيتقال للمستخدم قبل ما يبعت أي صوت."""
    if not job.consented:
        return ("الصوت ده مش بيطلع لأي خدمة خارجية غير لما تقولي «أيوه ابعت». "
                "لو عندك محرك تحويل على الجهاز، التحويل بيحصل عنده.")
    if job.personal:
        return ("الصوت ده هيتحوّل على جهازك. لو الجهاز مفيهوش محرك تحويل، "
                "مش هبعته للسحابة لأن فيه كلام شخصي.")
    return ("هحوّل الصوت على خدمة مجانية. بيتبعت الصوت واللغة والمدة بس — "
            "من غير اسم ملف ولا أي بيانات عنك. الخدمة المجانية ممكن تستخدم "
            "الطلبات لتحسين منتجاتها.")


def caption(text: str, decision: Decision) -> str:
    """الكابشن بيقول الحقيقة عن مكان التحويل."""
    where = {"local": "اتحوّل على جهازك", "remote": "اتحوّل على خدمة مجانية"}.get(
        decision.where, "ما تحوّلش")
    body = (text or "").strip()
    if not body:
        return "الصوت ما طلعش منه كلام مفهوم."
    return f"{body}\n\n({where})"


def limits() -> dict[str, str]:
    return {
        "free_tier": "الخدمة المجانية ممكن تستخدم الطلبات لتحسين منتجاتها، "
                     "فالصوت الشخصي مش بيتبعت لها.",
        "metadata": "بيتبعت الصوت واللغة والمدة بس: مفيش اسم ملف ولا معرّف ولا تاريخ.",
        "local": "التحويل المحلي محتاج محرك على الجهاز (faster-whisper)، "
                 "ولو مش موجود بنرفض الشخصي بدل ما نخرقه.",
        "consent": "أي إرسال لبرّه محتاج consented=True، والافتراضي إن الصوت شخصي.",
    }
