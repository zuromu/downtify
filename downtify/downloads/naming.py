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

_INVALID_FS_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
_WHITESPACE = re.compile(r'\s+')
# "Song (Remastered 2011)", "Song [Live]", "Song - Radio Edit": the part a
# title match ignores.
_TITLE_EXTRAS = re.compile(r'\s*(?:[(\[].*?[)\]]|\s-\s.*)$')

#: The most one file or folder name can hold on the filesystems Downtify
#: writes to: ext4, mergerfs and APFS all cap a name at 255 bytes (not
#: characters), so a 228-character "Zalgo" album name can be 448 bytes.
MAX_NAME_BYTES = 255


def _without_invalid_chars(text: str) -> str:
    return _INVALID_FS_CHARS.sub('', text or '').strip().strip('.')


def fit_name(text: str, limit: int = MAX_NAME_BYTES) -> str:
    """*text* cut to at most *limit* UTF-8 bytes, at a character boundary.

    A name longer than the filesystem allows fails to be created at all
    (``OSError: [Errno 36] File name too long``), so it is shortened
    instead of kept. The cut never splits a character, and trailing dots
    and spaces go after it too - a truncated name can end on one, and
    Windows refuses those.
    """

    encoded = text.encode('utf-8')
    if len(encoded) <= limit:
        return text
    return encoded[:limit].decode('utf-8', 'ignore').rstrip('. ')


def sanitize_file_name(text: str) -> str:
    """*text* as a single file or folder name: the characters a file name
    can't hold are dropped, and so are surrounding whitespace and dots;
    a name longer than the filesystem allows is cut to fit
    (:func:`fit_name`). ``'unknown'`` when nothing is left."""

    return fit_name(_without_invalid_chars(text)) or 'unknown'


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
