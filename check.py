#!/usr/bin/env python3
"""Checks the site before a push publishes it. Needs Python 3 and Chrome or Edge. Sends nothing."""
import json, os, re, shutil, struct, subprocess, sys, tempfile
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = 'https://seastatecyber.com/'
HOSTS = {'seastatecyber.com', 'api.web3forms.com', 'static.cloudflareinsights.com', 'cloudflareinsights.com', 'web3forms.com'}
# Text that has to agree across the page. When a figure changes, change every place and then this list.
FIGURES = ['Fifty of them', 'Five have controllers', 'The other 45', '45 stop commands', 'manages 45 of the turbines',
           'All 45 confirmed in 0.11 seconds', '45 of 45 confirmed over one association in 0.11 seconds',
           '45 of 50 turbines stopped', '322.1 MW', '34.6 MW', '37.9 megawatts and 5 turbines online',
           '37.9 MW, 5 online', '50 of 50 generating', '15 scripted attack chains', 'Four facilitated scenarios']
problems = []


def bad(text):
    problems.append(text)


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def webp_size(b):
    kind = b[12:16]
    if kind == b'VP8X':
        return int.from_bytes(b[24:27], 'little') + 1, int.from_bytes(b[27:30], 'little') + 1
    if kind == b'VP8L':
        n = int.from_bytes(b[21:25], 'little')
        return (n & 0x3fff) + 1, (n >> 14 & 0x3fff) + 1
    return tuple(v & 0x3fff for v in struct.unpack('<HH', b[26:30]))


def check_page(html, js):
    page = Page()
    page.feed(html)
    ids = [a['id'] for _, a in page.tags if a.get('id')]
    for i in sorted({i for i in ids if ids.count(i) > 1}):
        bad(f'two elements have the id "{i}"')
    links = [(t, a[k]) for t, a in page.tags for k in ('href', 'src', 'poster') if a.get(k)]
    links += [('css', u) for u in re.findall(r'url\(([^)]+)\)', html)]
    links += [('meta', a['content']) for t, a in page.tags if a.get('property') == 'og:image']
    for tag, url in links:
        if url.startswith(SITE):
            url = url[len(SITE):] or 'index.html'
        if url.startswith('#'):
            if url != '#top' and url[1:] not in ids:
                bad(f'link to {url}, which is not on the page')
        elif not re.match(r'\w+:', url) and not (ROOT / url).is_file():
            bad(f'{tag} points to {url}, which does not exist')
    for tag, a in page.tags:
        if tag == 'img':
            if 'alt' not in a:
                bad(f'{a.get("src")} has no alt text')
            f = ROOT / a.get('src', '')
            if f.suffix == '.webp' and f.is_file():
                size = webp_size(f.read_bytes())
                if size != (int(a.get('width', 0)), int(a.get('height', 0))):
                    bad(f'{a["src"]} is {size[0]}x{size[1]}, but the page says {a.get("width")}x{a.get("height")}')
        if tag == 'script' and not a.get('src'):
            bad('a script is written into index.html; the security policy blocks it, so put it in site.js')
        for k in a:
            if k.startswith('on'):
                bad(f'<{tag}> has {k}=, which the security policy blocks')
    for host in sorted(set(re.findall(r'https?://([\w.-]+)', html + js)) - HOSTS):
        bad(f'new outside address: {host}')
    if 'http-equiv="Content-Security-Policy"' not in html:
        bad('the security policy is missing')
    for text in FIGURES:
        if text not in html:
            bad(f'"{text}" is gone from the page; check that the other figures still agree')


# Runs in a copy of the page, with the network call replaced.
FORM_TEST = r"""
(async () => {
  const out = [], $ = id => document.getElementById(id), wait = ms => new Promise(r => setTimeout(r, ms));
  const reply = (body, status) => async () => { await wait(20); return new Response(body, { status }); };
  const cases = {
    'a good message': [reply('{"success":true}', 200), 'Hi', 1, 'Message sent', ''],
    'too many messages': [reply('{}', 429), 'Hi', 1, 'Too many messages', 'Hi'],
    'a server error': [reply('x', 500), 'Hi', 1, 'wasn\u2019t sent', 'Hi'],
    'a network failure': [async () => { throw new TypeError('x'); }, 'Hi', 1, 'may not have been sent', 'Hi'],
    'a blank message': [reply('{"success":true}', 200), '   ', 0, 'Write a message', ''],
  };
  for (const [name, [answer, text, sends, says, kept]] of Object.entries(cases)) {
    let n = 0;
    window.fetch = (...a) => { n++; return answer(...a); };
    $('name').value = 'A'; $('email').value = 'a@example.com'; $('message').value = text;
    const b = document.querySelector('#form button');
    b.click(); b.click(); await wait(150);
    if (n !== sends) out.push(`${name}: sent ${n} times, expected ${sends}`);
    if (!$('said').textContent.includes(says)) out.push(`${name}: the page said "${$('said').textContent}"`);
    if ($('message').value !== kept) out.push(`${name}: the message box holds "${$('message').value}"`);
  }
  const p = document.createElement('pre'); p.id = 'check-result'; p.textContent = JSON.stringify(out); document.body.append(p);
})().catch(e => { const p = document.createElement('pre'); p.id = 'check-result'; p.textContent = JSON.stringify([String(e)]); document.body.append(p); });
"""


def browser():
    names = ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome', 'msedge', 'microsoft-edge']
    paths = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
             '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge']
    for base in ('PROGRAMFILES', 'PROGRAMFILES(X86)', 'LOCALAPPDATA'):
        if os.environ.get(base):
            paths += [os.path.join(os.environ[base], *p) for p in
                      (('Google', 'Chrome', 'Application', 'chrome.exe'), ('Microsoft', 'Edge', 'Application', 'msedge.exe'))]
    return next(filter(None, map(shutil.which, names)), None) or next((p for p in paths if os.path.isfile(p)), None)


def check_form(html, js):
    exe = browser()
    if not exe:
        return bad('the form was not tested: Chrome or Edge was not found')
    html = re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>', '', html)
    html = re.sub(r'<video.*?</video>', '<video id="video"></video>', html, flags=re.S)
    html = html.replace('<script src="site.js"></script>', f'<script>{js}</script><script>{FORM_TEST}</script>')
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        page = Path(d, 'page.html')
        page.write_text(html, encoding='utf-8')
        try:
            run = subprocess.run([exe, '--headless=new', '--disable-gpu', '--no-first-run', f'--user-data-dir={d}/profile',
                                  '--host-resolver-rules=MAP * 127.0.0.1:9', '--virtual-time-budget=8000', '--dump-dom',
                                  page.as_uri()], capture_output=True, timeout=60)
        except subprocess.TimeoutExpired:
            return bad('the form test did not finish')
    found = re.search(r'<pre id="check-result">(.*?)</pre>', run.stdout.decode('utf-8', 'replace'), re.S)
    if not found:
        return bad('the form test gave no result')
    for text in json.loads(found[1].replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')):
        bad('form, ' + text)


if __name__ == '__main__':
    html, js = ((ROOT / f).read_text(encoding='utf-8') for f in ('index.html', 'site.js'))
    check_page(html, js)
    check_form(html, js)
    for p in problems:
        print('PROBLEM:', p)
    print(f'{len(problems)} problem(s). Fix them before publishing.' if problems else
          'All checks passed. Not checked: whether the claims are true, or what the pictures and film show.')
    sys.exit(bool(problems))
