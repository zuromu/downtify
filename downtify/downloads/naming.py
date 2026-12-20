"""How a name becomes a file or folder name - and, from that, when two names
are "the same name on disk".

A leaf module (it imports nothing from Downtify) so that both the
downloader, which writes the files, and the code that looks an artist up by
name on a streaming service can use the one rule without importing each
other.

Downloads store ``AC/DC`` as ``ACDC``: the characters a file name can't hold
are dropped. The library then takes an artist's name from the audio tag and,
for a track without one, from that file name - so the same artist can turn up
as ``AC/DC`` or as ``ACDC``. Matching a name against a service's search
results by :func:`file_name_key` treats both as the same, since to the disk
they are.
"""

from __future__ import annotations

import re
import unicodedata

_INVALID_FS_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
_WHITESPACE = re.compile(r'\s+')
# "Song (Remastered 2011)", "Song [Live]", "Song - Radio Edit": the part a
# title match ignores.
_TITLE_EXTRAS = re.compile(r'\s*(?:[(\[].*?[)\]]|\s-\s.*)$')
# Most Linux filesystems cap a single path component at 255 bytes;
# leave room for a file extension added after the name.
_MAX_NAME_BYTES = 240


def _without_invalid_chars(text: str) -> str:
    return _INVALID_FS_CHARS.sub('', text or '').strip().strip('.')


def _truncate_name_bytes(text: str, max_bytes: int = _MAX_NAME_BYTES) -> str:
    """Shorten *text* to at most *max_bytes* UTF-8 bytes.

    Cuts on a character boundary and drops any trailing combining marks so
    the kept name does not end on a mark detached from text that was cut
    away. Trailing spaces and dots are stripped again because truncation
    can expose them.
    """

    if len(text.encode('utf-8')) <= max_bytes:
        return text
    cut = text.encode('utf-8')[:max_bytes].decode('utf-8', errors='ignore')
    while cut and unicodedata.category(cut[-1]).startswith('M'):
        cut = cut[:-1]
    return cut.rstrip().rstrip('.')


def sanitize_file_name(text: str) -> str:
    """*text* as a single file or folder name: the characters a file name
    can't hold are dropped, surrounding whitespace and dots are stripped,
    and the result is shortened to fit a single path component (255 bytes).
    ``'unknown'`` when nothing is left."""

    name = _truncate_name_bytes(_without_invalid_chars(text))
    return name or 'unknown'


def file_name_key(name: str) -> str:
    """*name* reduced to what the disk keeps of it, for comparing names:
    ``'AC/DC'`` and ``'ACDC'`` give the same key, as do ``'*NSYNC'`` and
    ``'NSYNC'`` or ``'M.I.A.'`` and ``'M.I.A'``. Case and runs of spaces
    are ignored too.

    Empty when nothing is left of *name* (``'???'``) - unlike
    :func:`sanitize_file_name` there is no ``'unknown'`` stand-in, so two
    such names can't be mistaken for each other or for a real one; callers
    should not match on an empty key.
    """

    return _WHITESPACE.sub(' ', _without_invalid_chars(name)).casefold()


def title_key(title: str) -> str:
    """A song or album title as a title match compares it: its
    :func:`file_name_key`, without trailing ``(…)``/``[…]`` parts or a
    `` - …`` suffix - so ``Dummy (Deluxe Edition)``, ``Roads - Live`` and
    ``Glory Box [Remastered]`` match ``Dummy``, ``Roads`` and ``Glory Box``.
    """

    text = str(title or '').strip()
    while True:
        trimmed = _TITLE_EXTRAS.sub('', text).strip()
        if trimmed == text or not trimmed:
            break
        text = trimmed
    return file_name_key(text)
