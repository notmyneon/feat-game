import unittest
from importer import parse_kworb, match, build, title_key

# Synthetic HTML reproducing the table structure; counts are test values.
HTML='''<p>Last updated: 2026/12/11</p><table>
<tr><td><a href="https://open.spotify.com/track/a">FE!N (feat. Playboi Carti)</a></td><td>1,000</td><td>10</td></tr>
<tr><td><a href="https://open.spotify.com/track/b">LOST FOREVER (feat. Westside Gunn)</a></td><td>100</td><td>1</td></tr>
<tr><td><a href="https://open.spotify.com/track/c">FE!N - Instrumental</a></td><td>9</td><td>1</td></tr>
<tr><td>* <a href="https://open.spotify.com/track/d">LOST FOREVER</a></td><td>50</td><td>1</td></tr></table>'''
def ac(name): return {'name':name,'artist':{'id':name,'name':name}}
def track(title,*guests): return {'title':title,'artist-credit':[ac('Travis Scott'),*[ac(g) for g in guests]]}
def album(tracks): return {'title':'UTOPIA','id':'test','artist-credit':[ac('Travis Scott')],'media':[{'tracks':tracks}]}
class ImportTests(unittest.TestCase):
    def setUp(self): self.rows,self.date=parse_kworb(HTML)
    def test_parse(self): self.assertEqual(len(self.rows),4);self.assertEqual(self.date,'2026-12-11')
    def test_match(self): self.assertEqual(match('FE!N',self.rows)[0]['streams'],1000);self.assertEqual(match('LOST FOREVER',self.rows)[0]['streams'],100)
    def test_version(self): self.assertNotEqual(title_key('FE!N'),title_key('FE!N - Instrumental'))
    def test_ambiguous(self): self.assertEqual(match('FE!N',self.rows+[{**self.rows[0],'url':'another'}])[1],'ambiguous')
    def test_scoring(self):
        a=build(album([track('FE!N','Playboi Carti'),track('LOST FOREVER','Westside Gunn')]),self.rows,'test',self.date)
        self.assertEqual([(x['artist'],x['points']) for x in a['answers']],[('Westside Gunn',100),('Playboi Carti',10)]);self.assertFalse(a['approved'])
    def test_multiple_appearances(self):
        a=build(album([track('FE!N','Guest'),track('LOST FOREVER','Guest')]),self.rows,'test',self.date)
        self.assertEqual(a['answers'][0]['streams'],100)
    def test_missing(self):
        a=build(album([track('FE!N','Guest'),track('missing','Guest')]),self.rows,'test',self.date)
        self.assertIsNone(a['answers'][0]['points']);self.assertTrue(a['review_issues'])
if __name__=='__main__': unittest.main()
