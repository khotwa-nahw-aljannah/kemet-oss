"""أكتر من حساب على نفس الجهاز: كل profile ليه خزنته ومفتاحه، وصفر تسريب.

الفكرة إن الفصل مش بالنية: كل profile ليه مجلد، وخزنة، ومفاتيح قنوات ببادئة
خاصة بيه. أي محاولة تقرا بيانات profile تاني بترجع فاضي، ومفيش دالة بتجمع
بينهم.
"""
from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass

from . import localstore

NAME_RE = re.compile(r"^[\w\u0621-\u064A][\w\u0621-\u064A -]{0,30}$")


class ProfileError(ValueError):
    """اسم غير صالح أو محاولة وصول ممنوعة."""


@dataclass(frozen=True)
class Profile:
    name: str
    root: str

    @property
    def dir(self) -> str:
        return os.path.join(self.root, self.name)

    @property
    def vault_path(self) -> str:
        return os.path.join(self.dir, "vault.db")


class Profiles:
    """مدير الحسابات على الجهاز."""

    def __init__(self, root: str) -> None:
        self.root = root
        self.current: str = ""
        os.makedirs(root, exist_ok=True)

    def names(self) -> list[str]:
        if not os.path.isdir(self.root):
            return []
        return sorted(
            name for name in os.listdir(self.root)
            if os.path.isdir(os.path.join(self.root, name))
        )

    def _validate(self, name: str) -> str:
        name = (name or "").strip()
        if not NAME_RE.match(name):
            raise ProfileError(f"اسم غير صالح: {name!r}")
        return name

    def create(self, name: str, passphrase: str) -> Profile:
        name = self._validate(name)
        profile = Profile(name=name, root=self.root)
        if os.path.exists(profile.vault_path):
            raise ProfileError("الاسم ده موجود")
        os.makedirs(profile.dir, exist_ok=True)
        localstore.Vault.create(profile.vault_path, passphrase)
        return profile

    def open(self, name: str, passphrase: str) -> localstore.Vault:
        name = self._validate(name)
        profile = Profile(name=name, root=self.root)
        if not os.path.exists(profile.vault_path):
            raise ProfileError("مفيش profile بالاسم ده")
        vault = localstore.Vault.open(profile.vault_path, passphrase)
        self.current = name
        return vault

    def switch(self, name: str, passphrase: str) -> Profile:
        """التبديل بيفتح الخزنة فعلًا: مفيش تبديل على اسم من غير مفتاح صح."""
        self.open(name, passphrase)
        return Profile(name=name, root=self.root)

    def remove(self, name: str, *, passphrase: str, confirm: bool) -> bool:
        """الحذف محتاج تأكيد صريح وعبارة الخزنة، ومحدود بمجلد فيه خزنة كيميت."""
        name = self._validate(name)
        profile = Profile(name=name, root=self.root)
        if not os.path.isdir(profile.dir):
            return False
        if not confirm:
            raise ProfileError("الحذف محتاج تأكيد صريح")
        if not os.path.exists(profile.vault_path):
            raise ProfileError("المجلد ده مش profile كيميت — مش همسحه")
        localstore.Vault.open(profile.vault_path, passphrase)   # عبارة غلط = رفض
        shutil.rmtree(profile.dir)
        if self.current == name:
            self.current = ""
        return True

    def vault_path_for(self, name: str) -> str:
        return Profile(name=self._validate(name), root=self.root).vault_path


def scoped_key(profile: str, channel: str, handle: str) -> str:
    """مفتاح مربوط بالـprofile والقناة: مفيش تصادم بين حسابين."""
    from .channel_keys import key_for

    name = (profile or "").strip()
    if not NAME_RE.match(name):
        raise ProfileError(f"اسم غير صالح: {profile!r}")
    if "|" in name or ":" in name:
        raise ProfileError("اسم الprofile مش فيه فواصل")
    return f"{name}|{key_for(channel, handle)}"
