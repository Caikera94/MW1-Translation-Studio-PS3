# -*- coding: utf-8 -*-
"""Versão PS3: extração dos textos direto dos .ff do PS3, compilação direta (sem OAT) e pacote .DAT.

Toda a parte binária fica em ps3_fastfile.py. Aqui ficam os fluxos da interface:
  • Extrair: lê os textos (localize) de cada .ff do PS3 e grava 'translation/exported/str/<ff>/<ff>.str' no mesmo
    formato StringEd que o Studio do PC usa (o editor, a tradução em lote, o porte do MWR etc. funcionam iguais).
    No code_post_gfx também grava 'translation/exported/video/subtitles.csv' (a tabela das legendas de vídeo, com
    o texto em inglês no lugar das referências \\@VIDSUBTITLES_*), usada pela Aba 2.
  • Compilar: aplica as traduções do banco JSON no .ff original e grava o resultado em 'FF_Recompilados'.
  • Pacote: as traduções de cada .ff + assinatura dos originais, para o instalador .EXE aplicar no PS3 do usuário.
"""
from studio_common import *  # noqa: F401,F403
import ps3_fastfile as ps3ff


class BuildMixin:
    # =========================================================================
    # REFERÊNCIAS E TEXTOS FINAIS
    # =========================================================================
    def _ps3_reference_en(self):
        """Inglês das chaves segundo os .str do PC (translation/pc_reference/str). Usado só para resolver as
        poucas entradas do PS3 cujo texto é um ponteiro para outra string."""
        if self._ps3_en_reference is not None:
            return self._ps3_en_reference
        ref = {}
        base = getattr(self, "pc_reference_dir", "")
        if base and os.path.isdir(base):
            for root_dir, _dirs, files in os.walk(base):
                for fn in files:
                    if not fn.lower().endswith(".str"):
                        continue
                    try:
                        order, entries = self._parse_str_file_entries(os.path.join(root_dir, fn))
                    except Exception:
                        continue
                    for r_id in order:
                        if r_id not in ref:
                            ref[r_id] = ps3ff.str_value_to_game_text(entries[r_id]["en"])
        self._ps3_en_reference = ref
        return ref

    def _game_text(self, raw_value):
        """Valor do .str/banco (com escapes \\n, \\") -> texto final que vai para dentro do .ff."""
        safe = self._format_safe_str_value(raw_value)
        try:
            return json.loads('"' + safe + '"')
        except Exception:
            return ps3ff.str_value_to_game_text(raw_value)

    def _ps3_translations_for_ff(self, ff_name):
        """{chave: texto final PT} das linhas traduzidas do .ff (pela ordem do .str extraído)."""
        cache_dir = os.path.join(self.extracted_str_dir, ff_name)
        out = {}
        total = 0
        if not os.path.isdir(cache_dir):
            return out, total
        for sfname in sorted(os.listdir(cache_dir)):
            if not sfname.lower().endswith(".str"):
                continue
            order, entries = self._parse_str_file_entries(os.path.join(cache_dir, sfname))
            for r_id in order:
                total += 1
                pt_val = self.global_translations.get(r_id, "").strip()
                if pt_val:
                    en_val = entries[r_id]["en"]
                    out[r_id] = self._game_text(self._with_source_edge_spaces(en_val, pt_val))
        return out, total

    def _ps3_english_for_ff(self, ff_name, keys):
        cache_dir = os.path.join(self.extracted_str_dir, ff_name)
        out = {}
        for sfname in sorted(os.listdir(cache_dir)):
            if sfname.lower().endswith(".str"):
                order, entries = self._parse_str_file_entries(os.path.join(cache_dir, sfname))
                for r_id in order:
                    if r_id in keys:
                        out[r_id] = ps3ff.str_value_to_game_text(entries[r_id]["en"])
        return out

    def _merge_vidsubtitles_into_global(self):
        """No PS3 as legendas de vídeo são textos VIDSUBTITLES_* do code_post_gfx. Traduções guardadas só no banco
        da Aba 2 (video_subtitles_ptbr.json) passam para o banco global, de onde a compilação lê."""
        changed = 0
        for k, v in (self.csv_custom_pt_map or {}).items():
            if k.startswith("VIDSUBTITLES_") and isinstance(v, str) and v.strip():
                if not self.global_translations.get(k, "").strip():
                    self.global_translations[k] = v.strip()
                    changed += 1
        return changed

    # =========================================================================
    # PASSO 1: EXTRAÇÃO DOS TEXTOS DOS .FF DO PS3
    # =========================================================================
    def _translated_game_ff_reason(self, ff_name, game_path):
        """Motivo pelo qual o .FF da pasta NÃO é o original em inglês (ou None se parece original)."""
        zone_dir = game_zone_dir(game_path)
        if os.path.isfile(os.path.join(zone_dir, STATUS_FILENAME)):
            return f"a tradução está instalada nesta pasta (arquivo {STATUS_FILENAME})"
        game_ff = os.path.join(zone_dir, f"{ff_name}.ff")
        recompiled = os.path.join(self.recompiled_dir, f"{ff_name}.ff")
        try:
            if (os.path.isfile(game_ff) and os.path.isfile(recompiled)
                    and os.path.getsize(game_ff) == os.path.getsize(recompiled)
                    and self._sha1_of_file(game_ff) == self._sha1_of_file(recompiled)):
                return f"o '{ff_name}.ff' da pasta é a versão traduzida copiada de 'FF_Recompilados'"
        except OSError:
            pass
        return None

    def _write_video_csv_from_table(self, rows, strings_by_key):
        """Grava a tabela de legendas do PS3 em CSV (movie,start,end,texto), trocando '\\@CHAVE' pelo inglês."""
        if not rows:
            return False
        os.makedirs(self.extracted_video_dir, exist_ok=True)
        buf = io.StringIO()
        wr = csv.writer(buf, lineterminator="\n")
        raw_buf = io.StringIO()
        raw_wr = csv.writer(raw_buf, lineterminator="\n")
        for row in rows:
            raw_wr.writerow(row)
            if len(row) < 4:
                continue
            cell = row[3]
            m = re.match(r"^\\?@([A-Z0-9_]+)$", cell.strip())
            if m and m.group(1) in strings_by_key:
                cell = strings_by_key[m.group(1)]
            wr.writerow([row[0], row[1], row[2], cell] + list(row[4:]))
        with open(os.path.join(self.extracted_video_dir, "subtitles.csv"), "w", encoding="utf-8", newline="") as f:
            f.write(buf.getvalue())
        with open(os.path.join(self.extracted_video_dir, "subtitles_ps3_original.csv"), "w", encoding="utf-8",
                  newline="") as f:
            f.write(raw_buf.getvalue())
        return True

    def _unlink_ff_to_zone_raw_and_cache(self, ff_name, game_path, oat_path=None, overwrite_str=False):
        """(Nome mantido por compatibilidade.) Lê os textos do .ff do PS3 e grava o .str em translation/exported/str.
        Devolve (ok, mensagem, quantidade de .str gravados)."""
        game_ff = os.path.join(game_zone_dir(game_path), f"{ff_name}.ff")
        if not os.path.isfile(game_ff):
            return False, f"Arquivo '{game_ff}' não encontrado.", 0
        try:
            strings, table = ps3ff.extract_ff_strings(game_ff, self._ps3_reference_en())
        except ps3ff.Ps3FastFileError as e:
            return False, f"'{ff_name}.ff': {e}", 0

        if not strings:
            return True, f"'{ff_name}.ff' não possui textos (localize).", 0

        cache_ff_str_dir = os.path.join(self.extracted_str_dir, ff_name)
        os.makedirs(cache_ff_str_dir, exist_ok=True)
        dst_str = os.path.join(cache_ff_str_dir, f"{ff_name}.str")
        if overwrite_str or not os.path.isfile(dst_str):
            text = ps3ff.build_str_text(ff_name, strings)
            with open(dst_str, "wb") as f:
                f.write(text.encode("windows-1252", errors="replace"))
            with self._str_parse_cache_lock:
                self._str_parse_cache.pop(dst_str, None)

        if is_video_csv_ff(ff_name) and table:
            by_key = {s["key"]: s["text"] for s in strings}
            self._write_video_csv_from_table(table, by_key)
        return True, "OK", 1

    def extract_or_open_selected_ff(self):
        if self.is_busy:
            return
        sel = self.ff_tree.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecione um arquivo .FF na lista da esquerda primeiro!")
            return

        ff_name = sel[0]
        game_path = self.game_dir.get().strip()
        if not os.path.isdir(game_zone_dir(game_path)):
            messagebox.showerror("Erro", "Verifique se a pasta com os .ff do PS3 está correta.")
            return

        cache_ff_str_dir = os.path.join(self.extracted_str_dir, ff_name)
        if os.path.isdir(cache_ff_str_dir) and any(f.endswith(".str") for f in os.listdir(cache_ff_str_dir)):
            resp = messagebox.askyesnocancel(
                "Textos já extraídos",
                f"Os textos de '{ff_name}.ff' já foram extraídos.\n\n"
                f"• Clique em NÃO para abrir os textos imediatamente.\n"
                f"• Clique em SIM para ler o '{ff_name}.ff' do PS3 novamente."
            )
            if resp is None:
                return
            if not resp:
                self._load_strs_into_table(ff_name, cache_ff_str_dir)
                return

        reason = self._translated_game_ff_reason(ff_name, game_path)
        if reason:
            messagebox.showerror(
                "O .FF Está Traduzido",
                f"Não é seguro extrair '{ff_name}.ff' agora: {reason}.\n\n"
                "Os textos extraídos seriam o PORTUGUÊS no lugar do inglês original.\n\n"
                "Aponte o Studio para uma pasta com os .ff originais do PS3 e tente de novo."
            )
            return

        self.lbl_active_ff.config(text=f"Lendo {ff_name}.ff (PS3) e puxando textos...")

        def _restore_label():
            if self.current_ff_name:
                self.lbl_active_ff.config(text=f".FF Aberto: {self.current_ff_name}.ff")
            else:
                self.lbl_active_ff.config(text="Nenhum .FF aberto")

        def worker():
            self.is_busy = True
            try:
                ok, msg, cnt = self._unlink_ff_to_zone_raw_and_cache(ff_name, game_path, overwrite_str=True)
                if not ok or cnt == 0:
                    self.root.after(0, _restore_label)
                    self.root.after(0, lambda m=msg: messagebox.showinfo("Aviso", m))
                    return
                self.root.after(0, self.refresh_ff_list)
                self.root.after(0, self._load_strs_into_table, ff_name, cache_ff_str_dir)
                if is_video_csv_ff(ff_name):
                    self.root.after(0, self._init_video_subtitles_tab)
            except Exception as e:
                logging.error(f"Falha ao extrair '{ff_name}.ff':\n" + traceback.format_exc())
                self.root.after(0, _restore_label)
                self.root.after(0, lambda err=str(e): messagebox.showerror(
                    "Erro ao Extrair", f"Não foi possível ler '{ff_name}.ff':\n\n{err}"))
            finally:
                self.is_busy = False

        self.is_busy = True
        threading.Thread(target=worker, daemon=True).start()

    def extract_checked_ffs_batch(self):
        if self.is_busy:
            return

        target_ffs = sorted(self.checked_ffs)
        if not target_ffs:
            sel = self.ff_tree.selection()
            if sel:
                if messagebox.askyesno(
                    "Usar Arquivos Destacados?",
                    f"Nenhuma caixinha ☑ foi marcada, mas você destacou {len(sel)} arquivo(s) na lista.\n\n"
                    f"Deseja extrair os textos desses {len(sel)} arquivo(s) destacados?"
                ):
                    target_ffs = list(sel)
            if not target_ffs:
                messagebox.showwarning(
                    "Nenhum .FF Marcado",
                    "Marque as caixinhas ☑ nos arquivos .FF que deseja extrair (ou use '☑ Todos')."
                )
                return

        game_path = self.game_dir.get().strip()
        if not os.path.isdir(game_zone_dir(game_path)):
            messagebox.showerror("Erro", "Verifique se a pasta com os .ff do PS3 está correta.")
            return

        log_win, txt_log, safe_log = self._open_log_window(f"Extraindo Textos em Lote ({len(target_ffs)} arquivos .FF do PS3)")
        pbar_var = tk.DoubleVar(value=0.0)
        ttk.Progressbar(log_win, variable=pbar_var, maximum=len(target_ffs)).pack(fill="x", padx=10, pady=(0, 10))

        def worker():
            self.is_busy = True
            try:
                safe_log("=====================================================================")
                safe_log(f"EXTRAINDO TEXTOS DE {len(target_ffs)} ARQUIVO(S) .FF DO PS3 (leitura direta, sem OAT)")
                safe_log("=====================================================================\n")
                with_str = empty = 0
                last_valid = None
                for idx, ff_name in enumerate(target_ffs, start=1):
                    reason = self._translated_game_ff_reason(ff_name, game_path)
                    if reason:
                        empty += 1
                        safe_log(f"[{idx}/{len(target_ffs)}] ⛔ '{ff_name}.ff' NÃO extraído: {reason}.")
                        self.root.after(0, pbar_var.set, idx)
                        continue
                    safe_log(f"[{idx}/{len(target_ffs)}] Lendo '{ff_name}.ff'...")
                    ok, msg, cnt = self._unlink_ff_to_zone_raw_and_cache(ff_name, game_path, overwrite_str=True)
                    if ok and cnt:
                        with_str += 1
                        last_valid = ff_name
                        n = len(self._parse_str_file_entries(
                            os.path.join(self.extracted_str_dir, ff_name, f"{ff_name}.str"))[0])
                        extra = " + tabela de legendas de vídeo" if is_video_csv_ff(ff_name) else ""
                        safe_log(f"    ✅ {n} texto(s) extraído(s){extra}.")
                    else:
                        empty += 1
                        safe_log(f"    ⚪ {msg}")
                    self.root.after(0, pbar_var.set, idx)
                    self.root.after(0, self.refresh_ff_list)

                safe_log("\n=====================================================================")
                safe_log("🎉 EXTRAÇÃO FINALIZADA!")
                safe_log(f"   • .FF com textos extraídos: {with_str}")
                safe_log(f"   • .FF sem textos / ignorados: {empty}")
                safe_log("=====================================================================")
                if last_valid:
                    self.root.after(0, self._load_strs_into_table, last_valid,
                                    os.path.join(self.extracted_str_dir, last_valid))
                if VIDEO_CSV_FF in target_ffs:
                    self.root.after(0, self._init_video_subtitles_tab)
            except Exception:
                safe_log("\n[ERRO NA EXTRAÇÃO EM LOTE]:\n" + traceback.format_exc())
            finally:
                self.is_busy = False

        self.is_busy = True
        threading.Thread(target=worker, daemon=True).start()

    # =========================================================================
    # UTILITÁRIOS DE TEXTO (mesmos do Studio do PC)
    # =========================================================================
    def _format_safe_str_value(self, raw_str):
        normalized = (
            self._normalize_dashes(raw_str)
            .replace("“", '"')
            .replace("”", '"')
            .replace("‘", "'")
            .replace("’", "'")
        )
        unescaped = re.sub(r'\\(["n\\])', lambda m: {"n": "\n"}.get(m.group(1), m.group(1)), normalized)
        return json.dumps(unescaped, ensure_ascii=False)[1:-1]

    @staticmethod
    def _with_source_edge_spaces(en_val, pt_val):
        """A tradução vai para o jogo com os mesmos espaços nas pontas do original."""
        core = pt_val.strip()
        if not core:
            return pt_val
        lead = en_val[:len(en_val) - len(en_val.lstrip(" \t"))]
        trail = en_val[len(en_val.rstrip(" \t")):]
        return lead + core + trail

    def _build_str_file_bytes(self, ff_name, order, entries, use_pt=True):
        out_lines = [
            f'// Dumped from PS3 fastfile "{ff_name}".\n',
            'VERSION             "1"\n',
            'CONFIG              "C:/trees/cod3/cod3/bin/StringEd.cfg"\n',
            'FILENOTES           ""\n\n'
        ]
        translated_count = 0
        for r_id in order:
            en_val = entries[r_id]["en"]
            chosen_txt = en_val
            if use_pt:
                pt_val = self.global_translations.get(r_id, "").strip()
                if pt_val:
                    translated_count += 1
                    chosen_txt = self._with_source_edge_spaces(en_val, pt_val)
            safe_txt = self._format_safe_str_value(chosen_txt)
            out_lines.append(f'REFERENCE           {r_id}\n')
            out_lines.append(f'LANG_ENGLISH        "{safe_txt}"\n\n')
        out_lines.append("ENDMARKER\n")
        return "".join(out_lines).encode("windows-1252", errors="replace"), translated_count

    # =========================================================================
    # PASSO 3: COMPILAÇÃO DIRETA DOS .FF DO PS3
    # =========================================================================
    def _compile_ps3_ff(self, ff_name, game_path, safe_log, compact=False):
        orig_ff_path = os.path.join(game_zone_dir(game_path), f"{ff_name}.ff")
        if not os.path.isfile(orig_ff_path):
            safe_log(f" [!] Arquivo original não encontrado: {orig_ff_path}")
            return False
        cache_dir = os.path.join(self.extracted_str_dir, ff_name)
        if not os.path.isdir(cache_dir) or not any(f.lower().endswith(".str") for f in os.listdir(cache_dir)):
            reason = self._translated_game_ff_reason(ff_name, game_path)
            if reason:
                safe_log(f" [!] Ignorando '{ff_name}.ff': os textos ainda não foram extraídos e {reason}.")
                return False
            safe_log(f" -> Extraindo os textos de '{ff_name}.ff' primeiro...")
            ok, msg, cnt = self._unlink_ff_to_zone_raw_and_cache(ff_name, game_path)
            if not ok or not cnt:
                safe_log(f" [!] Ignorando '{ff_name}.ff': {msg}")
                return False

        translations, total = self._ps3_translations_for_ff(ff_name)
        if not translations:
            safe_log(f" -> '{ff_name}.ff' tem 0 linhas traduzidas no JSON. Pulando.")
            return None

        safe_log(f" -> [{ff_name}] Aplicando {len(translations)}/{total} textos...")
        with open(orig_ff_path, "rb") as f:
            data = f.read()
        try:
            new_ff, rep = ps3ff.patch_ff_bytes(data, translations, self._ps3_reference_en(), compact=compact)
        except ps3ff.Ps3FastFileError as e:
            safe_log(f"    ❌ [{ff_name}] {e}")
            return False
        os.makedirs(self.recompiled_dir, exist_ok=True)
        dest_ff = os.path.join(self.recompiled_dir, f"{ff_name}.ff")
        tmp_dest = dest_ff + ".tmp"
        with open(tmp_dest, "wb") as f:
            f.write(new_ff)
        os.replace(tmp_dest, dest_ff)

        details = [f"{rep['inline']} no lugar", f"{rep['tail']} no espaço extra"]
        if rep.get("padding"):
            details.append(f"{rep['padding']} byte(s) de preenchimento invisível")
        if rep.get("kept_keys"):
            details.append(f"{len(set(rep['kept_keys']))} mantido(s) em inglês por segurança")
        safe_log(f"    ✅ [{ff_name}] gerado ({len(new_ff)/1024.0:,.1f} KB; memória +{rep['virtual_growth']:,} bytes): "
                 + ", ".join(details))
        if rep.get("kept_keys"):
            safe_log(f"       Mantidos em inglês: {', '.join(sorted(set(rep['kept_keys']))[:12])}")
        return True

    def compile_selected_ff_only(self):
        if self.is_busy:
            return
        sel = self.ff_tree.selection()
        if not sel:
            if self.current_ff_name:
                sel = [self.current_ff_name]
            else:
                messagebox.showwarning("Aviso", "Selecione um arquivo .FF na lista da esquerda primeiro!")
                return
        self._run_compilation_dialog(list(sel), title=f"Compilando {len(sel)} arquivo(s) .FF do PS3")

    def _get_extracted_ff_list(self):
        game_path = self.game_dir.get().strip()
        zone_dir = game_zone_dir(game_path)
        extracted_ffs = []
        if os.path.isdir(self.extracted_str_dir):
            for dname in sorted(os.listdir(self.extracted_str_dir)):
                dpath = os.path.join(self.extracted_str_dir, dname)
                if not is_singleplayer_ff(dname):
                    continue
                if os.path.isdir(dpath) and any(f.lower().endswith(".str") for f in os.listdir(dpath)):
                    if not os.path.isdir(zone_dir) or os.path.isfile(os.path.join(zone_dir, f"{dname}.ff")):
                        extracted_ffs.append(dname)
        return extracted_ffs

    def compile_all_translated_ffs(self):
        if self.is_busy:
            return
        self._commit_current_row()
        self._commit_current_csv_row()
        self._save_config_and_memory()

        if not self.global_translations:
            messagebox.showwarning("Aviso", "O banco JSON ainda não possui traduções salvas!")
            return

        extracted_ffs = self._get_extracted_ff_list()
        if not extracted_ffs:
            messagebox.showwarning("Aviso", "Nenhum arquivo .FF foi extraído ainda (use '☑ Todos' + 'Extrair').")
            return

        crit_issues = self._get_critical_sanity_issues()
        if crit_issues:
            ans = messagebox.askyesno(
                "🚨 Alerta de Integridade Pré-Compilação",
                f"Foram detectadas {len(crit_issues)} inconsistência(s) crítica(s) (como tags %s ausentes ou [{{ não "
                "fechadas) que podem crashar o jogo!\n\nDeseja abrir o Sanity Check para revisar antes de compilar?\n\n"
                "(Clique em 'Sim' para abrir o Sanity Check ou 'Não' para continuar a compilação mesmo assim)"
            )
            if ans:
                self.open_sanity_check_dialog()
                return

        self._run_compilation_dialog(extracted_ffs, title="Compilando Todos os .FF Traduzidos (PS3)")

    def _open_log_window(self, title):
        log_win = tk.Toplevel(self.root)
        log_win.title(title)
        log_win.geometry("920x580")
        log_win.transient(self.root)
        txt_log = tk.Text(log_win, font=("Consolas", 9), bg="#1e1e1e", fg="#d4d4d4", wrap="word")
        txt_log.pack(fill="both", expand=True, padx=10, pady=(10, 5))

        def safe_log(msg):
            try:
                self.root.after(0, self._append_log, txt_log, msg)
            except Exception:
                pass
        return log_win, txt_log, safe_log

    def _run_compilation_dialog(self, ff_names_list, title="Compilando .FF"):
        self._commit_current_row()
        self._commit_current_csv_row()
        self._ensure_csv_loaded_silently()
        self.save_csv_translations(show_msg=False)
        self._merge_vidsubtitles_into_global()

        crash_prone = self._check_compilation_tag_errors(ff_names_list)
        if crash_prone:
            sample_str = "\n".join(f"• {k} ({', '.join(missing)})" for k, missing in crash_prone[:5])
            more = f"\n... e mais {len(crash_prone) - 5} linha(s)" if len(crash_prone) > 5 else ""
            if not messagebox.askyesno(
                "Validação Anti-Crash de FastFiles",
                f"Atenção! Foram detectadas {len(crash_prone)} string(s) com códigos de formatação "
                f"(%s, %d, &&) ausentes ou sobrando na tradução:\n\n{sample_str}{more}\n\n"
                "No Call of Duty, parâmetros faltando ou sobrando podem causar erro fatal (crash) do jogo.\n\n"
                "Deseja continuar com a compilação mesmo assim?"
            ):
                return

        game_path = self.game_dir.get().strip()
        zone_dir = game_zone_dir(game_path)
        compact = bool(self.ps3_compact_var.get())

        log_win, txt_log, safe_log = self._open_log_window(title)
        btn_bar = ttk.Frame(log_win, padding=(10, 0, 10, 10))
        btn_bar.pack(fill="x")
        ttk.Button(btn_bar, text="📂 Abrir Pasta 'FF_Recompilados'", command=self.open_recompiled_folder).pack(side="left", padx=5)
        ttk.Button(
            btn_bar, text="📂 Abrir Pasta dos .ff do PS3",
            command=lambda: os.startfile(zone_dir) if os.name == "nt" and os.path.isdir(zone_dir) else None
        ).pack(side="left", padx=5)

        def worker():
            self.is_busy = True
            try:
                safe_log("=====================================================================")
                safe_log(f"COMPILANDO {len(ff_names_list)} ARQUIVO(S) .FF DO PS3 (direto, sem OAT)")
                safe_log(" • Os textos são reescritos dentro do próprio .ff original; nenhum outro asset muda.")
                safe_log(f" • Modo: {'compacto (recomprime o resto do arquivo)' if compact else 'rápido (+64 KB de memória por .ff com texto extra; texturas intactas)'}")
                safe_log("=====================================================================\n")
                t0 = time.time()
                compiled_ok = []
                workers = max(1, min(4, int((os.cpu_count() or 2) * 0.5), len(ff_names_list)))
                with ThreadPoolExecutor(max_workers=workers) as ex:
                    futures = {ex.submit(self._compile_ps3_ff, ff, game_path, safe_log, compact): ff
                               for ff in ff_names_list}
                    for fut in futures:
                        ff_name = futures[fut]
                        try:
                            if fut.result():
                                compiled_ok.append(f"{ff_name}.ff")
                        except Exception:
                            safe_log(f"    ❌ [{ff_name}] Erro inesperado:\n{traceback.format_exc()}")
                compiled_ok.sort()
                for v_name, v_path in self._translated_videos():
                    shutil.copy2(v_path, os.path.join(self.recompiled_dir, v_name))
                    safe_log(f" ✅ Vídeo traduzido copiado: {v_name}")
                safe_log(f"\n⏱️ Tempo total: {time.time() - t0:,.1f} s")
                safe_log("\n=====================================================================")
                safe_log(f"🎉 PROCESSO CONCLUÍDO! {len(compiled_ok)} arquivo(s) compilado(s) em 'FF_Recompilados':")
                if compiled_ok:
                    safe_log(f"   {', '.join(compiled_ok)}")
                    safe_log("\n👉 Para testar: copie os .ff e .bik de 'FF_Recompilados' por cima dos originais na pasta USRDIR")
                    safe_log("   do jogo (RPCS3: dev_hdd0/game/<ID>/USRDIR, ou PS3_GAME/USRDIR do disco/ISO extraído).")
                    safe_log("   Guarde uma cópia dos originais antes!")
                safe_log("=====================================================================")
                self.root.after(0, self.refresh_ff_list)
            except Exception:
                safe_log("\n[ERRO]:\n" + traceback.format_exc())
            finally:
                self.is_busy = False

        self.is_busy = True
        threading.Thread(target=worker, daemon=True).start()

    # =========================================================================
    # RELATÓRIO DE ESPAÇO (quanto de cada tradução cabe no lugar do inglês)
    # =========================================================================
    def show_ps3_space_report(self):
        if self.is_busy:
            return
        self._commit_current_row()
        extracted = self._get_extracted_ff_list()
        if not extracted:
            messagebox.showwarning("Aviso", "Extraia os textos dos .ff primeiro.")
            return
        game_path = self.game_dir.get().strip()
        log_win, txt_log, safe_log = self._open_log_window("Espaço dos Textos nos .ff do PS3")

        def worker():
            self.is_busy = True
            try:
                safe_log("Simulando a gravação de cada .ff (nada é gravado)...\n")
                safe_log(f"{'Arquivo':<20} {'Trad.':>6} {'No lugar':>9} {'Extra':>6} {'Bytes extra':>11} {'Preench.':>8}  Inglês")
                for ff_name in extracted:
                    path = os.path.join(game_zone_dir(game_path), f"{ff_name}.ff")
                    if not os.path.isfile(path):
                        continue
                    tr, _total = self._ps3_translations_for_ff(ff_name)
                    if not tr:
                        continue
                    _v, zone_data, _b = ps3ff.decompress_ff(path)
                    z = ps3ff.Zone(zone_data)
                    _new, rep = ps3ff.rebuild_zone(z, tr, self._ps3_reference_en())
                    kept = len(set(rep.get("kept_keys", [])))
                    safe_log(f"{ff_name:<20} {len(tr):>6} {rep['inline']:>9} {rep['tail']:>6} {rep['tail_bytes']:>11,} "
                             f"{rep['padding']:>8}  {kept}")
                safe_log("\n• 'No lugar' = textos gravados no espaço do inglês original.")
                safe_log("• 'Extra' = textos maiores que foram para o espaço extra no fim da zone (sem limite de tamanho).")
                safe_log("• 'Preench.' = bytes invisíveis (^7) usados para fechar o espaço exato do grupo.")
                safe_log("• 'Inglês' = linhas mantidas em inglês por segurança (strings que outros assets usam).")
            except Exception:
                safe_log("\n[ERRO]:\n" + traceback.format_exc())
            finally:
                self.is_busy = False

        self.is_busy = True
        threading.Thread(target=worker, daemon=True).start()

    # =========================================================================
    # PASSO 4: PACOTE PARA O INSTALADOR (.DAT)
    # =========================================================================
    def _translated_videos(self):
        """Vídeos traduzidos (.bik) que vão junto com os .ff: [(nome, caminho)]."""
        if not os.path.isdir(self.translated_bik_dir):
            return []
        return [(n, os.path.join(self.translated_bik_dir, n))
                for n in sorted(os.listdir(self.translated_bik_dir)) if n.lower().endswith(".bik")]

    def export_installer_payload(self):
        if self.is_busy:
            return
        self._commit_current_row()
        self._commit_current_csv_row()
        self._ensure_csv_loaded_silently()
        self.save_csv_translations(show_msg=False)
        self._merge_vidsubtitles_into_global()

        if not self.global_translations:
            messagebox.showwarning("Aviso", "Ainda não há traduções salvas no banco JSON para exportar!")
            return
        extracted_ffs = self._get_extracted_ff_list()
        if not extracted_ffs:
            messagebox.showwarning("Aviso", "Extraia os textos dos .FF do PS3 primeiro antes de gerar o pacote.")
            return

        game_path = self.game_dir.get().strip()
        compact = bool(self.ps3_compact_var.get())
        log_win, txt_log, safe_log = self._open_log_window(f"Exportando Pacote para o Instalador ({PAYLOAD_FILENAME})")
        btn_bar = ttk.Frame(log_win, padding=(10, 0, 10, 10))
        btn_bar.pack(fill="x")
        ttk.Button(btn_bar, text="📂 Abrir Pasta 'Pacote_Instalador'", command=self.open_installer_pkg_folder).pack(side="left", padx=5)
        ttk.Button(
            btn_bar, text="🔨 Ir para Aba 3 (Gerar .EXE)", command=lambda: (log_win.destroy(), self.notebook.select(self.tab_exe))
        ).pack(side="right", padx=5)

        def worker():
            self.is_busy = True
            try:
                os.makedirs(self.installer_pkg_dir, exist_ok=True)
                payload_path = os.path.join(self.installer_pkg_dir, PAYLOAD_FILENAME)
                safe_log("=====================================================================")
                safe_log("GERANDO PACOTE DE DISTRIBUIÇÃO PARA O INSTALADOR (PS3)")
                safe_log("=====================================================================\n")
                manifest = {
                    "project": f"{GAME_TITLE} ({GAME_YEAR}) PS3 - Tradução PT-BR",
                    "game": GAME_SHORT,
                    "platform": PLATFORM_NAME,
                    "author": self.inst_author_var.get().strip() or "Caikera",
                    "discord": self.inst_discord_lbl_var.get().strip() or "Discord - caikera_",
                    "format_version": "ps3-1.0",
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "compact": compact,
                    "total_global_translated": len(self.global_translations),
                    "fastfiles": [],
                    "videos": [],
                }
                zone_dir = game_zone_dir(game_path)
                record_signatures = os.path.isdir(zone_dir) and not os.path.isfile(os.path.join(zone_dir, STATUS_FILENAME))
                if not record_signatures:
                    safe_log("⚠️ A pasta dos .ff não tem os originais: a verificação de versão NÃO será gravada.\n")

                ref = self._ps3_reference_en()
                compression_mode = getattr(zipfile, "ZIP_LZMA", zipfile.ZIP_DEFLATED)
                with zipfile.ZipFile(payload_path, "w", compression=compression_mode) as payload_zip:
                    for ff_name in extracted_ffs:
                        translations, total = self._ps3_translations_for_ff(ff_name)
                        if not translations:
                            safe_log(f" [Pulando] '{ff_name}.ff' (0 strings traduzidas).")
                            continue
                        entry = {"ff_name": ff_name, "translated_strings": len(translations), "total_strings": total}
                        pins = []
                        orig_ff = os.path.join(zone_dir, f"{ff_name}.ff")
                        if record_signatures and os.path.isfile(orig_ff):
                            entry["orig_size"] = os.path.getsize(orig_ff)
                            entry["orig_sha1"] = self._sha1_of_file(orig_ff)
                            # testa a aplicação agora: o instalador não pode descobrir um problema no PC do usuário
                            with open(orig_ff, "rb") as f:
                                data = f.read()
                            try:
                                new_ff, rep = ps3ff.patch_ff_bytes(data, translations, ref, compact=compact)
                                pins = rep["pins"]
                                entry["result_size"] = len(new_ff)
                                entry["result_sha1"] = ps3ff.sha1_bytes(new_ff)
                            except ps3ff.Ps3FastFileError as e:
                                safe_log(f" ❌ '{ff_name}.ff' NÃO incluído: {e}")
                                continue
                        payload_zip.writestr(
                            f"{ff_name}/pt.json",
                            json.dumps(translations, ensure_ascii=False, indent=0).encode("utf-8"))
                        # inglês das mesmas chaves (restaurar sem a cópia dos originais)
                        payload_zip.writestr(
                            f"{ff_name}/en.json",
                            json.dumps(self._ps3_english_for_ff(ff_name, translations), ensure_ascii=False).encode("utf-8"))
                        # inglês de referência só das chaves cujo texto no PS3 é um ponteiro (alias)
                        payload_zip.writestr(
                            f"{ff_name}/en_ref.json",
                            json.dumps({k: ref[k] for k in translations if k in ref}, ensure_ascii=False).encode("utf-8"))
                        # textos que outros dados do jogo apontam: não podem sair do lugar ao reinstalar/restaurar sem cópia
                        if pins:
                            payload_zip.writestr(f"{ff_name}/pins.json", json.dumps(pins).encode("utf-8"))
                        manifest["fastfiles"].append(entry)
                        safe_log(f" ✅ Embutido '{ff_name}.ff': {len(translations)}/{total} textos")
                    # vídeos soltos do jogo (ex.: legal.bik, o aviso legal da abertura)
                    for v_name, v_path in self._translated_videos():
                        with open(v_path, "rb") as f:
                            v_bytes = f.read()
                        payload_zip.writestr(f"videos/{v_name}", v_bytes)
                        manifest["videos"].append(
                            {"name": v_name, "size": len(v_bytes), "sha1": hashlib.sha1(v_bytes).hexdigest()})
                        safe_log(f" ✅ Embutido vídeo '{v_name}' ({len(v_bytes) / 1048576:.1f} MB)")
                    payload_zip.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))

                # o pacote fica só em 'Pacote_Instalador' (sem cópia na raiz do projeto)
                self.root.after(0, lambda p=payload_path: self.inst_payload_path_var.set(p))
                safe_log("\n=====================================================================")
                safe_log("🎉 PACOTE DO INSTALADOR GERADO COM SUCESSO!")
                safe_log(f"   Arquivo: {payload_path}")
                safe_log(f"   Tamanho: {os.path.getsize(payload_path)/1024.0:,.1f} KB ({len(manifest['fastfiles'])} arquivos .FF)")
                safe_log("   O pacote contém só os textos e os vídeos traduzidos: o instalador aplica no .ff do PS3 do próprio usuário.")
                safe_log("=====================================================================")
            except Exception:
                safe_log("\n[ERRO AO EXPORTAR PACOTE]:\n" + traceback.format_exc())
            finally:
                self.is_busy = False

        self.is_busy = True
        threading.Thread(target=worker, daemon=True).start()

    @staticmethod
    def _sha1_of_file(path, chunk=4 * 1024 * 1024):
        h = hashlib.sha1()
        with open(path, "rb") as f:
            while True:
                block = f.read(chunk)
                if not block:
                    break
                h.update(block)
        return h.hexdigest()

    def _append_log(self, widget, text):
        if widget.winfo_exists():
            widget.insert("end", text + "\n")
            widget.see("end")
