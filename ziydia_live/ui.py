"""Drive the visible public interface. No requests to a guessed private endpoint."""

import time
from urllib.parse import urlsplit

from .browser import session
from .core import (
    AUTHOR,
    BOOK,
    PAGE,
    SEARCH,
    SITE,
    Failure,
    classify,
    link,
    normalized,
    parse_page,
    stamp,
)

# Keep only visible results from the current results section, never site-wide links.
RESULTS_JS = r"""
const visible=e=>!!(e&&e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden');
const sections=[...document.querySelectorAll('.search-results-card,[data-search-results],.search-results,#search-results')].filter(visible);
const links=[], labels=[], cards=[];
for(const box of sections){
  for (const a of box.querySelectorAll('a[href]')){
    if(visible(a)&& /\/book\/\d+\/(?:page|p)\//.test(a.pathname)){
      links.push(a.href);
      const container=a.closest('li,article,[role=listitem]')||a;
      labels.push(container.innerText.trim().slice(0,160));
    }
  }
  for(const el of box.querySelectorAll('button,[role=button],[wire\\:click]')){
    if(!visible(el))continue;
    const t=el.innerText.trim();
    if(/(?:الصفحة|صفحة|ص\s*[:.])\s*[٠-٩0-9]/.test(t)&&t.length>24)cards.push(el);
  }
}
const query=[...document.querySelectorAll('input')].find(e=>visible(e)&&
    (e.id==='search-input'||e.id==='search-input-mobile'||e.getAttribute('wire:model.live')==='query'));
return {links,labels,cards,query:query?.value||'',notice:sections.map(e=>e.innerText).join('\n').slice(0,2000),
        loading:sections.some(e=>[...e.querySelectorAll('[aria-busy=true],[wire\\:loading]')].some(visible))};
"""


def is_site(url):
    u = urlsplit(url)
    return u.scheme == "https" and u.netloc == "ziydia.com"


def check_network(net, start=0):
    observed = net.items[start:]
    for _, _, status, after in observed:
        if status == 429:
            raise Failure("RATE_LIMITED", 429, after)
    if net.failed:
        raise Failure("NETWORK_MONITOR_FAILED")
    for method, path, status, after in observed:
        if (
            method == "POST"
            or path in ("/search", "/")
            or path.startswith(("/book/", "/authors/"))
        ) and (status == 0 or status >= 400):
            if status == 0:
                raise Failure("NETWORK_ERROR")
            if status in (408, 500, 502, 503, 504):
                raise Failure("TRANSIENT", status, after)
            raise Failure("HTTP_ERROR", status, after)


class Browser:
    def __init__(self, gate, log, show=False):
        self.gate, self.log, self.show = gate, log, show

    def __enter__(self):
        self.ctx = session()
        self.driver, self.net = self.ctx.__enter__()
        self.log["last_step"] = "browser_started"
        return self

    def __exit__(self, *args):
        return self.ctx.__exit__(*args)

    def js(self, script, *args):
        return self.driver.execute_script(script, *args)

    def text(self):
        return self.js("return document.body?.innerText || ''")

    def check(self, start):
        check_network(self.net, start)
        if not is_site(self.driver.current_url):
            raise Failure("INVALID_REDIRECT")
        if "حظرك مؤقت" in self.driver.title:
            raise Failure("RATE_LIMITED", 429)

    def get(self, url):
        if not is_site(url):
            raise Failure("INVALID_LINK")
        self.gate.wait()
        n = len(self.net.items)
        try:
            self.driver.get(url)
        finally:
            self.gate.mark()
            check_network(self.net, n)
        self.check(n)
        codes = [
            x[2]
            for x in self.net.items[n:]
            if x[1] == urlsplit(url).path and x[0] == "GET"
        ]
        if not codes or not any(200 <= c < 300 for c in codes):
            raise Failure("UNCONFIRMED_NAVIGATION")
        self.log["http"] = codes[-1]
        return n

    def landing(self):
        try:
            n = self.get(SEARCH)
        except Failure as exc:
            if exc.http not in (404, 410):
                raise
            self.get(SITE + "/")
            href = self.js(
                """return [...document.links].find(a=>a.innerText.trim()==='البحث')?.href"""
            )
            if not href or not is_site(href):
                raise Failure("SEARCH_MOVED")
            n = self.get(href)
        self.log.update(
            site_open=True,
            last_step="search_open",
            url=self.driver.current_url.split("?")[0],
        )
        # A single book form may have a static label. If a tab or radio is actually
        # offered, activate it before choosing any filters or typing the query.
        scope = self.js("""
            const el=[...document.querySelectorAll('[role=tab],label,button,a[href]')].find(e=>
                e.getClientRects().length && e.innerText.trim()==='نصوص الكتب');
            if(!el||el.matches('[aria-selected=true],[aria-pressed=true],.active')||
                el.querySelector('input:checked'))return null;
            if(el.href&&new URL(el.href).origin!==location.origin)return null;
            if(el.matches('[role=tab],a[href],button[type=button]')||el.querySelector('input[type=radio]'))
                return el;
            return null
        """)
        if scope:
            self.gate.wait()
            self.check(n)
            scope.click()
            self.gate.mark()
            self.log["scope_clicked"] = True
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            self.check(n)
            form = self.js("""
                const q=[...document.querySelectorAll('input')].find(e=>e.getClientRects().length &&
                    (e.id==='search-input'|| e.id==='search-input-mobile'||e.getAttribute('wire:model.live')==='query'));
                return q&&q.form&&window.Livewire&&document.body.innerText.includes('نصوص الكتب')?q:null
            """)
            if form is not None:
                self.log["last_step"] = "book_search_ready"
                self.log["scope_visible"] = True
                return form
            time.sleep(0.4)
        raise Failure("SEARCH_FORM_UNAVAILABLE")

    def checkbox(self, label, model):
        value = self.js(
            """
            const box=[...document.querySelectorAll('label')].find(e=>e.getClientRects().length &&
                [...e.querySelectorAll('input[type=checkbox]')].some(i=>i.getAttribute('wire:model')===arguments[1]) &&
                e.innerText.trim().replace(/\\s+[0-9٠-٩]+$/,'').trim()===arguments[0]);
            if(!box)return null;
            const field=box.querySelector('input[type=checkbox]');
            if(!field.checked) box.click();
            return field.checked;
        """,
            label,
            model,
        )
        if not value:
            raise Failure("FILTER_UNAVAILABLE")
        self.log["applied_filters"][model] = label

    def search(self, phrase, category, book, rank):
        q = self.landing()
        n = len(self.net.items)
        if category:
            self.checkbox(category, "categories")
        if book:
            # Select only an actual checkbox exposed by the site after typing its title.
            self.js(
                """
                const el=[...document.querySelectorAll('input')].find(e=>e.getClientRects().length&&e.placeholder.includes('البحث عن كتاب'));
                if(el){el.value=arguments[0];el.dispatchEvent(new Event('input',{bubbles:true}))}
            """,
                book,
            )
            time.sleep(3)
            self.check(n)
            self.checkbox(book, "books")
        self.gate.wait()
        self.check(n)
        before = self.js(RESULTS_JS)
        n = len(self.net.items)
        self.js(
            """
            const el=arguments[0];el.value=arguments[1];
            el.dispatchEvent(new Event('input',{bubbles:true}));
            el.form.requestSubmit()
        """,
            q,
            phrase,
        )
        self.log.update(
            submitted=True, last_step="query_submitted", submitted_at=stamp()
        )
        self.gate.mark()
        deadline = time.monotonic() + 32
        settled = 0
        while time.monotonic() < deadline:
            self.check(n)
            result = self.js(RESULTS_JS)
            sent = any(
                method == "POST" and 200 <= code < 300
                for method, _, code, _ in self.net.items[n:]
            )
            # Ignore the query field itself, pre-filled links and placeholder notices.
            changed = any(result[k] != before[k] for k in ("links", "notice", "cards"))
            complete = (
                sent
                and changed
                and not result["loading"]
                and normalized(result["query"]) == phrase
            )
            urls = list(dict.fromkeys(u for a in result["links"] if (u := link(a))))
            state = classify(result["links"], result["notice"], complete)
            if state == "EMPTY" and not result["cards"]:
                settled += 1
                if settled >= 3:
                    return "EMPTY", []
            else:
                settled = 0
            if state == "RESULTS":
                if self.show:
                    labels = {
                        link(a): normalized(t)
                        for a, t in zip(result["links"], result["labels"])
                    }
                    for index, url in enumerate(urls, 1):
                        print(index, labels.get(url, ""), url, flush=True)
                return state, urls
            if complete and result["cards"]:
                if self.show:
                    for index, card in enumerate(result["cards"], 1):
                        print(index, normalized(card.text)[:160], flush=True)
                if rank > len(result["cards"]):
                    raise Failure("NO_SUCH_RANK")
                self.log.update(
                    last_step="results_visible", results_visible=True, expanded=True
                )
                self.gate.wait()
                self.check(n)
                result["cards"][rank - 1].click()
                self.gate.mark()
                for _ in range(24):
                    time.sleep(0.5)
                    self.check(n)
                    url = link(self.driver.current_url)
                    if not url:
                        anchors = [
                            link(a) for a in self.js(RESULTS_JS)["links"] if link(a)
                        ]
                        url = anchors[0] if len(set(anchors)) == 1 else None
                    if url:
                        return "RESULTS", [url]
                raise Failure("RESULT_UNREADABLE")
            time.sleep(0.5)
        return "INCOMPLETE", []

    def document(self, url, kind):
        if link(url, kind) != url:
            raise Failure("INVALID_LINK")
        n = self.get(url)
        if link(self.driver.current_url, kind) != url:
            raise Failure("LOCATION_MISMATCH")
        # Wait for rendered content without requesting another copy of the page.
        deadline = time.monotonic() + 10
        while True:
            time.sleep(0.5)
            self.check(n)
            if link(self.driver.current_url, kind) != url:
                raise Failure("LOCATION_MISMATCH")
            body = self.text()
            if kind == PAGE:
                try:
                    parse_page(url, body)
                    break
                except Failure as exc:
                    if (
                        exc.status not in ("NO_HEADING", "EMPTY_BODY")
                        or time.monotonic() >= deadline
                    ):
                        raise
            elif (
                kind == BOOK
                and "معلومات الكتاب" in body
                and "المؤلف" in normalized(body)
            ):
                break
            elif (
                kind == AUTHOR
                and "تراجم الأعلام" in body
                and len(normalized(body.split("تراجم الأعلام")[-1])) >= 60
            ):
                break
            if time.monotonic() >= deadline:
                break
        if self.show and kind != PAGE:
            # Title and byline may come before the information heading.
            print(body, flush=True)
        return body

    def anchors(self, kind):
        return list(
            dict.fromkeys(
                s
                for a in self.js("return [...document.links].map(a=>a.href)")
                if (s := link(a, kind))
            )
        )

    def read(self, url, near):
        body = self.document(url, PAGE)
        info, passage = parse_page(url, body)
        self.log.update(location=info, last_step="body_open")
        if self.show:
            print(info, passage, flush=True)
        segment = ""
        if near:
            label = "التالي" if near == "next" else "السابقة"
            h = self.js(
                "return [...document.links].find(a=>a.innerText.trim()===arguments[0])?.href",
                label,
            )
            neighbor = link(h)
            if not neighbor or PAGE.fullmatch(neighbor)[1] != info["book_id"]:
                raise Failure("NO_NEIGHBOR_LINK")
            neighbor_info, segment = parse_page(neighbor, self.document(neighbor, PAGE))
            if neighbor_info == info:
                raise Failure("NO_NEIGHBOR_LINK")
            if self.show:
                print(neighbor_info, segment, flush=True)
            self.log["neighbor"] = neighbor_info
        card = next(
            (b for b in self.anchors(BOOK) if BOOK.fullmatch(b)[1] == info["book_id"]),
            None,
        )
        if not card:
            raise Failure("NO_BOOK_CARD")
        card_text = self.document(card, BOOK)
        if "معلومات الكتاب" not in card_text or "المؤلف" not in normalized(card_text):
            raise Failure("NO_BOOK_DATA")
        self.log.update(book_url=card, last_step="book_open")
        authors = self.anchors(AUTHOR)
        byline = self.js(
            "return [...document.links].filter(a=>a.href.includes('/authors/')&&a.innerText.trim()).map(a=>[a.href,a.innerText.trim()])"
        )
        relevant = [
            (link(u, AUTHOR), n)
            for u, n in byline
            if link(u, AUTHOR) in authors and n in card_text.split("معلومات الكتاب")[0]
        ]
        if len(set(u for u, _ in relevant)) != 1:
            raise Failure("AUTHOR_NOT_IDENTIFIED")
        author, name = relevant[0]
        bio = self.document(author, AUTHOR)
        if name not in bio or len(normalized(bio.split(name, 1)[-1])) < 60:
            raise Failure("NO_BIO")
        self.log.update(author_url=author, last_step="author_open", displayed=self.show)
        # Only the live reader sees the text. Never attach it to the persisted log.
        return dict(passage=passage, neighbor=segment, card=card_text, author=name, bio=bio)
