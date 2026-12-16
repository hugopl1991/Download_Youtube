#!/usr/bin/env python3
"""
Gerenciador automático de dependências (usa apenas biblioteca padrão do Python).
- Detecta e instala dependências ausentes antes de abrir a interface gráfica.
- Permite atualizar pacotes (especialmente yt-dlp) diretamente pelo aplicativo.
"""

from __future__ import annotations

import importlib
import importlib.metadata
import importlib.util
import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Optional


# Lista de (nome_no_pip, nome_do_modulo_python)
REQUIRED_PACKAGES: list[tuple[str, str]] = [
    ("yt-dlp", "yt_dlp"),
    ("requests", "requests"),
    ("customtkinter", "customtkinter"),
]


def is_frozen() -> bool:
    """Retorna True quando executado como executável empacotado (ex: PyInstaller)."""
    return bool(getattr(sys, "frozen", False))


def get_missing_packages() -> list[str]:
    """Retorna os nomes de pacotes pip que ainda não estão instalados."""
    missing: list[str] = []
    for pip_name, module_name in REQUIRED_PACKAGES:
        if importlib.util.find_spec(module_name) is None:
            missing.append(pip_name)
    return missing


def get_installed_versions() -> dict[str, str]:
    """Retorna um mapa {pacote: versao} dos pacotes instalados."""
    importlib.invalidate_caches()
    versions: dict[str, str] = {}
    for pip_name, _ in REQUIRED_PACKAGES:
        try:
            versions[pip_name] = importlib.metadata.version(pip_name)
        except importlib.metadata.PackageNotFoundError:
            versions[pip_name] = "não instalado"
    return versions


def _creation_flags() -> int:
    if sys.platform == "win32":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


def run_pip_install(
    packages: list[str],
    upgrade: bool = False,
    on_output: Optional[Callable[[str], None]] = None,
) -> tuple[bool, str]:
    """
    Executa `python -m pip install` para os pacotes informados.
    Retorna (sucesso, mensagem_resumo_ou_erro).
    """
    if is_frozen():
        return (
            False,
            "Atualização automática via pip não está disponível na versão executável (.exe).",
        )

    if not packages:
        return True, "Todas as dependências já estão instaladas."

    cmd = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check"]
    if upgrade:
        cmd.append("--upgrade")
    cmd.extend(packages)

    output_lines: list[str] = []
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_creation_flags(),
        )
        assert proc.stdout is not None
        for raw_line in proc.stdout:
            line = raw_line.strip()
            if not line:
                continue
            output_lines.append(line)
            if on_output:
                on_output(line)

        return_code = proc.wait()
        importlib.invalidate_caches()

        if return_code == 0:
            return True, "Dependências instaladas/atualizadas com sucesso."

        tail = "\n".join(output_lines[-8:]) if output_lines else f"Código de saída: {return_code}"
        return False, f"Falha ao executar pip:\n{tail}"

    except Exception as exc:
        return False, f"Erro ao executar pip: {exc}"


def ensure_dependencies_on_startup() -> bool:
    """
    Verifica dependências antes de carregar a interface principal.
    Se faltar algum pacote, exibe uma janela simples (Tkinter padrão)
    e instala automaticamente via pip.
    Retorna True se tudo estiver pronto para iniciar o app.
    """
    missing = get_missing_packages()
    if not missing:
        return True

    if is_frozen():
        return False

    # Tenta usar janela gráfica nativa do Tkinter para feedback durante a instalação
    try:
        root = tk.Tk()
    except tk.TclError:
        # Fallback para terminal caso não haja display disponível
        print(f"Instalando dependências ausentes: {', '.join(missing)}...")
        ok, msg = run_pip_install(missing, upgrade=False, on_output=print)
        if not ok:
            print(msg)
        return ok

    root.title("Preparando YouTube Downloader")
    root.geometry("460x185")
    root.resizable(False, False)
    root.configure(bg="#121318")

    result: dict[str, object] = {"ok": False, "msg": ""}

    frame = tk.Frame(root, bg="#121318", padx=20, pady=18)
    frame.pack(fill="both", expand=True)

    title_lbl = tk.Label(
        frame,
        text="Instalando dependências necessárias...",
        bg="#121318",
        fg="#F3F4F6",
        font=("Segoe UI", 12, "bold"),
        anchor="w",
    )
    title_lbl.pack(fill="x", pady=(0, 6))

    pkgs_lbl = tk.Label(
        frame,
        text=f"Pacotes ausentes: {', '.join(missing)}",
        bg="#121318",
        fg="#9CA3AF",
        font=("Segoe UI", 9),
        anchor="w",
    )
    pkgs_lbl.pack(fill="x", pady=(0, 12))

    progress = ttk.Progressbar(frame, mode="indeterminate")
    progress.pack(fill="x", pady=(0, 10))
    progress.start(12)

    status_lbl = tk.Label(
        frame,
        text="Iniciando pip...",
        bg="#121318",
        fg="#9CA3AF",
        font=("Segoe UI", 9),
        anchor="w",
    )
    status_lbl.pack(fill="x")

    def on_output(line: str) -> None:
        short = line[:70] + ("..." if len(line) > 70 else "")
        root.after(0, lambda: status_lbl.config(text=short))

    def finish(ok: bool, msg: str) -> None:
        progress.stop()
        result["ok"] = ok
        result["msg"] = msg
        if not ok:
            messagebox.showerror(
                "Erro ao instalar dependências",
                f"Não foi possível instalar automaticamente os pacotes necessários.\n\n{msg}",
                parent=root,
            )
        root.destroy()

    def worker() -> None:
        ok, msg = run_pip_install(missing, upgrade=False, on_output=on_output)
        root.after(0, finish, ok, msg)

    root.protocol("WM_DELETE_WINDOW", lambda: None)
    threading.Thread(target=worker, daemon=True).start()
    root.mainloop()

    return bool(result["ok"])


def restart_current_app() -> None:
    """Reinicia o processo Python atual para recarregar bibliotecas atualizadas."""
    if is_frozen():
        return
    subprocess.Popen([sys.executable, *sys.argv], cwd=os.getcwd())
