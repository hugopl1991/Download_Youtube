# 🎬 YouTube Downloader (Python + yt-dlp)

Scripts em Python para baixar vídeos, áudios e playlists do **YouTube** utilizando **yt-dlp** com suporte ao **FFmpeg** para conversão e merge automáticos.

---

## 🚀 Funcionalidades

- ✔️ Download de vídeos em **MP4** com escolha de qualidade (`melhor`, `menor`, `1080`, `720`, `480`, `360`)
- ✔️ Download e conversão de áudio para **MP3, M4A, WAV, FLAC, OPUS, AAC ou OGG** com bitrate configurável
- ✔️ Suporte a vídeos individuais e playlists completas
- ✔️ Detecção e download automático do **FFmpeg** no Windows (`ffmpeg_bin/`)
- ✔️ Organização automática em pastas dedicadas (`meus_videos_youtube/` e `meus_audios_youtube/`)
- ✔️ Exibição de progresso do download e status da conversão

---

## 📂 Estrutura do Projeto

- `app.py` — Aplicativo desktop moderno em **CustomTkinter** (tema escuro) para baixar vídeos, áudios e playlists sem usar o terminal.
- `dependency_manager.py` — Verifica e instala dependências ausentes automaticamente ao abrir o app e permite atualizá-las com um clique.
- `downloader_core.py` — Módulo unificado de download (vídeo, áudio, playlists, progresso e detecção/download automático do FFmpeg).
- `Download_video_v2.py` — Script CLI para download de vídeos em MP4 com barra de progresso, escolha de qualidade e download automático do FFmpeg.
- `download_audio_v2.py` — Script CLI para download de áudio com seleção de formato, bitrate, suporte a playlists e detecção/download automático do FFmpeg.
- `requirements.txt` — Dependências Python do projeto.

---

## 🛠️ Requisitos e Instalação

- **Python 3.9+**
- **FFmpeg** *(opcional no Windows: os scripts principais baixam automaticamente em `ffmpeg_bin/` caso não esteja no `PATH`)*

Instale as dependências com:

```bash
pip install -r requirements.txt
```

> **Dica:** mantenha o `yt-dlp` sempre atualizado para evitar erros com mudanças recentes do YouTube:
> ```bash
> pip install -U yt-dlp
> ```

---

## ▶️ Como Usar

### Aplicativo Desktop (`app.py`)

```bash
python app.py
```

- **Instalação automática:** ao abrir `app.py`, o aplicativo detecta se falta alguma dependência (`yt-dlp`, `requests`, `customtkinter`) e instala automaticamente antes de abrir a tela principal.
- **Atualização com 1 clique:** use o botão **↻ Atualizar dependências** no topo do aplicativo sempre que precisar atualizar o `yt-dlp` ou os demais pacotes (com opção de reiniciar o app automaticamente).
- Na janela do aplicativo, basta colar o link do YouTube, escolher **Vídeo (MP4)** ou **Áudio**, selecionar a qualidade/formato, definir a pasta de destino e clicar em **Baixar agora**.

> **Opcional — gerar executável (`.exe`) no Windows:**
> ```bash
> pip install pyinstaller
> pyinstaller --noconsole --onefile --collect-all customtkinter --name "YouTubeDownloader" app.py
> ```

### Baixar Vídeo via Terminal (`Download_video_v2.py`)

```bash
# Usando a URL e configurações padrão definidas no topo do arquivo
python Download_video_v2.py

# Passando URL, pasta de destino e qualidade pelo terminal
python Download_video_v2.py "https://youtu.be/VIDEO_ID" meus_videos_youtube 1080
```

Qualidades aceitas: `melhor`, `menor`, `1080`, `720`, `480`, `360`.

### Baixar Áudio (`download_audio_v2.py`)

```bash
# Usando as configurações padrão definidas no topo do arquivo (MP3 192 kbps)
python download_audio_v2.py

# Escolhendo URL, formato, qualidade e pasta pelo terminal
python download_audio_v2.py "https://youtu.be/VIDEO_ID" -f mp3 -q 320
python download_audio_v2.py "https://youtu.be/VIDEO_ID" -f wav -o minhas_musicas
python download_audio_v2.py "https://www.youtube.com/playlist?list=..." -f m4a --playlist
```

Formatos aceitos: `mp3`, `m4a`, `wav`, `flac`, `opus`, `aac`, `ogg`.

---

## 📄 Licença

Uso educacional e pessoal.  
Respeite sempre os termos de uso do YouTube e os direitos autorais do conteúdo baixado.

---

## 👨‍💻 Autor

**Hugo Lima**  
Projeto pessoal para automação de downloads via Python.
