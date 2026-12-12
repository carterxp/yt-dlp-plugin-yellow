import sys
import time
import types
import unittest
from unittest.mock import MagicMock


def _install_yt_dlp_stub_if_missing():
    """Install minimal yt_dlp stubs when yt_dlp is not installed in the test environment."""
    try:
        import yt_dlp  # noqa: F401
        return
    except ImportError:
        pass

    yt_dlp_mod = types.ModuleType('yt_dlp')
    extractor_mod = types.ModuleType('yt_dlp.extractor')
    common_mod = types.ModuleType('yt_dlp.extractor.common')
    utils_mod = types.ModuleType('yt_dlp.utils')

    class ExtractorError(Exception):
        pass

    class InfoExtractor:
        def _match_id(self, url):
            return 'test-id'

        def _download_webpage(self, url, video_id):
            raise NotImplementedError

        def to_screen(self, msg):
            pass

        def _extract_m3u8_formats(self, *args, **kwargs):
            return []

        def _og_search_title(self, webpage):
            return 'Test Title'

        def _og_search_description(self, webpage, default=''):
            return default

        def _og_search_thumbnail(self, webpage, default=None):
            return default

    common_mod.InfoExtractor = InfoExtractor
    utils_mod.ExtractorError = ExtractorError
    extractor_mod.common = common_mod
    yt_dlp_mod.extractor = extractor_mod
    yt_dlp_mod.utils = utils_mod

    sys.modules['yt_dlp'] = yt_dlp_mod
    sys.modules['yt_dlp.extractor'] = extractor_mod
    sys.modules['yt_dlp.extractor.common'] = common_mod
    sys.modules['yt_dlp.utils'] = utils_mod


_install_yt_dlp_stub_if_missing()

from yt_dlp.utils import ExtractorError
from yt_dlp_plugins.extractor.missav import MissAVIE


class TestMissAVIE(unittest.TestCase):
    def _make_ie(self, webpage):
        ie = MissAVIE()
        ie._match_id = MagicMock(return_value='blk-470-uncensored-leak')
        ie._download_webpage = MagicMock(return_value=webpage)
        ie.to_screen = MagicMock()
        ie._extract_m3u8_formats = MagicMock(return_value=[{'format_id': 'hls-1080'}])
        ie._og_search_title = MagicMock(return_value='Sample Title')
        ie._og_search_description = MagicMock(return_value='')
        ie._og_search_thumbnail = MagicMock(return_value='https://example.com/thumb.jpg')
        return ie

    def test_extracts_exact_sample_packed_playlist_url(self):
        packed = (
            "eval(function(p,a,c,k,e,d){e=function(c){return c.toString(36)};"
            "if(!''.replace(/^/,String)){while(c--){d[c.toString(a)]=k[c]||c.toString(a)}"
            "k=[function(e){return d[e]}];e=function(){return'\\\\w+'};c=1};"
            "while(c--){if(k[c]){p=p.replace(new RegExp('\\\\b'+e(c)+'\\\\b','g'),k[c])}}"
            "return p}"
            "('g=\\'8://c.7.6/5-4-3-2-1/f.0\\';e=\\'8://c.7.6/5-4-3-2-1/d/9.0\\';b=\\'8://c.7.6/5-4-3-2-1/a/9.0\\';',"
            "17,17,'m3u8|ac508641c689|822c|4aa8|8d8e|4f3b6aaa|com|surrit|https|video|1080p|source1280||720p|source842|playlist|source'.split('|'),0,{}))"
        )
        webpage = f'<html><script>{packed}</script></html>'
        ie = self._make_ie(webpage)

        result = ie._real_extract('https://missav.ws/en/blk-470-uncensored-leak')

        expected_url = 'https://c.surrit.com/4f3b6aaa-8d8e-4aa8-822c-ac508641c689/playlist.m3u8'
        ie._extract_m3u8_formats.assert_called_once_with(
            expected_url, 'blk-470-uncensored-leak', 'mp4', m3u8_id='hls',
        )
        ie.to_screen.assert_called_once_with(f'URL "{expected_url}" successfully captured')
        self.assertEqual(result['id'], 'blk-470-uncensored-leak')
        self.assertEqual(result['formats'], [{'format_id': 'hls-1080'}])

    def test_skips_unrelated_earlier_packed_block(self):
        unrelated_packed = (
            "eval(function(p,a,c,k,e,d){e=function(c){return c.toString(36)};"
            "if(!''.replace(/^/,String)){while(c--){d[c.toString(a)]=k[c]||c.toString(a)}"
            "k=[function(e){return d[e]}];e=function(){return'\\\\w+'};c=1};"
            "while(c--){if(k[c]){p=p.replace(new RegExp('\\\\b'+e(c)+'\\\\b','g'),k[c])}}"
            "return p}"
            "('0=\\'1\\';',2,2,'banner|https://ads.example.com/banner.js'.split('|'),0,{}))"
        )
        video_packed = (
            "eval(function(p,a,c,k,e,d){e=function(c){return c.toString(36)};"
            "if(!''.replace(/^/,String)){while(c--){d[c.toString(a)]=k[c]||c.toString(a)}"
            "k=[function(e){return d[e]}];e=function(){return'\\\\w+'};c=1};"
            "while(c--){if(k[c]){p=p.replace(new RegExp('\\\\b'+e(c)+'\\\\b','g'),k[c])}}"
            "return p}"
            "('g=\\'8://c.7.6/5-4-3-2-1/f.0\\';',"
            "17,17,'m3u8|ac508641c689|822c|4aa8|8d8e|4f3b6aaa|com|surrit|https|video|1080p|source1280||720p|source842|playlist|source'.split('|'),0,{}))"
        )
        webpage = f'<html><script>{unrelated_packed}</script><script>{video_packed}</script></html>'
        ie = self._make_ie(webpage)

        ie._real_extract('https://missav.ws/en/blk-470-uncensored-leak')

        ie._extract_m3u8_formats.assert_called_once_with(
            'https://c.surrit.com/4f3b6aaa-8d8e-4aa8-822c-ac508641c689/playlist.m3u8',
            'blk-470-uncensored-leak',
            'mp4',
            m3u8_id='hls',
        )

    def test_supports_base62_and_escaped_quotes_in_payload(self):
        # 40 tokens in base 62: index 36='A', 37='B', 38='C', 39='D'
        tokens = ['t' + str(i) for i in range(36)]
        tokens[12] = ''  # index 12 in base 62 is 'c', empty entry falls back to 'c'
        tokens.extend(['https', 'surrit', 'playlist', 'm3u8'])  # 36=A, 37=B, 38=C, 39=D
        symtab = '|'.join(tokens)
        # Payload has escaped single quote and escaped backslash before source URL
        packed = (
            "eval(function(p,a,c,k,e,d){e=function(c){return(c<a?'':e(parseInt(c/a)))+"
            "((c=c%a)>35?String.fromCharCode(c+29):c.toString(36))};"
            "if(!''.replace(/^/,String)){while(c--){d[e(c)]=k[c]||e(c)}"
            "k=[function(e){return d[e]}];e=function(){return'\\\\w+'};c=1};"
            "while(c--){if(k[c]){p=p.replace(new RegExp('\\\\b'+e(c)+'\\\\b','g'),k[c])}}"
            "return p}"
            f"('var label=\\'it\\\\\\'s\\\\\\\\ok\\';source=\\'A://c.B.com/uuid-one/C.D\\';',62,40,'{symtab}'.split('|'),0,{{}}))"
        )
        webpage = f'<html><script>{packed}</script></html>'
        ie = self._make_ie(webpage)

        ie._real_extract('https://missav.ws/en/blk-470-uncensored-leak')

        ie._extract_m3u8_formats.assert_called_once_with(
            'https://c.surrit.com/uuid-one/playlist.m3u8',
            'blk-470-uncensored-leak',
            'mp4',
            m3u8_id='hls',
        )

    def test_supports_custom_param_names_and_eval_whitespace(self):
        packed = (
            "eval  (function(p,a,c,k,e,r){return p}"
            "('4=\\'1://c.2.0/uuid-two/3.5\\';',6,6,'com|https|surrit|playlist|source|m3u8'.split('|'),0,{}))"
        )
        webpage = f'<html><script>{packed}</script></html>'
        ie = self._make_ie(webpage)

        ie._real_extract('https://missav.ws/en/blk-470-uncensored-leak')

        ie._extract_m3u8_formats.assert_called_once_with(
            'https://c.surrit.com/uuid-two/playlist.m3u8',
            'blk-470-uncensored-leak',
            'mp4',
            m3u8_id='hls',
        )

    def test_double_quoted_url_and_playlist_fallback(self):
        packed_double_quote = (
            'eval(function(p,a,c,k,e,d){return p}'
            '("source=\\"1://c.2.0/uuid-dq/3.4\\";",5,5,"com|https|surrit|playlist|m3u8".split("|"),0,{}))'
        )
        ie_dq = self._make_ie(f'<html><script>{packed_double_quote}</script></html>')
        ie_dq._real_extract('https://missav.ws/en/blk-470-uncensored-leak')
        ie_dq._extract_m3u8_formats.assert_called_once_with(
            'https://c.surrit.com/uuid-dq/playlist.m3u8',
            'blk-470-uncensored-leak',
            'mp4',
            m3u8_id='hls',
        )

        # Fallback to /playlist.m3u8 even when not assigned to `source=`
        packed_fallback = (
            "eval(function(p,a,c,k,e,d){return p}"
            "('var main=\\'1://c.2.0/uuid-fb/3.4\\';',5,5,'com|https|surrit|playlist|m3u8'.split('|'),0,{}))"
        )
        ie_fb = self._make_ie(f'<html><script>{packed_fallback}</script></html>')
        ie_fb._real_extract('https://missav.ws/en/blk-470-uncensored-leak')
        ie_fb._extract_m3u8_formats.assert_called_once_with(
            'https://c.surrit.com/uuid-fb/playlist.m3u8',
            'blk-470-uncensored-leak',
            'mp4',
            m3u8_id='hls',
        )

        # Mismatched quotes around URL must not match
        packed_mismatched = (
            "eval(function(p,a,c,k,e,d){return p}"
            "('source=\\'1://c.2.0/uuid-bad/3.4\";',5,5,'com|https|surrit|playlist|m3u8'.split('|'),0,{}))"
        )
        ie_bad = self._make_ie(f'<html><script>{packed_mismatched}</script></html>')
        with self.assertRaises(ExtractorError):
            ie_bad._real_extract('https://missav.ws/en/blk-470-uncensored-leak')

    def test_handles_huge_count_safely(self):
        packed = (
            "eval(function(p,a,c,k,e,d){return p}"
            "('4=\\'1://c.2.0/uuid-huge/3.5\\';',36,999999999,'com|https|surrit|playlist|source|m3u8'.split('|'),0,{}))"
        )
        ie = self._make_ie(f'<html><script>{packed}</script></html>')

        start = time.monotonic()
        ie._real_extract('https://missav.ws/en/blk-470-uncensored-leak')
        elapsed = time.monotonic() - start

        self.assertLess(elapsed, 1.0)
        ie._extract_m3u8_formats.assert_called_once_with(
            'https://c.surrit.com/uuid-huge/playlist.m3u8',
            'blk-470-uncensored-leak',
            'mp4',
            m3u8_id='hls',
        )

    def test_missing_or_invalid_packed_block_raises_extractor_error(self):
        for webpage in (
            '<html><body>No script here</body></html>',
            "<html><script>eval(function(p,a,c,k,e,d){return p}('0=\\'1\\';',2,2,'a|b'.split('|'),0,{}))</script></html>",
        ):
            with self.subTest(webpage=webpage):
                ie = self._make_ie(webpage)
                with self.assertRaises(ExtractorError):
                    ie._real_extract('https://missav.ws/en/blk-470-uncensored-leak')


if __name__ == '__main__':
    unittest.main()
