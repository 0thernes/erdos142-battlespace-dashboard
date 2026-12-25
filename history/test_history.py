from pathlib import Path
import json,hashlib,unittest,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_history import sources,entries,render,safe_link,destination_index,display_label,D,R
class History(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.meta=json.loads((D/'history.json').read_bytes());cls.legacy=sources()
    def test_files(self):
        fs=self.meta['files'];self.assertEqual(len(fs),len({x['file'] for x in fs}))
        for x in fs:
            p=R/x['file'];self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),x['sha256'])
            self.assertEqual(p.stat().st_size,x['bytes'])
    def test_exact_source_context(self):self.assertEqual(len(self.legacy['segments']),6)
    def test_references_preserved(self):
        occ=self.meta['rawReferenceOccurrences']
        rows=self.meta['archivedReferences']
        self.assertGreaterEqual(occ,len(rows));self.assertEqual(len(rows),len({(r['label'],r['url']) for r in rows}))
        self.assertTrue(all(r['origins'] for r in rows))
        self.assertEqual(sum(r['occurrences'] for r in rows),occ)
        for r in rows:
            self.assertEqual(set(r['originCounts']),set(r['origins']))
            self.assertEqual(sum(r['originCounts'].values()),r['occurrences'])
            self.assertTrue(all(isinstance(v,int) and v>0 for v in r['originCounts'].values()))
    def test_exact_destination_join(self):
        refs=self.meta['archivedReferences'];groups=self.meta['destinationIndex'];idx=[i for g in groups for i in g['aliasIndices']]
        self.assertEqual(sorted(idx),list(range(len(refs))))
        self.assertEqual(sum(g['occurrences'] for g in groups),self.meta['rawReferenceOccurrences'])
        self.assertEqual(groups,destination_index(self.meta['files'],refs))
        self.assertEqual(len({(g['destination'],g['unlinkedRawUrl']) for g in groups}),len(groups))
        self.assertEqual(len({g['assetFile'] for g in groups if g['assetFile']}),sum(g['assetFile'] is not None for g in groups))
        for g in groups:self.assertEqual(g['occurrences'],sum(refs[i]['occurrences'] for i in g['aliasIndices']))
    def test_alias_scope(self):
        groups=self.meta['destinationIndex'];refs=self.meta['archivedReferences']
        g=next(g for g in groups if g['assetFile']=='atlas-v100.html');self.assertEqual(len(g['aliasIndices']),4)
        self.assertTrue(any('All-Order Gowers & Extremals' in display_label(r['label']) for r in refs))
        self.assertTrue(any('All-Order Gowers &amp; Extremals' in r['label'] for r in refs))
        records=[{'url':u,'occurrences':1} for u in ['https://example.com/x#one','https://example.com/x#two','https://example.com/x?y=1','https://example.com/x?y=2','https://example.com/rev/a','https://example.com/rev/b','javascript:alert(1)']]
        self.assertEqual(len(destination_index([],records)),len(records))
        self.assertEqual(display_label('literal A & B &amp; C'),'literal A & B & C')
    def test_public_only(self):
        for x in self.meta['files']:self.assertFalse('/' in x['file'])
        self.assertNotIn('file://',(D/'index.html').read_text(encoding='utf8'))
    def test_unsafe_nav(self):
        self.assertIsNone(safe_link('javascript:alert(1)'))
        self.assertIsNone(safe_link('../../private'))
    def test_render_from_same_records(self):
        for n,v in render(self.legacy,self.meta['files']).items():self.assertEqual((D/n).read_bytes(),v)
if __name__=='__main__':unittest.main(verbosity=2)
