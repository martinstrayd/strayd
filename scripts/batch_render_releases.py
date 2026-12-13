import argparse, json, math, os, shutil, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OPEN_MIDI = [40, 45, 50, 55, 59, 64]
STAFF_TUNING = ["E4", "B3", "G3", "D3", "A2", "E2"]
STRING_COLORS = [(16, 185, 129), (59, 130, 246), (168, 85, 247), (236, 72, 153), (239, 68, 68), (245, 158, 11)]
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

def midi_to_name(m):
    m = int(round(m))
    return f"{NOTE_NAMES[m % 12]}{(m // 12) - 1}"

def load_notes(p, min_strength=0.45):
    data = json.loads(p.read_text(encoding="utf-8"))
    raw_evs = data.get("events", data if isinstance(data, list) else [])
    out = []
    for ev in raw_evs:
        items = ev.get("notes", [ev]) if isinstance(ev, dict) else [ev]
        for n in items:
            if not isinstance(n, dict): continue
            s = float(n.get("start", n.get("time", ev.get("time", 0.0) if isinstance(ev, dict) else 0.0)))
            e = float(n.get("end", s + 0.25))
            st = float(n.get("strength", 1.0))
            if st < min_strength: continue
            fret = max(0, min(24, int(n.get("fret", 0) or 0)))
            snum = int(n.get("string", n.get("stringIndex", 1)) or 1)
            row = (snum - 1) if 1 <= snum <= 6 else max(0, min(5, snum))
            pitch = int(n.get("pitch", n.get("midi", OPEN_MIDI[5 - row] + fret)))
            out.append({"start": s, "end": max(e, s + 0.16), "fret": fret, "row": row, "name": midi_to_name(pitch)})
    out.sort(key=lambda x: x["start"])
    return out

def get_font(sz):
    for fp in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        if os.path.exists(fp): return ImageFont.truetype(fp, size=sz)
    return ImageFont.load_default()

def render_frame(t, notes, title, w, h, f_sm, f_md, f_lg):
    base = Image.new("RGBA", (w, h), (10, 12, 16, 255))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw, gdraw = ImageDraw.Draw(base), ImageDraw.Draw(glow)
    draw.text((40, 20), title, fill=(248, 250, 252, 255), font=f_lg)
    draw.text((w - 170, 26), f"{t:05.1f}s", fill=(148, 163, 184, 255), font=f_md)
    fb_x, fb_y, fb_w, fb_h = 90, 74, w - 130, 175
    fw = fb_w / 18
    draw.rectangle([fb_x, fb_y, fb_x + fb_w, fb_y + fb_h], fill=(56, 26, 18, 255))
    draw.rectangle([fb_x - 6, fb_y, fb_x + 1, fb_y + fb_h], fill=(241, 245, 249, 255))
    for f in range(1, 19):
        fx = int(round(fb_x + f * fw))
        draw.line([(fx, fb_y), (fx, fb_y + fb_h)], fill=(226, 232, 240, 130), width=2)
        cx = int(round(fx - fw * 0.5))
        if f in (3, 5, 7, 9, 15, 17):
            draw.ellipse([cx - 5, fb_y + fb_h // 2 - 5, cx + 5, fb_y + fb_h // 2 + 5], fill=(248, 250, 252, 110))
        elif f == 12:
            for y_off in (0.3, 0.7):
                draw.ellipse([cx - 5, fb_y + int(fb_h * y_off) - 5, cx + 5, fb_y + int(fb_h * y_off) + 5], fill=(248, 250, 252, 110))
        draw.text((cx - 5, fb_y + fb_h + 6), str(f), fill=(148, 163, 184, 255), font=f_sm)
    sg = fb_h / 5.0
    for r in range(6):
        sy, col = int(round(fb_y + r * sg)), STRING_COLORS[r]
        draw.text((32, sy - 10), STAFF_TUNING[r], fill=(*col, 255), font=f_sm)
        draw.line([(fb_x, sy), (fb_x + fb_w, sy)], fill=(248, 250, 252, 190), width=2)
    active = [n for n in notes if n["start"] <= t <= n["end"]]
    for n in active:
        r, col = n["row"], STRING_COLORS[n["row"]]
        sy = int(round(fb_y + r * sg))
        fx = int(round(fb_x + 14 if n["fret"] == 0 else fb_x + (min(18, n["fret"]) - 0.5) * fw))
        gdraw.ellipse([fx - 22, sy - 22, fx + 22, sy + 22], fill=(*col, 170))
        draw.ellipse([fx - 16, sy - 16, fx + 16, sy + 16], fill=(*col, 255), outline=(255, 255, 255, 255), width=2)
        draw.text((fx - 5, sy - 8), str(n["fret"]), fill=(8, 12, 18, 255), font=f_sm)
    st_x, st_y, st_w, st_h = 90, 315, w - 130, 330
    draw.rectangle([st_x, st_y, st_x + st_w, st_y + st_h], fill=(16, 21, 32, 255))
    lt, lb = st_y + 34, st_y + st_h - 34
    lgap = (lb - lt) / 5.0
    px, pps = st_x + 150, (st_w - 170) / 4.2
    rg = [0.0] * 6
    for n in active:
        rg[n["row"]] = max(rg[n["row"]], max(0.4, 1.0 - max(0.0, t - n["start"]) * 1.3))
    for r in range(6):
        ly, col = int(round(lt + r * lgap)), STRING_COLORS[r]
        draw.text((32, ly - 10), STAFF_TUNING[r], fill=(*col, 255), font=f_sm)
        draw.line([(st_x + 12, ly), (st_x + st_w - 12, ly)], fill=(148, 163, 184, 70), width=2)
        if rg[r] > 0.05:
            a = int(255 * min(1.0, rg[r]))
            draw.line([(st_x + 12, ly), (st_x + st_w - 12, ly)], fill=(*col, a), width=4)
            gdraw.line([(st_x + 12, ly), (st_x + st_w - 12, ly)], fill=(*col, int(150 * min(1.0, rg[r]))), width=12)
    draw.line([(px, st_y + 12), (px, st_y + st_h - 12)], fill=(245, 158, 11, 235), width=3)
    for n in notes:
        dt = n["start"] - t
        if dt < -0.3 or dt > 4.2: continue
        nx, ny = int(round(px + dt * pps)), int(round(lt + n["row"] * lgap))
        col, hit = STRING_COLORS[n["row"]], (n["start"] <= t <= n["end"])
        bw = max(20, min(200, int((n["end"] - n["start"]) * pps)))
        draw.rectangle([nx, ny - 3, nx + bw, ny + 3], fill=(*col, 130 if hit else 55))
        bg = (8, 12, 18, 255) if hit else (22, 29, 46, 255)
        draw.rounded_rectangle([nx - 16, ny - 13, nx + 16, ny + 13], radius=6, fill=bg, outline=(*col, 255), width=2)
        draw.text((nx - 5, ny - 8), str(n["fret"]), fill=(255, 255, 255, 255), font=f_sm)
        draw.text((nx - 12, ny - 26), n["name"], fill=(203, 213, 225, 255), font=f_sm)
    return Image.alpha_composite(base, glow.filter(ImageFilter.GaussianBlur(radius=8))).convert("RGB")

def render_entry(entry, out_mp4, fps=30, min_strength=0.45):
    np = Path(entry["notes_path"]) if entry.get("notes_path") else None
    if not np or not np.exists(): return False
    notes = load_notes(np, min_strength=min_strength)
    if not notes: return False
    title = entry.get("title") or entry.get("slug") or out_mp4.stem
    ap = Path(entry["audio_path"]) if entry.get("audio_path") else None
    dur = max(notes[-1]["end"] + 1.2, 5.0)
    f_sm, f_md, f_lg = get_font(15), get_font(22), get_font(28)
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        for idx in range(int(math.ceil(dur * fps))):
            render_frame(idx / fps, notes, title, 1280, 720, f_sm, f_md, f_lg).save(td / f"f_{idx:06d}.png")
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        tmp_mp4 = out_mp4.with_suffix(".tmp.mp4")
        cmd = ["ffmpeg", "-y", "-framerate", str(fps), "-i", str(td / "f_%06d.png")]
        if ap and ap.exists(): cmd += ["-i", str(ap), "-map", "0:v:0", "-map", "1:a:0?", "-c:a", "aac", "-shortest"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(tmp_mp4)]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        tmp_mp4.replace(out_mp4)
    return out_mp4.exists() and out_mp4.stat().st_size > 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--output-dir", default="dist/release_videos")
    ap.add_argument("--state-file", default="dist/rendered_songs.json")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--limit", type=int, default=1)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--min-strength", type=float, default=0.45)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if not shutil.which("ffmpeg"): raise RuntimeError("ffmpeg not found on PATH")
    sp = Path(args.state_file)
    done = set(json.loads(sp.read_text(encoding="utf-8"))) if (sp.exists() and not args.force) else set()
    items = json.loads(Path(args.manifest).read_text(encoding="utf-8"))[args.start : args.start + args.limit]
    out_dir = Path(args.output_dir)
    for item in items:
        slug = item.get("slug") or Path(item.get("notes_path", "track")).parent.name
        out_mp4 = out_dir / f"{slug}.mp4"
        if ((slug in done) or (out_mp4.exists() and out_mp4.stat().st_size > 0)) and not args.force:
            print(f"[DONE-SKIP] {slug}"); continue
        if render_entry(item, out_mp4, fps=args.fps, min_strength=args.min_strength):
            done.add(slug); sp.parent.mkdir(parents=True, exist_ok=True)
            sp.write_text(json.dumps(sorted(done), indent=2), encoding="utf-8")
            print(f"[RENDERED ONCE] {slug} -> {out_mp4}")
        else:
            print(f"[SKIP-NOT-READY] {slug}")

if __name__ == "__main__":
    main()
