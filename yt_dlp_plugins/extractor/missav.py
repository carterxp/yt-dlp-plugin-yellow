import re

from yt_dlp.extractor.common import InfoExtractor
from yt_dlp.utils import ExtractorError

_PACKER_ALPHABET = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
_EVAL_PACKER_RE = re.compile(
    r'\beval\s*\(\s*function\s*\(\s*[A-Za-z_$][\w$]*(?:\s*,\s*[A-Za-z_$][\w$]*){5}\s*\)\s*\{'
)
_PACKER_OPEN_PAREN_RE = re.compile(r'\s*\(\s*')
_PACKER_INT_ARGS_RE = re.compile(r'\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*')
_SPLIT_PIPE_RE = re.compile(r'''\s*\.\s*split\(\s*(['"])\|\1\s*\)''')
_M3U8_PATTERNS = (
    re.compile(r'''\bsource\s*=\s*(['"])(?P<url>https?://[^'"]+\.m3u8[^'"]*)\1'''),
    re.compile(r'''(['"])(?P<url>https?://[^'"]+/playlist\.m3u8[^'"]*)\1'''),
    re.compile(r'''(['"])(?P<url>https?://[^'"]+\.m3u8[^'"]*)\1'''),
)
_JS_ESCAPE_MAP = {
    '\\': '\\',
    "'": "'",
    '"': '"',
    'n': '\n',
    'r': '\r',
    't': '\t',
    '/': '/',
}


def _read_js_string(text, pos):
    """Read and unescape a single- or double-quoted JS string starting at pos."""
    if pos >= len(text) or text[pos] not in ("'", '"'):
        return None, pos
    quote = text[pos]
    chars = []
    i = pos + 1
    while i < len(text):
        ch = text[i]
        if ch == '\\':
            i += 1
            if i >= len(text):
                return None, pos
            esc = text[i]
            chars.append(_JS_ESCAPE_MAP.get(esc, esc))
        elif ch == quote:
            return ''.join(chars), i + 1
        else:
            chars.append(ch)
        i += 1
    return None, pos


def _skip_js_function_body(text, brace_pos):
    """Return the index immediately after the matching closing brace of a JS block."""
    depth = 0
    i = brace_pos
    while i < len(text):
        ch = text[i]
        if ch in ("'", '"'):
            _, next_pos = _read_js_string(text, i)
            if next_pos == i:
                return None
            i = next_pos
            continue
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return None


def _encode_base_n(num, base):
    """Encode a non-negative integer in the given base (2..62) using Dean Edwards digits."""
    if num == 0:
        return '0'
    digits = []
    while num:
        num, rem = divmod(num, base)
        digits.append(_PACKER_ALPHABET[rem])
    return ''.join(reversed(digits))


def _unpack_dean_edwards(payload, base, count, keywords):
    """Decode a Dean Edwards Packer payload using the base-a keyword dictionary."""
    if not (2 <= base <= len(_PACKER_ALPHABET)):
        return None
    symtab = {}
    for idx, word in enumerate(keywords[:count]):
        if word:
            symtab[_encode_base_n(idx, base)] = word
    return re.sub(
        r'\b\w+\b',
        lambda m: symtab.get(m.group(0), m.group(0)),
        payload,
        flags=re.ASCII,
    )


def _extract_packed_m3u8_url(webpage):
    """Search Dean Edwards packed JS blocks in webpage and return the m3u8 URL."""
    for match in _EVAL_PACKER_RE.finditer(webpage):
        pos = _skip_js_function_body(webpage, match.end() - 1)
        if pos is None:
            continue
        open_match = _PACKER_OPEN_PAREN_RE.match(webpage, pos)
        if not open_match:
            continue
        pos = open_match.end()

        payload, pos = _read_js_string(webpage, pos)
        if payload is None:
            continue

        args_match = _PACKER_INT_ARGS_RE.match(webpage, pos)
        if not args_match:
            continue
        base = int(args_match.group(1))
        count = int(args_match.group(2))
        pos = args_match.end()

        keywords_raw, pos = _read_js_string(webpage, pos)
        if keywords_raw is None or not _SPLIT_PIPE_RE.match(webpage, pos):
            continue

        unpacked = _unpack_dean_edwards(payload, base, count, keywords_raw.split('|'))
        if not unpacked:
            continue

        for pattern in _M3U8_PATTERNS:
            url_match = pattern.search(unpacked)
            if url_match:
                return url_match.group('url')
    return None


class MissAVIE(InfoExtractor):
    _VALID_URL = r'https?://(?:www\.)?(?:missav|missav123)\.(?:ws|com)/(?:.+/)?(?P<id>[\w-]+)'
    _TESTS = [{
        'url': 'https://missav.ws/en/blk-470-uncensored-leak',
        'md5': 'f1537283a9bc073c31ff86ca35d9b2a6',
        'info_dict': {
            'id': 'blk-470-uncensored-leak',
            'ext': 'mp4',
            'title': 'BLK-470 A Bitch Gal Who Seduces Her Best Friend\'s Boyfriend With A Micro Mini One Piece Dress - Eimi Fukada',
            'description': '',
            'thumbnail': r're:^https?://.*\.jpg$',

        },
    }]

    def _real_extract(self, url):
        video_id = self._match_id(url)
        webpage = self._download_webpage(url, video_id)
        m3u8_url = _extract_packed_m3u8_url(webpage)
        if not m3u8_url:
            raise ExtractorError('Unable to extract m3u8 URL')

        self.to_screen('URL "%s" successfully captured' % m3u8_url)

        formats = self._extract_m3u8_formats(m3u8_url, video_id, 'mp4', m3u8_id='hls')

        return {
            'id': video_id,
            'title': self._og_search_title(webpage),
            'description': self._og_search_description(webpage, default=''),
            'thumbnail': self._og_search_thumbnail(webpage, default=None),
            'formats': formats,
            'age_limit': 18,
        }
