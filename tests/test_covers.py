"""Cover pictures: found on the book pages, asked for once, and a broken lookup is said."""
import datetime, unittest, urllib.error
from unittest import mock
from files import Case
from shelves import amazon, covers

PAGE = '<html><title>A Book</title>%s</html>'
HIT = PAGE % '"hiRes":"https://m.media-amazon.com/images/I/91Atp99hsZL._SL1500_.jpg"'
MISS = PAGE % '<img id="new" src="https://m.media-amazon.com/images/I/41unknown.jpg">'


class Match(unittest.TestCase):
    def test_every_known_way_the_main_image_is_written(self):
        for markup in ('"hiRes":"https://m.media-amazon.com/images/I/91Atp99hsZL._SL1500_.jpg"',
                       '"hiRes":"https://m.media-amazon.com/images/W/MEDIAX_1-T1/images/I/91Atp99hsZL._SL1500_.jpg"',
                       'data-a-dynamic-image="{&quot;https://m.media-amazon.com/images/I/91Atp99hsZL._SY342_.jpg&quot;:[342,214]}"',
                       'data-old-hires="https://m.media-amazon.com/images/I/91Atp99hsZL._SL1500_.jpg"',
                       '<img alt="x" src="https://m.media-amazon.com/images/I/91Atp99hsZL._SY445_.jpg" id="landingImage">',
                       '<img id="ebooksImgBlkFront" src="https://images-na.ssl-images-amazon.com/images/I/91Atp99hsZL.jpg">',
                       '"hiRes":null,"thumb":"x","large":"https://m.media-amazon.com/images/I/91Atp99hsZL._SX342_.jpg"',
                       '<meta property="og:image" content="https://m.media-amazon.com/images/I/91Atp99hsZL.jpg">'):
            self.assertEqual(covers.find(PAGE % markup), '91Atp99hsZL', markup)

    def test_some_other_picture_on_the_page_is_not_the_cover(self):
        self.assertIsNone(covers.find(MISS))


class Fetch(Case):
    def ensure(self, pages, asins=None):
        self.asked = []
        class Session:
            def get(_, path):
                self.asked.append(path.rsplit('/', 1)[1]); page = pages[self.asked[-1]]
                if isinstance(page, Exception): raise page
                return path, page
            def save(_): pass
        with mock.patch.object(amazon, 'Session', lambda file: Session()), mock.patch.object(covers.time, 'sleep'):
            return covers.ensure(self.data, asins or list(pages), log=lambda *a, **k: None)

    def saved(self): return self.read('covers.json')

    def test_a_run_of_misses_stops_says_so_and_is_not_remembered(self):
        self.ensure({f'B{i}': MISS for i in range(20)})
        self.assertEqual(len(self.asked), 5)
        self.assertEqual(self.saved(), {})
        note = (self.data / covers.BROKEN).read_text()
        self.assertIn('A Book', note); self.assertIn('41unknown', note)

    def test_a_miss_next_to_a_hit_is_remembered_and_clears_the_warning(self):
        (self.data / covers.BROKEN).write_text('old')
        self.ensure({'B1': MISS, 'B2': HIT})
        self.assertEqual({a: v['img'] for a, v in self.saved().items()}, {'B1': None, 'B2': '91Atp99hsZL'})
        self.assertFalse((self.data / covers.BROKEN).exists())

    def test_a_page_that_is_gone_is_told_apart_from_one_without_a_cover(self):
        gone = urllib.error.HTTPError('u', 404, 'Not Found', {}, None)
        self.ensure({'B1': MISS, 'B2': HIT, 'B3': gone})
        self.assertEqual({a: v.get('gone') for a, v in self.saved().items()}, {'B1': False, 'B2': None, 'B3': True})
        self.assertEqual(covers.dead(self.data), {'B3'})

    def test_misses_saved_before_that_are_tried_once_more(self):
        self.write('covers.json', ({'B1': {'img': None, 'at': '2099-01-01'}, 'B2': {'img': None, 'at': '2099-01-01', 'gone': True}}))
        self.ensure({'B1': HIT, 'B2': HIT})
        self.assertEqual(self.asked, ['B1'])

    def test_misses_from_the_broken_weeks_are_tried_again(self):
        self.write('covers.json', ({'B1': {'img': None, 'at': '2026-12-16'}}))
        self.assertEqual(self.ensure({'B1': HIT})['B1']['img'], '91Atp99hsZL')

    def test_the_log_says_what_is_counted_and_what_is_looked_up(self):
        said = []; today = datetime.date.today().isoformat()
        self.write('covers.json', {'B1': {'img': 'x', 'at': today}, 'B2': {'img': None, 'at': today, 'gone': True}})
        with mock.patch.object(covers, 'wanted', lambda data: ['B1', 'B2', 'B3', 'B4', 'B5']), mock.patch.object(covers, 'ensure'), mock.patch.object(amazon, 'log', lambda *a: said.append(' '.join(map(str, a)))):
            covers.fill(self.data, 2); covers.fill(self.data, 9)
        self.assertRegex(said[0], r'^covers: 4 of the 5 books .*not only yours.*none for 1 .* 3 are still .*looking up 2 '); self.assertIn('looking up 3 ', said[1])

    def test_covers_on_the_series_pages_need_no_fetch(self):
        self.write('preorders.json', ({'S': {'items': [{'num': '1', 'asin': 'B1', 'img': 'abc'}]}, 'E': {'error': 'x'}}))
        self.assertEqual(self.ensure({'B1': HIT})['B1']['img'], 'abc')
        self.assertEqual(self.asked, [])
