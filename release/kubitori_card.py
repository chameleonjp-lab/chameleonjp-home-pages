"""Add just Running Farmer to the two approved Lab pages at packaging time."""
from html import escape
import json

import kubitori
from lab_update import CARD, DIRECTORY, GUIDE, GUIDE_SERVED, SLOT, digest

LISTED = '2f3907cb4d3b8c49cc4a8115ff2783d780a94f55890fada063da8335c3948d24'
TITLE = '首獲り百姓'
TITLED = '50288f8efac2fea1d27d7a7f3aae71c7946ff10947a87ac806730db87955d2f0'
# Build the pinned older layers first, then update only this listing.
ARCHIVE_TITLE = '首取り百姓'
# Same locale order as LabI18n and the game.
DESCRIPTIONS = [
    '丸腰の百姓が関ヶ原を駆け抜ける。前転、ジャンプ、後退で矢や騎馬をかわし、1,000m先の敵本陣を目指せ！',
    'Run through Sekigahara as an unarmed farmer. Roll, jump and step back to dodge arrows and cavalry on your 1,000 m dash to the enemy camp!',
    'Cruza Sekigahara como un campesino desarmado. Rueda, salta y retrocede para esquivar flechas y jinetes hasta llegar al campamento enemigo, a 1.000 m.',
    'Corra por Sekigahara como um camponês sem armas. Role, pule e recue para desviar das flechas e da cavalaria até o acampamento inimigo, a 1.000 m.',
    '赤手空拳的农夫冲进关原战场。翻滚、跳跃、后退，躲开飞箭与骑兵，直奔1,000米外的敌军大营！',
    'Un paysan sans arme traverse Sekigahara. Roulez, sautez et reculez pour éviter les flèches et la cavalerie sur les 1 000 m qui vous séparent du camp ennemi !',
    'Laufe als unbewaffneter Bauer durch Sekigahara. Rolle, springe und weiche zurück, um Pfeilen und Reitern zu entkommen. Das feindliche Lager ist 1.000 m entfernt!',
    '맨손의 농부가 세키가하라를 달린다. 구르기, 점프, 후퇴로 화살과 기병을 피해 1,000m 앞의 적진에 도달하세요!',
    'Безоружный крестьянин бежит через Сэкигахару. Кувыркайтесь, прыгайте и отступайте, чтобы увернуться от стрел и конницы. До лагеря врага 1 000 м!',
    'Attraversa Sekigahara nei panni di un contadino disarmato. Rotola, salta e indietreggia per evitare frecce e cavalieri e raggiungere il campo nemico a 1.000 m!',
    '赤手空拳的農夫衝進關原戰場。翻滾、跳躍、後退，閃過飛箭與騎兵，直奔1,000公尺外的敵軍大營！',
    'Jadilah petani tak bersenjata di Sekigahara. Berguling, melompat, dan mundur untuk menghindari panah dan pasukan berkuda menuju markas musuh sejauh 1.000 m!',
    'Silahsız bir çiftçi olarak Sekigahara’da koş. Yuvarlan, zıpla ve geri çekil. Oklardan ve süvarilerden kaçarak 1.000 m uzaktaki düşman kampına ulaş!',
    'Vào vai nông dân tay không băng qua Sekigahara. Lăn, nhảy và lùi để tránh tên và kỵ binh trên đường tới trại địch cách 1.000 m!',
    'สวมบทชาวนามือเปล่าวิ่งฝ่าสมรภูมิเซกิงาฮาระ กลิ้ง กระโดด และถอยหลบลูกธนูกับทหารม้า เพื่อไปให้ถึงค่ายศัตรูที่อยู่ห่างออกไป 1,000 เมตร!'
]
ROWS = [[ARCHIVE_TITLE] + ['Running Farmer'] * 14, DESCRIPTIONS]
WORDS = ('\n  <script>window.LabI18nRows = (window.LabI18nRows || []).concat('
         + json.dumps(ROWS, ensure_ascii=False).replace('<', r'\u003c') + ');</script>').encode()
ENTRY = f'''        <li itemprop="mentions" itemscope itemtype="https://schema.org/VideoGame">
          <h3 id="title-kubitori_hyakushou"><a itemprop="url" href="{kubitori.SITE}"><img class="guide-cover" itemprop="image" src="{kubitori.SITE}{kubitori.IMAGE}" width="1200" height="630" alt="" loading="lazy" decoding="async" /><span itemprop="name">{ARCHIVE_TITLE}</span></a></h3>
          <p itemprop="description">{escape(DESCRIPTIONS[0])}</p>
        </li>
'''.encode()


def after(data, marker, extra):
    if data.count(marker) != 1:
        raise ValueError('Expected one Running Farmer insertion point')
    return data.replace(marker, marker + extra, 1)


def guide(data):
    if digest(data) != GUIDE_SERVED or data.count(SLOT + CARD) != 1 or b'kubitori_hyakushou' in data:
        raise ValueError('Unexpected guide before Running Farmer')
    return after(after(data, b'</title>', WORDS), SLOT, ENTRY)


def original_guide(data):
    # games.html is also an input on future releases. Only accept our exact
    # additions in their exact positions on top of the reviewed guide.
    if TITLE.encode() in data:
        data = title_edit(GUIDE, data, reverse=True)
    base = data.replace(ENTRY, b'', 1).replace(WORDS, b'', 1)
    if guide(base) != data:
        raise ValueError('Unexpected Running Farmer guide')
    return base


def directory(data):
    if digest(data) != kubitori.SERVED:
        raise ValueError('Unexpected directory before Running Farmer')
    data = after(data, b'</title>', WORDS)
    item = dict(slug='kubitori_hyakushou', title=ARCHIVE_TITLE, url=kubitori.SITE,
                description=DESCRIPTIONS[0], releaseDate='2026-12-22',
                displayOrder=79, isActive=True, playOnly=True)
    payload = json.dumps(item, ensure_ascii=False).replace('<', r'\u003c')
    helper = '''
    function addRunningFarmer() {
      const farmer = %s;
      areaByGame.set(farmer.slug, "action");
      GAMES = [...GAMES.filter(game => game.slug !== farmer.slug), farmer];
    }

    function farmerUrl(game) {
      const lang = window.LabI18n?.getLanguage?.();
      return lang && lang !== "ja" ? game.url + "?lang=" + encodeURIComponent(lang) : game.url;
    }
''' % payload
    data = after(data, b'    if (catalog) void initDirectory();',
                 helper.encode())
    for step in (b'GAMES = withPlayOnlyGames(GAMES).map(withVerifiedPlayUrl);',
                 b'GAMES = withPlayOnlyGames(games);'):
        data = after(data, step, b'\n      addRunningFarmer();')
    data = after(data, b'    function buildShareMessage(item) {', r'''
      if (item.slug === "kubitori_hyakushou") {
        const t = window.LabI18n?.t || (text => text);
        return [t(item.title), t(item.description), "#首取り百姓", item.url].join("\n");
      }'''.encode())
    data = after(data, b'      link.href = onThisSite(game.url);', b'''
      if (game.slug === "kubitori_hyakushou") link.href = farmerUrl(game);''')
    return after(data, b'          translate(game.description || ""), game.slug].join(" "));', '''
        if (card && game.slug === "kubitori_hyakushou") {
          card.searchText += " " + searchKey("Running Farmer 首獲り百姓");
          for (const a of card.querySelectorAll(".actions > a, .game-thumbnail")) a.href = farmerUrl(game);
        }'''.encode())


def install(root):
    index = directory((root / DIRECTORY).read_bytes())
    page = guide((root / GUIDE).read_bytes())
    if digest(index) != LISTED:
        raise ValueError('Unexpected Running Farmer directory')
    (root / DIRECTORY).write_bytes(index)
    (root / GUIDE).write_bytes(page)


def check(root, outside):
    from amayadori_lab import unlisted_guide
    page = unlisted_guide((root / GUIDE).read_bytes())
    if TITLE.encode() in page:
        page = title_edit(GUIDE, page, reverse=True)
    if outside.get(DIRECTORY) != LISTED or outside.get(GUIDE) != digest(page):
        raise ValueError('Unexpected Lab upload')
    outside[GUIDE] = digest(original_guide(page))
    outside[DIRECTORY] = kubitori.SERVED


def title_edit(key, body, *, reverse=False):
    """Reversible so all earlier inventory checks still see their exact bytes."""
    if key == GUIDE:
        markers = [WORDS, ENTRY]
    elif key == DIRECTORY:
        markers = [WORDS, kubitori.ROW, f'"title": "{ARCHIVE_TITLE}"'.encode(),
                   f'"#{ARCHIVE_TITLE}"'.encode()]
    else:
        raise ValueError('Unexpected Running Farmer title path')
    for old in markers:
        new = old.replace(ARCHIVE_TITLE.encode(), TITLE.encode())
        new = new.replace(b'assets/images/share.jpg"', b'assets/images/share.jpg?v=title1"')
        if reverse:
            old, new = new, old
        if body.count(old) != 1 or new in body:
            raise ValueError('Missing or ambiguous title in ' + key)
        body = body.replace(old, new, 1)
    return body


def install_title(root):
    for key in (DIRECTORY, GUIDE):
        path = root / key
        path.write_bytes(title_edit(key, path.read_bytes()))


def check_title(root, outside):
    for key in (DIRECTORY, GUIDE):
        current = (root / key).read_bytes()
        if digest(current) != outside.get(key):
            raise ValueError('Unexpected Running Farmer title inventory')
        outside[key] = digest(title_edit(key, current, reverse=True))
