#!/usr/bin/env python3
"""
YouTube Downloader — Aplicativo Desktop (CustomTkinter)
Interface moderna e direta para baixar vídeos (MP4), áudios e playlists do YouTube.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

from dependency_manager import (
    REQUIRED_PACKAGES,
    ensure_dependencies_on_startup,
    get_installed_versions,
    is_frozen,
    restart_current_app,
    run_pip_install,
)

# Garante automaticamente as dependências antes de carregar a interface
if __name__ == "__main__":
    if not ensure_dependencies_on_startup():
        sys.exit(1)

import customtkinter as ctk

from downloader_core import (
    AUDIO_BITRATES,
    AUDIO_FORMATS,
    LOSSLESS_FORMATS,
    DownloadCancelledError,
    download_media,
    get_default_output_dir,
)


VIDEO_QUALITY_LABELS = {
    "Melhor disponível": "melhor",
    "1080p (Full HD)": "1080",
    "720p (HD)": "720",
    "480p (SD)": "480",
    "360p (Leve)": "360",
    "Menor tamanho": "menor",
}

AUDIO_FORMAT_LABELS = [fmt.upper() for fmt in AUDIO_FORMATS.keys()]
AUDIO_BITRATE_LABELS = [f"{b} kbps" for b in AUDIO_BITRATES]

# Paleta de cores (tema escuro moderno)
BG_APP = "#121318"
BG_CARD = "#1B1D24"
BG_INPUT = "#252833"
BORDER_SUBTLE = "#2E3240"
ACCENT_RED = "#E53935"
ACCENT_RED_HOVER = "#C62828"
BTN_NEUTRAL = "#2B2F3C"
BTN_NEUTRAL_HOVER = "#373C4D"
TEXT_PRIMARY = "#F3F4F6"
TEXT_MUTED = "#9CA3AF"
TEXT_SUCCESS = "#4ADE80"
TEXT_ERROR = "#F87171"


class YouTubeDownloaderApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        self.title("YouTube Downloader")
        self.geometry("620x540")
        self.minsize(560, 500)
        self.configure(fg_color=BG_APP)

        self._downloading = False
        self._updating_deps = False
        self._cancel_event = threading.Event()
        self._custom_folder_set = False

        self.url_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="Vídeo (MP4)")
        self.video_quality_var = tk.StringVar(value="Melhor disponível")
        self.audio_format_var = tk.StringVar(value="MP3")
        self.audio_bitrate_var = tk.StringVar(value="192 kbps")
        self.playlist_var = tk.BooleanVar(value=False)
        self.folder_var = tk.StringVar(value=get_default_output_dir("video"))

        self._build_ui()
        self._on_mode_change(self.mode_var.get())
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ──────────────────────────────────────────────
    #  Construção da interface
    # ──────────────────────────────────────────────

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Cabeçalho
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, padx=24, pady=(20, 8), sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="YouTube Downloader",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            header,
            text="Baixe vídeos em MP4, áudios convertidos e playlists com FFmpeg integrado",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
            anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        self.update_deps_btn = ctk.CTkButton(
            header,
            text="↻ Atualizar dependências",
            width=165,
            height=32,
            corner_radius=8,
            fg_color=BTN_NEUTRAL,
            hover_color=BTN_NEUTRAL_HOVER,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=12),
            command=self._on_update_deps_click,
        )
        if not is_frozen():
            self.update_deps_btn.grid(row=0, column=1, rowspan=2, padx=(12, 0), sticky="e")

        # Card principal
        card = ctk.CTkFrame(
            self,
            fg_color=BG_CARD,
            corner_radius=14,
            border_width=1,
            border_color=BORDER_SUBTLE,
        )
        card.grid(row=1, column=0, padx=24, pady=(8, 20), sticky="nsew")
        card.grid_columnconfigure(0, weight=1)

        # 1. URL
        ctk.CTkLabel(
            card,
            text="Link do YouTube",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).grid(row=0, column=0, padx=20, pady=(18, 6), sticky="w")

        url_row = ctk.CTkFrame(card, fg_color="transparent")
        url_row.grid(row=1, column=0, padx=20, pady=(0, 14), sticky="ew")
        url_row.grid_columnconfigure(0, weight=1)

        self.url_entry = ctk.CTkEntry(
            url_row,
            textvariable=self.url_var,
            placeholder_text="Cole aqui o link do vídeo ou playlist...",
            height=40,
            corner_radius=8,
            fg_color=BG_INPUT,
            border_color=BORDER_SUBTLE,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=13),
        )
        self.url_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.paste_btn = ctk.CTkButton(
            url_row,
            text="Colar",
            width=76,
            height=40,
            corner_radius=8,
            fg_color=BTN_NEUTRAL,
            hover_color=BTN_NEUTRAL_HOVER,
            text_color=TEXT_PRIMARY,
            command=self._paste_url,
        )
        self.paste_btn.grid(row=0, column=1, padx=(0, 6))

        self.clear_btn = ctk.CTkButton(
            url_row,
            text="Limpar",
            width=76,
            height=40,
            corner_radius=8,
            fg_color=BTN_NEUTRAL,
            hover_color=BTN_NEUTRAL_HOVER,
            text_color=TEXT_MUTED,
            command=self._clear_url,
        )
        self.clear_btn.grid(row=0, column=2)

        # 2. Tipo (Vídeo / Áudio)
        ctk.CTkLabel(
            card,
            text="Formato de saída",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).grid(row=2, column=0, padx=20, pady=(2, 6), sticky="w")

        self.mode_switch = ctk.CTkSegmentedButton(
            card,
            values=["Vídeo (MP4)", "Áudio"],
            variable=self.mode_var,
            height=38,
            corner_radius=8,
            fg_color=BG_INPUT,
            selected_color=ACCENT_RED,
            selected_hover_color=ACCENT_RED_HOVER,
            unselected_color=BG_INPUT,
            unselected_hover_color=BTN_NEUTRAL_HOVER,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_mode_change,
        )
        self.mode_switch.grid(row=3, column=0, padx=20, pady=(0, 14), sticky="ew")

        # 3. Opções específicas (Vídeo OU Áudio)
        self.options_container = ctk.CTkFrame(card, fg_color="transparent")
        self.options_container.grid(row=4, column=0, padx=20, pady=(0, 12), sticky="ew")
        self.options_container.grid_columnconfigure(0, weight=1)

        # Sub-frame Vídeo
        self.video_frame = ctk.CTkFrame(self.options_container, fg_color="transparent")
        self.video_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self.video_frame,
            text="Qualidade do vídeo",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        self.video_quality_menu = ctk.CTkOptionMenu(
            self.video_frame,
            values=list(VIDEO_QUALITY_LABELS.keys()),
            variable=self.video_quality_var,
            height=36,
            corner_radius=8,
            fg_color=BG_INPUT,
            button_color=BTN_NEUTRAL,
            button_hover_color=BTN_NEUTRAL_HOVER,
            dropdown_fg_color=BG_CARD,
        )
        self.video_quality_menu.grid(row=1, column=0, sticky="ew")

        # Sub-frame Áudio
        self.audio_frame = ctk.CTkFrame(self.options_container, fg_color="transparent")
        self.audio_frame.grid_columnconfigure(0, weight=1)
        self.audio_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            self.audio_frame,
            text="Formato do áudio",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
        ).grid(row=0, column=0, sticky="w", padx=(0, 8), pady=(0, 4))

        ctk.CTkLabel(
            self.audio_frame,
            text="Qualidade (Bitrate)",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_MUTED,
        ).grid(row=0, column=1, sticky="w", padx=(8, 0), pady=(0, 4))

        self.audio_format_menu = ctk.CTkOptionMenu(
            self.audio_frame,
            values=AUDIO_FORMAT_LABELS,
            variable=self.audio_format_var,
            height=36,
            corner_radius=8,
            fg_color=BG_INPUT,
            button_color=BTN_NEUTRAL,
            button_hover_color=BTN_NEUTRAL_HOVER,
            dropdown_fg_color=BG_CARD,
            command=self._on_audio_format_change,
        )
        self.audio_format_menu.grid(row=1, column=0, sticky="ew", padx=(0, 8))

        self.audio_bitrate_menu = ctk.CTkOptionMenu(
            self.audio_frame,
            values=AUDIO_BITRATE_LABELS,
            variable=self.audio_bitrate_var,
            height=36,
            corner_radius=8,
            fg_color=BG_INPUT,
            button_color=BTN_NEUTRAL,
            button_hover_color=BTN_NEUTRAL_HOVER,
            dropdown_fg_color=BG_CARD,
        )
        self.audio_bitrate_menu.grid(row=1, column=1, sticky="ew", padx=(8, 0))

        # 4. Opção de Playlist
        self.playlist_switch = ctk.CTkSwitch(
            card,
            text="Baixar playlist completa (se o link for uma lista)",
            variable=self.playlist_var,
            font=ctk.CTkFont(size=12),
            text_color=TEXT_PRIMARY,
            progress_color=ACCENT_RED,
        )
        self.playlist_switch.grid(row=5, column=0, padx=20, pady=(2, 14), sticky="w")

        # 5. Pasta de destino
        ctk.CTkLabel(
            card,
            text="Pasta de destino",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).grid(row=6, column=0, padx=20, pady=(0, 6), sticky="w")

        folder_row = ctk.CTkFrame(card, fg_color="transparent")
        folder_row.grid(row=7, column=0, padx=20, pady=(0, 18), sticky="ew")
        folder_row.grid_columnconfigure(0, weight=1)

        self.folder_entry = ctk.CTkEntry(
            folder_row,
            textvariable=self.folder_var,
            height=36,
            corner_radius=8,
            fg_color=BG_INPUT,
            border_color=BORDER_SUBTLE,
            text_color=TEXT_MUTED,
            font=ctk.CTkFont(size=12),
        )
        self.folder_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.browse_btn = ctk.CTkButton(
            folder_row,
            text="Escolher...",
            width=96,
            height=36,
            corner_radius=8,
            fg_color=BTN_NEUTRAL,
            hover_color=BTN_NEUTRAL_HOVER,
            text_color=TEXT_PRIMARY,
            command=self._choose_folder,
        )
        self.browse_btn.grid(row=0, column=1, padx=(0, 6))

        self.open_folder_btn = ctk.CTkButton(
            folder_row,
            text="Abrir",
            width=68,
            height=36,
            corner_radius=8,
            fg_color=BTN_NEUTRAL,
            hover_color=BTN_NEUTRAL_HOVER,
            text_color=TEXT_PRIMARY,
            command=self._open_folder,
        )
        self.open_folder_btn.grid(row=0, column=2)

        # 6. Botão principal
        self.action_btn = ctk.CTkButton(
            card,
            text="Baixar agora",
            height=44,
            corner_radius=10,
            fg_color=ACCENT_RED,
            hover_color=ACCENT_RED_HOVER,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._on_action_click,
        )
        self.action_btn.grid(row=8, column=0, padx=20, pady=(0, 14), sticky="ew")

        # 7. Progresso e status
        self.progress_bar = ctk.CTkProgressBar(
            card,
            height=10,
            corner_radius=5,
            fg_color=BG_INPUT,
            progress_color=ACCENT_RED,
        )
        self.progress_bar.set(0)
        self.progress_bar.grid(row=9, column=0, padx=20, pady=(0, 8), sticky="ew")

        self.status_label = ctk.CTkLabel(
            card,
            text="Pronto para baixar.",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        )
        self.status_label.grid(row=10, column=0, padx=20, pady=(0, 2), sticky="ew")

        self.detail_label = ctk.CTkLabel(
            card,
            text="",
            font=ctk.CTkFont(size=11),
            text_color=TEXT_MUTED,
            anchor="w",
        )
        self.detail_label.grid(row=11, column=0, padx=20, pady=(0, 16), sticky="ew")

    # ──────────────────────────────────────────────
    #  Eventos da interface
    # ──────────────────────────────────────────────

    def _is_video_mode(self) -> bool:
        return self.mode_var.get().startswith("Vídeo")

    def _on_mode_change(self, _value: str) -> None:
        if self._is_video_mode():
            self.audio_frame.grid_forget()
            self.video_frame.grid(row=0, column=0, sticky="ew")
            if not self._custom_folder_set:
                self.folder_var.set(get_default_output_dir("video"))
        else:
            self.video_frame.grid_forget()
            self.audio_frame.grid(row=0, column=0, sticky="ew")
            self._on_audio_format_change(self.audio_format_var.get())
            if not self._custom_folder_set:
                self.folder_var.set(get_default_output_dir("audio"))

    def _on_audio_format_change(self, fmt_label: str) -> None:
        fmt = fmt_label.strip().lower()
        if fmt in LOSSLESS_FORMATS:
            self.audio_bitrate_menu.configure(state="disabled")
        else:
            self.audio_bitrate_menu.configure(state="normal")

    def _paste_url(self) -> None:
        try:
            text = self.clipboard_get().strip()
            if text:
                self.url_var.set(text)
        except tk.TclError:
            pass

    def _clear_url(self) -> None:
        self.url_var.set("")
        self.url_entry.focus_set()

    def _choose_folder(self) -> None:
        current = self.folder_var.get().strip()
        initial = current if os.path.isdir(current) else os.getcwd()
        selected = filedialog.askdirectory(initialdir=initial, title="Escolher pasta de destino")
        if selected:
            self.folder_var.set(os.path.normpath(selected))
            self._custom_folder_set = True

    def _open_folder(self) -> None:
        folder = self.folder_var.get().strip()
        if not folder:
            return
        os.makedirs(folder, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(folder)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])

    def _set_controls_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.url_entry.configure(state=state)
        self.paste_btn.configure(state=state)
        self.clear_btn.configure(state=state)
        self.mode_switch.configure(state=state)
        self.video_quality_menu.configure(state=state)
        self.audio_format_menu.configure(state=state)
        self.playlist_switch.configure(state=state)
        self.folder_entry.configure(state=state)
        self.browse_btn.configure(state=state)
        self.update_deps_btn.configure(state=state)

        if enabled and not self._is_video_mode():
            self._on_audio_format_change(self.audio_format_var.get())
        else:
            self.audio_bitrate_menu.configure(state=state)

    # ──────────────────────────────────────────────
    #  Atualização de dependências
    # ──────────────────────────────────────────────

    def _on_update_deps_click(self) -> None:
        if self._downloading or self._updating_deps:
            return

        self._updating_deps = True
        self._set_controls_enabled(False)
        self.action_btn.configure(state="disabled")
        self.update_deps_btn.configure(text="Atualizando...")

        self.progress_bar.configure(mode="indeterminate")
        self.progress_bar.start()
        self._set_status("Atualizando dependências (yt-dlp, requests, customtkinter)...", TEXT_PRIMARY)
        self.detail_label.configure(text="Consultando PyPI via pip...")

        threading.Thread(target=self._run_update_deps, daemon=True).start()

    def _run_update_deps(self) -> None:
        before = get_installed_versions()
        packages = [pip_name for pip_name, _ in REQUIRED_PACKAGES]

        def on_output(line: str) -> None:
            short = line[:95] + ("..." if len(line) > 95 else "")
            self.after(0, lambda: self.detail_label.configure(text=short))

        ok, msg = run_pip_install(packages, upgrade=True, on_output=on_output)
        after = get_installed_versions()
        self.after(0, self._on_update_deps_finished, ok, msg, before, after)

    def _on_update_deps_finished(
        self,
        ok: bool,
        msg: str,
        before: dict[str, str],
        after: dict[str, str],
    ) -> None:
        self._updating_deps = False
        self.progress_bar.stop()
        self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(1.0 if ok else 0.0)

        self._set_controls_enabled(True)
        self.action_btn.configure(state="normal")
        self.update_deps_btn.configure(text="↻ Atualizar dependências")

        if not ok:
            self._set_status("Erro ao atualizar dependências.", TEXT_ERROR)
            self.detail_label.configure(text="Verifique sua conexão com a internet.")
            messagebox.showerror("Erro ao atualizar dependências", msg)
            return

        changed = [
            f"{pkg}: {before.get(pkg)} → {after.get(pkg)}"
            for pkg in after
            if before.get(pkg) != after.get(pkg)
        ]

        if changed:
            self._set_status("Dependências atualizadas com sucesso!", TEXT_SUCCESS)
            self.detail_label.configure(text=" • ".join(changed))
            resumo = "\n".join(f"• {item}" for item in changed)
            if messagebox.askyesno(
                "Atualização concluída",
                f"Pacotes atualizados:\n\n{resumo}\n\n"
                "Deseja reiniciar o aplicativo agora para aplicar as novas versões?",
            ):
                restart_current_app()
                self.destroy()
        else:
            self._set_status("Tudo já está na versão mais recente.", TEXT_SUCCESS)
            self.detail_label.configure(
                text=f"yt-dlp {after.get('yt-dlp', '')} • customtkinter {after.get('customtkinter', '')}"
            )

    # ──────────────────────────────────────────────
    #  Fluxo de download
    # ──────────────────────────────────────────────

    def _on_action_click(self) -> None:
        if self._downloading:
            self._cancel_event.set()
            self.action_btn.configure(state="disabled", text="Cancelando...")
            self._set_status("Cancelando download...", TEXT_MUTED)
            return

        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("Link obrigatório", "Cole o link de um vídeo ou playlist do YouTube.")
            self.url_entry.focus_set()
            return

        output_dir = self.folder_var.get().strip()
        if not output_dir:
            mode_key = "video" if self._is_video_mode() else "audio"
            output_dir = get_default_output_dir(mode_key)
            self.folder_var.set(output_dir)

        mode = "video" if self._is_video_mode() else "audio"
        video_quality = VIDEO_QUALITY_LABELS.get(self.video_quality_var.get(), "melhor")
        audio_format = self.audio_format_var.get().strip().lower()
        audio_bitrate = self.audio_bitrate_var.get().split()[0]
        is_playlist = self.playlist_var.get()

        self._downloading = True
        self._cancel_event.clear()
        self._set_controls_enabled(False)
        self.progress_bar.set(0)
        self.action_btn.configure(
            text="Cancelar download",
            fg_color=BTN_NEUTRAL,
            hover_color=BTN_NEUTRAL_HOVER,
        )
        self._set_status("Iniciando...", TEXT_PRIMARY)
        self.detail_label.configure(text="")

        worker = threading.Thread(
            target=self._run_download,
            args=(url, output_dir, mode, video_quality, audio_format, audio_bitrate, is_playlist),
            daemon=True,
        )
        worker.start()

    def _run_download(
        self,
        url: str,
        output_dir: str,
        mode: str,
        video_quality: str,
        audio_format: str,
        audio_bitrate: str,
        is_playlist: bool,
    ) -> None:
        try:
            dest = download_media(
                url=url,
                output_dir=output_dir,
                mode=mode,
                video_quality=video_quality,
                audio_format=audio_format,
                audio_bitrate=audio_bitrate,
                is_playlist=is_playlist,
                on_status=lambda msg: self.after(0, self._set_status, msg, TEXT_PRIMARY),
                on_progress=lambda frac, detail: self.after(0, self._set_progress, frac, detail),
                cancel_event=self._cancel_event,
            )
            self.after(0, self._on_download_success, dest)
        except DownloadCancelledError:
            self.after(0, self._on_download_cancelled)
        except Exception as exc:
            self.after(0, self._on_download_error, str(exc))

    def _set_status(self, message: str, color: str = TEXT_PRIMARY) -> None:
        self.status_label.configure(text=message, text_color=color)

    def _set_progress(self, fraction: float, detail: str) -> None:
        self.progress_bar.set(max(0.0, min(1.0, fraction)))
        self.detail_label.configure(text=detail)

    def _reset_after_download(self) -> None:
        self._downloading = False
        self._set_controls_enabled(True)
        self.action_btn.configure(
            state="normal",
            text="Baixar agora",
            fg_color=ACCENT_RED,
            hover_color=ACCENT_RED_HOVER,
        )

    def _on_download_success(self, dest_folder: str) -> None:
        self.progress_bar.set(1.0)
        self._set_status("Download concluído com sucesso!", TEXT_SUCCESS)
        self.detail_label.configure(text=f"Salvo em: {dest_folder}")
        self._reset_after_download()

    def _on_download_cancelled(self) -> None:
        self.progress_bar.set(0)
        self._set_status("Download cancelado.", TEXT_MUTED)
        self.detail_label.configure(text="")
        self._reset_after_download()

    def _on_download_error(self, error_msg: str) -> None:
        self.progress_bar.set(0)
        self._set_status("Erro durante o download.", TEXT_ERROR)
        short_msg = error_msg.splitlines()[0][:110]
        self.detail_label.configure(text=short_msg)
        self._reset_after_download()
        messagebox.showerror("Erro no download", error_msg)

    def _on_close(self) -> None:
        if self._updating_deps:
            messagebox.showinfo(
                "Atualização em andamento",
                "Aguarde a conclusão da atualização das dependências antes de fechar.",
            )
            return
        if self._downloading:
            if not messagebox.askyesno(
                "Download em andamento",
                "Há um download em andamento. Deseja cancelar e fechar o aplicativo?",
            ):
                return
            self._cancel_event.set()
        self.destroy()


def main() -> None:
    app = YouTubeDownloaderApp()
    app.mainloop()


if __name__ == "__main__":
    main()
