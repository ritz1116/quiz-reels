"""Build the Make webhook payload for a Trend Sniper video.
Usage: python tools/trend_payload.py <dir with quiz.json and trend.json> <video_url> <public|private>  > payload.json
"""
import json, os, sys

d, video_url, privacy = sys.argv[1], sys.argv[2], sys.argv[3]
q = json.load(open(os.path.join(d, "quiz.json")))
t = json.load(open(os.path.join(d, "trend.json")))
tags = " ".join(q.get("hashtags") or ["#quiz", "#trending"])
if "#trending" not in tags: tags += " #trending"
title = f"{q['category']} Quiz | Trending Now - Can You Score 5/5? #Shorts"
if len(title) > 100: title = f"{q['category']} Quiz | Trending Now #Shorts"[:100]
desc = (f"{q['caption']}\n\nTrending in India today. Comment your score from 1 to 5!\n\n{tags}"
        "\n\nNew quiz every day - subscribe to QuizNova!")
ig = f"{q['caption']}\n\nTrending in India today. Comment your score!\n\nFollow @itsquiznova for a new quiz every day!\n\n{tags}"
print(json.dumps(dict(video_url=video_url, title=title, description=desc, ig_caption=ig, privacy=privacy), ensure_ascii=False))
