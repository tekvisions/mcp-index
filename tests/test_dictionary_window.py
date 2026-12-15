"""The shared deflate dictionary must leave room in the 32 KB window for the page's own shared <head>/header.

Dec 14 2026 (GMI-4 merge, run 49461221356): the first rendered page under 32 KB was 32,413 bytes, so it became
the dictionary. Deflate can only reach 32,768 bytes back, so once a page's first few hundred bytes were written
its shared <head> and header (about 7 KB) could no longer reference the dictionary's copy. Pages packed ~40%
larger, pages.bin passed the 210 MB budget (ReleaseError 'Function package byte budget exceeded') and the push
deploy failed. On Dec 14 17:33 UTC the dictionary was a 19,838-byte page and pages.bin was 170.8 MB."""
import unittest
import release_pipeline
import test_packed_dictionary as packed
from test_packed_dictionary import server


def near_32kb(name):
 # one remote header renders a ~31.4 KB page: under 32 KB, so the old rule took it as the dictionary
 s=server(name,60);s['server']['remotes'][0]['headers']=s['server']['remotes'][0]['headers'][:1];return s


class DictionaryWindow(unittest.TestCase):
 build=packed.PackedDictionary.build

 def test_dictionary_leaves_window_room_for_the_shared_head(self):
  dictionary,pages=self.build([near_32kb('org.example/zz-big')]+[server(f'org.example/small-{i}',0) for i in range(3)])
  first=min(pages.values(),key=lambda p:p['offset'])
  self.assertGreater(first['bytes'],release_pipeline.DICT_PAGE_MAX,'fixture must render a first page between the cap and 32 KB')
  self.assertLessEqual(first['bytes'],32768)
  self.assertLessEqual(len(dictionary),release_pipeline.DICT_PAGE_MAX,len(dictionary))
  self.assertIn(len(dictionary),{p['bytes'] for p in pages.values()},'dictionary must be one whole page')
  small=[p['length'] for p in pages.values() if p['bytes']<=release_pipeline.DICT_PAGE_MAX]
  self.assertTrue(all(n<1000 for n in small),small)

 def test_fallback_dictionary_also_fits_under_the_cap(self):
  dictionary,pages=self.build([server(f'org.example/big-{i}',60) for i in range(3)])
  self.assertTrue(all(p['bytes']>release_pipeline.DICT_PAGE_MAX for p in pages.values()))
  self.assertLessEqual(len(dictionary),release_pipeline.DICT_PAGE_MAX)
  self.assertTrue(dictionary.startswith(b'<!DOCTYPE html>'),dictionary[:60])
  self.assertTrue(dictionary.rstrip().endswith(b'</html>'),dictionary[-60:])


if __name__=='__main__':unittest.main()
