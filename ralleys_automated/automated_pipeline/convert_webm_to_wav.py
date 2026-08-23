import soundfile as sf
import librosa
import os
import glob


def convert_webm_to_wav(webm_path: str, wav_path: str, start_time: float = None, end_time: float = None):
    try:
        audio_data, sample_rate = librosa.load(str(webm_path), sr=16000, mono=True)

        if start_time is not None and end_time is not None:
            print(f"\nTRIM From {start_time}s to {end_time}s")
            start_sample = int(start_time * sample_rate)
            end_sample = int(end_time * sample_rate)
            audio_data = audio_data[start_sample:end_sample]
            print(f"trimmed audio length: {len(audio_data)}")

        sf.write(str(wav_path), audio_data, sample_rate, subtype='PCM_16')
        print("Conversion completed!!!")

    except Exception as e:
        print(f"error in Conversion - failed: {e}")


if __name__ == "__main__":
    RAW_VIDEO_ROOT = "../../data/raw_videos"
    RAW_AUDIO_ROOT = "../../data/raw_audios"

    for input_path in glob.glob(f"{RAW_VIDEO_ROOT}/*/*"):
        if not input_path.endswith((".webm", ".mp4", ".mkv", ".m4a")):
            continue

        party = os.path.basename(os.path.dirname(input_path))
        name = os.path.splitext(os.path.basename(input_path))[0]

        out_dir = os.path.join(RAW_AUDIO_ROOT, party)
        os.makedirs(out_dir, exist_ok=True)
        wav_path = os.path.join(out_dir, f"{name}.wav")

        if os.path.exists(wav_path):
            continue

        convert_webm_to_wav(webm_path=input_path, wav_path=wav_path)