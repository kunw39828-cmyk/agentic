"""解析路书修改指令：换成 / 不要 / 加上。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class ModificationRequest:
    must_visit: list[str] = field(default_factory=list)
    must_exclude: list[str] = field(default_factory=list)
    raw: str = ""


_REPLACE_PATTERNS = [
    re.compile(r"把(.+?)(?:换|改)(?:成|为)(.+?)(?:$|，|。)"),
    re.compile(r"(.+?)(?:换|改)(?:成|为)(.+?)(?:$|，|。)"),
]

_EXCLUDE_PATTERNS = [
    re.compile(r"(?:不要|去掉|删除|移除|不去)(.+?)(?:$|了|，|。)"),
]

_INCLUDE_PATTERNS = [
    re.compile(r"(?:加上|添加|增加|想去|纳入)(.+?)(?:$|，|。)"),
]


def parse_modification(text: str) -> ModificationRequest:
    text = text.strip()
    req = ModificationRequest(raw=text)

    for pat in _REPLACE_PATTERNS:
        m = pat.search(text)
        if m:
            old_name, new_name = m.group(1).strip(), m.group(2).strip()
            if old_name and new_name:
                req.must_exclude.append(old_name)
                req.must_visit.append(new_name)
                return req

    for pat in _EXCLUDE_PATTERNS:
        m = pat.search(text)
        if m:
            name = m.group(1).strip()
            if name:
                req.must_exclude.append(name)

    for pat in _INCLUDE_PATTERNS:
        m = pat.search(text)
        if m:
            name = m.group(1).strip()
            if name:
                req.must_visit.append(name)

    return req
