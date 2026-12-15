#!/usr/bin/env python3
"""
Baixador de áudio do YouTube — com conversão automática via FFmpeg
Dependências: pip install yt-dlp

O ffmpeg é detectado automaticamente no PATH ou em ffmpeg_bin/
(e baixado automaticamente no Windows caso não exista).

Exemplos de uso:
  python download_audio.py
  python download_audio.py "https://youtu.be/VIDEO_ID" -f mp3 -q 320
  python download_audio.py "https://youtu.be/VIDEO_ID" -f wav -o minhas_musicas
  python download_audio.py "https://youtube.com/playlist?list=..." -f m4a --playlist
"""

import argparse
import os
import shutil
import sys
import urllib.request
import zipfile
import yt_dlp


# ──────────────────────────────────────────────
#  CONFIGURAÇÃO PADRÃO — edite aqui ou use via terminal
# ──────────────────────────────────────────────

URL = "https://www.youtube.com/watch?v=gjR6eLZjxrE"
PASTA = "meus_audios_youtube"
FORMATO_AUDIO = "mp3"      # Opções: mp3, m4a, wav, flac, opus, aac, ogg
QUALIDADE_AUDIO = "192"    # Bitrate em kbps: 128, 192, 256, 320 (ignorado em wav/flac)
BAIXAR_PLAYLIST = False    # True para baixar playlist inteira; False para baixar só o vídeo

# ──────────────────────────────────────────────


FORMATOS_VALIDOS = {
    "mp3": "mp3",
    "m4a": "m4a",
    "wav": "wav",
    "flac": "flac",
    "opus": "opus",
    "aac": "aac",
    "ogg": "vorbis",
    "vorbis": "vorbis",
}

FORMATOS_SEM_PERDA = {"wav", "flac"}
FORMATOS_COM_METADATA = {"mp3", "m4a", "flac", "opus", "ogg", "vorbis", "wav"}

FFMPEG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ffmpeg_bin")
FFMPEG_EXE = os.path.join(FFMPEG_DIR, "ffmpeg.exe")
FFPROBE_EXE = os.path.join(FFMPEG_DIR, "ffprobe.exe")


def verificar_ou_baixar_ffmpeg() -> str:
    """
    Retorna a pasta onde estão ffmpeg e ffprobe.
    Tenta, em ordem:
      1. ffmpeg e ffprobe no PATH do sistema
      2. ffmpeg_bin/ ao lado deste script
      3. Download automático do build estático para Windows
    """
    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    if ffmpeg_path and ffprobe_path:
        print("✅ ffmpeg encontrado no PATH do sistema.")
        return os.path.dirname(ffmpeg_path)

    if os.path.isfile(FFMPEG_EXE) and os.path.isfile(FFPROBE_EXE):
        print("✅ ffmpeg encontrado em ffmpeg_bin/")
        return FFMPEG_DIR

    if sys.platform != "win32":
        print("❌ ffmpeg não encontrado no PATH do sistema.")
        print("   Instale via gerenciador de pacotes (ex: apt/brew install ffmpeg).")
        sys.exit(1)

    print("⬇  ffmpeg não encontrado. Baixando automaticamente (uma única vez)...")
    url_zip = (
        "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/"
        "ffmpeg-master-latest-win64-gpl.zip"
    )

    os.makedirs(FFMPEG_DIR, exist_ok=True)
    zip_path = os.path.join(FFMPEG_DIR, "ffmpeg.zip")

    try:
        def reporthook(blocos, tam_bloco, total):
            if total > 0:
                baixado = min(blocos * tam_bloco, total)
                pct = baixado / total * 100
                print(
                    f"\r   {pct:.1f}%  ({baixado // 1_048_576} / {total // 1_048_576} MB)",
                    end="",
                    flush=True,
                )

        urllib.request.urlretrieve(url_zip, zip_path, reporthook=reporthook)
        print("\n   Extraindo...")

        with zipfile.ZipFile(zip_path, "r") as z:
            for membro in z.namelist():
                if membro.endswith("bin/ffmpeg.exe") or membro.endswith("bin/ffprobe.exe"):
                    nome = os.path.basename(membro)
                    destino = os.path.join(FFMPEG_DIR, nome)
                    with z.open(membro) as origem, open(destino, "wb") as dest:
                        shutil.copyfileobj(origem, dest)

        os.remove(zip_path)

        if os.path.isfile(FFMPEG_EXE) and os.path.isfile(FFPROBE_EXE):
            print(f"✅ ffmpeg instalado em: {FFMPEG_DIR}\n")
            return FFMPEG_DIR

        raise FileNotFoundError("ffmpeg.exe/ffprobe.exe não encontrados após extração.")

    except Exception as e:
        if os.path.exists(zip_path):
            os.remove(zip_path)
        print(f"\n❌ Falha ao baixar ffmpeg automaticamente: {e}")
        print("   Instale manualmente em: https://ffmpeg.org/download.html")
        print(f"   E coloque ffmpeg.exe e ffprobe.exe em: {FFMPEG_DIR}")
        sys.exit(1)


def progresso_download(d: dict):
    """Exibe o progresso do download do stream de áudio."""
    status = d.get("status")
    if status == "downloading":
        total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
        baixado = d.get("downloaded_bytes") or 0
        velocidade = d.get("speed") or 0
        eta = d.get("eta")
        eta_str = f"{int(eta)}s" if eta is not None else "--"

        if total > 0:
            pct = baixado / total * 100
            print(
                f"\r  ⬇  {pct:.1f}%  |  {baixado / 1_048_576:.1f}/{total / 1_048_576:.1f} MB"
                f"  |  {velocidade / 1_048_576:.2f} MB/s  |  ETA: {eta_str}      ",
                end="",
                flush=True,
            )
    elif status == "finished":
        nome = os.path.basename(d.get("filename", ""))
        print(f"\n  📦 Stream baixado: {nome}")
    elif status == "error":
        print("\n  ❌ Erro durante o download.")


def progresso_conversao(d: dict):
    """Exibe o progresso da conversão pelo FFmpeg."""
    if d.get("postprocessor") not in {"ExtractAudio", "FFmpegExtractAudio"}:
        return

    status = d.get("status")
    if status == "started":
        print("  🔄 Convertendo áudio com FFmpeg...")
    elif status == "finished":
        filepath = d.get("info_dict", {}).get("filepath")
        if filepath:
            print(f"  ✅ Áudio convertido: {os.path.basename(filepath)}")


def baixar_audio(
    url: str,
    pasta_destino: str,
    formato: str,
    qualidade: str,
    baixar_playlist: bool,
    ffmpeg_dir: str,
):
    """Baixa o melhor áudio disponível e converte para o formato selecionado."""
    formato_norm = formato.strip().lower().lstrip(".")
    if formato_norm not in FORMATOS_VALIDOS:
        opcoes_str = ", ".join(sorted(set(FORMATOS_VALIDOS.keys()) - {"vorbis"}))
        print(f"❌ Formato inválido: '{formato}'. Formatos aceitos: {opcoes_str}")
        sys.exit(1)

    codec = FORMATOS_VALIDOS[formato_norm]
    qualidade_pp = "0" if formato_norm in FORMATOS_SEM_PERDA else str(qualidade)

    os.makedirs(pasta_destino, exist_ok=True)

    postprocessors = [
        {
            "key": "FFmpegExtractAudio",
            "preferredcodec": codec,
            "preferredquality": qualidade_pp,
        }
    ]
    if formato_norm in FORMATOS_COM_METADATA:
        postprocessors.append(
            {
                "key": "FFmpegMetadata",
                "add_metadata": True,
            }
        )

    ydl_opts = {
        "format": "bestaudio/best",
        "ffmpeg_location": ffmpeg_dir,
        "outtmpl": os.path.join(pasta_destino, "%(title)s.%(ext)s"),
        "noplaylist": not baixar_playlist,
        # Em playlist ignora vídeos privados/removidos; em vídeo único falha com erro claro
        "ignoreerrors": baixar_playlist,
        "keepvideo": False,
        "nooverwrites": True,
        "progress_hooks": [progresso_download],
        "postprocessor_hooks": [progresso_conversao],
        "postprocessors": postprocessors,
    }

    print("\n🎵 Iniciando download de áudio...")
    print(f"   URL      : {url}")
    print(f"   Destino  : {os.path.abspath(pasta_destino)}")
    print(f"   Formato  : {formato_norm.upper()}")
    if formato_norm not in FORMATOS_SEM_PERDA:
        print(f"   Qualidade: {qualidade} kbps")
    print(f"   Playlist : {'Sim' if baixar_playlist else 'Não (apenas vídeo atual)'}")
    print(f"   FFmpeg   : {ffmpeg_dir}\n")

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except yt_dlp.utils.DownloadError as e:
        print(f"\n❌ Erro no download/conversão: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Erro inesperado: {e}")
        sys.exit(1)

    print(f"\n🎉 Concluído! Arquivo(s) em: {os.path.abspath(pasta_destino)}")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Baixa áudio do YouTube convertido para o formato escolhido."
    )
    parser.add_argument(
        "url",
        nargs="?",
        default=URL,
        help="URL do vídeo ou playlist do YouTube (opcional; usa a constante URL se omitida).",
    )
    parser.add_argument(
        "-f",
        "--formato",
        default=FORMATO_AUDIO,
        choices=["mp3", "m4a", "wav", "flac", "opus", "aac", "ogg"],
        help=f"Formato de saída do áudio (padrão: {FORMATO_AUDIO}).",
    )
    parser.add_argument(
        "-q",
        "--qualidade",
        default=QUALIDADE_AUDIO,
        help=f"Qualidade/bitrate em kbps para formatos com perda (padrão: {QUALIDADE_AUDIO}).",
    )
    parser.add_argument(
        "-o",
        "--pasta",
        default=PASTA,
        help=f"Pasta de destino dos arquivos (padrão: {PASTA}).",
    )
    parser.add_argument(
        "--playlist",
        action="store_true",
        default=BAIXAR_PLAYLIST,
        help="Baixa a playlist inteira caso a URL contenha uma lista.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    ffmpeg_dir = verificar_ou_baixar_ffmpeg()
    baixar_audio(
        url=args.url,
        pasta_destino=args.pasta,
        formato=args.formato,
        qualidade=args.qualidade,
        baixar_playlist=args.playlist,
        ffmpeg_dir=ffmpeg_dir,
    )
