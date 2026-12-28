{
  const v = document.getElementById('video');
  // Visit counter: Cloudflare Web Analytics, on the real site only. The token is public by design.
  const token = 'cba69979a77148e7b27be47839631005';
  if (/^(www\.)?seastatecyber\.com$/.test(location.hostname)) {
    const s = document.createElement('script');
    s.type = 'module';
    s.src = 'https://static.cloudflareinsights.com/beacon.min.js';
    s.dataset.cfBeacon = JSON.stringify({ token });
    document.head.append(s);
  }
  // Contact form: Web3Forms emails the message on. Its key is public by design and only identifies the inbox.
  const form = document.getElementById('form'), said = document.getElementById('said'), send = form.querySelector('button');
  // The result shows under the button; a problem with one field shows under that field, so both fit on a short screen.
  // Both jump there: a smooth scroll is sometimes dropped, which leaves the message off screen.
  const say = (text, bad, field) => {
    form.querySelector('[aria-describedby]')?.removeAttribute('aria-describedby');
    (field || send).after(said);
    said.textContent = text; said.classList.toggle('bad', !!bad);
    if (field) { field.setAttribute('aria-describedby', 'said'); field.focus({ preventScroll: true }); field.scrollIntoView({ block: 'center', behavior: 'instant' }); }
    else if (text) said.scrollIntoView({ block: 'nearest', behavior: 'instant' });
  };
  let busy = false;   // the button stays focusable while sending, so keyboard users keep their place
  form.addEventListener('submit', async e => {
    e.preventDefault();
    if (busy) return;
    for (const f of [form.elements.name, form.elements.message]) {
      f.value = f.value.trim();
      if (!f.value) { say(f.id === 'name' ? 'Add your name, then send it again.' : 'Write a message, then send it again.', true, f); return; }
    }
    busy = true; send.setAttribute('aria-disabled', 'true'); send.textContent = 'Sending…'; say('');
    try {
      const r = await fetch(form.action, { method: 'POST', headers: { Accept: 'application/json' }, body: new FormData(form), signal: AbortSignal.timeout?.(20000) });
      const d = await r.json().catch(() => ({}));
      if (r.ok && d.success) { form.reset(); say('Message sent. Thanks for getting in touch.'); }
      else say(r.status === 429 ? 'Too many messages were sent just now. Wait a few minutes, then send it again.' : 'Your message wasn’t sent. Your text is still here, so try again in a few minutes.', true);
    } catch { say('Your message may not have been sent. Check your connection, or try another network: some workplaces block the service that delivers it.', true); }
    busy = false; send.removeAttribute('aria-disabled'); send.textContent = 'Send message';
  });
  document.getElementById('play').addEventListener('click', () => { v.play().catch(() => {}); });
}
