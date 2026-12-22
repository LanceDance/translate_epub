"""The app reads and saves the translation bible of a translation.

Run with:  python -m unittest discover tests
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app  # noqa: E402
import book_translator as bt  # noqa: E402

BIBLE = {
    'address': ['Anna -> Hale: informal'],
    'characters': ['Anna: female; detective'],
    'glossary': ['the Yard = Scotland Yard', {'source': 'Reg', 'target': 'Reg', 'status': 'tentative'}],
    'style': ['Close third person, past tense.'],
}


class BibleEditorTest(unittest.TestCase):
    def setUp(self):
        self.books = Path(tempfile.mkdtemp())
        self.old_books = app.BOOKS
        app.BOOKS = self.books
        self.job = self.books / 'book_czech_work'
        self.job.mkdir()
        bt.write_json(self.job / 'job.json', {'settings': {}})
        bt.write_json(self.job / 'progress.json', {'status': 'done', 'preview': 2})
        bt.write_json(self.job / 'checkpoint.json', {'bible': BIBLE, 'translations': {'p1': 'Ahoj'}})
        bt.write_json(self.job / 'book_bible.json', BIBLE)

    def tearDown(self):
        app.BOOKS = self.old_books

    def checkpoint(self):
        return json.loads((self.job / 'checkpoint.json').read_text(encoding='utf-8'))

    def test_read_shows_every_section_as_lines(self):
        data = app.read_bible(self.job.name)
        self.assertEqual(list(data['sections']), list(bt.BIBLE_KEYS))
        self.assertEqual(data['sections']['glossary'], ['the Yard = Scotland Yard', 'Reg = Reg'])
        self.assertEqual(data['sections']['risks'], [])
        self.assertFalse(data['running'])

    def test_save_changes_the_bible_and_keeps_the_rest(self):
        sections = app.read_bible(self.job.name)['sections']
        sections['address'] = ['Anna -> Hale: formal', '  ', 'Hale -> Anna:   informal  ']
        sections['glossary'].append('the Met = metropolitní policie')
        self.assertEqual(app.save_bible(self.job.name, {'sections': sections}), {'changed': True})
        state = self.checkpoint()
        self.assertEqual(state['bible']['address'], ['Anna -> Hale: formal', 'Hale -> Anna: informal'])
        # A term found during translation stays structured when its line is unchanged.
        self.assertEqual(state['bible']['glossary'][1], BIBLE['glossary'][1])
        self.assertEqual(state['bible']['glossary'][2], 'the Met = metropolitní policie')
        self.assertEqual(state['translations'], {'p1': 'Ahoj'})
        self.assertEqual(json.loads((self.job / 'book_bible.json').read_text(encoding='utf-8')), state['bible'])

    def test_unchanged_save_writes_nothing(self):
        before = (self.job / 'checkpoint.json').read_text(encoding='utf-8')
        sections = app.read_bible(self.job.name)['sections']
        self.assertEqual(app.save_bible(self.job.name, {'sections': sections}), {'changed': False})
        self.assertEqual((self.job / 'checkpoint.json').read_text(encoding='utf-8'), before)

    def test_refused_while_running(self):
        app.PROCESSES[self.job.name] = type('Proc', (), {'poll': lambda self: None, 'pid': 1})()
        try:
            with self.assertRaises(app.ApiError) as err:
                app.save_bible(self.job.name, {'sections': {'address': []}})
            self.assertEqual(err.exception.status, 409)
        finally:
            app.PROCESSES.pop(self.job.name)
        self.assertEqual(self.checkpoint()['bible'], BIBLE)

    def test_invalid_input_is_refused(self):
        for sections in ({'unknown': ['x']}, {'address': 'not a list'}, {'address': [1]},
                         {'address': ['x' * 2000]}):
            with self.assertRaises(app.ApiError):
                app.save_bible(self.job.name, {'sections': sections})
        self.assertEqual(self.checkpoint()['bible'], BIBLE)

    def test_no_bible_yet(self):
        bt.write_json(self.job / 'checkpoint.json', {'translations': {}})
        with self.assertRaises(app.ApiError) as err:
            app.read_bible(self.job.name)
        self.assertEqual(err.exception.status, 404)


if __name__ == '__main__':
    unittest.main()
