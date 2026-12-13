"""The Deck daily news refresh.
Runs on GitHub Actions every morning. Reads public business-news RSS feeds,
keeps stories with a consulting angle, and adds up to 30 new Shorts to
data/shorts.json (headline, short source summary, link to the original).
Deeper analysis is added separately from the Claude chat.
"""
import json, re, html, hashlib, datetime, urllib.request, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
NOW = datetime.datetime.now(IST)
TODAY = NOW.strftime("%Y-%m-%d")
MAX_NEW = 30
UA = "TheDeckApp/1.0 (https://ramanjeet0107-art.github.io/the-deck/; news digest)"

GN = "https://news.google.com/rss/search?hl=en-IN&gl=IN&ceid=IN:en&q="
FEEDS = [
    ("Economic Times", "https://economictimes.indiatimes.com/industry/rssfeeds/13352306.cms"),
    ("Economic Times", "https://economictimes.indiatimes.com/tech/rssfeeds/13357270.cms"),
    ("Mint", "https://www.livemint.com/rss/companies"),
    ("Mint", "https://www.livemint.com/rss/industry"),
    ("Business Standard", "https://www.business-standard.com/rss/companies-101.rss"),
    ("BusinessLine", "https://www.thehindubusinessline.com/companies/feeder/default.rss"),
    ("Google News", GN + "India+company+acquisition+OR+merger+OR+stake+when:2d"),
    ("Google News", GN + "India+company+price+hike+OR+price+cut+when:2d"),
    ("Google News", GN + "India+company+launch+OR+expansion+OR+market+entry+when:2d"),
    ("Google News", GN + "India+quarterly+results+revenue+profit+when:2d"),
    ("Google News", GN + "startup+funding+India+when:2d"),
]

ANGLE = re.compile(r"\b(acquir\w*|merger|merge[sd]?|stake|deal|buyout|takeover|ipo|listing|price[sd]?|pricing|tariff|hike|cut|launch\w*|enter\w*|entry|expan\w*|market share|revenue|profit|loss|margin|quarter|q[1-4]|results|funding|raise[sd]?|valuation|strategy|restructur\w*|layoff\w*|plant|capacity|capex|investment|invest\w*|regulator|sebi|rbi|cci|policy|exports?|imports?|partnership|joint venture|jv|demerger|spin.?off)\b", re.I)
NOISE = re.compile(r"\b(price today|rate today|petrol|diesel price|gold price|smuggl\w*|warren buffett|sensex|nifty|stocks? to buy|shares? to buy|target price|stock picks?|horoscope|live updates?|share price today|multibagger|dividend date|record date|gold rate|silver rate|petrol price today|weather)\b", re.I)

TRUSTED = re.compile(r"^(the )?(economic times|et \w+|etauto|etretail|ettelecom|mint|livemint|business standard|businessline|the hindu businessline|the hindu|moneycontrol|moneycontrol\.com|financial express|the financial express|ndtv profit|reuters|bloomberg|cnbc|cnbc-tv18|cnbctv18|inc42|yourstory|entrackr|the ken|fortune india|forbes india|business today|hindustan times|times of india|the times of india|financial times|bbc|business insider|techcrunch|the arc|medianama)( \w+)?$", re.I)

TAGS = [
    ("M&A", r"acquir|merger|merge|stake|buyout|takeover|demerger|spin.?off|joint venture|\bjv\b"),
    ("Pricing", r"price|pricing|tariff|hike|discount|fare|\bfees?\b|charges?\b|subscription"),
    ("Market entry", r"launch|enter|entry|expan|new market|foray|debut|opens"),
    ("Crisis", r"probe|penalt|fine[sd]?\b|ban\b|recall|fraud|default|insolven|layoff|strike|outage|lawsuit"),
    ("Operations", r"plant|capacity|supply chain|factory|logistics|capex|manufactur"),
    ("Strategy", r"."),
]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()


def clean(s, limit=None):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    if limit:
        words = s.split()
        if len(words) > limit:
            s = " ".join(words[:limit]).rstrip(",;:") + "…"
    return s


def slug(title):
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60].strip("-")
    return f"{base}-{hashlib.md5(title.encode()).hexdigest()[:5]}"


def main():
    path = "data/shorts.json"
    items = json.load(open(path, encoding="utf-8"))
    seen = {re.sub(r"\W+", "", t.lower())[:60] for x in items for t in (x["title"], x.get("orig", "")) if t}
    budget = MAX_NEW - sum(1 for x in items if x.get("date") == TODAY)
    if budget <= 0:
        print("Today's edition is already full.")
        return
    cands = []
    for source, url in FEEDS:
        try:
            root = ET.fromstring(fetch(url))
        except Exception as e:
            print("skip feed", url[:70], e)
            continue
        for it in root.iter("item"):
            title = clean(it.findtext("title"))
            link = (it.findtext("link") or "").strip()
            desc = clean(it.findtext("description"))
            pub = it.findtext("pubDate")
            src = source
            if " - " in title and len(title.rsplit(" - ", 1)[1].split()) <= 4:
                title, tail = title.rsplit(" - ", 1)
                if source == "Google News":
                    src = tail
            if source == "Google News":
                desc = ""  # Google News descriptions are only link lists
            try:
                when = parsedate_to_datetime(pub).astimezone(IST) if pub else NOW
            except Exception:
                when = NOW
            if NOW - when > datetime.timedelta(hours=40):
                continue
            if not TRUSTED.match(src.strip()):
                continue
            text = f"{title} {desc}"
            if not title or not link or NOISE.search(text) or not ANGLE.search(text):
                continue
            key = re.sub(r"\W+", "", title.lower())[:60]
            if key in seen:
                continue
            seen.add(key)
            tag = next(t for t, rx in TAGS if re.search(rx, text, re.I))
            body = clean(desc, 45) if len(desc.split()) >= 12 else ""
            cands.append({"id": slug(title), "date": TODAY, "tag": tag, "title": title[:140],
                          "body": body or title, "why": "", "image": "", "credit": "",
                          "source": src, "url": link, "auto": True, "_t": when.isoformat()})
    cands.sort(key=lambda x: x["_t"], reverse=True)
    picked, per_tag = [], {}
    for c in cands:
        if len(picked) >= budget:
            break
        if per_tag.get(c["tag"], 0) >= 8:
            continue
        per_tag[c["tag"]] = per_tag.get(c["tag"], 0) + 1
        picked.append(c)
    for c in picked:
        c.pop("_t", None)
    if not picked:
        print("No new stories found.")
        return
    first_old = next((i for i, x in enumerate(items) if x.get("date") != TODAY), len(items))
    items[first_old:first_old] = picked
    json.dump(items[:600], open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Added {len(picked)} stories for {TODAY}. Tags: {per_tag}")


if __name__ == "__main__":
    main()
