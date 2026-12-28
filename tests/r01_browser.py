"""Optional Firefox smoke test. Only data: URLs, synthetic controls, no site calls."""

import base64
import io
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ziydia_live.browser import session
from ziydia_live.ui import Browser


def local(html):
    return (
        "data:text/html;charset=utf-8;base64,"
        + base64.b64encode(html.encode()).decode()
    )


with session() as (driver, traffic):
    js = driver.execute_script
    html = (ROOT / "Guide.html").read_text(encoding="utf-8")
    # Don't play or reproduce the example during the search-only phase.
    html = re.sub(r"<video\b.*?</video>", "", html, flags=re.S)
    driver.get(local(html))
    for scope in [0, 1, 2]:
        text = js(
            """const select=document.querySelector('#scope');select.selectedIndex=arguments[0];
                    select.dispatchEvent(new Event('change'));return document.querySelector('#result').value;""",
            scope,
        )
        assert "ziydia_live search" in text and "R01" in text and "Retry-After" in text
    print("PASS Guide prompt in all three modes")
    url = "https://ziydia.com/book/9938/page/9090005/2"
    driver.get(
        local(
            """<h1>نصوص الكتب</h1>
        <form><input id="search-input"><label><input wire:model="categories" type="checkbox">تصنيف تجريبي 53</label></form>
        <div class="search-results-card"></div>
        <script>window.Livewire={};
        document.querySelector('form').onsubmit=e=>{e.preventDefault();
          if(document.querySelector('[type=checkbox]').checked)
            setTimeout(()=>document.querySelector('div').innerHTML='<a href="URL">موضع تجريبي</a>',230);
        };</script>""".replace("URL", url)
        )
    )

    class Synthetic(Browser):
        def get(self, url):
            return 0

        def check(self, n):
            pass

        def js(self, s, *args):
            val = super().js(s, *args)
            if "requestSubmit" in s:
                self.net.items.append(("POST", "/mock", 200, None))
            return val

    browser = Synthetic(Mock(), {"applied_filters": {}}, True)
    browser.driver = driver
    browser.net = SimpleNamespace(items=[], failed=False)
    options = io.StringIO()
    with redirect_stdout(options):
        assert browser.search("تجربة", "تصنيف تجريبي", None, 1) == ("RESULTS", [url])
    assert "موضع تجريبي" in options.getvalue() and "موضع تجريبي" not in str(browser.log)
    assert browser.log["applied_filters"] == {"categories": "تصنيف تجريبي"}
    # Repeating a submit without a change to a pre-existing list cannot prove completion.
    js("document.querySelector('form').onsubmit=e=>e.preventDefault()")
    with patch(
        "ziydia_live.ui.time",
        SimpleNamespace(monotonic=Mock(side_effect=[0, 1, 2, 3, 50]), sleep=Mock()),
    ):
        assert browser.search("عبارة أخرى", "تصنيف تجريبي", None, 1) == (
            "INCOMPLETE",
            [],
        )
    print("PASS ignored stale list despite successful simulated POST")
    js("""document.querySelector('form').onsubmit=e=>{e.preventDefault();
        setTimeout(()=>document.querySelector('div').innerText='لا توجد نتائج',100)}""")
    assert browser.search("استعلام خال", "تصنيف تجريبي", None, 1) == ("EMPTY", [])
    print("PASS explicit empty result after simulated submit")
    assert not traffic.items
    print(
        "PASS simulated dynamic result in Firefox, selected checkbox, no live network traffic to library"
    )
    # The test driver itself only loads synthetic data: URLs. Logical addresses
    # are supplied to the DOM reader to test header parsing and link traversal.
    next_url = url.replace("/9090005/", "/9090047/")
    book = "https://ziydia.com/book/9938"
    author = "https://ziydia.com/authors/9917"

    def page(number):
        return f"""<a href="{book}">بطاقة اختبار</a><a href="{next_url}">التالي</a>
        <h3>الجزء ٢ · صفحة {number}</h3><article>جاري التحميل</article>
        <script>setTimeout(()=>document.querySelector('article').innerText='عبارة اصطناعية خاصة بالاختبار لملء حقل القراءة في المثال',650)</script>"""

    pages = {
        url: page(32),
        next_url: page(33),
        book: f'<h1>عنوان تجريبي</h1><a href="{author}">اسم تجريبي</a><p>معلومات الكتاب</p><p>المؤلف والطبعة بيانات اختبار</p>',
        author: "<h2>تراجم الأعلام</h2><p>اسم تجريبي</p><p>تجربة غير حقيقية لفحص حقول المعلومات المتعلقة بالمؤلف عبر قراءة محتوى مؤقت في المتصفح وحده</p>",
    }

    class Reader(Synthetic):
        def get(self, target):
            driver.get(local(pages[target]))
            self.driver.current_url = target
            return 0

    reader = Reader(Mock(), {}, True)
    reader.driver = SimpleNamespace(execute_script=js, current_url="")
    reader.net = SimpleNamespace(items=[], failed=False)
    output = io.StringIO()
    with redirect_stdout(output):
        reader.read(url, "next")
    assert reader.log["location"]["page"] == 32 and reader.log["neighbor"]["page"] == 33
    assert reader.log["author_url"] == author and reader.log["book_url"] == book
    for term in ("عبارة اصطناعية", "عنوان تجريبي", "اسم تجريبي"):
        assert term in output.getvalue() and term not in str(reader.log)
    assert reader.log["displayed"] and not traffic.items
    print(
        "PASS delayed synthetic body, neighbor, book card and author, no body or snippets in event"
    )
