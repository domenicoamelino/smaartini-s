"""Validate the static site without network access."""
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key == 'id':
                self.ids.add(value)
            if key in ('href','src') and value:
                self.urls.append(value)


def main(root):
    pages = {}
    errors = []
    if not (root/'index.html').is_file():
        raise SystemExit('Pass the built site root')
    files = ([root/'index.html', *(root/'docs').rglob('*.html')]
             if (root/'docs/deploy.html').exists() else root.rglob('*.html'))
    for f in files:
        p = Links()
        p.feed(f.read_text(encoding='utf-8'))
        pages[f.resolve()] = p
    for f, p in pages.items():
        for link in p.urls:
            u = urlsplit(link)
            if u.scheme or u.netloc:
                continue
            target = (f.parent/unquote(u.path)).resolve() if u.path else f
            if target.is_dir():
                target = target/'index.html'
            if (not target.is_relative_to(root) or not target.is_file()
                    or (u.fragment and target in pages and unquote(u.fragment) not in pages[target].ids)):
                errors.append(f'{f.name} -> {link}')
    if errors:
        raise SystemExit(chr(10).join(errors))
    print('Validated links and assets on', len(pages), 'pages')


if __name__ == '__main__':
    main(Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve())
