# -*- coding: utf-8 -*-
# MODELO do instalador standalone gerado pelo MW1 Translation Studio PS3 (Aba 3) — Call of Duty 4: Modern Warfare
# para PlayStation 3. Aplica as traduções direto nos .ff do PS3 do usuário (motor ps3_fastfile.py, sem OAT).
# Não execute este arquivo diretamente: o Studio substitui os marcadores __NOME__
# (título, autor, caminhos...) e gera o script final antes de chamar o PyInstaller.
import os
import re
import sys
import json
import time
import hashlib
import struct
import shutil
import zipfile
import tempfile
import traceback
import threading
import subprocess
import webbrowser
from concurrent.futures import ThreadPoolExecutor, as_completed
import tkinter as tk
import ps3_fastfile as ps3ff
from tkinter import ttk, filedialog, messagebox

try:
    from PIL import Image, ImageTk, ImageOps
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

WINDOW_TITLE = __WINDOW_TITLE__
WIZARD_HEADER_TITLE = __WIZARD_HEADER_TITLE__
TRANSLATION_VERSION = __TRANSLATION_VERSION__
AUTHOR_NAME = __AUTHOR_NAME__
DISCORD_LABEL = __DISCORD_LABEL__
DISCORD_URL = __DISCORD_URL__

STATUS_FILENAME = "cod4_ps3_traducao_status.json"
BACKUP_DIRNAME = "_backup_original_cod4_ps3_ptbr"
PAYLOAD_FILENAME = "cod4_ps3_ptbr_payload.dat"

# O jogo: Call of Duty 4: Modern Warfare (2007, motor IW3) — versão PlayStation 3
GAME_NAME = "Call of Duty 4: Modern Warfare (PS3)"
GAME_EXE = "rpcs3.exe"            # só para avisar se o emulador estiver aberto
GAME_EXES = ("rpcs3.exe",)
VIDEO_CSV_FF = "code_post_gfx"
PS3_GAME_IDS = ("BLUS30072", "BLES00148", "BLES00149", "BLES00150", "BLES00151", "BLES00152", "BLJM60032",
                "BCAS20012", "NPUB30580", "NPEB00584")
# Cada .ff grande (até ~130 MB) ocupa uns 500 MB de memória durante a aplicação: poucos ao mesmo tempo
MAX_PARALLEL_FFS = 2


def find_zone_dir(path):
    """Pasta com os .ff do PS3 a partir da pasta escolhida. No PS3 os .ff ficam soltos na USRDIR
    (PS3_GAME/USRDIR no disco/ISO, dev_hdd0/game/<ID>/USRDIR no HDD/RPCS3). Aceita também a pasta acima dela
    (PS3_GAME ou a raiz do disco) e uma pasta solta só com os .ff."""
    if not path:
        return ""
    def _has_ff(d):
        try:
            return os.path.isdir(d) and any(fn.lower().endswith(".ff") for fn in os.listdir(d))
        except OSError:
            return False
    for sub in ("", "USRDIR", os.path.join("PS3_GAME", "USRDIR"),
                # variações com subpasta 'zone' (cópias feitas a partir da versão de PC, por exemplo)
                "zone", os.path.join("USRDIR", "zone"), os.path.join("PS3_GAME", "USRDIR", "zone")):
        cand = os.path.join(path, sub) if sub else path
        if _has_ff(cand):
            return cand
    return ""


# Folga de espaço em disco além do estimado para a instalação
DISK_MARGIN_BYTES = 200 * 1024 * 1024

UI_SCALE = 1.0


def px(value):
    """Medida em pixels ajustada à escala da tela (125%, 150%...)."""
    return int(round(value * UI_SCALE))


def _set_ui_scale(scale):
    """Tamanhos da janela na escala da tela. Em 100% são os valores de sempre."""
    global UI_SCALE, INSTALLER_WIDTH, SIDEBAR_WIDTH, BODY_HEIGHT, FOOTER_HEIGHT, PAGE_PADX
    global TEXT_WRAP, BOX_WRAP, INSTALLER_HEIGHT
    UI_SCALE = max(1.0, float(scale))
    INSTALLER_WIDTH = px(520)
    SIDEBAR_WIDTH = px(168)
    # Altura inicial da área das páginas. Se um texto (título longo, caminho da USRDIR...) precisar de mais espaço,
    # a janela cresce sozinha (_fit_window_to_page) em vez de cortar o fim da página.
    BODY_HEIGHT = px(360)
    FOOTER_HEIGHT = px(55)
    PAGE_PADX = px(18)
    # Largura útil do texto nas páginas (janela - imagem lateral - margens) e dentro das caixas com moldura
    TEXT_WRAP = INSTALLER_WIDTH - SIDEBAR_WIDTH - 1 - 2 * PAGE_PADX - px(4)
    BOX_WRAP = TEXT_WRAP - px(24)
    INSTALLER_HEIGHT = BODY_HEIGHT + FOOTER_HEIGHT


_set_ui_scale(1.0)


def enable_dpi_awareness():
    """Sem isto o Windows amplia a janela como uma imagem nas telas com escala acima de 100% e o texto fica
    borrado. Avisando que o programa cuida da escala, o texto sai nítido e os tamanhos são ajustados aqui.
    Devolve a escala da tela (1.0 = 100%)."""
    if os.name != "nt":
        return 1.0
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # escala do sistema
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            return 1.0
    try:
        return ctypes.windll.user32.GetDpiForSystem() / 96.0
    except Exception:
        try:
            hdc = ctypes.windll.user32.GetDC(0)
            dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)  # LOGPIXELSX
            ctypes.windll.user32.ReleaseDC(0, hdc)
            return dpi / 96.0
        except Exception:
            return 1.0


class CoD4ClassicInstaller:
    def __init__(self, root):
        self.root = root
        self.is_frozen = getattr(sys, "frozen", False)

        self.root.title(WINDOW_TITLE)
        self.root.geometry(f"{INSTALLER_WIDTH}x{INSTALLER_HEIGHT}")
        self.root.resizable(False, False)
        self.root.configure(bg="#f0f0f0")

        self.base_dir = os.path.dirname(os.path.abspath(sys.executable if self.is_frozen else __file__))
        self.meipass_dir = getattr(sys, "_MEIPASS", self.base_dir)

        self.dev_oat_dir = tk.StringVar()
        self.dev_payload_path = tk.StringVar()
        self.dev_image_path = tk.StringVar()
        self.dev_ico_path = tk.StringVar()

        self.game_dir_var = tk.StringVar()
        self.operation_mode_var = tk.StringVar(value="install")
        self.launch_after_var = tk.BooleanVar(value=True)
        # Backup dos .FF originais: no PS3 vem MARCADO (restauração exata; sem ele a restauração reescreve o inglês)
        self.backup_originals_var = tk.BooleanVar(value=True)
        self._backup_this_run = False
        self._backup_verify_original = False

        self.body_height = BODY_HEIGHT
        self.sidebar_photo = None
        self.icon_photo = None
        self.is_working = False
        self.cancel_requested = False
        self.current_page = 0
        self.can_proceed_install = False

        self.op_start_time = 0.0
        self.done_ffs_count = 0
        self.total_ffs_count = 0
        self.done_bytes = 0
        self.total_bytes = 0
        self.estimated_total_sec = None
        self.timer_job = None
        self.progress_lock = threading.Lock()

        self._init_paths()
        self._setup_styles()
        self._build_main_layout()
        self._load_and_fit_sidebar_image()
        self._auto_locate_game_on_startup()
        self.show_page(0)
        # O "X" da janela segue as mesmas regras do botão Cancelar: durante a instalação ele só pede para
        # interromper com segurança (antes fechava na hora e deixava o jogo meio traduzido, sem arquivo de status)
        self.root.protocol("WM_DELETE_WINDOW", self.on_window_close)

    def _init_paths(self):
        candidates_payload = [
            os.path.join(self.meipass_dir, PAYLOAD_FILENAME),
            os.path.join(self.base_dir, PAYLOAD_FILENAME),
            os.path.join(self.base_dir, "Pacote_Instalador", PAYLOAD_FILENAME),
            __DEV_DEFAULT_PAYLOAD__,
        ]
        found_payload = next((p for p in candidates_payload if p and os.path.isfile(p)), "")
        self.dev_payload_path.set(found_payload)

        image_names = [
            "lateral.jpg", "lateral.png", "lateral.jpeg",
            "bg.jpg", "bg.png", "bg.jpeg",
            "banner.jpg", "banner.png", "cod4.jpg", "mw.jpg", "cod4.png", "mw.png"
        ]
        candidates_img = [__DEV_DEFAULT_IMAGE__]
        for d in (self.meipass_dir, self.base_dir):
            for name in image_names:
                candidates_img.append(os.path.join(d, name))
        found_img = next((p for p in candidates_img if p and os.path.isfile(p)), "")
        self.dev_image_path.set(found_img)

        candidates_ico = [
            __DEV_DEFAULT_ICO__,
            os.path.join(self.meipass_dir, "icone_studio.ico"),
            os.path.join(self.base_dir, "icone_studio.ico"),
            os.path.join(self.meipass_dir, "icone.ico"),
            os.path.join(self.base_dir, "icone.ico"),
            os.path.join(self.meipass_dir, "mw.ico"),
            os.path.join(self.base_dir, "mw.ico"),
        ]
        # Qualquer .ico embutido pelo construtor (o nome segue o arquivo escolhido no Studio)
        if os.path.isdir(self.meipass_dir):
            for fn in sorted(os.listdir(self.meipass_dir)):
                if fn.lower().endswith(".ico"):
                    candidates_ico.append(os.path.join(self.meipass_dir, fn))
        found_ico = next((p for p in candidates_ico if p and os.path.isfile(p)), "")
        self.dev_ico_path.set(found_ico)
        if found_ico:
            try:
                self.root.iconbitmap(found_ico)
            except Exception:
                pass

        self.dev_oat_dir.set("")  # a versão PS3 não usa o OAT (__DEV_DEFAULT_OAT__)

        default_game = __DEV_DEFAULT_GAME__
        if default_game and os.path.isdir(default_game):
            self.game_dir_var.set(default_game)

    def _load_and_fit_sidebar_image(self):
        img_path = self.dev_image_path.get().strip()
        self.sidebar_canvas.delete("all")

        if img_path and os.path.isfile(img_path) and HAS_PIL:
            try:
                pil_img = Image.open(img_path).convert("RGB")
                resample_filter = getattr(Image, "Resampling", Image).LANCZOS
                fitted_img = ImageOps.fit(
                    pil_img,
                    (SIDEBAR_WIDTH, self.body_height),
                    method=resample_filter,
                    centering=(0.5, 0.25)
                )
                self.sidebar_photo = ImageTk.PhotoImage(fitted_img)
                self.sidebar_canvas.create_image(0, 0, anchor="nw", image=self.sidebar_photo)

                if not self.dev_ico_path.get().strip():
                    icon_pil = ImageOps.fit(pil_img, (32, 32), method=resample_filter)
                    self.icon_photo = ImageTk.PhotoImage(icon_pil)
                    self.root.iconphoto(True, self.icon_photo)
                return
            except Exception:
                pass

        self.sidebar_canvas.create_rectangle(0, 0, SIDEBAR_WIDTH, self.body_height, fill="#e8ece8", outline="")
        self.sidebar_canvas.create_text(
            SIDEBAR_WIDTH // 2, self.body_height // 2 - px(20),
            text="CALL OF DUTY", fill="#222222", font=("Impact", 18)
        )
        self.sidebar_canvas.create_text(
            SIDEBAR_WIDTH // 2, self.body_height // 2 + px(12),
            text="CoD4", fill="#4ca618", font=("Impact", 26)
        )

    def _setup_styles(self):
        style = ttk.Style()
        if "vista" in style.theme_names():
            style.theme_use("vista")
        elif "xpnative" in style.theme_names():
            style.theme_use("xpnative")
        else:
            style.theme_use("clam")

        style.configure("White.TFrame", background="#ffffff")
        style.configure("Footer.TFrame", background="#f0f0f0")
        style.configure("White.TRadiobutton", background="#ffffff", foreground="#000000", font=("Segoe UI", 9))
        style.configure("White.TCheckbutton", background="#ffffff", foreground="#000000", font=("Segoe UI", 9))

    def _build_main_layout(self):
        self.body_frame = tk.Frame(self.root, bg="#ffffff", width=INSTALLER_WIDTH, height=BODY_HEIGHT)
        self.body_frame.pack(side="top", fill="x")
        self.body_frame.pack_propagate(False)

        self.sidebar_frame = tk.Frame(self.body_frame, bg="#ffffff", width=SIDEBAR_WIDTH, height=BODY_HEIGHT)
        self.sidebar_frame.pack(side="left", fill="y")
        self.sidebar_frame.pack_propagate(False)

        self.sidebar_canvas = tk.Canvas(
            self.sidebar_frame, width=SIDEBAR_WIDTH, height=BODY_HEIGHT,
            bg="#ffffff", highlightthickness=0, bd=0
        )
        self.sidebar_canvas.pack(fill="both", expand=True)

        tk.Frame(self.body_frame, bg="#ececec", width=1, height=BODY_HEIGHT).pack(side="left", fill="y")

        self.right_container = tk.Frame(
            self.body_frame, bg="#ffffff", width=INSTALLER_WIDTH - SIDEBAR_WIDTH - 1, height=BODY_HEIGHT
        )
        self.right_container.pack(side="left", fill="both", expand=True)
        self.right_container.pack_propagate(False)

        tk.Frame(self.root, bg="#d9d9d9", height=1).pack(side="top", fill="x")

        self.footer_frame = tk.Frame(self.root, bg="#f0f0f0", width=INSTALLER_WIDTH, height=FOOTER_HEIGHT - 1)
        self.footer_frame.pack(side="bottom", fill="x")
        self.footer_frame.pack_propagate(False)

        self.btn_cancel = ttk.Button(self.footer_frame, text="Cancelar", width=11, command=self.on_cancel_click)
        self.btn_cancel.pack(side="right", padx=(px(6), px(14)), pady=px(12))

        self.btn_next = ttk.Button(self.footer_frame, text="Próximo >", width=11, command=self.on_next_click)
        self.btn_next.pack(side="right", padx=px(4), pady=px(12))

        self.btn_back = ttk.Button(self.footer_frame, text="< Voltar", width=11, command=self.on_back_click)
        self.btn_back.pack(side="right", padx=px(4), pady=px(12))

        self.page_welcome = tk.Frame(self.right_container, bg="#ffffff", padx=PAGE_PADX, pady=px(16))
        self.page_select = tk.Frame(self.right_container, bg="#ffffff", padx=PAGE_PADX, pady=px(14))
        self.page_progress = tk.Frame(self.right_container, bg="#ffffff", padx=PAGE_PADX, pady=px(14))
        self.page_finish = tk.Frame(self.right_container, bg="#ffffff", padx=PAGE_PADX, pady=px(16))

        self._build_page_welcome()
        self._build_page_select()
        self._build_page_progress()
        self._build_page_finish()

    def _build_page_welcome(self):
        p = self.page_welcome
        tk.Label(
            p, text=WIZARD_HEADER_TITLE, bg="#ffffff", fg="#000000",
            font=("Segoe UI", 11, "bold"), justify="left", anchor="w", wraplength=TEXT_WRAP
        ).pack(fill="x", pady=(0, 12))

        body_txt = (
            f"Este assistente o guiará durante a instalação de {WINDOW_TITLE}.\n\n"
            "É recomendado fechar todos os outros programas antes de iniciar a instalação. "
            "Isto possibilitará atualizar os arquivos de sistemas relevantes sem reiniciar o computador.\n\n"
            "Clique em Próximo para continuar."
        )
        tk.Label(
            p, text=body_txt, bg="#ffffff", fg="#111111",
            font=("Segoe UI", 9), justify="left", anchor="w", wraplength=TEXT_WRAP
        ).pack(fill="x")

        cred_box = tk.Frame(p, bg="#ffffff")
        cred_box.pack(side="bottom", fill="x", pady=(8, 0))
        tk.Frame(cred_box, bg="#eeeeee", height=1).pack(fill="x", pady=(0, 6))
        tk.Label(
            cred_box, text=f"Autor da Tradução: {AUTHOR_NAME}",
            bg="#ffffff", fg="#222222", font=("Segoe UI", 9, "bold"), anchor="w", justify="left",
            wraplength=TEXT_WRAP
        ).pack(fill="x")
        lbl_discord = tk.Label(
            cred_box, text=DISCORD_LABEL, bg="#ffffff", fg="#0055cc",
            font=("Segoe UI", 9, "bold", "underline"), cursor="hand2", anchor="w",
            justify="left", wraplength=TEXT_WRAP
        )
        lbl_discord.pack(anchor="w", pady=(2, 0))
        lbl_discord.bind("<Button-1>", lambda e: webbrowser.open(DISCORD_URL))

    def _build_page_select(self):
        p = self.page_select
        tk.Label(
            p, text="Localização dos Arquivos do CoD4 (PS3)", bg="#ffffff", fg="#000000",
            font=("Segoe UI", 10, "bold"), anchor="w", justify="left", wraplength=TEXT_WRAP
        ).pack(fill="x", pady=(0, 6))

        tk.Label(
            p, text="Selecione a pasta USRDIR do jogo (PS3_GAME/USRDIR do disco/ISO ou dev_hdd0/game/<ID>/USRDIR):", bg="#ffffff",
            fg="#222222", font=("Segoe UI", 8), anchor="w", justify="left", wraplength=TEXT_WRAP
        ).pack(fill="x", pady=(0, 4))

        path_row = tk.Frame(p, bg="#ffffff")
        path_row.pack(fill="x", pady=(0, 10))

        self.ent_game_dir = ttk.Entry(path_row, textvariable=self.game_dir_var, font=("Segoe UI", 8))
        self.ent_game_dir.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.ent_game_dir.bind("<KeyRelease>", lambda e: self.validate_selected_game_path())

        ttk.Button(path_row, text="Procurar...", width=10, command=self.browse_game_exe).pack(side="left")

        diag_box = tk.LabelFrame(
            p, text=" Diagnóstico da Instalação ", bg="#ffffff", fg="#333333",
            font=("Segoe UI", 8, "bold"), padx=8, pady=6
        )
        diag_box.pack(fill="x", pady=(0, 10))

        self.lbl_diag_exe = tk.Label(
            diag_box, text="• Arquivos .ff: Aguardando...", bg="#ffffff", fg="#444444",
            font=("Segoe UI", 8), anchor="w", justify="left", wraplength=BOX_WRAP
        )
        self.lbl_diag_exe.pack(fill="x", pady=1)

        self.lbl_diag_arch = tk.Label(
            diag_box, text="• Versão do jogo: —", bg="#ffffff", fg="#444444",
            font=("Segoe UI", 8), anchor="w", justify="left", wraplength=BOX_WRAP
        )
        self.lbl_diag_arch.pack(fill="x", pady=1)

        self.lbl_diag_status = tk.Label(
            diag_box, text="• Status Atual: —", bg="#ffffff", fg="#000000",
            font=("Segoe UI", 8, "bold"), anchor="w", justify="left", wraplength=BOX_WRAP
        )
        self.lbl_diag_status.pack(fill="x", pady=(4, 1))

        op_box = tk.LabelFrame(
            p, text=" Operação Desejada ", bg="#ffffff", fg="#333333",
            font=("Segoe UI", 8, "bold"), padx=8, pady=6
        )
        op_box.pack(fill="x")

        self.rb_install = ttk.Radiobutton(
            op_box, text="Instalar / Atualizar Tradução Português (BR)",
            variable=self.operation_mode_var, value="install",
            style="White.TRadiobutton", command=self._update_footer_buttons_for_select_page
        )
        self.rb_install.pack(anchor="w", pady=2)

        self.rb_restore = ttk.Radiobutton(
            op_box, text="Restaurar Idioma Inglês Original (Backup integrado)",
            variable=self.operation_mode_var, value="restore",
            style="White.TRadiobutton", command=self._update_footer_buttons_for_select_page
        )
        self.rb_restore.pack(anchor="w", pady=2)

        self.chk_backup = ttk.Checkbutton(
            op_box, text="Guardar cópia dos .FF originais\n(recomendado: restauração exata; ocupa espaço extra)",
            variable=self.backup_originals_var, style="White.TCheckbutton"
        )
        self.chk_backup.pack(anchor="w", pady=(4, 0))

    def _build_page_progress(self):
        p = self.page_progress
        self.lbl_prog_title = tk.Label(
            p, text="Instalando Tradução Português (BR)...", bg="#ffffff", fg="#000000",
            font=("Segoe UI", 10, "bold"), anchor="w", justify="left", wraplength=TEXT_WRAP
        )
        self.lbl_prog_title.pack(fill="x", pady=(0, 4))

        self.lbl_curr_file = tk.Label(
            p, text="Preparando arquivos...", bg="#ffffff", fg="#333333",
            font=("Segoe UI", 8), anchor="w", justify="left", wraplength=TEXT_WRAP
        )
        self.lbl_curr_file.pack(fill="x", pady=(0, 2))

        self.progress_var = tk.DoubleVar(value=0.0)
        self.pbar = ttk.Progressbar(p, variable=self.progress_var, maximum=100.0)
        self.pbar.pack(fill="x", pady=(0, 3))

        self.lbl_timer = tk.Label(
            p,
            text="⏱️ Decorrido: 00:00   |   ⏳ Restante: Calculando...",
            bg="#ffffff",
            fg="#004d99",
            font=("Segoe UI", 8, "bold"),
            anchor="w", justify="left", wraplength=TEXT_WRAP
        )
        self.lbl_timer.pack(fill="x", pady=(0, 5))

        log_container = tk.Frame(p, bg="#cccccc", bd=1, relief="solid")
        log_container.pack(fill="both", expand=True)

        self.txt_log = tk.Text(
            log_container, font=("Consolas", 8), bg="#f9f9f9", fg="#111111",
            wrap="word", relief="flat", height=9
        )
        log_scroll = ttk.Scrollbar(log_container, orient="vertical", command=self.txt_log.yview)
        self.txt_log.configure(yscrollcommand=log_scroll.set)
        self.txt_log.pack(side="left", fill="both", expand=True, padx=2, pady=2)
        log_scroll.pack(side="right", fill="y")

    def _build_page_finish(self):
        p = self.page_finish
        self.lbl_finish_title = tk.Label(
            p, text="Instalação Concluída com Sucesso!", bg="#ffffff", fg="#000000",
            font=("Segoe UI", 11, "bold"), justify="left", anchor="w", wraplength=TEXT_WRAP
        )
        self.lbl_finish_title.pack(fill="x", pady=(0, 10))

        self.lbl_finish_body = tk.Label(
            p, text="", bg="#ffffff", fg="#111111",
            font=("Segoe UI", 9), justify="left", anchor="w", wraplength=TEXT_WRAP
        )
        self.lbl_finish_body.pack(fill="x", pady=(0, 12))

        self.chk_launch = ttk.Checkbutton(
            p, text="Abrir a pasta dos arquivos agora",
            variable=self.launch_after_var, style="White.TCheckbutton"
        )
        self.chk_launch.pack(anchor="w", pady=4)

        cred_box = tk.Frame(p, bg="#ffffff")
        cred_box.pack(side="bottom", fill="x", pady=(8, 0))
        tk.Frame(cred_box, bg="#eeeeee", height=1).pack(fill="x", pady=(0, 6))
        tk.Label(
            cred_box, text=f"Tradução por: {AUTHOR_NAME}",
            bg="#ffffff", fg="#222222", font=("Segoe UI", 9, "bold"), anchor="w", justify="left",
            wraplength=TEXT_WRAP
        ).pack(fill="x")
        lbl_discord_end = tk.Label(
            cred_box, text=DISCORD_LABEL, bg="#ffffff", fg="#0055cc",
            font=("Segoe UI", 9, "bold", "underline"), cursor="hand2", anchor="w",
            justify="left", wraplength=TEXT_WRAP
        )
        lbl_discord_end.pack(anchor="w", pady=(2, 0))
        lbl_discord_end.bind("<Button-1>", lambda e: webbrowser.open(DISCORD_URL))

    def show_page(self, idx):
        for page in (self.page_welcome, self.page_select, self.page_progress, self.page_finish):
            page.pack_forget()
        self.current_page = idx

        if idx == 0:
            self.page_welcome.pack(fill="both", expand=True)
            self.btn_back.config(state="disabled")
            self.btn_next.config(text="Próximo >", state="normal")
            self.btn_cancel.config(text="Cancelar", state="normal")
            self.btn_next.focus_set()
        elif idx == 1:
            self.page_select.pack(fill="both", expand=True)
            self.btn_back.config(state="normal")
            self.btn_cancel.config(text="Cancelar", state="normal")
            self.validate_selected_game_path()
        elif idx == 2:
            self.page_progress.pack(fill="both", expand=True)
            self.btn_back.config(state="disabled")
            self.btn_next.config(text="Próximo >", state="disabled")
            self.btn_cancel.config(text="Cancelar", state="normal")
        elif idx == 3:
            self.page_finish.pack(fill="both", expand=True)
            self.btn_back.config(state="disabled")
            self.btn_next.config(text="Concluir", state="normal")
            self.btn_cancel.config(state="disabled")
            self.btn_next.focus_set()
        self._fit_window_to_page()

    def _fit_window_to_page(self):
        """Aumenta a janela quando a página atual não cabe (título longo, caminho da USRDIR em várias linhas...):
        com a altura fixa, o fim da página era cortado. Só cresce, para a janela não ficar pulando de tamanho."""
        page = (self.page_welcome, self.page_select, self.page_progress, self.page_finish)[self.current_page]
        self.root.update_idletasks()
        need = page.winfo_reqheight()
        if need <= self.body_height:
            return
        self.body_height = need
        for w in (self.body_frame, self.sidebar_frame, self.sidebar_canvas, self.right_container):
            w.config(height=need)
        self.root.geometry(f"{INSTALLER_WIDTH}x{need + FOOTER_HEIGHT}")
        self._load_and_fit_sidebar_image()

    def _update_footer_buttons_for_select_page(self):
        if self.current_page != 1:
            return
        if self.operation_mode_var.get() == "restore":
            self.btn_next.config(text="Restaurar >", state="normal" if self.can_proceed_install else "disabled")
        else:
            self.btn_next.config(text="Instalar >", state="normal" if self.can_proceed_install else "disabled")

    def on_back_click(self):
        if self.is_working:
            return
        if self.current_page == 1:
            self.show_page(0)
        elif self.current_page == 2:
            # Após um erro, volta para a seleção da pasta/operação
            self.show_page(1)

    def on_next_click(self):
        if self.current_page == 0:
            self.show_page(1)
        elif self.current_page == 1:
            self.start_patch_operation(mode=self.operation_mode_var.get())
        elif self.current_page == 3:
            if self.launch_after_var.get():
                self.launch_game()
            else:
                self.root.destroy()

    def on_cancel_click(self):
        if self.is_working:
            if messagebox.askyesno("Cancelar", "Deseja realmente interromper o processo atual?"):
                self.cancel_requested = True
                self._append_log("\n[!] Cancelando após concluir os arquivos em andamento...")
        else:
            if messagebox.askyesno("Sair do Instalador", "Deseja sair do Assistente de Instalação?"):
                self.root.destroy()

    def on_window_close(self):
        if self.is_working:
            if self.cancel_requested:
                messagebox.showinfo(
                    "Aguarde",
                    "O cancelamento já foi pedido. Aguarde os arquivos em andamento terminarem; "
                    "fechar agora deixaria o jogo com arquivos pela metade."
                )
                return
            self.on_cancel_click()
            return
        if self.current_page == 3:
            self.root.destroy()
            return
        self.on_cancel_click()

    def _auto_locate_game_on_startup(self):
        curr = self.game_dir_var.get().strip()
        if curr and find_zone_dir(curr):
            return
        home = os.path.expanduser("~")
        roots = [os.path.join(home, "RPCS3"), os.path.join(home, "Desktop", "RPCS3"),
                 os.path.join(os.environ.get("APPDATA", ""), "rpcs3"), os.path.join(os.environ.get("LOCALAPPDATA", ""), "rpcs3")]
        for drive_letter in "CDEFGHIJ":
            roots += [f"{drive_letter}:\\RPCS3", f"{drive_letter}:\\Emuladores\\RPCS3", f"{drive_letter}:\\rpcs3"]
        for r in roots:
            if not r or not os.path.isdir(r):
                continue
            for gid in PS3_GAME_IDS:
                for cand in (os.path.join(r, "dev_hdd0", "game", gid, "USRDIR"),
                             os.path.join(r, "dev_hdd0", "disc", gid, "PS3_GAME", "USRDIR")):
                    zd = find_zone_dir(cand)
                    if zd and os.path.isfile(os.path.join(zd, f"{VIDEO_CSV_FF}.ff")):
                        self.game_dir_var.set(zd)
                        return
        # ao lado do instalador
        for name in ("USRDIR", os.path.join("PS3_GAME", "USRDIR"), "Arquivos .ff do ps3"):
            zd = find_zone_dir(os.path.join(self.base_dir, name))
            if zd:
                self.game_dir_var.set(zd)
                return

    def browse_game_exe(self):
        folder = filedialog.askdirectory(
            title="Selecione a pasta USRDIR do Call of Duty 4 de PS3 (com code_post_gfx.ff, common.ff...)")
        if folder:
            self.game_dir_var.set(os.path.abspath(folder))
            self.validate_selected_game_path()

    def _detect_pe_architecture(self, exe_path):
        try:
            with open(exe_path, "rb") as f:
                if f.read(2) != b"MZ":
                    return "unknown"
                f.seek(0x3C)
                pe_offset = struct.unpack("<I", f.read(4))[0]
                f.seek(pe_offset)
                if f.read(4) != b"PE\x00\x00":
                    return "unknown"
                machine = struct.unpack("<H", f.read(2))[0]
                if machine == 0x014C:
                    return "32bit"
                elif machine == 0x8664:
                    return "64bit"
                return "other"
        except Exception:
            return "error"


    @staticmethod
    def _is_game_process_running(proc_name=GAME_EXE):
        try:
            r = subprocess.run(
                ["tasklist", "/FI", f"IMAGENAME eq {proc_name}"], capture_output=True, text=True, errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            )
            return proc_name.lower() in (r.stdout or "").lower()
        except Exception:
            return False

    @staticmethod
    def _is_same_file(p1, p2):
        if not p1 or not p2:
            return False
        if os.path.normcase(os.path.abspath(p1)) == os.path.normcase(os.path.abspath(p2)):
            return True
        try:
            if os.path.exists(p1) and os.path.exists(p2):
                return os.path.samefile(p1, p2)
        except Exception:
            pass
        return False

    def validate_selected_game_path(self):
        raw_path = self.game_dir_var.get().strip().strip('"')
        zone_dir = find_zone_dir(raw_path)
        status_file = os.path.join(zone_dir, STATUS_FILENAME) if zone_dir else ""
        self.can_proceed_install = False

        if not raw_path or not os.path.isdir(raw_path):
            self.lbl_diag_exe.config(text="• Arquivos .ff: ❌ Pasta não encontrada.", fg="#cc0000")
            self.lbl_diag_arch.config(text="• Versão do jogo: —", fg="#555555")
            self.lbl_diag_status.config(text="• Status Atual: Indique a pasta USRDIR do jogo.", fg="#555555")
            self._update_footer_buttons_for_select_page()
            return

        if not zone_dir or not os.path.isfile(os.path.join(zone_dir, f"{VIDEO_CSV_FF}.ff")):
            self.lbl_diag_exe.config(text=f"• Arquivos .ff: ❌ '{VIDEO_CSV_FF}.ff' não encontrado nesta pasta", fg="#cc0000")
            self.lbl_diag_arch.config(text="• Versão do jogo: —", fg="#555555")
            self.lbl_diag_status.config(text="• Status Atual: Selecione a pasta USRDIR do CoD4 de PS3.", fg="#555555")
            self._update_footer_buttons_for_select_page()
            return

        ff_files = [f for f in os.listdir(zone_dir) if f.lower().endswith(".ff")]
        self.lbl_diag_exe.config(text=f"• Arquivos .ff: ✅ {len(ff_files)} encontrados em\n  {zone_dir}", fg="#1b7e1b")
        mism = self._find_version_mismatches(self.dev_payload_path.get().strip(), zone_dir) if not os.path.isfile(status_file) else []
        if mism:
            self.lbl_diag_arch.config(text=f"• Versão do jogo: ⚠️ {len(mism)} arquivo(s) diferentes do esperado", fg="#b36b00")
        else:
            self.lbl_diag_arch.config(text="• Versão do jogo: ✅ Compatível", fg="#1b7e1b")
        self.can_proceed_install = True

        if os.path.isfile(status_file):
            self.lbl_diag_status.config(text="• Status Atual: 🟢 Tradução PT-BR já instalada", fg="#1b7e1b")
            self.operation_mode_var.set("restore")
        else:
            self.lbl_diag_status.config(text="• Status Atual: ⚪ Idioma Inglês Original", fg="#222222")
            self.operation_mode_var.set("install")
        self._update_footer_buttons_for_select_page()
        if self.current_page == 1:
            self._fit_window_to_page()

    @staticmethod
    def _format_seconds(seconds):
        sec = max(0, int(round(seconds)))
        mins, s = divmod(sec, 60)
        hrs, m = divmod(mins, 60)
        if hrs > 0:
            return f"{hrs:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

    def _start_realtime_timer(self):
        self.op_start_time = time.time()
        self.done_ffs_count = 0
        self.done_bytes = 0
        self.estimated_total_sec = None
        self._tick_timer()

    def _stop_realtime_timer(self):
        if self.timer_job is not None:
            try:
                self.root.after_cancel(self.timer_job)
            except Exception:
                pass
            self.timer_job = None

    def _tick_timer(self):
        if not self.is_working:
            return
        now = time.time()
        elapsed = max(0.0, now - self.op_start_time)
        elapsed_str = self._format_seconds(elapsed)

        with self.progress_lock:
            done_cnt = self.done_ffs_count
            tot_cnt = self.total_ffs_count
            est_sec = self.estimated_total_sec

        if done_cnt == 0 or tot_cnt == 0:
            eta_str = "Calculando..."
        elif done_cnt >= tot_cnt:
            eta_str = "00:00"
        else:
            if est_sec is not None:
                rem = max(1.0, est_sec - elapsed)
            else:
                frac = done_cnt / max(1, tot_cnt)
                rem = max(1.0, (elapsed / frac) - elapsed)
            eta_str = f"~{self._format_seconds(rem)}"

        if self.lbl_timer.winfo_exists():
            self.lbl_timer.config(text=f"⏱️ Decorrido: {elapsed_str}   |   ⏳ Restante: {eta_str}")
        self.timer_job = self.root.after(500, self._tick_timer)

    def _record_ff_completed(self, file_bytes):
        now = time.time()
        with self.progress_lock:
            self.done_ffs_count += 1
            self.done_bytes += max(0, file_bytes)
            elapsed_so_far = max(0.1, now - self.op_start_time)

            frac_count = self.done_ffs_count / max(1, self.total_ffs_count)
            if self.total_bytes > 0 and self.done_bytes > 0:
                frac_bytes = min(1.0, self.done_bytes / self.total_bytes)
                progress_fraction = (0.7 * frac_bytes) + (0.3 * frac_count)
            else:
                progress_fraction = frac_count

            if progress_fraction > 0.01:
                self.estimated_total_sec = elapsed_so_far / progress_fraction

            done_cnt = self.done_ffs_count
            tot_cnt = self.total_ffs_count

        pct = (done_cnt / max(1, tot_cnt)) * 100.0
        self.root.after(0, lambda p=pct: self.progress_var.set(p))

    def _append_log(self, msg):
        self.root.after(0, self._write_log_ui, msg)

    def _write_log_ui(self, msg):
        if self.txt_log.winfo_exists():
            self.txt_log.insert("end", msg + "\n")
            self.txt_log.see("end")

    @staticmethod
    def _find_version_mismatches(payload_path, zone_dir):
        """Compara o tamanho dos .FF do usuário com o registrado no pacote (manifest 'orig_size')."""
        try:
            with zipfile.ZipFile(payload_path, "r") as zf:
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        except Exception:
            return []
        out = []
        for ff in manifest.get("fastfiles", []):
            expected = ff.get("orig_size")
            if not expected:
                continue
            p = os.path.join(zone_dir, f"{ff['ff_name']}.ff")
            if os.path.isfile(p) and os.path.getsize(p) != expected:
                out.append(f"{ff['ff_name']}.ff ({os.path.getsize(p):,} bytes; esperado {expected:,})".replace(",", "."))
        return out

    def _backup_dir(self, zone_dir):
        return os.path.join(zone_dir, BACKUP_DIRNAME)

    @staticmethod
    def _max_workers():
        """Quantos .FF são aplicados ao mesmo tempo."""
        return max(1, min(MAX_PARALLEL_FFS, os.cpu_count() or 2))

    def _payload_ff_paths(self, payload_path, zone_dir):
        """Caminhos dos .FF do jogo que o pacote altera (só os que existem)."""
        try:
            with zipfile.ZipFile(payload_path, "r") as zf:
                fastfiles = json.loads(zf.read("manifest.json").decode("utf-8")).get("fastfiles", [])
        except Exception:
            return []
        paths = [os.path.join(zone_dir, f"{ff['ff_name']}.ff") for ff in fastfiles]
        return [p for p in paths if os.path.isfile(p)]

    # ------------------------------------------------------------------ permissão de gravação
    @staticmethod
    def _first_unwritable_dir(dirs):
        """Primeira pasta em que o Windows não deixa gravar (pasta protegida, ex.: dentro de Arquivos de Programas)."""
        for d in dirs:
            probe = os.path.join(d, f".ptbr_teste_gravacao_{os.getpid()}.tmp")
            try:
                with open(probe, "wb") as f:
                    f.write(b"0")
                os.remove(probe)
            except PermissionError:
                return d
            except OSError:
                pass
        return None

    @staticmethod
    def _is_admin():
        try:
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            return False

    def _offer_admin_relaunch(self, blocked_dir):
        if os.name != "nt" or self._is_admin():
            messagebox.showerror(
                "Sem Permissão de Gravação",
                f"O Windows não deixou gravar na pasta do jogo:\n{blocked_dir}\n\n"
                "Verifique se a pasta não está como somente leitura e se nenhum antivírus está bloqueando o acesso."
            )
            return
        if not messagebox.askyesno(
            "Sem Permissão de Gravação",
            f"O Windows não deixou gravar na pasta do jogo:\n{blocked_dir}\n\n"
            "Isso acontece quando os arquivos estão numa pasta protegida (como Arquivos de Programas).\n\n"
            "Deseja abrir o instalador novamente como administrador?",
            icon="warning"
        ):
            return
        self._relaunch_as_admin()

    def _relaunch_as_admin(self):
        import ctypes
        if self.is_frozen:
            exe, params = sys.executable, ""
        else:
            exe, params = sys.executable, subprocess.list2cmdline([os.path.abspath(__file__)])
        result = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, self.base_dir, 1)
        if result > 32:
            self.root.destroy()
        else:
            # o usuário recusou o pedido do Windows (ou ele falhou): o instalador continua aberto
            messagebox.showinfo(
                "Administrador",
                "O instalador não foi aberto como administrador.\n\n"
                "Você também pode clicar com o botão direito no instalador e escolher 'Executar como administrador'."
            )

    @staticmethod
    def _friendly_error(err):
        """Erros comuns do Windows em português, com o que fazer (antes aparecia só '[WinError 5] Acesso negado')."""
        winerror = getattr(err, "winerror", None)
        where = getattr(err, "filename", None)
        where_txt = f"\n{where}" if where else ""
        # arquivo em uso vem antes: o Python também o trata como PermissionError
        if winerror in (32, 33):
            return ("Um arquivo do jogo está aberto em outro programa." + where_txt +
                    "\n\nFeche o RPCS3 e qualquer programa que esteja usando a pasta do jogo (FTP, gerenciador "
                    "de arquivos...), e tente de novo.")
        if isinstance(err, PermissionError) or winerror == 5:
            return ("Sem permissão para gravar na pasta do jogo." + where_txt +
                    "\n\nFeche o instalador, clique nele com o botão direito e escolha 'Executar como administrador'.")
        if winerror in (39, 112) or getattr(err, "errno", None) == 28:
            return ("O disco ficou sem espaço livre." + where_txt +
                    "\n\nLibere espaço no disco (ou desmarque a cópia dos .FF originais) e tente de novo.")
        return str(err)

    # ------------------------------------------------------------------ espaço em disco
    @staticmethod
    def _format_size(num_bytes):
        gb = num_bytes / (1024 ** 3)
        if gb >= 1:
            return f"{gb:.1f} GB".replace(".", ",")
        return f"{max(1, round(num_bytes / (1024 ** 2)))} MB"

    def _disk_space_shortfalls(self, mode, zone_dir, ff_paths):
        """Disco sem espaço estimado para a operação: [(pasta, livre, necessário)].

        Cada .FF novo é gravado ao lado do original antes de trocar (alguns ao mesmo tempo) e, na instalação
        com cópia de segurança, os originais são copiados para a pasta de backup."""
        sizes = {p: os.path.getsize(p) for p in ff_paths}
        if not sizes:
            return []
        need = sum(sorted(sizes.values(), reverse=True)[:self._max_workers()])
        if mode == "install" and self._backup_this_run:
            bkp = self._backup_dir(zone_dir)
            need += sum(s for p, s in sizes.items() if not os.path.isfile(os.path.join(bkp, os.path.basename(p))))
        try:
            free = shutil.disk_usage(zone_dir).free
        except OSError:
            return []
        if free < need + DISK_MARGIN_BYTES:
            return [(zone_dir, free, need + DISK_MARGIN_BYTES)]
        return []

    def _confirm_disk_space(self, mode, zone_dir, payload_path):
        short = self._disk_space_shortfalls(mode, zone_dir, self._payload_ff_paths(payload_path, zone_dir))
        if not short:
            return True
        lines = "\n".join(
            f"• Disco {os.path.splitdrive(os.path.abspath(p))[0] or p}  livre: {self._format_size(free)}  "
            f"necessário: cerca de {self._format_size(need)}"
            for p, free, need in short)
        tip = ("\n\nDesmarcar 'Guardar cópia dos .FF originais' diminui bastante o espaço necessário."
               if mode == "install" and self._backup_this_run else "")
        return messagebox.askyesno(
            "Pouco Espaço em Disco",
            f"Pode faltar espaço para a operação:\n\n{lines}{tip}\n\n"
            "Se o disco encher no meio, alguns arquivos podem ficar sem traduzir. Deseja continuar mesmo assim?",
            icon="warning"
        )

    def start_patch_operation(self, mode="install"):
        if self.is_working:
            return
        game_dir = self.game_dir_var.get().strip()
        zone_dir = find_zone_dir(game_dir)
        payload_path = self.dev_payload_path.get().strip()
        oat_dir = linker_exe = unlinker_exe = ""

        if not os.path.isfile(payload_path):
            messagebox.showerror("Pacote .DAT Ausente", f"O arquivo '{PAYLOAD_FILENAME}' não foi encontrado!")
            return
        if not zone_dir:
            messagebox.showerror("Erro", "Selecione a pasta USRDIR do Call of Duty 4 de PS3 (onde ficam os arquivos .ff).")
            return

        running = [p for p in GAME_EXES if self._is_game_process_running(p)]
        if running:
            messagebox.showwarning(
                "Jogo em Execução",
                f"O emulador ({', '.join(running)}) está aberto!\n\n"
                "Feche o RPCS3 (ou pelo menos o jogo) antes de instalar ou restaurar a tradução."
            )
            return

        # Pasta protegida: avisa antes de começar (e oferece abrir como administrador), em vez de falhar no meio
        blocked_dir = self._first_unwritable_dir([zone_dir])
        if blocked_dir:
            self._offer_admin_relaunch(blocked_dir)
            return

        already_installed = os.path.isfile(os.path.join(zone_dir, STATUS_FILENAME))
        if mode == "install" and not already_installed:
            # Jogo ainda em Inglês: confere se os .FF são da mesma versão usada para gerar a tradução
            mismatched = self._find_version_mismatches(payload_path, zone_dir)
            if mismatched:
                lista = "\n".join(f"• {m}" for m in mismatched[:8])
                mais = f"\n... e mais {len(mismatched) - 8}" if len(mismatched) > 8 else ""
                if not messagebox.askyesno(
                    "Versão Diferente do Jogo",
                    "Alguns arquivos .FF do seu jogo são diferentes da versão usada para criar a tradução "
                    "(outra versão/patch, outro idioma ou arquivos já modificados):\n\n"
                    f"{lista}{mais}\n\n"
                    "A instalação pode falhar ou deixar textos incorretos nesses arquivos.\n\n"
                    "Deseja continuar mesmo assim?",
                    icon="warning"
                ):
                    return

        # Backup só faz sentido de arquivos ainda em Inglês (senão copiaria arquivos já traduzidos).
        # Instalação anterior PARCIAL (cancelada/com erro): os .FF que não chegaram a ser alterados também
        # ganham backup, mas só se o hash confirmar que são os originais (antes ficavam sem backup).
        previous_partial = False
        if already_installed:
            try:
                with open(os.path.join(zone_dir, STATUS_FILENAME), "r", encoding="utf-8") as sf:
                    previous_partial = bool(json.load(sf).get("partial"))
            except Exception:
                previous_partial = False
        self._backup_this_run = bool(
            mode == "install" and self.backup_originals_var.get() and (not already_installed or previous_partial))
        self._backup_verify_original = bool(already_installed)
        if not self._confirm_disk_space(mode, zone_dir, payload_path):
            return

        if mode == "restore":
            self.lbl_prog_title.config(text="Restaurando Idioma Inglês Original...")
        else:
            self.lbl_prog_title.config(text="Instalando Tradução Português (BR)...")

        self.txt_log.delete("1.0", "end")
        self.progress_var.set(0.0)
        self.lbl_timer.config(text="⏱️ Decorrido: 00:00   |   ⏳ Restante: Calculando...")
        self.is_working = True
        self.cancel_requested = False
        self.show_page(2)
        self._start_realtime_timer()

        threading.Thread(
            target=self._patch_worker,
            args=(mode, game_dir, zone_dir, payload_path, oat_dir, linker_exe, unlinker_exe),
            daemon=True
        ).start()

    def _process_single_ff_task(self, idx, total_ffs, ff_info, ff_payload_data, mode, game_dir, zone_dir, oat_dir, linker_exe, unlinker_exe, base_temp_dir):
        if self.cancel_requested:
            return False, 0

        ff_name = ff_info["ff_name"]
        target_ff_path = os.path.join(zone_dir, f"{ff_name}.ff")
        if not os.path.isfile(target_ff_path):
            self._append_log(f"[{idx}/{total_ffs}] Pulando {ff_name}.ff (ausente)")
            self._record_ff_completed(0)
            return False, 0

        curr_ff_size = os.path.getsize(target_ff_path)
        backup_path = os.path.join(self._backup_dir(zone_dir), f"{ff_name}.ff")
        compact = bool(ff_payload_data.get("compact"))
        tmp_target = target_ff_path + f".ptbr_{idx}_tmp"

        if mode == "restore" and os.path.isfile(backup_path):
            # Restauração exata: devolve o arquivo original guardado na instalação
            shutil.copy2(backup_path, tmp_target)
            os.replace(tmp_target, target_ff_path)
            try:
                os.remove(backup_path)
            except OSError:
                pass
            self._record_ff_completed(curr_ff_size)
            self._append_log(f" -> OK [{idx}/{total_ffs}]: {ff_name}.ff (original restaurado da cópia)")
            return True, ff_info.get("translated_strings", 0)

        self.root.after(0, lambda f=ff_name: self.lbl_curr_file.config(text=f"Aplicando: {f}.ff..."))

        try:
            if mode == "restore":
                # Sem cópia: grava de volta os textos em inglês
                texts = ff_payload_data.get("en") or {}
                if not texts:
                    raise RuntimeError(f"Erro em '{ff_name}.ff': não há cópia do original nem textos em inglês no pacote.")
                src_path = target_ff_path
            else:
                texts = ff_payload_data["pt"]
                # parte sempre do original quando houver cópia dele (reinstalar/atualizar não acumula alterações)
                src_path = backup_path if os.path.isfile(backup_path) and self._file_matches(backup_path, ff_info) else target_ff_path

            with open(src_path, "rb") as f:
                data = f.read()
            new_ff, rep = ps3ff.patch_ff_bytes(data, texts, ff_payload_data.get("en_ref") or {}, compact=compact,
                                               pins=ff_payload_data.get("pins"))

            if (mode == "install" and self._backup_this_run and not os.path.isfile(backup_path)
                    and src_path == target_ff_path and self._is_verified_original(target_ff_path, ff_info)):
                os.makedirs(os.path.dirname(backup_path), exist_ok=True)
                tmp_bkp = backup_path + ".tmp"
                shutil.copy2(target_ff_path, tmp_bkp)
                os.replace(tmp_bkp, backup_path)

            with open(tmp_target, "wb") as f:
                f.write(new_ff)
            os.replace(tmp_target, target_ff_path)
            self._record_ff_completed(curr_ff_size)
            extra = f" ({rep['tail']} texto(s) longos no espaço extra)" if rep.get("tail") else ""
            self._append_log(f" -> OK [{idx}/{total_ffs}]: {ff_name}.ff{extra}")
            return True, ff_info.get("translated_strings", 0) if mode == "install" else 0
        except ps3ff.Ps3FastFileError as e:
            raise RuntimeError(f"Erro em '{ff_name}.ff': {e}")
        finally:
            if os.path.isfile(tmp_target):
                try:
                    os.remove(tmp_target)
                except OSError:
                    pass

    @staticmethod
    def _file_matches(path, ff_info):
        size, sha1 = ff_info.get("orig_size"), ff_info.get("orig_sha1")
        if not size or not sha1:
            return True
        if os.path.getsize(path) != size:
            return False
        h = hashlib.sha1()
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(4 * 1024 * 1024), b""):
                h.update(block)
        return h.hexdigest() == sha1

    def _is_verified_original(self, ff_path, ff_info):
        """Na primeira instalação todo .FF é o original. Ao retomar uma instalação parcial, só é original o
        .FF cujo tamanho/hash confere com o registrado no pacote (sem esse registro, não arrisca o backup)."""
        if not getattr(self, "_backup_verify_original", False):
            return True
        size, sha1 = ff_info.get("orig_size"), ff_info.get("orig_sha1")
        if not size or not sha1 or os.path.getsize(ff_path) != size:
            return False
        h = hashlib.sha1()
        with open(ff_path, "rb") as f:
            for block in iter(lambda: f.read(4 * 1024 * 1024), b""):
                h.update(block)
        return h.hexdigest() == sha1

    @staticmethod
    def _sha1_file(path):
        h = hashlib.sha1()
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(4 * 1024 * 1024), b""):
                h.update(block)
        return h.hexdigest()

    def _process_video(self, info, new_bytes, mode, zone_dir):
        """Troca (ou devolve) um vídeo solto do jogo, como o legal.bik do aviso legal. True se o arquivo mudou.

        O original é sempre guardado, mesmo com a cópia dos .FF desmarcada: um vídeo não tem como ser refeito
        a partir dos textos em inglês."""
        name = os.path.basename(info["name"])
        target = os.path.join(zone_dir, name)
        backup = os.path.join(self._backup_dir(zone_dir), name)
        tmp = target + ".ptbr_tmp"
        try:
            if mode == "restore":
                if os.path.isfile(backup):
                    shutil.copy2(backup, tmp)
                    os.replace(tmp, target)
                    os.remove(backup)
                    self._append_log(f" -> OK: {name} (vídeo original restaurado da cópia)")
                    return True
                if os.path.isfile(target) and self._sha1_file(target) == info["sha1"]:
                    self._append_log(f" -> Aviso: {name} continua em português (não há cópia do original).")
                return False

            if not os.path.isfile(target):
                self._append_log(f"Pulando {name} (ausente)")
                return False
            if self._sha1_file(target) == info["sha1"]:
                self._append_log(f" -> OK: {name} (o vídeo já estava em português)")
                return False
            if not os.path.isfile(backup):
                os.makedirs(os.path.dirname(backup), exist_ok=True)
                shutil.copy2(target, backup + ".tmp")
                os.replace(backup + ".tmp", backup)
            with open(tmp, "wb") as f:
                f.write(new_bytes)
            os.replace(tmp, target)
            self._append_log(f" -> OK: {name} (vídeo em português; original guardado)")
            return True
        finally:
            if os.path.isfile(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    def _patch_worker(self, mode, game_dir, zone_dir, payload_path, oat_dir, linker_exe, unlinker_exe):
        temp_work_dir = tempfile.mkdtemp(prefix="CoD4_Setup_")
        modified_count = 0
        total_strings_applied = 0

        try:
            status_file = os.path.join(zone_dir, STATUS_FILENAME)

            preloaded_tasks = []
            with zipfile.ZipFile(payload_path, "r") as zf:
                namelist_set = set(zf.namelist())
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                fastfiles = manifest.get("fastfiles", [])
                total_ffs = len(fastfiles)
                self.total_ffs_count = total_ffs
                if total_ffs == 0:
                    raise RuntimeError("Nenhum arquivo .FF listado no pacote de tradução.")

                total_b = 0
                for f_item in fastfiles:
                    p_ff = os.path.join(zone_dir, f"{f_item['ff_name']}.ff")
                    if os.path.isfile(p_ff):
                        total_b += os.path.getsize(p_ff)
                self.total_bytes = total_b

                def _load(name):
                    return json.loads(zf.read(name).decode("utf-8")) if name in namelist_set else {}

                for idx, ff_info in enumerate(fastfiles, start=1):
                    ff_name = ff_info["ff_name"]
                    preloaded_tasks.append((idx, ff_info, {
                        "pt": _load(f"{ff_name}/pt.json"),
                        "en": _load(f"{ff_name}/en.json"),
                        "en_ref": _load(f"{ff_name}/en_ref.json"),
                        "pins": _load(f"{ff_name}/pins.json") or None,
                        "compact": bool(manifest.get("compact")),
                    }))
                videos = [(v, zf.read(f"videos/{v['name']}")) for v in manifest.get("videos", [])]

            max_workers = self._max_workers()
            self._append_log(f"🚀 Aplicando a tradução nos .ff do PS3 ({max_workers} ao mesmo tempo)...")

            ff_errors = []
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = [
                    executor.submit(
                        self._process_single_ff_task,
                        idx, total_ffs, ff_info, ff_data,
                        mode, game_dir, zone_dir, oat_dir, linker_exe, unlinker_exe, temp_work_dir
                    )
                    for (idx, ff_info, ff_data) in preloaded_tasks
                ]

                for fut in as_completed(futures):
                    try:
                        ok, str_cnt = fut.result()
                    except Exception as ff_err:
                        # Um .FF com erro não interrompe a contagem dos demais (que já podem ter sido gravados)
                        ff_errors.append(self._friendly_error(ff_err))
                        self._append_log(f"\n[ERRO]: {ff_errors[-1]}")
                        continue
                    if ok:
                        modified_count += 1
                        total_strings_applied += str_cnt

            videos_changed = 0
            for v_info, v_bytes in videos:
                if self.cancel_requested:
                    break
                try:
                    videos_changed += bool(self._process_video(v_info, v_bytes, mode, zone_dir))
                except Exception as v_err:
                    ff_errors.append(f"{v_info['name']}: {self._friendly_error(v_err)}")
                    self._append_log(f"\n[ERRO]: {ff_errors[-1]}")

            is_partial = bool(ff_errors) or self.cancel_requested
            if mode == "install":
                # Grava o status sempre que algum .FF/arquivo foi alterado, mesmo em instalação parcial,
                # para que o assistente ofereça a restauração do Inglês na próxima abertura.
                if modified_count > 0 or videos_changed:
                    with open(status_file, "w", encoding="utf-8") as sf:
                        json.dump({
                            "project": WINDOW_TITLE,
                            "version": TRANSLATION_VERSION,
                            "author": AUTHOR_NAME,
                            "installed_at": time.strftime("%d/%m/%Y %H:%M:%S"),
                            "modified_ffs": modified_count,
                            "partial": is_partial
                        }, sf, indent=2, ensure_ascii=False)
            else:
                # Só considera o jogo 100% em Inglês se a restauração terminou sem falhas
                if not is_partial and os.path.isfile(status_file):
                    os.remove(status_file)
                bkp_dir = self._backup_dir(zone_dir)
                if not is_partial and os.path.isdir(bkp_dir) and not os.listdir(bkp_dir):
                    os.rmdir(bkp_dir)

            if ff_errors:
                raise RuntimeError(
                    f"{len(ff_errors)} arquivo(s) falharam ({modified_count} .FF atualizados).\n\n"
                    + "\n\n".join(ff_errors[:3])
                )

            self.root.after(0, self._on_operation_complete, mode, modified_count, total_strings_applied, None)

        except Exception as e:
            err_trace = traceback.format_exc()
            self._append_log("\n[ERRO]:\n" + err_trace)
            try:
                with open(os.path.join(self.base_dir, "install_crash.log"), "a", encoding="utf-8") as cf:
                    cf.write(f"\n--- {time.strftime('%d/%m/%Y %H:%M:%S')} ---\n{err_trace}\n")
            except Exception:
                pass
            self.root.after(0, self._on_operation_complete, mode, modified_count, total_strings_applied,
                            self._friendly_error(e))
        finally:
            shutil.rmtree(temp_work_dir, ignore_errors=True)
            self.is_working = False

    def _on_operation_complete(self, mode, modified_count, total_strings, error_msg):
        self.is_working = False
        self._stop_realtime_timer()
        total_elapsed_str = self._format_seconds(time.time() - self.op_start_time)

        partial_note = ""
        if modified_count > 0:
            partial_note = (
                f"\n\nAtenção: {modified_count} arquivo(s) .FF já foram alterados. "
                "Execute a operação novamente ou use 'Restaurar Idioma Inglês Original'."
            )

        if self.cancel_requested:
            messagebox.showinfo("Cancelado", "A operação foi interrompida pelo usuário." + partial_note)
            self.show_page(1)
            return

        if error_msg:
            messagebox.showerror(
                "Erro na Instalação",
                f"Ocorreu um erro:\n{error_msg}{partial_note}\n\nClique em '< Voltar' para tentar novamente."
            )
            self.btn_back.config(state="normal")
            self.btn_cancel.config(text="Sair", state="normal")
            return

        self.progress_var.set(100.0)
        if mode == "install":
            total_strings_txt = f"{total_strings:,}".replace(",", ".")  # milhar no padrão brasileiro: 61.234
            self.lbl_finish_title.config(text="Tradução BR Instalada com Sucesso!")
            self.lbl_finish_body.config(
                text=(
                    f"O Assistente concluiu a instalação de {WINDOW_TITLE}.\n\n"
                    f"• Arquivos .FF atualizados: {modified_count}\n"
                    f"• Linhas traduzidas aplicadas: {total_strings_txt}\n"
                    + f"• Tempo total decorrido: {total_elapsed_str}\n\n"
                    "No PS3 de verdade: copie os .ff e o legal.bik desta pasta para a USRDIR do jogo (via FTP/HDD).\n"
                    "Para voltar ao Inglês, abra este mesmo instalador novamente."
                )
            )
        else:
            self.lbl_finish_title.config(text="Idioma Inglês Original Restaurado!")
            self.lbl_finish_body.config(
                text=(
                    f"Todos os {modified_count} arquivos do jogo foram restaurados para o Inglês original de fábrica.\n\n"
                    + f"• Tempo total decorrido: {total_elapsed_str}\n\n"
                    "Clique em Concluir para encerrar o assistente."
                )
            )
        self.show_page(3)

    def launch_game(self):
        zone_dir = find_zone_dir(self.game_dir_var.get().strip())
        if zone_dir and os.name == "nt":
            try:
                os.startfile(zone_dir)
            except Exception:
                pass
        self.root.destroy()


if __name__ == "__main__":
    _set_ui_scale(enable_dpi_awareness())
    root = tk.Tk()
    app = CoD4ClassicInstaller(root)
    root.mainloop()
