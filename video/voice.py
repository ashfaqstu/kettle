"""Add a narration track to video/kettle.mp4 with Windows' built-in text-to-speech.  python video/voice.py"""
import subprocess
from pathlib import Path

import imageio_ffmpeg

V = Path(__file__).resolve().parent
FF = imageio_ffmpeg.get_ffmpeg_exe()
VO = V / "raw" / "vo"
VO.mkdir(parents=True, exist_ok=True)

SEGS = ["01_interview", "02_problem", "03_solution", "04_demo", "05_live", "06_impact", "07_ending", "08_end"]

# (segment, seconds into that segment, line)
LINES = [
    ("01_interview", 1.0, "Every morning, millions of families make the same phone call. Is Mum all right?"),
    ("02_problem", 0.8, "One in four adults over sixty-five lives alone."),
    ("02_problem", 5.6, "One in four falls, every year."),
    ("02_problem", 10.2, "Eighty percent of those who fell alone never pressed their alarm."),
    ("02_problem", 16.0, "Many lay on the floor for an hour or more."),
    ("03_solution", 0.3, "This is Kettle. It learns her normal day."),
    ("04_demo", 0.5, "A real home, from a university study. Just motion, and the front door."),
    ("04_demo", 6.0, "Kettle learns her day from the last twenty-eight days. She is usually in the kitchen around ten past seven."),
    ("04_demo", 13.5, "Today, the data stops at six in the morning. Kettle keeps watching, minute by minute."),
    ("04_demo", 25.0, "By seven fifty-four she is later than any weekday in a month. Kettle asks her first."),
    ("04_demo", 32.0, "No answer. Relate finds the nearest person with a key."),
    ("04_demo", 37.0, "Two people tap. One transaction. One goes."),
    ("04_demo", 42.2, "She is fine. Every step is stored in the graph."),
    ("05_live", 0.3, "At home, it runs on a Raspberry Pi, with an ordinary webcam as a motion sensor."),
    ("06_impact", 0.3, "On four hundred and sixty four real days: three point six times fewer false alarms, and help called a hundred minutes sooner."),
    ("07_ending", 0.5, "Because living alone should never mean being alone."),
    ("08_end", 0.3, "Kettle. Built on Relate by Neo4j."),
]


def dur(p: Path) -> float:
    err = subprocess.run([FF, "-i", str(p)], capture_output=True, text=True).stderr
    h, m, s = next(l for l in err.splitlines() if "Duration" in l).split("Duration:")[1].split(",")[0].strip().split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def tts(text: str, out: Path):
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          "$v = $s.GetInstalledVoices() | % { $_.VoiceInfo.Name }; "
          "foreach ($n in 'Microsoft Zira Desktop','Microsoft Hazel Desktop','Microsoft Susan Desktop') { if ($v -contains $n) { $s.SelectVoice($n); break } }; "
          f"$s.Rate = 1; $s.SetOutputToWaveFile('{out}'); $s.Speak(\"{text}\"); $s.Dispose()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def main():
    seg_dir = V / "segments"
    offs, t = {}, 0.0
    for s in SEGS:
        own = seg_dir / f"{s}_own.mp4"
        offs[s] = t
        t += dur(own if own.exists() else seg_dir / f"{s}.mp4")
    total = t
    inputs, filters = [], []
    for i, (seg, at, text) in enumerate(LINES):
        w = VO / f"{i:02d}.wav"
        tts(text, w)
        start = offs[seg] + at
        d = dur(w)
        nxt = next((offs[s2] + a2 for s2, a2, _ in LINES[i + 1:]), total)
        if start + d > nxt + 0.2:
            print(f"warning: line {i} runs {start + d - nxt:.1f}s into the next")
        inputs += ["-i", str(w)]
        ms = int(start * 1000)
        filters.append(f"[{i + 1}:a]adelay={ms}|{ms},volume=1.6[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(LINES)))
    fc = ";".join(filters) + f";{mix}amix=inputs={len(LINES)}:normalize=0,apad,atrim=0:{total:.2f}[vo]"
    src, out = V / "kettle.mp4", V / "kettle_voiced.mp4"
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(src), *inputs, "-filter_complex", fc,
                    "-map", "0:v", "-map", "[vo]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", str(out)],
                   check=True)
    print("voiced", out, f"{dur(out):.1f}s")


if __name__ == "__main__":
    main()
