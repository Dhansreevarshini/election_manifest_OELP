import yt_dlp
import os
import json


def load_cleaned_videos(path="cleaned_videos.json"):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def safe_name(video):
    speaker = (video.get("speaker") or "unknown").replace(" ", "")
    place = (video.get("place") or video["id"]).replace(" ", "")
    return f"{speaker}_{place}"


def download_video(videos):
    failed = []
    for v in videos:
        party = v.get("party") or "Unclassified"
        out_dir = f"../data/raw_audios/{party}"
        os.makedirs(out_dir, exist_ok=True)

        wav_path = f"{out_dir}/{safe_name(v)}.wav"
        if os.path.exists(wav_path):
            print(f"Skipping {safe_name(v)} — already downloaded.")
            continue

        output_path = f"{out_dir}/{safe_name(v)}.%(ext)s"

        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': output_path,
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'wav',
                'preferredquality': '192',
            }],
            'quiet': False,
            "retries": 10,
            "fragment_retries": 10,
            "sleep_interval": 2,
            "max_sleep_interval": 5,
        }

        print(f"\nDownloading [{party}] {safe_name(v)} from {v['url']} ...")
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([v["url"]])
            print(f"{safe_name(v)} downloaded successfully.")
        except Exception as e:
            print(f"FAILED: {safe_name(v)} — {e}")
            failed.append(v["url"])

    if failed:
        print(f"\n{len(failed)} video(s) failed to download:")
        for url in failed:
            print(f"  {url}")


if __name__ == "__main__":
    videos = load_cleaned_videos()
    download_video(videos)