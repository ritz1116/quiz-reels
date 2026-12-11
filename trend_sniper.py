"""Trend Sniper: find a quiz-worthy trend right now (US + UK by default) and hand it to generate_quiz.py.

Usage: python trend_sniper.py --out out_dir
Reads Google Trends' public "trending now" feeds for the countries in TREND_GEOS (default US,GB),
merges them (a trend in both countries ranks higher), drops anything already used or unsafe
(tragedy, crime, politics, lotteries, exam results, money tips...), then asks a small Claude model
to pick the one trend that makes the best family-friendly 5-question quiz.

Writes out_dir/trend.json: {"trend", "category", "guidance", "reason", "traffic", "news": [...]}
Exit code 0 = a trend was picked, 3 = nothing suitable right now (not an error), 1 = real failure.
Needs ANTHROPIC_API_KEY (except with --dry-run, which only prints the safe candidates).
"""
import os, sys, re, json, argparse, datetime, urllib.request
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
GEOS = [g.strip().upper() for g in os.environ.get("TREND_GEOS", "US,GB").split(",") if g.strip()]
FEED = "https://trends.google.com/trending/rss?geo={geo}"
PICK_MODEL = os.environ.get("TREND_PICK_MODEL", "claude-haiku-5-5")
MIN_TRAFFIC = int(os.environ.get("TREND_MIN_TRAFFIC", "100"))   # the US/UK feeds list most trends at 100+ to 2000+
SEEN_FILE = os.path.join(HERE, "data", "trends_seen.json")
NOTHING = 3

def _words(ws): return re.compile(r"\b(" + "|".join(ws) + r")\b", re.I)

# SEVERE: if the trend OR its news headlines mention these, never quiz it (sad, dangerous or divisive).
SEVERE = _words([
    r"dies?", r"died", r"death", r"dead", r"passes away", r"passed away", r"funeral", r"rip", r"killed?", r"murder", r"suicide",
    r"accident", r"crash", r"collapse", r"blast", r"explosion", r"attack", r"terror\w*", r"shooting", r"stampede",
    r"earthquake", r"flood", r"cyclone", r"landslide", r"tsunami", r"disaster", r"war", r"missile",
    r"rape", r"assault", r"arrest(ed)?", r"police", r"fir", r"court", r"verdict", r"bail", r"jail", r"scam", r"fraud",
    r"election", r"elections", r"vote", r"voting", r"bjp", r"congress", r"aap", r"tmc", r"minister", r"modi", r"rahul gandhi",
    r"trump", r"biden", r"harris", r"vance", r"republicans?", r"democrats?", r"gop", r"senate", r"senator", r"parliament", r"starmer",
    r"labour", r"tory", r"tories", r"impeach\w*", r"president", r"white house", r"downing street", r"ice raids?", r"deport\w*",
    r"protest", r"riot", r"bandh", r"scandal", r"controversy", r"leak(ed)?", r"mms", r"divorce", r"hospital\w*",
    r"virus", r"outbreak", r"covid", r"dengue", r"sex\w*", r"execution", r"executed", r"missing", r"attacked", r"hack(ed)?",
    r"breach", r"stolen", r"cyber[- ]?attack", r"epstein", r"overdose", r"abuse\w*",
])
# MILD: fine inside a news headline, but a trend whose own name has these is not a quiz (lotteries, results, prices...).
MILD = _words([
    r"lottery", r"lotteries", r"satta", r"matka", r"powerball", r"mega millions", r"jackpot", r"lotto", r"result", r"results", r"admit card", r"answer key", r"cut ?off",
    r"share price", r"stocks?", r"etf", r"nasdaq", r"dow jones", r"price of \w+", r"sensex", r"nifty", r"ipo", r"gold rate", r"gold price", r"petrol price", r"bitcoin", r"crypto",
    r"betting", r"dream11", r"viral video", r"pregnan\w*", r"holiday list", r"bank holiday", r"weather", r"aqi", r"live score",
    r"poll", r"polls", r"case", r"strike", r"fire", r"storm",
])
BLOCK = SEVERE   # also used as a last check on Claude's own wording


def norm(s):
    return re.sub(r"[^\w ]", "", (s or "").lower()).strip()   # keeps Hindi/Tamil letters too


def traffic_number(s):
    m = re.search(r"([\d,.]+)\s*([KkMm]?)", s or "")
    if not m: return 0
    n = float(m.group(1).replace(",", ""))
    return int(n * (1000 if m.group(2).lower() == "k" else 1_000_000 if m.group(2).lower() == "m" else 1))


def parse_feed(xml_text):
    """Google Trends RSS -> [{title, traffic, news:[{title, source, url}]}]. Namespace-agnostic."""
    root = ET.fromstring(xml_text)
    local = lambda el: el.tag.rsplit("}", 1)[-1]
    out = []
    for item in root.iter():
        if local(item) != "item": continue
        t = {"title": "", "traffic": 0, "news": []}
        for ch in item:
            name = local(ch)
            if name == "title": t["title"] = (ch.text or "").strip()
            elif name == "approx_traffic": t["traffic"] = traffic_number(ch.text)
            elif name == "news_item":
                n = {local(x).replace("news_item_", ""): (x.text or "").strip() for x in ch}
                t["news"].append({"title": n.get("title", ""), "source": n.get("source", ""), "url": n.get("url", "")})
        if t["title"]: out.append(t)
    return out


def safe_candidates(trends, seen):
    seen = {norm(s) for s in seen}
    keep = []
    for t in trends:
        heads = " ".join(n["title"] for n in t["news"][:3])
        if norm(t["title"]) in seen: continue
        if t["traffic"] and t["traffic"] < MIN_TRAFFIC: continue
        first = t["news"][0]["title"] if t["news"] else ""
        if SEVERE.search(t["title"] + " " + heads) or MILD.search(t["title"] + " " + first): continue
        keep.append(t)
    return keep


PICK_SYS = ("You pick trending topics for QuizNova, a family-friendly quiz channel (YouTube Shorts and Instagram Reels) for a global English-speaking audience. "
            "Reply with JSON only.")


def pick(cands, today):
    import anthropic
    lines = []
    for i, t in enumerate(cands):
        heads = "; ".join(f"{n['title']} ({n['source']})" for n in t["news"][:3])
        lines.append(f"{i}. {t['title']}  [~{t['traffic']} searches]  news: {heads}")
    prompt = f"""Today is {today}. These topics are trending right now in {', '.join(GEOS)} (Google Trends):

{chr(10).join(lines)}

Choose the ONE topic that would make the best 5-question multiple-choice quiz that people would enjoy RIGHT NOW.
A good pick:
- has many stable, checkable facts around it (a big sports game and its teams, a holiday and its traditions, a film or show and its cast, a space mission, a famous musician's career, a new gadget launch)
- makes sense to viewers anywhere in the world, not only in one town or one country
- is positive or neutral and fun for families
- is big enough that lots of people are searching for it
Never pick: deaths, illness, crime, accidents, disasters, war, politics or politicians, religion-based disputes, court cases,
lotteries, exam results, money or investment tips, gossip, anything sad or divisive, or a topic too thin for 5 facts.
If none is good, return pick null.

Return JSON exactly like:
{{"pick": <index or null>, "category": "<display name for the video heading in ENGLISH, max 24 characters, e.g. 'NFL Playoffs' or 'Thanksgiving'>",
 "guidance": "<one or two sentences telling the quiz writer what the 5 questions should cover, e.g. players, records, venue, history, traditions>",
 "reason": "<one short sentence>"}}"""
    client = anthropic.Anthropic()
    text = ""
    # Small model first; if it returns no answer (e.g. it used its budget thinking), try the main quiz model once.
    for model in dict.fromkeys([PICK_MODEL, os.environ.get("QUIZ_MODEL") or "claude-sonnet-5-5"]):
        r = client.messages.create(model=model, max_tokens=3000, system=PICK_SYS, messages=[{"role": "user", "content": prompt}])
        text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        if re.search(r"\{.*\}", text, re.S): break
        print(f"picker {model}: no JSON (stop_reason={r.stop_reason}, blocks={[getattr(b, 'type', '?') for b in r.content]})")
    m = re.search(r"\{.*\}", text, re.S)
    if not m: raise ValueError("picker returned no JSON: " + text[:300])
    j = json.loads(m.group(0))
    i = j.get("pick")
    if i is None or not isinstance(i, int) or not 0 <= i < len(cands): return None
    cat = (j.get("category") or cands[i]["title"]).strip()[:24]
    if BLOCK.search(cat + " " + (j.get("guidance") or "")): return None   # belt and braces
    return dict(trend=cands[i]["title"], category=cat, guidance=(j.get("guidance") or "").strip(),
                reason=(j.get("reason") or "").strip(), traffic=cands[i]["traffic"], news=cands[i]["news"][:3])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--feed-file", help="read the RSS from a file instead of the internet (testing)")
    ap.add_argument("--dry-run", action="store_true", help="print safe candidates, do not call Claude")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    if a.feed_file:
        trends = parse_feed(open(a.feed_file, encoding="utf-8").read())
    else:
        merged = {}
        for geo in GEOS:
            req = urllib.request.Request(FEED.format(geo=geo), headers={"User-Agent": "Mozilla/5.0 (QuizNova trend sniper)"})
            try:
                items = parse_feed(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
            except Exception as e:
                print(f"feed {geo} failed: {e}"); continue
            for t in items:
                k = norm(t["title"])
                if k in merged:   # trending in several countries: add up the searches, keep the news
                    merged[k]["traffic"] += t["traffic"]; merged[k]["geos"].append(geo)
                else:
                    merged[k] = dict(t, geos=[geo])
        trends = sorted(merged.values(), key=lambda t: (len(t["geos"]), t["traffic"]), reverse=True)
    seen = json.load(open(SEEN_FILE)) if os.path.exists(SEEN_FILE) else []
    cands = safe_candidates(trends, seen)
    print(f"{len(trends)} trends, {len(cands)} safe candidates: " + " | ".join(t["title"] for t in cands[:15]))
    if a.dry_run or not cands:
        return NOTHING if not cands else 0

    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).date()
    chosen = pick(cands[:20], today)
    if not chosen:
        print("No trend good enough for a quiz right now."); return NOTHING
    json.dump(chosen, open(os.path.join(a.out, "trend.json"), "w"), indent=1, ensure_ascii=False)
    # Remember it so the same trend is never quizzed twice, even if the quiz later fails verification.
    json.dump((seen + [chosen["trend"]])[-300:], open(SEEN_FILE, "w"), indent=1, ensure_ascii=False)
    print("PICKED:", chosen["trend"], "->", chosen["category"], "|", chosen["reason"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
