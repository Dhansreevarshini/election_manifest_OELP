import torch
from transformers import pipeline
import os
import time
import glob

model_type = "openai/whisper-medium"
input_root = "../data/raw_audios"
output_root = "../data/transcripts"

# Speakers whose speeches are typically in Hindi/English rather than Tamil.
# Matched against the first part of the filename (speaker key from safe_name()).
NATIONAL_HINDI_SPEAKERS = {"narendramodi", "amitshah", "rahulgandhi"}

device = 0 if torch.cuda.is_available() else -1
print(f"\nUsing Device: {'GPU' if device == 0 else 'CPU'}")

pipe = pipeline(task="automatic-speech-recognition", model=model_type, chunk_length_s=30, device=device)

print("\nStarting transcription...\n")
for inputfile in glob.glob(f"{input_root}/*/*.wav"):
    party = os.path.basename(os.path.dirname(inputfile))
    audio_name = os.path.splitext(os.path.basename(inputfile))[0]

    output_file = os.path.join(output_root, party)
    os.makedirs(output_file, exist_ok=True)

    output_path = os.path.join(output_file, f"{audio_name}_transcript.txt")
    if os.path.exists(output_path):
        continue

    speaker_key = audio_name.split("_")[0].lower()
    lang = "hi" if speaker_key in NATIONAL_HINDI_SPEAKERS else "ta"

    print(f"\nStarting transcription for: {inputfile}  (language={lang})")
    start_time = time.time()

    result = pipe(inputfile, generate_kwargs={"language": lang, "task": "transcribe"}, return_timestamps=True)

    end_time = time.time()
    print(result["text"])
    print(f"Transcription Time: {end_time - start_time:.2f} seconds")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(result["text"])

    print(f"\nTranscript saved to:\n{output_path}")

    if "chunks" in result:
        timestamp_file = os.path.join(output_file, f"{audio_name}_timestamps.txt")
        with open(timestamp_file, "w", encoding="utf-8") as f:
            for chunk in result["chunks"]:
                timestamp = chunk["timestamp"]
                text = chunk["text"]
                f.write(f"[{timestamp[0]} --> {timestamp[1]}] {text}\n")
        print(f"\nTimestamps saved to:\n{timestamp_file}")