"""Footnotes and endnotes are found for translation, and their links survive export.

Run with:  python -m unittest discover tests
"""
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import book_translator as bt  # noqa: E402

XHTML = ('<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml" '
         'xmlns:epub="http://www.idpf.org/2007/ops"><head><title>t</title></head><body>{}</body></html>')

CHAPTER = XHTML.format(
    '<h1>Chapter One</h1>'
    '<p>The treaty was signed in 1648.<a href="notes.xhtml#n1" id="r1" epub:type="noteref">1</a></p>'
    '<div class="wrapper"><p>A paragraph inside a wrapper div.</p></div>'
    '<div><div>Bare text in a nested div.</div></div>'
    '<aside epub:type="footnote" id="f1">A footnote written as bare text.</aside>'
    '<ol><li><p>List item with a paragraph.</p></li></ol>'
    '<div class="break">•\u00a0\u00a0•\u00a0\u00a0•</div>'
    '<table><tr><td>DOMI</td><td>NUS</td></tr></table>')

NAV = XHTML.format('<nav epub:type="toc"><ol><li><a href="chapter.xhtml">Chapter One</a></li></ol></nav>')

NOTES = XHTML.format(
    '<section epub:type="endnotes"><ol>'
    '<li id="n1"><p>Peace of Westphalia. <a href="chapter.xhtml#r1" epub:type="backlink">↩</a></p></li>'
    '</ol></section>')

OPF = ('<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">'
       '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Test</dc:title>'
       '<dc:identifier id="id">x</dc:identifier></metadata><manifest>'
       '<item id="notes" href="notes.xhtml" media-type="application/xhtml+xml"/>'
       '<item id="ch" href="chapter.xhtml" media-type="application/xhtml+xml"/>'
       '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
       '</manifest><spine><itemref idref="notes" linear="no"/><itemref idref="ch"/>'
       '<itemref idref="nav" linear="no"/></spine></package>')


def make_epub(path):
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('mimetype', 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
        z.writestr('META-INF/container.xml',
                   '<?xml version="1.0"?><container version="1.0" '
                   'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                   '<rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>'
                   '</rootfiles></container>')
        z.writestr('OEBPS/content.opf', OPF)
        z.writestr('OEBPS/chapter.xhtml', CHAPTER)
        z.writestr('OEBPS/notes.xhtml', NOTES)
        z.writestr('OEBPS/nav.xhtml', NAV)


class NotesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.src = self.tmp / 'book.epub'
        make_epub(self.src)
        self.raw, self.infos, self.trees, self.paras, self.meta = bt.parse_epub(self.src)
        self.texts = [p.text for p in self.paras]

    def test_nonlinear_endnotes_are_read_after_the_reading_order(self):
        self.assertIn('Peace of Westphalia. ↩', self.texts)
        chapters = list(bt.chapter_groups(self.paras))
        # Linear chapter keeps label 001 even though the notes come first in the spine.
        self.assertEqual(chapters, ['001:chapter', '002:notes'])

    def test_bare_text_footnotes_are_found_once(self):
        for text in ('A footnote written as bare text.', 'Bare text in a nested div.',
                     'A paragraph inside a wrapper div.', 'List item with a paragraph.'):
            self.assertEqual(self.texts.count(text), 1, text)
        # Layout tables and the navigation document stay as they were.
        self.assertNotIn('DOMI', self.texts)
        self.assertFalse(any(t.startswith('•') for t in self.texts))
        self.assertNotIn('nav.xhtml', {p.file.rsplit('/', 1)[-1] for p in self.paras})
        # A wrapper div is not translated as a block of its own.
        self.assertEqual(sorted(p.tag for p in self.paras),
                         sorted(['h1', 'p', 'p', 'div', 'aside', 'li', 'li']))

    def test_note_links_survive_translation(self):
        translations = {}
        for p in self.paras:
            node = bt.element_at(self.trees[p.file], p.path)
            marked, _ = bt.marked_source(node)
            # Uppercase stands in for a translation; markers and note numbers are kept.
            translations[p.id] = re.sub(r'[a-z]+', lambda m: m.group(0).upper(), marked)
        out = self.tmp / 'out.epub'
        report = {'unresolved': [], 'warnings': []}
        bt.save_epub(self.src, out, self.raw, self.infos, self.trees, self.paras, translations, report)
        self.assertEqual(report['unresolved'], [])
        with zipfile.ZipFile(out) as z:
            chapter = z.read('OEBPS/chapter.xhtml').decode()
            notes = z.read('OEBPS/notes.xhtml').decode()
        self.assertIn('A FOOTNOTE WRITTEN AS BARE TEXT.', chapter)
        self.assertRegex(chapter, r'<(\w+:)?a href="notes.xhtml#n1" id="r1" [^>]*>1</(\w+:)?a>')
        self.assertIn('PEACE OF WESTPHALIA.', notes)
        self.assertIn('id="n1"', notes)
        self.assertRegex(notes, r'<(\w+:)?a href="chapter.xhtml#r1" [^>]*>↩</(\w+:)?a>')


if __name__ == '__main__':
    unittest.main()
