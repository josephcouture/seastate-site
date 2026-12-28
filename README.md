# seastatecyber.com

The information page for Sea State, a cyber range for offshore wind. Plain static files, served by GitHub Pages.

Outside requests: Cloudflare Web Analytics, which counts visits and sets no cookies, and Web3Forms, which delivers messages from the contact form.

IBM Plex is used under the SIL Open Font License (`fonts/LICENSE.txt`). Everything else © 2026 Sea State, all rights reserved.

## Before publishing

A push to `main` publishes the site. `python3 check.py` checks the links, pictures, repeated figures, security policy and contact form first, and sends nothing. To run it before every push, turn the hook on once in each clone:

    git config core.hooksPath .githooks
