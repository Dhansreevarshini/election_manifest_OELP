import os
import re
import yt_dlp
from difflib import SequenceMatcher
from pathlib import Path
from datetime import datetime
import json
import pandas as pd

QUERIES = [
    "Tamil Nadu Election rally 2026",
    "TVK Vijay rally 2026",
    "DMK Stalin rally Tamil Nadu 2026",
    "AIADMK EPS rally Tamil Nadu 2026",
    "Tamil Nadu election campaign speech 2026"
    "DMK Stalin rally Tamil 2026",
    "DMK Stalin campaign Tamil Nadu 2026",
    "TVK Vijay rally Tamil 2026",
    "TVK Vijay campaign Tamil Nadu 2026",
    "AIADMK EPS rally Tamil 2026",
    "AIADMK EPS campaign Tamil Nadu 2026",
    "DMK election public meeting 2026 Tamil",
    "TVK election public meeting 2026 Tamil",
    "AIADMK election public meeting 2026 Tamil",
]
DATE_dmy = "22/04/2026"  # just before the elections apr 24th
DATE = datetime.strptime(DATE_dmy, "%d/%m/%Y")
STATE = "Tamil Nadu"

SPEAKER_ALIASES = {
    "mk stalin": ["mk stalin", "m.k. stalin", "stalin", "cm stalin"],
    "udhayanidhi stalin": ["udhayanidhi stalin", "udhayanidhi", "udhaya stalin"],
    "edappadi palaniswami": ["edappadi palaniswami", "eps", "e palaniswami", "edappadi k palaniswami"],
    "vijay": ["vijay", "thalapathy vijay", "tvk vijay"],
    "annamalai": ["annamalai", "k annamalai"],
    "seeman": ["seeman"],
    "vijayakanth": ["vijayakanth"],
    "kamal haasan": ["kamal haasan", "kamal hassan"],
    "rahul gandhi": ["rahul gandhi"],
    # "amit shah": ["amit shah", "amitshah"],
    # "narendra modi": ["narendra modi", "pm narendra modi", "pm modi", "modi"],
    "prakash raj": ["prakash raj"],
}

PLACE_ALIASES = {
    "chennai": ["chennai", "madras"],
    "coimbatore": ["coimbatore", "kovai"],
    "madurai": ["madurai"],
    "salem": ["salem"],
    "tiruchirappalli": ["tiruchirappalli", "trichy"],
    "tirunelveli": ["tirunelveli"],
    "vellore": ["vellore"],
    "erode": ["erode"],
    "thoothukudi": ["thoothukudi", "tuticorin"],
    "dindigul": ["dindigul"],
    "thanjavur": ["thanjavur", "tanjore"],
    "kanyakumari": ["kanyakumari"],
}

SPEAKER_PARTY = {
    "mk stalin": "DMK", "udhayanidhi stalin": "DMK",
    "edappadi palaniswami": "AIADMK",
    "vijay": "TVK",
    "annamalai": "BJP",
    "seeman": "NTK",
    "kamal haasan": "MNM",
    "rahul gandhi": "INC", "amit shah": "BJP", "narendra modi": "BJP",
}
PARTY_ALIASES = {
    "DMK": [
        "dmk",
        "dravidar munnetra kazhagam",
    ],
    "TVK": [
        "tvk",
        "tamilaga vettri kazhagam",
        "tamilaga vettri kalagam",
    ],
    "AIADMK": [
        "aiadmk",
        "anna dravida munnetra kazhagam",
        "admk",
    ],
}


def generate_place_aliases(csv_file, state_name):
    df = pd.read_csv(csv_file)
    df.columns = [c.strip() for c in df.columns]
    df = df[df["State/Union territory*"].str.strip().str.lower() == state_name.lower()]

    aliases = {}
    for col in ["City/Town", "District"]:
        for place in df[col].dropna().unique():
            place = str(place).strip().lower()
            aliases.setdefault(place, [place])
    return aliases


def _norm(s):
   
    s = (s or "").lower()
    s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)   #anything not a word character or numbers or underscores substitute with ""
    return re.sub(r"\s+", " ", s).strip()
    
    


def _lookup_canonical(title_norm, alias_dict):
    for canon, aliases in alias_dict.items():
        for alias in aliases:
            if _norm(alias) in title_norm:
                return canon
    return None

def detect_party(title, description="", channel=""):
    text = _norm(f"{title} {description} {channel}")

    for party, aliases in PARTY_ALIASES.items():
        for alias in aliases:
            if _norm(alias) in text:
                return party

    return None


def extract_speaker_place(title, desr):
    t = _norm(title)
    des = _norm(desr)
    place = _lookup_canonical(t, PLACE_ALIASES)
    if place is None:
        place = _lookup_canonical(des, PLACE_ALIASES)
    return _lookup_canonical(t, SPEAKER_ALIASES), place


def search_youtube(query, max_videos=50):
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "skip_download": True,
        "ignoreerrors": True
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        results = ydl.extract_info(f"ytsearch{max_videos}:{query}", download=False)

    videos = []
    seen = set()
    for entry in results.get("entries", []):  #yt-dlp returns a dictionry with one of the key as entries 
        if entry is None:
            continue

        video_id = entry.get("id")
        if not video_id or video_id in seen:
            continue

        duration = entry.get('duration')
        if duration is None or duration < 300:
            continue
        uploaddata = entry.get('upload_date')
        upload_date = datetime.strptime(uploaddata, "%Y%m%d")

        if upload_date > DATE:
            continue

        title = entry.get("title", "").lower()
        descri = (entry.get("description") or "").lower()
        combined = title + " " + descri
        
        if "election result" in combined:
            continue
        relevant_keywords = [
    "rally", "rallies", "speech", "road show", "public meeting", "campaign",
    "பேரணி", "பொதுக்கூட்டம்", "பிரச்சாரம்"  # Tamil: rally, public meeting, campaign
]
        if not any(kw in combined for kw in relevant_keywords):
            continue

        seen.add(video_id)
        release_ts = entry.get("release_timestamp") or entry.get("timestamp")

        videos.append({
            "id": video_id,
            "title": entry.get("title", ""),
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "duration": duration,
            "channel": entry.get("channel", ""),
            "channel_id": entry.get("channel_id", ""),
            "upload_date": entry.get("upload_date", ""),
            "release_timestamp": release_ts,
            "description": entry.get("description", ""),
            "view_count": entry.get("view_count", 0),
            "thumbnail": entry.get("thumbnail", ""),
            "tags": entry.get("tags", []),
            "categories": entry.get("categories", []),
            "search_query": query,
            "live_status": entry.get("live_status", ""),
            "was_live": entry.get("was_live", "")
        })
    return videos


    


def normalize_title(title):
    title = title.lower()
    # title = re.sub(r'[^a-z\s]', ' ', title)
    title = ' '.join(title.split())
    noise = ['live', 'aaj tak', 'abp', 'ndtv', 'news18', 'zee news', 'rally', 'elections', 'election',
             'india today', '|', ':', '-', '\u00a0', 'full speech', 'addresses', 'public', 'prime minister',
             'cheif minister', 'pm', 'cm', 'breaking', 'hm', '', '2026', 'tamil nadu', 'dmk', 'aiadmk', 'tvk',
             'bjp', 'congress', 'ntk', 'mnm']
    for n in noise:
        title = title.replace(n, ' ')
    title = re.sub(r'[^\w\s]', ' ', title)
    title = re.sub(r'\s+', ' ', title).strip()
    return title


def title_similarity(t1, t2):
    return SequenceMatcher(None, normalize_title(t1), normalize_title(t2)).ratio()


def same_date(v1, v2):
    try:
        d1 = datetime.strptime(v1['upload_date'], "%Y%m%d")
        d2 = datetime.strptime(v2['upload_date'], "%Y%m%d")
        return abs((d1 - d2).days) <= 2
    except (ValueError, TypeError):
        return False


MIN_OVERLAP_FRACTION = 0.4


def live_window(v):
    start = v.get("release_timestamp")
    duration = v.get("duration")
    if not start or not duration:
        return None
    return start, start + duration


def time_windows_overlap(v1, v2):
    w1, w2 = live_window(v1), live_window(v2)
    if w1 is None or w2 is None:
        return False
    overlap = min(w1[1], w2[1]) - max(w1[0], w2[0])
    if overlap <= 0:
        return False
    shorter_duration = min(v1["duration"], v2["duration"])
    return (overlap / shorter_duration) >= MIN_OVERLAP_FRACTION


def same_event(v1, v2, title_threshold=0.7):
    if time_windows_overlap(v1, v2):
        s1, p1 = extract_speaker_place(v1["title"], v1["description"])
        s2, p2 = extract_speaker_place(v2["title"], v2["description"])
        if (s1 and s2 and s1 == s2) and (p1 and p2 and p1 == p2):
            return True
        if (s1 and s2 and s1 != s2) or (p1 and p2 and p1 != p2):
            return False
    return False


def group_similar_videos(videos, title_threshold=0.7):
    n = len(videos)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x, y):
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[rx] = ry

    for i in range(n):
        for j in range(i + 1, n):
            if same_event(videos[i], videos[j], title_threshold=title_threshold):
                union(i, j)

    groups_dict = {}
    for idx in range(n):
        root = find(idx)
        groups_dict.setdefault(root, []).append(videos[idx])

    return list(groups_dict.values())


def select_best_from_groups(groups):
    kept = []
    for group in groups:
        best = max(group, key=lambda v: v['duration'])
        best['duplicate_count'] = len(group)
        best['duplicate_sources'] = [g['channel'] for g in group]
        kept.append(best)

        if len(group) > 1:
            print(f"Group of {len(group)} -> kept: "
                  f"{best['channel']} ({best['duration']:.0f}s) '{best['title']}'")
            for g in sorted(group, key=lambda v: v['duration'], reverse=True):
                if g['id'] != best['id']:
                    print(f"  dropped: {g['channel']} ({g['duration']:.0f}s) '{g['title']}'")

    # cleaned = []
    for video in kept:
        speaker, place = extract_speaker_place(video["title"], video["description"])
        party = detect_party(video["title"],video["description"],video["channel"])

    # If party wasn't detected directly,
    # use the speaker as a fallback.
    if party is None:
        party = SPEAKER_PARTY.get(speaker, "Unclassified")


    # cleaned.append({
    #     "id": video["id"],
    #     "title": video["title"],
    #     "url": video["url"],
    #     "speaker": speaker,
    #     "place": place,
    #     "party": SPEAKER_PARTY.get(speaker, "Unclassified"),
    #     })

    # with open("cleaned_videos.json", "w", encoding="utf-8") as f:
    #     json.dump(cleaned, f, indent=4, ensure_ascii=False)
    return kept


def main():
    # Optional: auto-generate PLACE_ALIASES from a state-wide CSV instead of the hand-typed dict above
    # global PLACE_ALIASES
    # PLACE_ALIASES = generate_place_aliases("data/Cities_Towns_District_State_India.csv", STATE)

    all_videos = []

    for query in QUERIES:
        print(f"\nSearching: {query}")
        videos = search_youtube(query, 50)
        all_videos.extend(videos)
    

    unique = {}
    for video in all_videos:
        unique[video["id"]] = video

    videos = list(unique.values())
    with open("videos.json", "w", encoding="utf-8") as f:
      json.dump(videos, f, indent=4, ensure_ascii=False)

    print(f"\nBefore dedup: {len(videos)} videos")

    groups = group_similar_videos(videos, title_threshold=0.7)

    print(f"\nFound {len(groups)} unique event groups\n")

    unique_videos = select_best_from_groups(groups)

    print(f"\nAfter dedup: {len(unique_videos)} videos")

    with open("final_videos.json", "w", encoding="utf-8") as f:
       json.dump(unique_videos, f, indent=4, ensure_ascii=False)
if __name__ == "__main__":
    main()