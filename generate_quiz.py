"""Generate and verify one 5-question quiz with the Claude API.
# (re-run trigger: credits added)

Usage: python generate_quiz.py --out out_dir [--topic "Science & Space"]
Needs env ANTHROPIC_API_KEY. Writes out_dir/quiz.json (renderer input) and out_dir/verification.json.
Exit code 1 if five verified questions could not be produced (no video should be made).
"""
import os, sys, json, re, random, argparse, datetime
from concurrent.futures import ThreadPoolExecutor
import anthropic

MODEL = os.environ.get("QUIZ_MODEL", "claude-sonnet-5-5")
HERE = os.path.dirname(os.path.abspath(__file__))
E="Difficulty: easy to medium. 3 easy questions (well-known facts) + 2 medium ones (a school student thinks a little, but still fair and clear). Wrong options must be plausible. ALL five questions must be about this ONE subject only."
TOPICS = [
    ("Geography", "countries, capitals, oceans, continents, rivers, mountains, flags. "+E, True),
    ("English Vocabulary", "word meanings, opposites, synonyms, everyday words. Unambiguous, American English. "+E, False),
    ("Science", "school science: physics, chemistry, biology basics, everyday science. "+E, True),
    ("Maths", "mental arithmetic, tables, fractions, percentages, shapes, simple number facts. Each answer must be exactly computable. "+E, False),
    ("History", "famous events, people, inventions, ancient civilisations; avoid disputed dates. "+E, True),
    ("English Grammar & Spelling", "correct spelling, their/there, your/you're, tenses, common mistakes. Unambiguous, American English. "+E, False),
    ("Animals & Nature", "animals, birds, ocean life, plants, nature records. "+E, True),
    ("Space", "planets, the Sun, Moon, stars, famous space missions. "+E, True),
    ("Human Body", "organs, bones, senses, health basics. "+E, True),
    ("Famous Firsts & Inventions", "who invented what, famous firsts, landmarks, world records that will not change. "+E, True),
    ("Food & Drink", "world cuisines, ingredients, famous dishes, fruits and vegetables, kitchen basics. "+E, True),
    ("Sports Basics", "rules, equipment, famous tournaments, Olympics and well-known sports facts that will not change. "+E, True),
    ("Movies & Music", "famous films, animated movies, instruments, genres; facts only, no opinions. "+E, True),
    ("Technology & Computers", "computer basics, the internet, famous tech inventions, everyday gadgets. "+E, True),
    ("Mythology & Legends", "Greek, Roman, Norse and Egyptian myths, famous gods and heroes, well-known stories. No Ramayana or Mahabharata. "+E, True),
    ("Landmarks & World Wonders", "famous buildings, monuments, bridges and wonders and where they are. "+E, True),
]
# one subject per video; the subject changes every day
# special topics: never in the daily rotation, only used with --topic
CURRENT_AFFAIRS = "World Current Affairs"
_C = "Easy to medium, neutral, factual, from roughly the last 8 weeks, FOUND VIA WEB SEARCH. "
SPECIAL = [
    (CURRENT_AFFAIRS, "notable recent world events: international summits and agreements, sports finals and records, major awards, space and science milestones, technology and business milestones, culture. " + _C, True),
    ("AI, Nvidia & Cricket News", "ONE mixed quiz of recent news: exactly 2 questions about AI news (model or product releases, company announcements, funding, new AI laws passed), 1 question about Nvidia (chip or product launches, keynotes, partnerships, earnings, milestones; facts only, never investment advice), and 2 questions about international or major-league cricket (series and tournament results, records, awards, squads, auctions; no controversies, no injuries). Mix the order. " + _C, True),
    ("Nvidia News", "recent Nvidia news: product and chip launches, keynotes, partnerships, earnings results and company milestones, data-centre and gaming announcements. Facts only, never investment advice or price predictions. " + _C, True),
    ("Cricket News", "recent international and major-league cricket: series and tournament results, records, awards, retirements, squad announcements, auctions. Facts only, no controversies, no injuries. " + _C, True),
    ("AI News", "recent artificial-intelligence news: model and product releases, company announcements, funding and partnership milestones, notable research results, new AI laws that were passed. Facts only, no opinions or hype. " + _C, True),
]
SPECIAL.append(("Cricket Special", "ALL FIVE questions are about cricket. Exactly 3 of them are about Indian cricket players (their records, teams, roles, milestones), and one of those 3 must be about the young batter Vaibhav Suryavanshi (for example his Indian Premier League debut, his team, his record-breaking innings or his age-related records, only facts confirmed by reputable sources). The other 2 questions are about recent international or major-league cricket news. "+_C+"Every question must be easy to medium and unambiguous, with one clearly correct option. No injuries, controversies or opinions.", True))
CURRENT_SET = {t[0] for t in SPECIAL}
ONE_OFF = {"2026-11-29": "Cricket Special"}   # date -> SPECIAL topic name (overrides the normal rotation for that day)
DISPLAY = {"Cricket Special": "Cricket"}
# seasonal stable-fact topics (NOT current affairs, so the normal blind check, no news search): date -> topic.
# 31 Dec: "New Year quiz" / New Year's Eve trivia searches peak 29 Dec-1 Jan, and a topical title gets picked up
# by search and the seasonal feed; the Find it New Year edition (27 Dec-2 Jan) already rides the same wave.
SEASONAL = {"2026-12-31": ("New Year", "New Year's Eve and New Year's Day traditions around the world: famous midnight celebrations (Times Square ball drop, Sydney Harbour fireworks, Hogmanay in Scotland, 12 grapes at midnight in Spain), which places see the new year first and last, the Gregorian calendar and January, New Year foods, songs and customs. Well-documented facts only, nothing about a specific year's events. "+E, True)}
def pick_topic(d):
    if str(d) in SEASONAL: return SEASONAL[str(d)]
    if str(d) in ONE_OFF: return next(t for t in SPECIAL if t[0] == ONE_OFF[str(d)])
    if d.weekday() == 6 and (d.toordinal() // 7) % 2 == 0: return SPECIAL[1]  # every second Sunday: current-affairs quiz (AI, Nvidia & cricket)
    return TOPICS[d.toordinal() % len(TOPICS)]
def load_user_quiz(today, csv_text=None):
    """If the weekly Google Sheet has 5 complete rows for today's date, use them (no API cost). Otherwise return None."""
    import csv, io, urllib.request
    try:
        if csv_text is None:
            url = open(os.path.join(HERE, "sheet_url.txt")).read().strip()
            csv_text = urllib.request.urlopen(url, timeout=25).read().decode("utf-8-sig")
        rows = [r for r in csv.reader(io.StringIO(csv_text))][1:]
    except Exception as e:
        print("sheet unavailable, auto-generating:", e); return None
    mine = [r + [""] * 8 for r in rows if r and r[0].strip() == str(today)]
    mine = [r for r in mine if any(c.strip() for c in r[3:8])]
    if not mine: return None
    qs, errs = [], []
    for r in mine:
        text, opts, ans = r[3].strip(), [c.strip() for c in r[4:7]], r[7].strip().upper()[:1]
        q = dict(text=text, options=opts, answer="ABC".find(ans) if ans in ("A", "B", "C") else -1)
        e = validate(q, True)
        if e: errs.append(f"{text or '(blank)'}: {'; '.join(e)}")
        qs.append(q)
    if len(qs) not in (5, 10) or errs:
        print("sheet rows for today are incomplete/invalid, auto-generating:", len(qs), errs); return None
    topic = next((r[1].strip() for r in mine if r[1].strip()), "General Knowledge")
    return topic, qs

usage = dict(input=0, output=0, searches=0)
client = None

def get_client():
    global client
    if client is None: client = anthropic.Anthropic()
    return client

def call(system, user, tools=None, max_tokens=2500):
    msgs = [{"role": "user", "content": user}]
    n_search = 0; all_urls = []
    for _ in range(6):
        kw = dict(model=MODEL, max_tokens=max_tokens, system=system, messages=msgs)
        if tools: kw["tools"] = tools
        r = get_client().messages.create(**kw)
        usage["input"] += r.usage.input_tokens; usage["output"] += r.usage.output_tokens
        st = getattr(getattr(r.usage, "server_tool_use", None), "web_search_requests", 0) or 0
        usage["searches"] += st; n_search += st
        for b in r.content:
            if getattr(b, "type", "") == "web_search_tool_result" and isinstance(b.content, list):
                for it in b.content:
                    u = getattr(it, "url", None)
                    if u and u not in all_urls: all_urls.append(u)
        if r.stop_reason == "pause_turn":
            msgs.append({"role": "assistant", "content": r.content}); continue
        return r, n_search, all_urls
    raise RuntimeError("too many pause_turn continuations")

def text_of(r): return "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
def urls_of(r):
    out = []
    for b in r.content:
        for c in (getattr(b, "citations", None) or []):
            u = getattr(c, "url", None)
            if u and u not in out: out.append(u)
    return out
def extract_json(t):
    m = re.search(r"\{.*\}", t, re.S)
    if not m: raise ValueError("no JSON in reply")
    return json.loads(m.group(0))

def norm(s): return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()

def validate(q, current=False):
    errs = []; t = (q.get("text") or "").strip(); o = q.get("options"); a = q.get("answer")
    if not t or len(t) > 75: errs.append("question missing or longer than 75 characters")
    if not isinstance(o, list) or len(o) != 3 or any((not isinstance(x, str)) or not x.strip() or len(x) > 22 for x in o):
        errs.append("need exactly 3 non-empty options of 22 characters or fewer")
    elif len({norm(x) for x in o}) != 3: errs.append("duplicate options")
    elif any(re.search(r"all of the above|none of the above|\bboth\b", x, re.I) for x in o): errs.append("banned option wording")
    if a not in (0, 1, 2): errs.append("answer must be 0, 1 or 2")
    if not current and re.search(r"\b(current|currently|latest|newest|most recent|today|this year|right now)\b", t, re.I): errs.append("time-sensitive wording")
    return errs

GEN_SYS = "You write simple, accurate multiple-choice quiz questions for short vertical videos. Reply with JSON only."
def generate(topic, guidance, n, avoid, failures, want_caption):
    cur = topic in CURRENT_SET
    p = f"""Write {n} multiple-choice questions for the category: {topic}.
Style: {guidance}
Rules:
- Each question has exactly 3 options and exactly one clearly correct answer. "answer" is the 0-based index of the correct option.
- Question text at most 70 characters. Each option at most 18 characters.
- Easy to medium difficulty, ordered easy first. {'Questions are about recent news (see below).' if cur else "Questions must be about stable facts (no 'current', 'latest', 'today')."}
- No 'all of the above', no 'both'. Do not repeat or closely paraphrase any of these existing questions:
{json.dumps(avoid[-80:], ensure_ascii=False)}
"""
    if cur:
        p += (f"\nToday is {datetime.date.today()}. USE WEB SEARCH to find real news from the last ~8 weeks, then write questions only about events you found. "
              "Each question must name its month and year (for example 'In Nov 2026, ...') or otherwise be unambiguous, with exactly one correct answer confirmed by a reputable news source. "
              "STRICT: neutral facts only. No election winners, no party politics, no opinions, no wars, casualties, crimes, deaths or disasters, no unconfirmed or disputed claims, nothing a reasonable source disagrees on. "
              "Prefer summits, sports finals, awards, space/science, technology and business milestones, international agreements, culture.\n")
    if failures:
        p += "\nEarlier attempts failed checks; avoid these problems and these topics:\n" + json.dumps(failures[-10:], ensure_ascii=False) + "\n"
    shape = '{"questions":[{"text":"...","options":["...","...","..."],"answer":0}]'
    if want_caption: shape += ',"caption":"one engaging line, max 120 chars, ends with a question to comment on, never mention a number of questions","hashtags":["#quiz","..."]'
    p += f"\nReturn JSON exactly shaped like: {shape}}}"
    tools = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 6}] if cur else None
    return extract_json(text_of(call(GEN_SYS, p, tools=tools, max_tokens=4000)[0]))

VER_SYS = ("You are a strict fact-checker. You will get a multiple-choice question WITHOUT being told the intended answer. "
           "Decide the correct option yourself. For factual questions you MUST run at least one web search and base your answer on the results, "
           "even if you already know the answer. If the question is ambiguous, two options are defensible, or the premise is disputed, say so. "
           'Reply with JSON only: {"answer":"A"|"B"|"C"|null,"confidence":"high"|"medium"|"low","source_url":"url of a page you found","notes":"short"}')
def verify_one(q, must_search):
    L = "ABC"; opts = "\n".join(f"{L[i]}) {o}" for i, o in enumerate(q["options"]))
    tools = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 3}]
    extra = ""
    for attempt in range(2):
        r, n, urls = call(VER_SYS, f"Question: {q['text']}\n{opts}{extra}", tools=tools, max_tokens=1500)
        if n > 0 or not must_search: break
        extra = "\n\nYou did not run a web search. Run a web search now, then answer."
    j = extract_json(text_of(r)); a = j.get("answer")
    found = L.index(a) if a in ("A", "B", "C") else None
    retrieved = list(dict.fromkeys(urls_of(r) + urls))
    src = j.get("source_url") or ""
    if src not in retrieved: src = retrieved[0] if retrieved else ""   # only accept sources that were really retrieved
    return dict(found=found, confidence=j.get("confidence", "low"), source=src, searches=n, notes=j.get("notes", ""), all_sources=retrieved[:3])

BATCH_SYS = ("You are a strict fact-checker. You get several multiple-choice questions WITHOUT the intended answers. "
             "Decide the correct option for each yourself. If a question is ambiguous, two options are defensible, or the premise is disputed, say so with answer null. "
             'Reply with JSON only: {"results":[{"answer":"A"|"B"|"C"|null,"confidence":"high"|"medium"|"low","notes":"short"}]} in the same order as the questions.')
def verify_batch(cands):
    """Cheap single blind check for stable-fact quizzes (no web search). Current-affairs quizzes still use verify_one with search."""
    L = "ABC"
    body = "\n\n".join(f"{i+1}. {q['text']}\n" + "\n".join(f"{L[j]}) {o}" for j, o in enumerate(q["options"])) for i, q in enumerate(cands))
    r, _, _ = call(BATCH_SYS, body, max_tokens=1500)
    res = extract_json(text_of(r)).get("results", [])
    out = []
    for i in range(len(cands)):
        j = res[i] if i < len(res) else {}
        a = j.get("answer")
        out.append(dict(found=L.index(a) if a in ("A", "B", "C") else None, confidence=j.get("confidence", "low"), source="", searches=0, notes=j.get("notes", ""), all_sources=[]))
    return out

def passes(q, v, needs_source, current=False):
    if v["found"] != q["answer"]: return False, f"verifier chose {v['found']} but intended {q['answer']}: {v['notes']}"
    if v["confidence"] == "low" or (current and v["confidence"] != "high"): return False, f"verifier confidence {v['confidence']}"
    if needs_source and (v.get("searches", 0) < 1 or not v["source"]): return False, "no real web search/source for factual claim"
    return True, ""

def finalize_order(questions, seed):
    rng = random.Random(seed)
    for _ in range(50):
        qs = []
        for q in questions:
            opts = list(q["options"]); correct = opts[q["answer"]]
            if all(re.fullmatch(r"[\d,.\s]+", o) for o in opts):
                order = sorted(opts, key=lambda s: float(re.sub(r"[^\d.]", "", s) or 0))
            else:
                order = opts[:]; rng.shuffle(order)
            qs.append(dict(text=q["text"], options=order, answer=order.index(correct)))
        counts = [sum(1 for q in qs if q["answer"] == i) for i in range(3)]
        if max(counts) <= 3: return qs
    return qs

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--topic")
    ap.add_argument("--trend", help="free-form trending subject (from trend_sniper.py); treated as current news, web-verified")
    ap.add_argument("--guidance", default="", help="extra guidance for --trend")
    ap.add_argument("--history", default=os.path.join(HERE, "data", "history.json")); a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    today = datetime.date.fromisoformat(os.environ["QUIZ_DATE"]) if os.environ.get("QUIZ_DATE") else datetime.date.today()
    if a.trend:
        topic, guidance, needs_source = a.trend, (a.guidance + " " + _C).strip(), True
        CURRENT_SET.add(topic)   # same strict web-search generation and per-question web verification as the news quizzes
    else:
        topic, guidance, needs_source = (next(t for t in TOPICS + SPECIAL + list(SEASONAL.values()) if t[0] == a.topic) if a.topic else pick_topic(today))
    current = topic in CURRENT_SET
    history = json.load(open(a.history)) if os.path.exists(a.history) else []
    mine = None if (a.topic or a.trend) else load_user_quiz(today)
    if mine:
        utopic, uq = mine
        n = len(uq); last = uq[-1]["text"]
        cap = (f"Only 1 in 10 score {n}/{n} 🧠 Question {n} stumps most people: {last}\n\n"
               f"Comment your answer to Q{n} + your score out of {n} 👇")
        tl = utopic.lower()
        tags = (["#medical", "#health", "#medicalquiz", "#doctor"] if any(k in tl for k in ("doctor", "disease", "medical", "infection", "vitamin", "pregnan", "hormone")) else
                ["#humanbody", "#anatomy", "#biology", "#science"] if any(k in tl for k in ("body", "anatomy", "gland", "chemistry")) else
                ["#space", "#astronomy", "#planets", "#science"] if "space" in tl else
                ["#geography", "#capitals", "#countries", "#worldmap"] if "capital" in tl or "countr" in tl else
                ["#cricket", "#indiancricket", "#ipl", "#teamindia"] if "cricket" in tl else
                ["#christmas", "#christmasquiz", "#christmastrivia"] if "christmas" in tl else
                ["#quiz2026", "#yearinreview", "#trivia"] if tl.startswith("2026") else
                ["#winter", "#science", "#mythorfact"] if "winter" in tl else
                ["#indianrailways", "#trains", "#trivia"] if "railway" in tl else
                ["#ramayana", "#mythology", "#trivia"] if "ramayana" in tl else ["#generalknowledge", "#gk", "#trivia"])
        quiz = dict(category=utopic, title=f"Only 1 in 10 score {n}/{n}", questions=uq, caption=cap,
                    hashtags=["#quiz"] + tags + ["#quiznova"], meta=dict(date=str(today), model="user-provided"))
        json.dump(quiz, open(os.path.join(a.out, "quiz.json"), "w"), indent=1, ensure_ascii=False)
        json.dump(dict(topic=utopic, date=str(today), verified=len(uq), model="user-provided", usage=usage, log=[]), open(os.path.join(a.out, "verification.json"), "w"), indent=1)
        if os.environ.get("QUIZ_RECORD") == "1":
            json.dump((history + [q["text"] for q in uq])[-400:], open(a.history, "w"), indent=1, ensure_ascii=False)
        print("OK user-provided questions for", today, "topic", utopic); return
    seen = {norm(h) for h in history}
    good, failures, log, caption, tags = [], [], [], None, None
    for rnd in range(1, 5):
        need = 5 - len(good)
        if need == 0: break
        g = generate(topic, guidance, need + 1, history + [x["text"] for x in good], failures, caption is None)
        if caption is None: caption, tags = g.get("caption"), g.get("hashtags")
        cands = []
        for q in g.get("questions", []):
            errs = validate(q, current)
            if norm(q.get("text", "")) in seen or any(norm(q.get("text", "")) == norm(x["text"]) for x in good): errs.append("repeat")
            if errs: failures.append(f"{q.get('text')}: {'; '.join(errs)}"); log.append(dict(round=rnd, text=q.get("text"), ok=False, reason="; ".join(errs))); continue
            cands.append(q)
        if current:
            with ThreadPoolExecutor(4) as ex: vs = list(ex.map(lambda q: verify_one(q, needs_source), cands))
        else: vs = verify_batch(cands) if cands else []
        for q, v in zip(cands, vs):
            ok, why = passes(q, v, needs_source and current, current)
            log.append(dict(round=rnd, text=q["text"], intended=q["answer"], ok=ok, reason=why, **v))
            if ok and len(good) < 5: good.append(dict(q, verification=v))
            elif not ok: failures.append(f"{q['text']}: {why}")
    status = dict(topic=topic, date=str(today), verified=len(good), model=MODEL, usage=usage, log=log)
    json.dump(status, open(os.path.join(a.out, "verification.json"), "w"), indent=1, ensure_ascii=False)
    if len(good) < 5:
        print(f"FAILED: only {len(good)} verified questions", file=sys.stderr); sys.exit(1)
    final = finalize_order(good, f"{today}-{topic}")
    quiz = dict(category=DISPLAY.get(topic, "Current Affairs" if topic == SPECIAL[1][0] else topic), title=os.environ.get("QUIZ_TITLE") or "Can you score 5/5?", questions=final, caption=(caption if caption and not any(c.isdigit() for c in caption) else f"{topic} quiz - how many did you get? Tell us in the comments!"),
                hashtags=tags or ["#quiz", "#trivia"], meta=dict(date=str(today), model=MODEL))
    json.dump(quiz, open(os.path.join(a.out, "quiz.json"), "w"), indent=1, ensure_ascii=False)
    if os.environ.get("QUIZ_RECORD") == "1":
        json.dump((history + [q["text"] for q in final])[-400:], open(a.history, "w"), indent=1, ensure_ascii=False)
    print("OK", topic, "usage", usage)

if __name__ == "__main__":
    main()
