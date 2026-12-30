"""Offline tests. No API, no account, no external assets."""
import sys, json, copy, tempfile, tomllib, os, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import studio as st
from unittest.mock import patch
base=Path(__file__).resolve().parents[1]
class Tests(unittest.TestCase):
    def setUp(self):
        self.d=json.loads((base/'examples/garden.json').read_text(encoding='utf-8'))
    def test_structure(self):
        st.validate(self.d)
        self.assertEqual(sum(len(x['narration'].split()) for x in self.d['scenes']),134)
        files=list((base/'.codex/agents').glob('*.toml'))
        self.assertEqual({p.stem for p in files}, {
            "art_director", "evidence_reviewer", "release_reviewer", "scene_director",
            "series_editor", "source_reader", "story_writer", "video_editor", "voice_director", "producer",
            "a02_ziydia", "a03_evidence", "a04_script", "a05_voice", "a06_boards",
            "a07_continuity", "a08_illustration", "a09_arabic", "a10_edit", "a11_critic",
        })
        for p in files:
            x=tomllib.loads(p.read_text(encoding='utf-8'))
            self.assertEqual(x['name'],p.stem)
            self.assertEqual((x['model'], x['model_reasoning_effort']), ('gpt-6.3-astra','max'))
            self.assertTrue(x['description'] and x['developer_instructions'])
    def test_invalid_ref(self):
        self.d['scenes'][0]['refs']=['missing']
        with self.assertRaises(ValueError): st.validate(self.d)
    def test_duplicates(self):
        self.d['scenes'][0]['id']='S02'
        with self.assertRaises(ValueError): st.validate(self.d)
    def test_queue(self):
        j=st.tasks(self.d)
        self.assertEqual(len(j),21)
        self.d['scenes'][0]['bubble']='ماذا حدث؟'
        self.assertEqual(st.tasks(self.d),j)
        self.d['scenes'][0]['narration']='ماذا حدث؟'
        self.assertEqual([k for k,v in st.tasks(self.d).items() if j[k]!=v],['vo_S01'])
    def test_paid_guard(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(st,'call_api',side_effect=AssertionError) as api:
            j,a,q=st.queue(self.d,Path(tmp))
            for cap,flag in [(1,True),(25,False)]:
                with self.assertRaises(ValueError): st.generate(j,a,q,cap,flag,'all')
            api.assert_not_called()
    def test_assemble(self):
        import assemble
        d,maps=assemble.assemble([self.d]*6,'six','ست قصص تجريبية')
        self.assertEqual(d['target_seconds'],360)
        self.assertEqual(len(d['scenes']),60)
        self.assertEqual(len(d['sources']),42)
        self.assertEqual(len(st.tasks(d)),111)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            st.captions(st.times(d,{},root,True),root)
            txt=(root/'chapters.txt').read_text(encoding='utf-8')
            self.assertEqual(len(txt.splitlines()),6)
            self.assertTrue(txt.splitlines()[-1].startswith('05:00'))
    def test_reject_external_or_search(self):
        item=self.d['sources']['C1']['evidence'][0]
        for wrong in ('https://example.org/book/102/page/2529/4','https://ziydia.com/search','https://ziydia.com/book/102','https://ziydia.com/book/102/page/2530/4'):
            item['url']=wrong
            with self.assertRaises(ValueError): st.validate(self.d)
    def test_reject_unregistered_book(self):
        item=self.d['sources']['C4']['evidence'][0]
        item.update(book_id='190',url='https://ziydia.com/book/190/p/589/4')
        with self.assertRaises(ValueError): st.validate(self.d)
    def test_no_evidence(self):
        self.d['sources']['C2']['evidence']=[]
        with self.assertRaises(ValueError): st.validate(self.d)
    def test_wrong_volume_page_type(self):
        original=self.d['sources']['C2']['evidence'][0]
        for field,value in [('volume',3),('page',491),('type','search'),('note','')]:
            self.d['sources']['C2']['evidence'][0]={**original,field:value}
            with self.assertRaises(ValueError): st.validate(self.d)
    def test_hadith_requires_attribution(self):
        self.d['sources']['C1']['evidence'][0]['type']='hadith'
        with self.assertRaises(ValueError): st.validate(self.d)
    def test_source_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); st.queue(self.d,root)
            self.assertEqual((root/'credits.txt').read_bytes(),(base/'examples/garden-credits.txt').read_bytes())
            self.assertEqual((root/'sources.md').read_bytes(),(base/'examples/garden-sources.md').read_bytes())
            self.assertEqual((root/'credits.txt').read_text(encoding='utf-8').count('https://ziydia.com/'),4)
    def test_general_only(self):
        self.d['category']='general'
        for r in self.d['sources'].values():
            del r['evidence']
            r['url']='https://example.org/'
        st.validate(self.d)
        del self.d['category']
        with self.assertRaises(ValueError): st.validate(self.d)
    def test_agents_have_policy(self):
        for p in (base/'.codex/agents').glob('*.toml'):
            self.assertIn('https://ziydia.com/',tomllib.loads(p.read_text(encoding='utf-8'))['developer_instructions'])
    def test_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=self.d; d['scenes']=d['scenes'][:2]; d['target_seconds']=12
            root=Path(tmp); j,a,q=st.queue(d,root)
            for item in q:
                f=a/item['file']
                if item['category']=='voice':
                    seconds=2.21 if item['key']=='vo_S01' else 3.1
                    st.run('-f','lavfi','-i','anullsrc=r=24000:cl=mono','-t',seconds,'-c:a','pcm_s16le',f)
                else:
                    src='color=c=0x905426@0.6:s=416x416,format=rgba' if item['category']=='host' else 'color=c=0x194940:s=640x360'
                    st.run('-f','lavfi','-i',src,'-frames:v',1,'-threads',1,f)
            self.assertFalse(st.queue(d,root)[2])
            st.render(d,root,j,a,False)
            rows=json.loads((root/'render/timeline.json').read_text(encoding='utf-8'))
            self.assertEqual(rows[0]['end'],2.4)
            self.assertEqual(rows[1]['end'],5.68)
            self.assertIn(st.stamp(5.68),(root/'render/captions.srt').read_text(encoding='utf-8'))
if __name__=='__main__': unittest.main(verbosity=2)
