#!/usr/bin/env python3
"""
Núcleo de download do YouTube (Vídeo, Áudio e Playlist) via yt-dlp + FFmpeg.
Projetado para integração com interface gráfica (callbacks de progresso e cancelamento).
"""

from __future__ import annotations

import os
import shutil
import sys
import threading
import zipfile
from typing import Callable, Optional

import requests
import yt_dlp


VIDEO_QUALITIES = ["melhor", "1080", "720", "480", "360", "menor"]

AUDIO_FORMATS = {
    "mp3": "mp3",
    "m4a": "m4a",
    "wav": "wav",
    "flac": "flac",
    "opus": "opus",
    "aac": "aac",
    "ogg": "vorbis",
}

AUDIO_BITRATES = ["128", "192", "256", "320"]
LOSSLESS_FORMATS = {"wav", "flac"}
METADATA_FORMATS = {"mp3", "m4a", "flac", "opus", "ogg", "wav"}

FFMPEG_WIN_ZIP_URL = (
    "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/"
    "ffmpeg-master-latest-win64-gpl.zip"
)


class DownloadCancelledError(Exception):
    """Exceção lançada quando o usuário cancela o download em andamento."""


def get_base_dir() -> str:
    """Retorna a pasta base do projeto (compatível com execução normal e PyInstaller)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def get_default_output_dir(mode: str) -> str:
    """Retorna a pasta padrão de saída conforme o modo ('video' ou 'audio')."""
    folder = "meus_videos_youtube" if mode == "video" else "meus_audios_youtube"
    return os.path.join(get_base_dir(), folder)


def _format_eta(seconds: Optional[float]) -> str:
    if seconds is None or seconds < 0:
        return "--"
    total = int(seconds)
    mins, secs = divmod(total, 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours}h {mins:02d}m {secs:02d}s"
    if mins > 0:
        return f"{mins}m {secs:02d}s"
    return f"{secs}s"


def ensure_ffmpeg(
    on_status: Optional[Callable[[str], None]] = None,
    on_progress: Optional[Callable[[float, str], None]] = None,
    cancel_event: Optional[threading.Event] = None,
) -> str:
    """
    Garante que ffmpeg e ffprobe estejam disponíveis e retorna a pasta onde estão.
    Ordem de busca:
      1. PATH do sistema
      2. ffmpeg_bin/ ao lado do aplicativo
      3. Download automático (Windows)
    """
    ffmpeg_sys = shutil.which("ffmpeg")
    ffprobe_sys = shutil.which("ffprobe")
    if ffmpeg_sys and ffprobe_sys:
        return os.path.dirname(ffmpeg_sys)

    ffmpeg_dir = os.path.join(get_base_dir(), "ffmpeg_bin")
    ffmpeg_exe = os.path.join(ffmpeg_dir, "ffmpeg.exe")
    ffprobe_exe = os.path.join(ffmpeg_dir, "ffprobe.exe")

    if os.path.isfile(ffmpeg_exe) and os.path.isfile(ffprobe_exe):
        return ffmpeg_dir

    if sys.platform != "win32":
        raise RuntimeError(
            "FFmpeg não encontrado no PATH do sistema. Instale o FFmpeg para continuar."
        )

    if on_status:
        on_status("FFmpeg não encontrado. Baixando automaticamente (uma única vez)...")

    os.makedirs(ffmpeg_dir, exist_ok=True)
    zip_path = os.path.join(ffmpeg_dir, "ffmpeg.zip")

    try:
        with requests.get(FFMPEG_WIN_ZIP_URL, stream=True, timeout=60) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("content-length", 0))
            baixado = 0

            with open(zip_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=1024 * 256):
                    if cancel_event and cancel_event.is_set():
                        raise DownloadCancelledError("Download do FFmpeg cancelado.")
                    if not chunk:
                        continue
                    f.write(chunk)
                    baixado += len(chunk)
                    if total > 0 and on_progress:
                        frac = min(baixado / total, 1.0)
                        mb_done = baixado / 1_048_576
                        mb_total = total / 1_048_576
                        on_progress(
                            frac,
                            f"Baixando FFmpeg: {frac * 100:.1f}% ({mb_done:.1f} / {mb_total:.1f} MB)",
                        )

        if on_status:
            on_status("Extraindo FFmpeg...")

        with zipfile.ZipFile(zip_path, "r") as z:
            for member in z.namelist():
                if member.endswith("bin/ffmpeg.exe") or member.endswith("bin/ffprobe.exe"):
                    target = os.path.join(ffmpeg_dir, os.path.basename(member))
                    with z.open(member) as src, open(target, "wb") as dst:
                        shutil.copyfileobj(src, dst)

        if os.path.exists(zip_path):
            os.remove(zip_path)

        if os.path.isfile(ffmpeg_exe) and os.path.isfile(ffprobe_exe):
            if on_status:
                on_status("FFmpeg instalado com sucesso.")
            return ffmpeg_dir

        raise FileNotFoundError("ffmpeg.exe/ffprobe.exe não encontrados após extração.")

    except DownloadCancelledError:
        if os.path.exists(zip_path):
            os.remove(zip_path)
        raise
    except Exception as exc:
        if os.path.exists(zip_path):
            os.remove(zip_path)
        raise RuntimeError(f"Falha ao baixar FFmpeg automaticamente: {exc}") from exc


class _SilentLogger:
    """Logger silencioso para evitar escrita em stdout/stderr sem console."""

    def debug(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        pass

    def error(self, msg: str) -> None:
        pass


def download_media(
    url: str,
    output_dir: str,
    mode: str = "video",
    video_quality: str = "melhor",
    audio_format: str = "mp3",
    audio_bitrate: str = "192",
    is_playlist: bool = False,
    on_status: Optional[Callable[[str], None]] = None,
    on_progress: Optional[Callable[[float, str], None]] = None,
    cancel_event: Optional[threading.Event] = None,
) -> str:
    """
    Baixa vídeo ou áudio (individual ou playlist) do YouTube.
    Retorna o caminho absoluto da pasta de destino ao concluir.
    """
    url = url.strip()
    if not url:
        raise ValueError("Informe uma URL válida do YouTube.")

    if mode not in {"video", "audio"}:
        raise ValueError(f"Modo inválido: {mode}")

    ffmpeg_dir = ensure_ffmpeg(
        on_status=on_status,
        on_progress=on_progress,
        cancel_event=cancel_event,
    )

    os.makedirs(output_dir, exist_ok=True)
    abs_output_dir = os.path.abspath(output_dir)

    if is_playlist:
        outtmpl = os.path.join(
            abs_output_dir,
            "%(playlist_title)s",
            "%(playlist_index)02d - %(title)s.%(ext)s",
        )
    else:
        outtmpl = os.path.join(abs_output_dir, "%(title)s.%(ext)s")

    def progress_hook(d: dict) -> None:
        if cancel_event and cancel_event.is_set():
            raise DownloadCancelledError("Download cancelado pelo usuário.")

        status = d.get("status")
        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            speed = d.get("speed") or 0
            eta = d.get("eta")

            if total > 0:
                frac = min(downloaded / total, 1.0)
                detail = (
                    f"{frac * 100:.1f}%  •  "
                    f"{downloaded / 1_048_576:.1f} / {total / 1_048_576:.1f} MB  •  "
                    f"{speed / 1_048_576:.2f} MB/s  •  ETA: {_format_eta(eta)}"
                )
                if on_progress:
                    on_progress(frac, detail)
            else:
                if on_progress:
                    on_progress(
                        0.0,
                        f"Baixando... {downloaded / 1_048_576:.1f} MB ({speed / 1_048_576:.2f} MB/s)",
                    )

        elif status == "finished":
            filename = os.path.basename(d.get("filename", ""))
            if on_progress:
                on_progress(1.0, "Download do stream concluído. Processando...")
            if on_status and filename:
                on_status(f"Processando: {filename}")

    def postprocessor_hook(d: dict) -> None:
        if cancel_event and cancel_event.is_set():
            raise DownloadCancelledError("Download cancelado pelo usuário.")

        status = d.get("status")
        pp = d.get("postprocessor", "")
        if status == "started":
            if on_status:
                if "Audio" in pp:
                    on_status("Convertendo áudio com FFmpeg...")
                elif "Merger" in pp or "Merge" in pp:
                    on_status("Unindo vídeo e áudio (MP4) com FFmpeg...")
                else:
                    on_status("Finalizando arquivo...")
        elif status == "finished":
            filepath = d.get("info_dict", {}).get("filepath")
            if filepath and on_status:
                on_status(f"Pronto: {os.path.basename(filepath)}")

    ydl_opts: dict = {
        "ffmpeg_location": ffmpeg_dir,
        "outtmpl": outtmpl,
        "noplaylist": not is_playlist,
        "ignoreerrors": is_playlist,
        "nooverwrites": True,
        "quiet": True,
        "no_warnings": True,
        "logger": _SilentLogger(),
        "progress_hooks": [progress_hook],
        "postprocessor_hooks": [postprocessor_hook],
    }

    if mode == "video":
        if video_quality == "melhor":
            fmt = "bestvideo+bestaudio/best"
        elif video_quality == "menor":
            fmt = "worstvideo+worstaudio/worst"
        else:
            fmt = f"bestvideo[height<={video_quality}]+bestaudio/best[height<={video_quality}]"

        ydl_opts.update(
            {
                "format": fmt,
                "merge_output_format": "mp4",
                "postprocessor_args": {
                    "ffmpeg": ["-c:v", "copy", "-c:a", "aac"],
                },
            }
        )
    else:
        fmt_norm = audio_format.strip().lower().lstrip(".")
        if fmt_norm not in AUDIO_FORMATS:
            raise ValueError(f"Formato de áudio inválido: {audio_format}")

        codec = AUDIO_FORMATS[fmt_norm]
        quality_pp = "0" if fmt_norm in LOSSLESS_FORMATS else str(audio_bitrate)

        postprocessors = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": codec,
                "preferredquality": quality_pp,
            }
        ]
        if fmt_norm in METADATA_FORMATS:
            postprocessors.append(
                {
                    "key": "FFmpegMetadata",
                    "add_metadata": True,
                }
            )

        ydl_opts.update(
            {
                "format": "bestaudio/best",
                "keepvideo": False,
                "postprocessors": postprocessors,
            }
        )

    if on_status:
        tipo = "playlist" if is_playlist else ("vídeo" if mode == "video" else "áudio")
        on_status(f"Conectando ao YouTube ({tipo})...")

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except DownloadCancelledError:
        raise
    except yt_dlp.utils.DownloadError as exc:
        raise RuntimeError(f"Erro no download: {exc}") from exc

    return abs_output_dir
