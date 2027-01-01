"""Daily brain-trap puzzle Shorts: maths, English or science, built on viral mechanics.

Each video: 4 traps, 2 seconds to answer, then the answer with a one-line reason; the 4th is left open for the
comments and answered at the start of the next day's puzzle. Voice-over by Kokoro.
  PUZZLE_KIND = maths | english | science | myth | illusion     PUZZLE_K = number of this video in its series (fresh content)
  PUZZLE_PREV = "Yesterday's answer: ..." (optional)   PUZZLE_OUT = output folder
"""
import os, sys, json, random, math
import numpy as np, soundfile as sf
from kit import *

KIND = os.environ.get("PUZZLE_KIND", "maths"); K = int(os.environ.get("PUZZLE_K", "0")); PREV = os.environ.get("PUZZLE_PREV", "")
rng = random.Random(f"{KIND}-{K}")
GREY = (150, 156, 170); BLUE = (80, 170, 255)
WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}

# ---------------- content ----------------
MATHS_RIDDLES = [  # question, options, answer index, spoken question, reason
    ("5 machines make 5 toys\nin 5 minutes. How long for\n100 machines to make 100 toys?", ["100 minutes", "5 minutes", "20 minutes"], 1,
     "Five machines make five toys in five minutes. How long do a hundred machines take to make a hundred toys?", "Each machine makes 1 toy in 5 minutes"),
    ("A bat and a ball cost ₹110.\nThe bat costs ₹100 more\nthan the ball. The ball costs…", ["₹10", "₹5", "₹1"], 1,
     "A bat and a ball cost a hundred and ten rupees. The bat costs a hundred rupees more than the ball. How much is the ball?", "Ball ₹5 + bat ₹105 = ₹110"),
    ("Lily pads double every day and\ncover a lake on day 48.\nWhen was it half covered?", ["Day 24", "Day 47", "Day 46"], 1,
     "Lily pads double every day and cover a lake on day forty-eight. On which day was it half covered?", "It doubles from half to full in one day"),
    ("You overtake the runner\nin 2nd place.\nWhat place are you in now?", ["1st", "2nd", "3rd"], 1,
     "In a race, you overtake the runner in second place. What place are you in now?", "You took their place: 2nd"),
    ("A farmer has 17 sheep.\nAll but 9 run away.\nHow many are left?", ["8", "9", "17"], 1,
     "A farmer has seventeen sheep. All but nine run away. How many are left?", "'All but 9' means 9 stay"),
    ("How many months\nhave 28 days?", ["1", "12", "2"], 1, "How many months of the year have twenty-eight days?", "Every month has at least 28 days"),
    ("3 cats catch 3 mice in 3 minutes.\nHow many cats catch\n100 mice in 100 minutes?", ["100", "33", "3"], 2,
     "Three cats catch three mice in three minutes. How many cats does it take to catch a hundred mice in a hundred minutes?", "Each cat catches 1 mouse every 3 minutes"),
    ("Divide 30 by half,\nthen add 10.", ["25", "70", "40"], 1, "Divide thirty by half, then add ten. What do you get?", "30 ÷ ½ = 60, then 60 + 10"),
    ("A clock strikes 6 times in 5 seconds.\nHow long to strike 12 times?", ["10 seconds", "12 seconds", "11 seconds"], 2,
     "A clock strikes six times in five seconds. How long does it take to strike twelve times?", "5 gaps take 5 s, so 11 gaps take 11 s"),
    ("You have 3 apples and\ntake away 2.\nHow many do YOU have?", ["1", "2", "3"], 1, "There are three apples and you take away two. How many do you have?", "You took 2, so you have 2"),
    ("9 − 3 ÷ ⅓ + 1 = ?", ["3", "1", "9"], 1, "Nine minus three divided by a third, plus one. What is it?", "3 ÷ ⅓ = 9, so 9 − 9 + 1"),
    ("A doctor gives you 3 pills,\none every half hour.\nHow long do they last?", ["90 minutes", "60 minutes", "30 minutes"], 1,
     "A doctor gives you three pills and tells you to take one every half hour. How long do they last?", "Now, +30 min, +60 min"),
    ("A brick weighs 1 kg plus\nhalf a brick.\nHow much is one brick?", ["1.5 kg", "2 kg", "1 kg"], 1,
     "A brick weighs one kilo plus half a brick. How much does one brick weigh?", "Half a brick = 1 kg, so a brick = 2 kg"),
    ("How many 9s are there\nfrom 1 to 100?", ["10", "20", "11"], 1, "How many times does the digit nine appear from one to a hundred?", "9 in the ones place 10×, tens place 10×"),
]

ENGLISH = [  # question, options, answer, spoken question, reason
    ("Which spelling is correct?", ["embarass", "embarrass", "embarras"], 1, None, "Double r AND double s"),
    ("Which spelling is correct?", ["millenium", "milennium", "millennium"], 2, None, "Double l AND double n"),
    ("Which spelling is correct?", ["liason", "liaison", "liasion"], 1, None, "i-a-i: liaison"),
    ("Which spelling is correct?", ["occurence", "occurrence", "ocurrence"], 1, None, "Double c, double r"),
    ("Which spelling is correct?", ["questionaire", "questionnare", "questionnaire"], 2, None, "Double n, ends in -aire"),
    ("Which spelling is correct?", ["entrepreneur", "entrepeneur", "enterpreneur"], 0, None, "entre-pre-neur"),
    ("Which spelling is correct?", ["rythm", "rhythm", "rhythem"], 1, None, "r-h-y-t-h-m, no vowels after y"),
    ("Which spelling is correct?", ["privelege", "priviledge", "privilege"], 2, None, "No d, and -lege"),
    ("Which spelling is correct?", ["maintainance", "maintenance", "maintenence"], 1, None, "main-ten-ance"),
    ("Which spelling is correct?", ["pronounciation", "pronunciation", "pronunsiation"], 1, None, "pronounce, but pro-NUN-ciation"),
    ("Which spelling is correct?", ["conscientious", "consciencious", "conscientous"], 0, None, "conscience + -tious"),
    ("Which spelling is correct?", ["beaurocracy", "bureaucrasy", "bureaucracy"], 2, None, "bureau + -cracy"),
    ("The news ___ good today.", ["are", "is", "were"], 1, "Fill the gap: The news, blank, good today.", "'News' is singular"),
    ("___ people came than expected.", ["Fewer", "Less", "Lesser"], 0, "Fill the gap: blank people came than expected.", "Fewer for things you can count"),
    ("The dog wagged ___ tail.", ["it's", "its", "its'"], 1, "Fill the gap: The dog wagged, blank, tail.", "it's = it is; its = belonging to it"),
    ("The rain will ___ the match.", ["effect", "affect", "affects"], 1, "Fill the gap: The rain will, blank, the match.", "Affect is the verb, effect the noun"),
    ("This stays between you and ___.", ["I", "me", "myself"], 1, "Fill the gap: This stays between you and, blank.", "After 'between', use me"),
    ("One criterion, two ___", ["criterions", "criteria", "criterias"], 1, "One criterion, two what?", "Greek plural: criteria"),
    ("'Biennial' means…", ["Twice a year", "Every 2 years", "Every year"], 1, "What does biennial mean?", "Biannual = twice a year"),
    ("'Ubiquitous' means…", ["Found everywhere", "Very rare", "Very old"], 0, "What does ubiquitous mean?", "From Latin 'ubique': everywhere"),
    ("I ___ come if you'd asked.", ["could of", "could have", "could of had"], 1, "Fill the gap: I, blank, come if you had asked.", "'Could of' is just how 'could've' sounds"),
    ("A parked car is…", ["stationery", "stationary", "stationairy"], 1, "A parked car is stationary. But which spelling?", "Stationery is paper and pens"),
    ("The school ___ called my parents.", ["principle", "principal", "principel"], 1, "Fill the gap: The school, blank, called my parents.", "The principal is your 'pal'"),
    ("To ___ it may concern", ["who", "whom", "whose"], 1, "To, blank, it may concern?", "After 'to', use whom"),
    ("Don't ___ your keys!", ["loose", "lose", "loos"], 1, "Fill the gap: Don't, blank, your keys!", "Loose = not tight"),
    ("'Literally' originally means…", ["Very much", "Actually, really", "Figuratively"], 1, "What does literally actually mean?", "It means exactly as stated"),
    ("Which spelling is correct?", ["neccessary", "necesary", "necessary"], 2, None, "One collar, two sleeves: 1 c, 2 s"),
    ("Which spelling is correct?", ["calender", "calendar", "calandar"], 1, None, "Ends in -dar"),
]

SCIENCE = [  # question, options, answer, spoken question, reason
    ("Which is heavier?", ["1 kg of iron", "1 kg of cotton", "Both the same"], 2, "Which is heavier? One kilo of iron, or one kilo of cotton?", "A kilogram is a kilogram"),
    ("On top of Mount Everest,\nwater boils at about…", ["100 °C", "70 °C", "120 °C"], 1, "On top of Mount Everest, water boils at about how many degrees?", "Lower air pressure = lower boiling point"),
    ("With no air, a hammer and a\nfeather are dropped together.\nWhich lands first?", ["The hammer", "The feather", "Same time"], 2,
     "With no air at all, a hammer and a feather are dropped together. Which lands first?", "Astronauts tested it on the Moon in 1971"),
    ("Sound travels fastest\nthrough…", ["Air", "Water", "Steel"], 2, "Sound travels fastest through which of these?", "Tightly packed atoms pass it on faster"),
    ("Which planet's day is longer\nthan its year?", ["Mercury", "Venus", "Mars"], 1, "Which planet has a day longer than its year?", "Venus spins once every 243 Earth days"),
    ("What colour is sunlight\nreally?", ["Yellow", "White", "Orange"], 1, "What colour is the Sun's light, really?", "It mixes all colours; air makes it look yellow"),
    ("At what temperature are\n°C and °F the same?", ["0°", "−40°", "100°"], 1, "At what temperature are Celsius and Fahrenheit equal?", "−40 °C is exactly −40 °F"),
    ("Who has more bones?", ["A baby", "An adult", "Same number"], 0, "Who has more bones, a baby or an adult?", "Babies' bones fuse as they grow"),
    ("Which is NOT a mammal?", ["Dolphin", "Bat", "Penguin"], 2, "Which of these is not a mammal?", "Penguins are birds"),
    ("Bananas are slightly…", ["Magnetic", "Radioactive", "Poisonous"], 1, "Bananas are slightly what?", "They contain potassium-40"),
    ("Sunlight reaches Earth in\nabout…", ["8 seconds", "8 minutes", "8 hours"], 1, "How long does sunlight take to reach Earth?", "150 million km at the speed of light"),
    ("Which is the hottest planet?", ["Mercury", "Venus", "Mars"], 1, "Which is the hottest planet in our solar system?", "Venus's thick air traps the heat"),
    ("Glass is made mainly\nfrom…", ["Sand", "Salt", "Clay"], 0, "Glass is made mainly from what?", "Melted silica sand"),
    ("Ginger comes from which\npart of the plant?", ["Root", "Stem", "Leaf"], 1, "Which part of the plant is ginger?", "It's a rhizome: an underground stem"),
    ("A tomato is botanically\na…", ["Fruit", "Vegetable", "Herb"], 0, "Botanically, a tomato is a what?", "It grows from a flower and holds seeds"),
    ("Which is hotter?", ["Lightning", "The Sun's surface", "Lava"], 0, "Which is hotter: lightning, the Sun's surface, or lava?", "Lightning is about 5× the Sun's surface"),
    ("Which organ uses about 20%\nof your body's energy?", ["Heart", "Brain", "Liver"], 1, "Which organ uses about a fifth of your body's energy?", "Though it's only about 2% of your weight"),
    ("You see lightning before\nthunder because…", ["Light is faster", "Thunder is quieter", "Ears are slower"], 0,
     "Why do you see lightning before you hear thunder?", "Light is about a million times faster"),
    ("Which metal is liquid at\nroom temperature?", ["Mercury", "Aluminium", "Copper"], 0, "Which metal is liquid at room temperature?", "Mercury melts at −39 °C"),
    ("An ostrich's eye is bigger\nthan its…", ["Brain", "Heart", "Stomach"], 0, "An ostrich's eye is bigger than its what?", "Each eye is about 5 cm across"),
    ("Hot water sometimes freezes\nfaster than cold. This is the…", ["Mpemba effect", "Doppler effect", "Placebo effect"], 0,
     "Hot water can sometimes freeze faster than cold water. What is this called?", "Named after student Erasto Mpemba"),
    ("Which gas do plants take\nin to make food?", ["Oxygen", "Carbon dioxide", "Nitrogen"], 1, "Which gas do plants take in to make their food?", "They give out oxygen"),
    ("Diamonds are made of…", ["Carbon", "Glass", "Silicon"], 0, "What are diamonds made of?", "Same element as pencil graphite"),
    ("Which is closest to\nthe Sun?", ["Venus", "Mercury", "Earth"], 1, "Which planet is closest to the Sun?", "But Venus is hotter!"),
]

def fruit_puzzle():
    """the viral fruit-maths format with fresh numbers: the last line quietly changes two details"""
    X = rng.choice(["🍎", "🍔", "🍩", "🍕", "🍓", "🧁"]); Bm = rng.choice(["🍌", "🥕", "🍪"])
    x = rng.randint(4, 12); u = rng.choice([1, 2]); h = rng.randint(2, 4 * u - 1) if 4 * u - 1 >= 2 else 2
    h2 = h + rng.choice([1, -1]) if h > 1 else h + 1; m = rng.choice([3, 5])
    clk = lambda hr: chr(0x1F550 + hr - 1)
    rows = [[X, "+", X, "+", X, "=", str(3 * x)], [X, "+", f"B4", "+", "B4", "=", str(x + 8 * u)],
            ["B4", "−", clk(h), "=", str(4 * u - h)], [clk(h2), "+", X, "×", f"B{m}", "=", "?"]]
    right = h2 + x * m * u; naive = h + x * 4 * u; order = (h2 + x) * m * u
    opts = [right, naive, order]
    while len(set(opts)) < 3: opts[2] += 1
    rng.shuffle(opts)
    return dict(q="Look closely", rows=rows, bunch=Bm, opts=[str(o) for o in opts], ans=opts.index(right), open=True,
                say="Last one, and most people get it wrong. Look closely at every picture. Comment A, B or C. The answer is in tomorrow's puzzle!",
                answer=f"{'ABC'[opts.index(right)]}) {right}")

def maths_cards():
    a, b, c = rng.randint(3, 9), rng.randint(2, 9), rng.randint(2, 6)
    good, bad = a + b * c, (a + b) * c
    o = [str(good), str(bad), str(good + rng.choice([2, -2, 4]))]; rng.shuffle(o)
    c1 = dict(q=f"{a} + {b} × {c} = ?", opts=o, ans=o.index(str(good)), say=f"{a} plus {b} times {c}. What do you get?",
              why=f"Multiply first: {b} × {c} = {b * c}, then {a} + {b * c}", say_ans=f"{good}! Multiply first, then add.")
    s0, d0, dd = rng.randint(1, 5), rng.randint(2, 5), rng.choice([2, 3])
    seq, gaps, g = [s0], [], d0
    for _ in range(4): seq.append(seq[-1] + g); gaps.append(g); g += dd
    nxt = seq[-1] + g                                  # g is now the next, bigger gap
    o = [str(nxt), str(seq[-1] + gaps[-1]), str(nxt + dd)]
    while len(set(o)) < 3: o[2] = str(int(o[2]) + 1)
    rng.shuffle(o)
    c2 = dict(q=", ".join(map(str, seq)) + ", ?", opts=o, ans=o.index(str(nxt)), say="What comes next in this pattern?",
              why=f"The gaps grow by {dd}: " + ", ".join(f"+{x}" for x in gaps) + f", +{g}", say_ans=f"{nxt}! The gap grows by {dd} every time.")
    r = MATHS_RIDDLES[K % len(MATHS_RIDDLES)]
    c3 = dict(q=r[0], opts=r[1], ans=r[2], say=r[3], why=r[4], say_ans=f"{r[1][r[2]]}! {r[4]}.")
    return [c1, c2, c3, fruit_puzzle()]

def bank_cards(bank):
    n = len(bank); picks = [bank[(K * 4 + j) % n] for j in range(4)]
    cards = []
    for j, (q, opts, ans, say, why) in enumerate(picks):
        say = say or "Which spelling is correct?"
        if j == 3:
            cards.append(dict(q=q, opts=opts, ans=ans, open=True, answer=f"{'ABC'[ans]}) {opts[ans]}",
                              say="Last one. " + say + " Comment A, B or C. The answer is in tomorrow's puzzle!"))
        else:
            cards.append(dict(q=q, opts=opts, ans=ans, say=say, why=why, say_ans=f"{opts[ans]}! {why}."))
    return cards


MYTHS = [  # claim, picture, answer (0 = Myth, 1 = Fact), reason
    ("We only use 10%\nof our brain", "🧠", 0, "Scans show we use almost all of it"),
    ("Octopuses have\nthree hearts", "🐙", 1, "Two for the gills, one for the body"),
    ("Goldfish have a\n3-second memory", "🐟", 0, "They remember things for months"),
    ("Bananas are\nberries", "🍌", 1, "Botanically, yes. Strawberries are not!"),
    ("Bulls get angry at\nthe colour red", "🐂", 0, "They react to the cape's movement"),
    ("A day on Venus is\nlonger than its year", "🪐", 1, "It spins slower than it orbits the Sun"),
    ("Bats are\nblind", "🦇", 0, "Bats can see; many also use echolocation"),
    ("Sharks are older\nthan trees", "🦈", 1, "Sharks came about 50 million years earlier"),
    ("Cracking knuckles\ncauses arthritis", "🤜", 0, "Studies have found no link"),
    ("Wombat poop is\ncube-shaped", "🟫", 1, "Their gut shapes it into cubes"),
    ("You lose most body\nheat through your head", "🧢", 0, "No more than any other uncovered skin"),
    ("The Eiffel Tower is\ntaller in summer", "🗼", 1, "Heat makes the iron expand"),
    ("Swallowed gum stays\ninside you for 7 years", "🍬", 0, "It passes through in a few days"),
    ("Sea otters hold hands\nwhen they sleep", "🦦", 1, "So they don't drift apart"),
    ("Camels store water\nin their humps", "🐪", 0, "The humps store fat"),
    ("Scotland's national\nanimal is the unicorn", "🦄", 1, "It has been since the 1300s"),
    ("Shaving makes hair\ngrow back thicker", "🪒", 0, "It only feels coarser at the cut tip"),
    ("There are more trees on\nEarth than stars in our galaxy", "🌳", 1, "About 3 trillion trees vs a few hundred billion stars"),
    ("Different parts of the tongue\ntaste different flavours", "👅", 0, "Every part tastes every flavour"),
    ("Koalas sleep up to\n20 hours a day", "🐨", 1, "Their leafy diet gives little energy"),
    ("Lightning never strikes\nthe same place twice", "⚡", 0, "Tall towers get hit many times a year"),
    ("A group of flamingos is\ncalled a flamboyance", "🦩", 1, "Yes, really"),
    ("The Great Wall is visible\nfrom space by eye", "🧱", 0, "It's far too narrow to see from orbit"),
    ("Honey can last\nfor thousands of years", "🍯", 1, "Edible honey was found in ancient tombs"),
    ("Ostriches bury their\nheads in the sand", "🐦", 0, "They lower their heads to tend their eggs"),
    ("Your stomach lining renews\nevery few days", "🍽️", 1, "Its cells are replaced every 3 to 5 days"),
    ("Sugar makes children\nhyperactive", "🍭", 0, "Controlled studies find no effect"),
    ("Some metals explode\nin water", "💥", 1, "Sodium and potassium react violently"),
]

def myth_cards():
    n = len(MYTHS); cards = []
    for j in range(4):
        claim, pic, ans, why = MYTHS[(K * 4 + j) % n]; spoken = claim.replace("\n", " ")
        c = dict(q=claim, pic=pic, opts=["Myth", "Fact"], ans=ans)
        if j == 3:
            c.update(open=True, answer=["Myth", "Fact"][ans], say=f"Last one. {spoken}. Myth or fact? Comment it. The answer is in tomorrow's puzzle!")
        else:
            c.update(say=f"{spoken}. Myth or fact?", why=why, say_ans=f"{['Myth', 'Fact'][ans]}! {why}.")
        cards.append(c)
    return cards

# ---- emoji guess (from 1 Jan 2027, in place of English traps): "Guess the word by emoji" is one of the biggest quiz
# formats in Shorts (a Quiz Dino emoji video passed 10M views). Questions live in data/emoji_bank.json, so the weekly
# trend research can add new ones without touching code.
def emoji_cards():
    # K 0 is the first emoji puzzle, posted 1 Jan 2027: a New Year set (data/emoji_newyear.json). Meta said in Oct 2026
    # that ~45% of recommended Reels are under a day old and timely topics should go out promptly; New Year searches peak 1 Jan.
    bank = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "emoji_newyear.json" if K == 0 else "emoji_bank.json")))
    n = len(bank); r = random.Random(K); cards = []
    for j in range(4):
        x = bank[(K * 4 + j) % n]; opts = [x["a"]] + x["w"][:2]; r.shuffle(opts); ans = opts.index(x["a"])
        c = dict(q="Guess the word", emojis=x["e"], opts=opts, ans=ans)
        if j == 3:
            c.update(open=True, answer=f"{'ABC'[ans]}) {x['a']}", say="Last one. Guess the word. Comment A, B or C. The answer is in tomorrow's puzzle!")
        else:
            c.update(say="Guess the word!", why=x["why"], say_ans=f"{x['a']}! {x['why']}.")
        cards.append(c)
    return cards

# ---- Higher or Lower (from 1 Jan 2027): two things side by side, "which is taller / older / faster?", with surprising
# real numbers revealed. Comparison games are a top quiz format, and a surprise answer is what people share and comment on.
# Facts live in data/hl_bank.json so the weekly research can add more.
def hl_draw(c):
    def draw(img, d, a):
        rv = c.get("_rv", 0)
        for side, item in enumerate((c["duo_a"], c["duo_b"])):
            cx = 290 + side * 500; win = rv > 0 and side == c["ans"]
            col = (60, 210, 110) if win else (255, 255, 255)
            d.rounded_rectangle((cx - 220, 420, cx + 220, 1060), 40, fill=A((70, 30, 28), a), outline=A(col if win else (150, 110, 100), a), width=10 if win else 4)
            paste_emoji(img, item[0], cx, 600, 230)
            f = F('ExtraBold', 50)
            while f.getlength(item[1]) > 410 and f.size > 30: f = F('ExtraBold', f.size - 2)
            text_c(d, 800, item[1], f, A(CREAM, a), x=cx)
            if rv > 0:
                f2 = F('ExtraBold', 46)
                while f2.getlength(item[2]) > 410 and f2.size > 28: f2 = F('ExtraBold', f2.size - 2)
                text_c(d, 910, item[2], f2, A((60, 210, 110) if win else YEL, rv), x=cx)
        d.ellipse((540 - 62, 680 - 62, 540 + 62, 680 + 62), fill=A((240, 70, 80), a)); text_c(d, 652, "VS", F('ExtraBold', 50), A((255, 255, 255), a), x=540)
    return draw

def hl_cards():
    bank = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "hl_bank.json")))
    n = len(bank); cards = []
    for j in range(4):
        x = bank[(K * 4 + j) % n]
        c = dict(q=x["q"], duo_a=x["a"], duo_b=x["b"], opts=[x["a"][1], x["b"][1]], ans=x["ans"])
        c["draw"] = hl_draw(c)
        if j == 3:
            c.update(open=True, answer=f"{'AB'[x['ans']]}) {[x['a'][1], x['b'][1]][x['ans']]}",
                     say=f"Last one. {x['q']} {x['a'][1]}, or {x['b'][1]}? Comment A or B. The answer is in tomorrow's puzzle!")
        else:
            c.update(say=f"{x['q']} {x['a'][1]}, or {x['b'][1]}?", why=x["why"], say_ans=f"{[x['a'][1], x['b'][1]][x['ans']]}! {x['why']}.")
        cards.append(c)
    return cards

# ---- Would You Rather (from 2 Jan 2027): no right answer, so everyone has an opinion and comments. Research (Dec 2026):
# one of the highest-comment formats on Shorts and TikTok; comments are QuizNova's weakest number. data/wyr_bank.json.
def wyr_draw(c):
    def draw(img, d, a):
        for side, (item, col, lab) in enumerate(((c["wa"], (225, 60, 70), "RED"), (c["wb"], (50, 110, 230), "BLUE"))):
            y0 = 400 + side * 400
            d.rounded_rectangle((80, y0, W - 80, y0 + 360), 48, fill=A(col, a))
            paste_emoji(img, item[0], 250, y0 + 180, 200)
            f = F('ExtraBold', 62); words = item[1].split(); lines = [""]
            for w_ in words:
                t_ = (lines[-1] + " " + w_).strip()
                if f.getlength(t_) <= 560: lines[-1] = t_
                else: lines.append(w_)
            for k_, ln in enumerate(lines[:3]): d.text((400, y0 + 180 + (k_ - (len(lines[:3]) - 1) / 2) * 74), ln, font=f, fill=A((255, 255, 255), a), anchor="lm")
            d.text((W - 120, y0 + 40), lab, font=F('ExtraBold', 40), fill=A((255, 255, 255), a * 0.8), anchor="rm")
        d.ellipse((540 - 70, 780 - 70, 540 + 70, 780 + 70), fill=A((255, 220, 60), a), outline=A((24, 20, 40), a), width=6)
        text_c(d, 780 - 34, "OR", F('ExtraBold', 60), A((24, 20, 40), a))
    return draw

def wyr_cards():
    bank = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "wyr_bank.json")))
    n = len(bank); cards = []; reacts = ["Tough one!", "Hmm, I'd pick red!", "This one splits everyone!"]
    for j in range(4):
        x = bank[(K * 4 + j) % n]
        c = dict(q="Would you rather...", wa=x["a"], wb=x["b"], opts=[], ans=None)
        c["draw"] = wyr_draw(c)
        if j == 3:
            c.update(open=True, answer="", say=f"Last one. Would you rather {x['a'][1].lower()}, or {x['b'][1].lower()}? Comment red or blue!")
        else:
            c.update(say=f"Would you rather {x['a'][1].lower()}, or {x['b'][1].lower()}?", why="Red or blue? Comment yours!", say_ans=reacts[j % 3])
        cards.append(c)
    return cards

# ---- optical illusions: each is drawn so that the truth is sometimes "the same" and sometimes really different ----
def _rng(j): return random.Random(K * 10 + j + 7)

def ill_lines(j):
    trick = _rng(j).random() < 0.5   # trick: the line that LOOKS shorter really is longer
    L1 = 520; L2 = int(L1 * 1.08) if trick else L1
    def draw(img, d, a):
        for y, L, out in ((560, L1, True), (900, L2, False)):
            x0, x1 = W / 2 - L / 2, W / 2 + L / 2; col = A(CREAM, a); f = 70 if out else -70
            d.line([(x0, y), (x1, y)], fill=col, width=12)
            for x, s in ((x0, -1), (x1, 1)):
                d.line([(x, y), (x + s * f, y - 70)], fill=col, width=12); d.line([(x, y), (x + s * f, y + 70)], fill=col, width=12)
            d.text((140, y), "A" if out else "B", font=F('ExtraBold', 64), fill=A(YEL, a), anchor="mm")
    ans = 1 if trick else 2
    return dict(q="Which line is longer?", draw=draw, opts=["Line A", "Line B", "Both the same"], ans=ans,
                why="B is really longer: the arrows fool you" if trick else "They are exactly the same length",
                say="Which line is longer? A, B, or are they the same?")

def ill_circles(j):
    trick = _rng(j).random() < 0.5   # trick: the orange circle that LOOKS smaller really is bigger
    r1 = 62; r2 = r1 if not trick else int(r1 * 1.1)
    def draw(img, d, a):
        for cx, r, ring, rr, lab in ((300, r2, 150, 62, "A"), (780, r1, 112, 22, "B")):
            cy = 760; k = 6 if rr > 40 else 8
            for m in range(k):
                ang = 2 * math.pi * m / k; x, y = cx + ring * math.cos(ang), cy + ring * math.sin(ang)
                d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=A((120, 150, 230), a))
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=A((255, 150, 40), a))
            d.text((cx, cy + 290), lab, font=F('ExtraBold', 64), fill=A(YEL, a), anchor="mm")
    ans = 0 if trick else 2
    return dict(q="Which orange circle is bigger?", draw=draw, opts=["Circle A", "Circle B", "Both the same"], ans=ans,
                why="A is really bigger: big neighbours shrink it" if trick else "They are exactly the same size",
                say="Which orange circle is bigger? A, B, or the same?")

def ill_grey(j):
    trick = _rng(j).random() < 0.5   # trick: the square that LOOKS darker really is lighter
    g = 128; gA = g + 14 if trick else g
    def draw(img, d, a):
        for x0 in range(140, W - 140):
            v = int(245 - 225 * (x0 - 140) / (W - 280)); d.line([(x0, 420), (x0, 1100)], fill=A((v, v, v), a))
        for cx, gv, lab in ((330, gA, "A"), (750, g, "B")):
            d.rectangle((cx - 110, 650, cx + 110, 870), fill=A((gv, gv, gv), a))
            d.text((cx, 1000), lab, font=F('ExtraBold', 64), fill=A((200, 40, 60), a), anchor="mm")
    ans = 0 if trick else 2
    return dict(q="Which grey square is lighter?", draw=draw, opts=["Square A", "Square B", "Both the same"], ans=ans,
                why="A is really lighter: the light background hides it" if trick else "They are exactly the same grey",
                say="Which grey square is lighter? A, B, or the same?")

def ill_parallel(j):
    trick = _rng(j).random() < 0.35   # trick: the lines really are not parallel
    tilt = 10 if trick else 0
    def draw(img, d, a):
        for k, x in enumerate((330, 540, 750)):
            dx = tilt if k == 1 else 0
            d.line([(x - dx, 430), (x + dx, 1090)], fill=A(CREAM, a), width=10)
            for m in range(9):
                y = 470 + m * 75; s = 1 if k % 2 == 0 else -1
                d.line([(x - 45, y - 30 * s), (x + 45, y + 30 * s)], fill=A(CREAM, a), width=7)
    ans = 1 if trick else 0
    return dict(q="Are the 3 long lines parallel?", draw=draw, opts=["Yes, parallel", "No, they lean", "Can't tell"], ans=ans,
                why="The middle one really leans" if trick else "They are perfectly parallel",
                say="Are the three long lines parallel?")

def illusion_cards():
    kinds = [ill_lines, ill_circles, ill_grey, ill_parallel]; r = random.Random(K); r.shuffle(kinds)
    cards = []
    for j, mk in enumerate(kinds):
        c = mk(j)
        if j == 3:
            c.update(open=True, answer=f"{'ABC'[c['ans']]}) {c['opts'][c['ans']]}",
                     say="Last one. " + c["say"] + " Comment A, B or C. The answer is in tomorrow's puzzle!")
        else:
            c["say_ans"] = f"{c['opts'][c['ans']]}! {c['why']}."
        cards.append(c)
    return cards

# hooks/titles name one item (19 Dec review: "90% get number 3 wrong" English was the best trap puzzle on YouTube 1,581 and Instagram 1,218;
# vague "1 in 20 get all 4" myth got 10 / 113). They point at the last, open item so viewers stay to the end and comment.
CFG = {"maths": dict(tag="MATHS", bg=((30, 40, 100), (10, 12, 40)), hook="Most people get number 4 wrong", voice="am_puck", cards=maths_cards),
       "english": dict(tag="ENGLISH", bg=((90, 30, 70), (30, 8, 26)), hook="90% get number 3 wrong", voice="bf_emma", cards=lambda: bank_cards(ENGLISH)),
       "science": dict(tag="SCIENCE", bg=((14, 70, 80), (4, 22, 28)), hook="90% get number 4 wrong", voice="am_puck", cards=lambda: bank_cards(SCIENCE)),
       "wyr": dict(tag="WOULD YOU RATHER", bg=((60, 20, 80), (16, 6, 24)), hook="Number 4 is impossible", voice="bf_emma", cards=wyr_cards),
       "hl": dict(tag="HIGHER OR LOWER", bg=((110, 40, 30), (30, 10, 8)), hook="Number 3 shocks everyone", voice="am_puck", cards=hl_cards),
       "emoji": dict(tag="GUESS THE WORD", bg=((30, 70, 140), (8, 18, 48)), hook="Only 1 in 20 get all 4", voice="bf_emma", cards=emoji_cards),
       "myth": dict(tag="MYTH OR FACT", bg=((70, 30, 110), (20, 8, 40)), hook="Number 4 fools almost everyone", voice="bf_emma", cards=myth_cards),
       "illusion": dict(tag="ILLUSION", bg=((20, 30, 40), (6, 8, 12)), hook="Your eyes WILL lie to you", voice="am_puck", cards=illusion_cards)}[KIND]
CARDS = CFG["cards"]()

# ---------------- voice ----------------
def synth():
    import urllib.request
    md = os.environ.get("KOKORO_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".kokoro"); os.makedirs(md, exist_ok=True)
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        p = os.path.join(md, f)
        if not os.path.exists(p): urllib.request.urlretrieve("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/" + f, p)
    from kokoro_onnx import Kokoro
    k = Kokoro(os.path.join(md, "kokoro-v1.0.onnx"), os.path.join(md, "voices-v1.0.bin")); v = CFG["voice"]
    lines = {}
    for i, c in enumerate(CARDS):
        lines[f"q{i}"] = c["say"]
        if not c.get("open"): lines[f"a{i}"] = c["say_ans"]
    lines["end"] = ("Which did you pick? Comment red or blue for all four, and see who agrees with you!" if KIND == "wyr"
                    else "How many did you get? Comment your score, and your answer to the last one!")
    for key, text in lines.items():
        s, sr = k.create(text, voice=v, speed=1.1, lang="en-gb" if v[0] == "b" else "en-us")
        ab = np.abs(s); idx = np.where(ab > 0.01)[0]; s = s[max(0, idx[0] - 400):idx[-1] + 1600]
        sf.write(f"{D}/vo_{key}.wav", s, sr); VO[key] = round(len(s) / sr, 2)

# ---------------- pictures ----------------
def pills(d, y, opts, correct, a, reveal, size=60, step=150, hh=120):
    for k, o in enumerate(opts):
        y0 = y + k * step; win = reveal > 0 and k == correct
        fill = GREEN if win else (52, 58, 96); al = a * (1 if (reveal == 0 or win) else 0.35)
        d.rounded_rectangle((140, y0, W - 140, y0 + hh), hh // 2, fill=A(fill, al))
        d.text((215, y0 + hh / 2), "ABC"[k], font=F('ExtraBold', 60), fill=A(YEL if not win else (10, 40, 20), al), anchor="mm")
        f = F('Bold', size)
        while f.getlength(o) > 640 and f.size > 34: f = F('Bold', f.size - 4)
        d.text((290, y0 + hh / 2), o, font=f, fill=A(CREAM if not win else (10, 40, 20), al), anchor="lm")

def draw_fruit(img, d, c, a):
    for r, row in enumerate(c["rows"]):
        y = 520 + r * 175; ws = [130 if (s.startswith("B") or ord(s[0]) > 0x2500) else 70 for s in row]; x = W / 2 - sum(ws) / 2
        for s, w in zip(row, ws):
            cx = x + w / 2
            if s.startswith("B"):
                n = int(s[1])
                for j in range(n): paste_emoji(img, c["bunch"], cx - (n - 1) * 14 + j * 28, y - abs(j - (n - 1) / 2) * 8, 64)
            elif ord(s[0]) > 0x2500: paste_emoji(img, s, cx, y, 96)
            else: d.text((cx, y), s, font=F('ExtraBold', 78), fill=A(YEL if s == "?" else CREAM, a), anchor="mm")
            x += w

THINK = 3.0 if KIND == "emoji" else 2.0
def timeline():
    t = 0.2; T = []
    for i, c in enumerate(CARDS):
        q0 = t; t += VO[f"q{i}"] + 0.3; th0 = t; t += THINK; r0 = t
        t += 2.5 if c.get("open") else VO[f"a{i}"] + 0.7
        T.append((q0, th0, r0, t))
    return T, t, t + VO["end"] + 1.0

def make_frame():
    T, END, TOTAL = timeline(); BG = make_bg(*CFG["bg"]); n = len(CARDS)
    def frame(t):
        img = BG.copy(); d = ImageDraw.Draw(img)
        if t >= END:
            u = t - END
            wy = KIND == "wyr"
            text_c(d, 660, "Your picks?" if wy else "Your score?", F('ExtraBold', 110), A(CREAM, back(seg(u, 0, .4))))
            text_c(d, 820, "Comment RED or BLUE for all 4" if wy else f"Comment it + your answer to #{n}", F('Bold', 54), A(YEL, eout(seg(u, .4, .8))))
            text_c(d, 940, "See who agrees with you" if wy else "Answer in tomorrow's puzzle", F('SemiBold', 50), A(MUTE, eout(seg(u, .8, 1.2))))
            text_c(d, 1150, "FOLLOW QUIZNOVA", F('ExtraBold', 76), A(CREAM, eout(seg(u, 1.2, 1.6))))
            if PREV:  # yesterday's answer lives on the end card: it rewards watching to the end and keeps the first 3 s for the hook
                h = eout(seg(u, 1.6, 2.0)); f = F('ExtraBold', 52)
                while f.getlength(PREV) > W - 260 and f.size > 30: f = F('ExtraBold', f.size - 2)
                d.rounded_rectangle((110, 1380, W - 110, 1500), 34, fill=A(YEL, h))
                text_c(d, 1440 - f.size * 0.62, PREV, f, A((24, 20, 40), h))
            return img.convert('RGB')
        i = max([k for k in range(n) if t >= T[k][0]] or [0]); q0, th0, r0, e0 = T[i]; c = CARDS[i]; u = max(0.0, t - q0)
        a = eout(seg(u, 0, .35)); rv = eout(seg(t, r0, r0 + .3)) if (t >= r0 and not c.get("open")) else 0.0
        spaced(d, 130, f"{CFG['tag']} {i + 1} OF {n}" if KIND in ("myth", "illusion", "emoji", "hl", "wyr") else f"{CFG['tag']} TRAP {i + 1} OF {n}", F('Bold', 40), YEL, sp=8)
        for k in range(n):
            x = W / 2 + (k - (n - 1) / 2) * 56; col = GREEN if k < i else (YEL if k == i else (90, 96, 130))
            d.ellipse((x - 12, 203, x + 12, 227), fill=col)
        if c.get("rows"):
            draw_fruit(img, d, c, a); text_c(d, 290, c["q"], F('ExtraBold', 70), A(CREAM, a)); oy = 1150; compact = True
        elif c.get("draw"):
            c["_rv"] = rv; c["draw"](img, d, a); f = F('ExtraBold', 70)
            while f.getlength(c["q"]) > W - 120: f = F('ExtraBold', f.size - 4)
            text_c(d, 290, c["q"], f, A(CREAM, a)); oy = 1150; compact = True
        else:
            lines = c["q"].split("\n"); fs = 96 if len(lines) == 1 and len(c["q"]) < 22 else 64; y0 = 470
            if c.get("pic"): paste_emoji(img, c["pic"], W / 2, 420, int(190 * (0.6 + 0.4 * back(seg(u, 0, .4))))); y0 = 610
            if c.get("emojis"):  # the emoji clue, big, popping in one by one, with "+" between them
                es = c["emojis"]; sz = 210 if len(es) <= 2 else 170; gap = sz + 90; x0 = W / 2 - gap * (len(es) - 1) / 2
                for k_, em in enumerate(es):
                    sc = back(seg(u, 0.15 * k_, 0.15 * k_ + 0.35))
                    if sc > 0: paste_emoji(img, em, x0 + k_ * gap, 470, int(sz * (0.5 + 0.5 * sc)))
                    if k_: text_c(d, 470 - 40, "+", F('ExtraBold', 80), A(YEL, a)) if False else d.text((x0 + (k_ - .5) * gap, 470), "+", font=F('ExtraBold', 80), fill=A(YEL, a), anchor="mm")
                y0 = 700
            for j, l in enumerate(lines):
                f = F('ExtraBold', fs)
                while f.getlength(l) > W - 120: f = F('ExtraBold', f.size - 4)
                text_c(d, y0 + j * (fs + 22), l, f, A(CREAM, a))
            oy = y0 + len(lines) * (fs + 22) + 90; compact = False
        step, hh = (112, 100) if compact else (150, 120)
        pills(d, oy, c["opts"], c.get("ans"), eout(seg(u, .3, .7)), rv, size=56 if compact else 60, step=step, hh=hh)
        pend = oy + (len(c["opts"]) - 1) * step + hh   # bottom of the last option
        ty = min(oy + len(c["opts"]) * step + 120, 1548)   # timer circle stays above y 1610
        if th0 <= t < r0: timer(d, t, th0, r0, W / 2, ty, R=62, a=1.0)
        if rv > 0:
            f = F('SemiBold', 46)
            while f.getlength(c["why"]) > W - 100: f = F('SemiBold', f.size - 2)
            text_c(d, min(oy + len(c["opts"]) * step + 60, 1640), c["why"], f, A(YEL, rv))
        if c.get("open") and t >= r0:
            p = eout(seg(t, r0, r0 + .35))
            # banners sit inside the safe zone: Reels and Shorts cover the bottom ~300 px (y > 1610) with the caption and buttons
            by = min(pend + 40, 1490)
            d.rounded_rectangle((90, by, W - 90, by + 120), 40, fill=A((255, 196, 40), p))
            text_c(d, by + 8, "RED or BLUE? Comment it!" if KIND == "wyr" else ("A or B? Comment it!" if KIND == "hl" else "MYTH or FACT? Comment it!") if len(c["opts"]) == 2 else "A, B or C? Comment it!", F('ExtraBold', 56), A((24, 20, 40), p))
            text_c(d, by + 72, "See what everyone picked in the comments" if KIND == "wyr" else "Answer in tomorrow's puzzle", F('Bold', 38), A((24, 20, 40), p))
        # hook for the first 3 s (yesterday's answer is on the end card). Placed under the options/timer but above y 1610,
        # where Instagram/Facebook Reels and YouTube Shorts draw the caption and buttons (it used to sit at 1720-1840, hidden)
        hy = min(ty + 62 + 24, 1500); hend = 3.0 if hy >= ty + 62 or i else min(3.0, th0)
        if i == 0 and t < hend:
            h = min(ease(seg(t, .1, .35)), ease(seg(hend - t, 0, .3)))
            txt = CFG["hook"]
            f = F('ExtraBold', 56)
            while f.getlength(txt) > W - 260 and f.size > 30: f = F('ExtraBold', f.size - 2)
            d.rounded_rectangle((110, hy, W - 110, hy + 100), 34, fill=A(YEL, h))
            text_c(d, hy + 50 - f.size * 0.62, txt, f, A((24, 20, 40), h))
        return img.convert('RGB')
    return frame, T, END, TOTAL

if __name__ == "__main__":
    synth(); frame, T, END, TOTAL = make_frame()
    if sys.argv[1:] == ["preview"]:
        for k, tt in enumerate([1.0, 2.0] + [T[i][2] + 1.0 for i in range(len(T))] + [END + 2]):
            frame(min(tt, TOTAL - 0.1)).save(f'{D}/bp_{k}.jpg', quality=85)
    else:
        ev = []
        for i, (q0, th0, r0, e0) in enumerate(T):
            ev += [('whoosh', q0), ('vo', q0 + 0.1, f'q{i}'), ('tick', th0), ('tick', th0 + 1)]
            if not CARDS[i].get("open"): ev += [('ding', r0), ('vo', r0 + 0.15, f'a{i}')]
        ev += [('whoosh', END), ('vo', END + 0.3, 'end')]
        out = render('puzzle', TOTAL, frame, ev, mood='bright', seed=11 + K)
        last = CARDS[-1]
        title = {"maths": "Maths Traps: Most People Get Number 4 Wrong #Shorts", "english": "English Traps: 90% Get Number 3 Wrong #Shorts",
                 "science": "Science Traps: 90% Get Number 4 Wrong #Shorts", "myth": "Myth or Fact: Number 4 Fools Almost Everyone #Shorts",
                 "illusion": "Your Eyes Will Lie to You 👀 4 Optical Illusions #Shorts",
                 "emoji": "Guess the Word by Emoji 🤔 Only 1 in 20 Get All 4 #Shorts",
                 "hl": "Higher or Lower? Number 3 Shocks Everyone 🤯 #Shorts",
                 "wyr": "Would You Rather? Number 4 Is Impossible 😱 #Shorts"}[KIND]
        caption = {"wyr": "Would you rather...? 4 impossible choices 😱 Comment RED or BLUE for each one 👇 Let's see who agrees with you!",
                   "hl": "Which is bigger, older, faster? 4 comparisons that sound easy 🤯 The last one is on you: comment A or B 👇 The answer opens tomorrow's puzzle, so follow!",
                   "emoji": "Guess the word from the emojis 🤔 3 seconds each. The last one is on you: comment A, B or C 👇 The answer opens tomorrow's puzzle, so follow!",
                   "myth": "Myth or fact? 4 things you've probably believed your whole life 🤯 The last one is on you: comment MYTH or FACT 👇 The answer opens tomorrow's puzzle, so follow!",
                   "illusion": "4 optical illusions, 2 seconds each 👀 Trust your eyes? The last one is on you: comment A, B or C 👇 The answer opens tomorrow's puzzle, so follow!"
                   }.get(KIND, f"4 {KIND} traps, 2 seconds each 🧠 The last one is on you: comment A, B or C 👇 The answer opens tomorrow's puzzle, so follow!")
        tags = {"wyr": ["#wouldyourather", "#thisorthat", "#choose", "#fun"], "hl": ["#higherorlower", "#didyouknow", "#facts", "#mindblown"], "emoji": ["#emojiquiz", "#guesstheword", "#emojichallenge", "#brainteaser"], "myth": ["#mythorfact", "#didyouknow", "#facts", "#mindblown"], "illusion": ["#opticalillusion", "#illusion", "#braintest", "#eyetest"]
                }.get(KIND, ["#" + KIND + "quiz", "#brainteaser", "#puzzle", "#trickquestion"])
        if KIND == "emoji" and K == 0:  # 1 Jan New Year edition (see emoji_cards)
            title = "New Year Emoji Quiz 🎆 Only 1 in 20 Get All 4 #Shorts"
            caption = "Guess the New Year word from the emojis 🎆🤔 3 seconds each. The last one is on you: comment A, B or C 👇 The answer opens tomorrow's puzzle, so follow!"
            tags = ["#newyear"] + tags[:3]
        json.dump(dict(title=title, caption=caption, hashtags=tags + ["#quiz", "#quiznova"],
                       open_answer=last["answer"]), open(f'{D}/meta.json', 'w'), ensure_ascii=False, indent=1)
        print(out)
