import os, re, shutil, tempfile
from urllib.parse import urlparse, quote
from flask import Flask, request, render_template, jsonify, Response
import yt_dlp

app = Flask(__name__)

SITUS = ("youtube.com", "youtu.be", "tiktok.com", "facebook.com", "fb.watch",
         "instagram.com", "twitter.com", "x.com", "soundcloud.com", "vimeo.com")

def link_valid(url):
    p = urlparse(url)
    host = p.hostname or ""
    return p.scheme in ("http", "https") and any(
        host == s or host.endswith("." + s) for s in SITUS)

@app.get("/")
def beranda():
    return render_template("index.html")

@app.post("/download")
def download():
    url = request.form.get("url", "").strip()
    jenis = request.form.get("jenis", "video")
    if not link_valid(url):
        return jsonify(error="Link tidak valid atau situsnya belum didukung."), 400

    folder = tempfile.mkdtemp()
    opsi = {
        "outtmpl": os.path.join(folder, "%(title).80B.%(ext)s"),
        "noplaylist": True,
        "max_filesize": 200 * 1024 * 1024,
        "cachedir": False,
    }
    if jenis == "audio":
        opsi["format"] = "bestaudio/best"
        opsi["postprocessors"] = [{"key": "FFmpegExtractAudio",
                                   "preferredcodec": "mp3",
                                   "preferredquality": "192"}]
    else:
        opsi["format"] = "bv*+ba/b"
        opsi["format_sort"] = ["res:1080", "vcodec:h264", "acodec:m4a"]
        opsi["merge_output_format"] = "mp4"

    try:
        with yt_dlp.YoutubeDL(opsi) as ydl:
            ydl.download([url])
        files = [f for f in os.listdir(folder) if not f.endswith(".part")]
        if not files:
            raise RuntimeError("Tidak ada file terunduh, mungkin lebih dari 200 MB.")
        nama = files[0]
    except Exception as e:
        app.logger.error(e)
        shutil.rmtree(folder, ignore_errors=True)
        pesan = re.sub(r"\x1b\[[0-9;]*m", "", str(e))[:300]
        return jsonify(error="Gagal: " + pesan), 500

    path = os.path.join(folder, nama)

    def kirim():
        try:
            with open(path, "rb") as f:
                while potongan := f.read(1024 * 1024):
                    yield potongan
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    return Response(kirim(), mimetype="application/octet-stream", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(nama)}",
    })

if __name__ == "__main__":
    app.run(debug=False, port=5000)
