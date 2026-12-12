"""Check what players receive, including the existing play.html bookmark."""
from html.parser import HTMLParser
from urllib.parse import urljoin

TITLE = '置き配トラップ〜Porch Pirate Trap〜'
GAME = 'https://chameleonjp.com/porch_pirate/'
LAB = 'https://chameleonjp.com/chameleonjp_lab/'


class Home(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.links = []
        self.logos = []

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        name = fields.get('id')
        if name:
            self.ids.append(name)
        if tag == 'a' and name == 'otherGames':
            self.links.append(fields.get('href'))
        if tag == 'img' and fields.get('alt') == TITLE:
            self.logos.append(urljoin(GAME, fields.get('src', '')))


def check_home(page, logo):
    home = Home()
    home.feed(page)
    assert '<title>' + TITLE + '</title>' in page, 'Outdated game title'
    assert home.links == [LAB], 'Missing or incorrect Lab link'
    assert home.ids.index('openShop') < home.ids.index('rules') < home.ids.index('otherGames')
    assert home.logos == [GAME + 'assets/art/wordmark.svg?v=2'], 'Unexpected logo'
    assert '<title>' + TITLE + '</title>' in logo, 'Outdated title artwork'
