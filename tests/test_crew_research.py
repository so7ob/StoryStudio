"""A02/A03 use the actual R01 gate and journals with synthetic browser pages."""
from contextlib import redirect_stdout
from functools import partial
import io
import tempfile
import unittest
from pathlib import Path
from ziydia_live import __main__ as live
from ziydia_live.core import Failure
from producer.astra import validate_answer, Blocked
from producer.crew import research

URL = 'https://ziydia.com/book/77/p/5/1'


class Page:
    def __init__(self, gate, log, show):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def search(self, term, category, book, rank):
        if term == 'تقييد':
            raise Failure('RATE_LIMITED', 429)
        self.log.update(site_open=True, submitted=True)
        return 'RESULTS', [URL]

    def read(self, url, near):
        self.log.update(location=dict(url=url, volume=1, page=5, book_id='77'),
                        book_url='https://ziydia.com/book/77',
                        author_url='https://ziydia.com/authors/88',
                        last_step='author_open')
        return dict(passage='PRIVATE_PAGE', neighbor='PRIVATE_NEIGHBOR',
                    card='PRIVATE_CARD', author='مؤلف تجريبي', bio='PRIVATE_BIO')


def answer(agent, prompt, data, schema):
    if agent == 'A02' and 'evidence' not in data:
        return dict(terms=['تجربة'], scope='tafsir', rationale='عنوان')
    if agent == 'A02':
        obj = dict(verdict='candidate', title='عنوان تجريبي', author='مؤلف تجريبي',
                   edition='الأولى', affiliation='اختبار', attribution='اختبار', exclusions=[],
                   facts=[dict(claim='واقعة تجريبية', kind='tafsir', speaker='المؤلف', locator='٥',
                               assessment='تفسير', meaning='المعنى')])
    else:
        obj = dict(author='مؤلف تجريبي', edition='الأولى', basis='تجربة',
                   source='zaydi_verified', context='قراءة أخرى', verdict='sufficient',
                   decisions=[dict(ref='F001', decision='accept', reason='تجربة')])
    validate_answer(schema, obj)
    return obj


class ResearchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ctx = dict(topic='موضوع افتراضي')
        self.opts = dict(term='', scope='tafsir', rank=1, near='next')
        self.note = lambda msg: None
        self.read = partial(live.read, factory=Page)
        self.capture = io.StringIO()
        self.enterContext(redirect_stdout(self.capture))

    def run02(self):
        return research.discover(self.ctx, answer, self.note, self.root, 'test', self.opts,
                                 partial(live.search, factory=Page), self.read)

    def run03(self, source, ask=answer):
        return research.audit(self.ctx, source, ask, self.note, self.root, self.read)

    def test_two_real_code_paths_independent_reads_no_page_archive(self):
        a = self.run02()
        b = self.run03(a)
        self.assertNotEqual(a['reading']['id'], b['reading']['id'])
        self.assertEqual(b['reading']['role'], 'evidence_reviewer')
        self.assertEqual(b['supported'][0]['ref'], 'F001')
        for p in self.root.rglob('*.json*'):
            self.assertNotIn('PRIVATE_', p.read_text())
        self.assertNotIn('PRIVATE_', self.capture.getvalue() + repr((a,b)))

    def test_429_blocks_following_call(self):
        self.opts['term'] = 'تقييد'
        with self.assertRaisesRegex(Blocked, '429'):
            self.run02()
        with self.assertRaisesRegex(Blocked, 'COOLDOWN'):
            self.run02()

    def test_different_page_or_missing_review_is_blocked(self):
        a = self.run02()
        a['reading']['passage_hash'] = 'changed'
        with self.assertRaisesRegex(Blocked, 'اختلف'):
            self.run03(a)
        a = self.run02()
        with self.assertRaisesRegex(Blocked, 'كل واقعة'):
            self.run03(a, lambda *args: dict(answer(*args), decisions=[]))
        self.assertFalse(self.run03(a, lambda *args: dict(answer(*args), source='uncertain'))['supported'])

    def test_unknown_edition_can_only_hold_and_hadith_needs_assessment(self):
        def uncertain(*args):
            result=answer(*args)
            if 'edition' in result:
                result.update(edition='', verdict='hold', exclusions=['الطبعة غير مقروءة'],facts=[])
            return result
        source=research.discover(self.ctx,uncertain,self.note,self.root,'hold',self.opts,
                                 partial(live.search,factory=Page),self.read)
        self.assertEqual(source['proposed']['verdict'],'hold')
        def missing(*args):
            result=answer(*args)
            if 'facts' in result:
                result['facts'][0].update(kind='hadith',assessment='')
            return result
        with self.assertRaisesRegex(Blocked,'assessment'):
            research.discover(self.ctx,missing,self.note,self.root,'missing',self.opts,
                              partial(live.search,factory=Page),self.read)
