# -*- coding: utf-8 -*-
"""Wolfsburg AI Manager v0.5 - local read-only decision desk for FIFA 22."""
from __future__ import annotations
import csv, json, os, shutil, subprocess, sys, webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from analysis_engine import recommend_lineup, recommend_bench, recommend_training, scout_depth, rank_youth

APP_DIR = Path(__file__).resolve().parent
DESKTOP = Path.home() / "Desktop"
FILES = {
    "roster": "WOLFSBURG_AI_ROSTER.csv",
    "stats": "WOLFSBURG_AI_STATS.csv",
    "meta": "WOLFSBURG_AI_META.csv",
}

def read_csv(path: Path):
    if not path.exists(): return []
    for enc in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            with path.open("r", encoding=enc, newline="") as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError:
            continue
    raise UnicodeError(f"Не удалось прочитать {path}")

def write_csv(path: Path, rows, headers=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if headers is None:
        headers = list(rows[0].keys()) if rows else []
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)

def fmt_money(value):
    try: return f"€{int(float(value)):,}".replace(",", " ")
    except (TypeError, ValueError): return "—"

def safe_int(value, default=0):
    try: return int(float(value))
    except (TypeError, ValueError): return default

class ManagerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Wolfsburg AI Manager — FIFA 22")
        self.geometry("1220x820")
        self.minsize(1000, 680)
        self.configure(bg="#0b1220")
        self.folder = tk.StringVar(value=str(DESKTOP))
        self.topmost = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Открой экспорт FIFA 22 или нажми «Обновить».")
        self.club = tk.StringVar(value="Клуб: —")
        self.date = tk.StringVar(value="Дата: —")
        self.budget = tk.StringVar(value="Бюджет: —")
        self.roster=[]; self.stats=[]; self.meta={}; self.prospects=[]
        self.xi=[]; self.bench=[]; self.training=[]; self.youth_ranked=[]
        self.academy_members=[]; self.generated_pool=[]; self.scouts=[]; self.missions=[]
        self._build()
        self.refresh(False)
        self.after(3500, self._poll)

    def _build(self):
        style=ttk.Style(self)
        try: style.theme_use("clam")
        except tk.TclError: pass
        style.configure("TNotebook", background="#0b1220", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(13,8), font=("Segoe UI",10,"bold"), background="#1e293b", foreground="#e5e7eb")
        style.map("TNotebook.Tab", background=[("selected","#365314")], foreground=[("selected","#ffffff")])
        style.configure("Treeview", rowheight=26, font=("Segoe UI",9), background="#172033", foreground="#f8fafc", fieldbackground="#172033")
        style.configure("Treeview.Heading", font=("Segoe UI",9,"bold"), background="#334155", foreground="#f8fafc")
        style.map("Treeview", background=[("selected","#1d4ed8")], foreground=[("selected","#ffffff")])
        head=tk.Frame(self,bg="#0b1220",padx=18,pady=12); head.pack(fill="x")
        tk.Label(head,text="WOLFSBURG AI MANAGER",bg="#0b1220",fg="#a3e635",font=("Segoe UI",18,"bold")).pack(anchor="w")
        tk.Label(head,text="FIFA 22 Career Mode • аналитика, матч-день, развитие и молодёжная академия",bg="#0b1220",fg="#cbd5e1",font=("Segoe UI",10)).pack(anchor="w")
        tools=tk.Frame(self,bg="#111827",padx=12,pady=9); tools.pack(fill="x")
        tk.Label(tools,text="Папка экспорта:",bg="#111827",fg="#e5e7eb").pack(side="left")
        tk.Entry(tools,textvariable=self.folder,width=42).pack(side="left",padx=6)
        tk.Button(tools,text="Обзор…",command=self.choose_folder,bg="#334155",fg="white",relief="flat",padx=10).pack(side="left",padx=3)
        tk.Button(tools,text="Обновить данные",command=lambda:self.refresh(True),bg="#365314",fg="white",relief="flat",padx=10).pack(side="left",padx=5)
        tk.Button(tools,text="Импорт отчёта молодёжки",command=self.import_youth,bg="#1d4ed8",fg="white",relief="flat",padx=10).pack(side="left",padx=3)
        tk.Button(tools,text="Собрать пакет рекомендаций",command=self.export_action_pack,bg="#7c3aed",fg="white",relief="flat",padx=10).pack(side="left",padx=3)
        tk.Checkbutton(tools,text="Поверх игры",variable=self.topmost,command=lambda:self.attributes("-topmost",self.topmost.get()),bg="#111827",fg="#e5e7eb",selectcolor="#334155",activebackground="#111827",activeforeground="white").pack(side="right")
        info=tk.Frame(self,bg="#1e293b",padx=14,pady=9); info.pack(fill="x",padx=12,pady=(0,8))
        for var,fg in ((self.club,"#f8fafc"),(self.date,"#cbd5e1"),(self.budget,"#a3e635")):
            tk.Label(info,textvariable=var,bg="#1e293b",fg=fg,font=("Segoe UI",10,"bold")).pack(side="left",padx=(0,22))
        self.nb=ttk.Notebook(self); self.nb.pack(fill="both",expand=True,padx=12,pady=(0,8))
        self.tab_over=self._make_tab("Обзор")
        self.tab_squad=self._make_tab("Состав")
        self.tab_match=self._make_tab("Матч-день")
        self.tab_dev=self._make_tab("Развитие")
        self.tab_youth=self._make_tab("Молодёжная академия")
        self.tab_ops=self._make_tab("Автоматизация и инструкции")
        self._build_overview(); self._build_squad(); self._build_match(); self._build_dev(); self._build_youth(); self._build_ops()
        foot=tk.Frame(self,bg="#0b1220",padx=12,pady=7); foot.pack(fill="x")
        tk.Label(foot,textvariable=self.status,bg="#0b1220",fg="#9ca3af",anchor="w").pack(fill="x")

    def _make_tab(self,title):
        f=tk.Frame(self.nb,bg="#111827"); self.nb.add(f,text=title); return f
    def _tree(self,parent,columns):
        wrap=tk.Frame(parent,bg="#111827"); wrap.pack(fill="both",expand=True,padx=8,pady=8)
        tree=ttk.Treeview(wrap,columns=[x[0] for x in columns],show="headings")
        vs=ttk.Scrollbar(wrap,orient="vertical",command=tree.yview); hs=ttk.Scrollbar(wrap,orient="horizontal",command=tree.xview)
        tree.configure(yscrollcommand=vs.set,xscrollcommand=hs.set)
        for key,title,width in columns:
            tree.heading(key,text=title); tree.column(key,width=width,minwidth=60,anchor="center" if key not in {"name","role","note"} else "w")
        tree.grid(row=0,column=0,sticky="nsew"); vs.grid(row=0,column=1,sticky="ns"); hs.grid(row=1,column=0,sticky="ew")
        wrap.grid_rowconfigure(0,weight=1); wrap.grid_columnconfigure(0,weight=1)
        return tree
    def _text(self,parent,height=15):
        t=tk.Text(parent,bg="#172033",fg="#f8fafc",insertbackground="white",font=("Segoe UI",10),wrap="word",padx=12,pady=10,height=height)
        t.pack(fill="both",expand=True,padx=8,pady=8); return t
    def _set_text(self,widget,text):
        widget.configure(state="normal"); widget.delete("1.0","end"); widget.insert("1.0",text); widget.configure(state="disabled")

    def _build_overview(self):
        self.over_text=self._text(self.tab_over)
        self._set_text(self.over_text,"Загрузи WOLFSBURG_AI_ROSTER.csv и WOLFSBURG_AI_META.csv из Live Editor.\n\nЗатем помощник построит план стартового состава, рекомендации по развитию и список приоритетов молодёжного поиска.")
    def _build_squad(self):
        self.squad_tree=self._tree(self.tab_squad,[("name","Игрок",220),("pos","Поз.",70),("ovr","ОВР БД",70),("pot","Потенциал",80),("gap","Запас роста",90),("stamina","Выносливость атрибут",130),("pace","Скорость ср.",90),("plan","План развития",110)])
    def _build_match(self):
        bar=tk.Frame(self.tab_match,bg="#111827"); bar.pack(fill="x",padx=8,pady=8)
        tk.Label(bar,text="Предлагаемая схема: 4-2-3-1 Wide",bg="#111827",fg="#a3e635",font=("Segoe UI",12,"bold")).pack(side="left")
        tk.Button(bar,text="Пересчитать состав",command=self.update_derived,bg="#365314",fg="white",relief="flat",padx=10).pack(side="right")
        self.match_tree=self._tree(self.tab_match,[("role","Роль",205),("name","Игрок",230),("pos","Поз.",65),("ovr","ОВР БД",75),("pot","Потенциал",80),("note","Почему выбран",250)])
        self.match_note=tk.Label(self.tab_match,text="Важно: из текущего экспорта не читаются фактическая усталость, sharpness, травмы и дисквалификации. Подбор пока по позициям, ОВР БД и атрибутам.",bg="#111827",fg="#fbbf24",wraplength=1050,justify="left")
        self.match_note.pack(fill="x",padx=12,pady=(0,10))
    def _build_dev(self):
        self.dev_tree=self._tree(self.tab_dev,[("name","Игрок",210),("pos","Поз.",60),("ovr","ОВР",60),("pot","Потенциал",80),("focus","Рекомендация",210),("reason","Основание",390),("plan","Запись плана",100)])
        tk.Label(self.tab_dev,text="Это рекомендации по индивидуальным планам развития, не назначение тренировок. Live Editor API подтверждает наличие записи плана, но не чтение/смену названия плана и не выбор упражнений Training Day.",bg="#111827",fg="#fbbf24",wraplength=1080,justify="left").pack(fill="x",padx=12,pady=(0,10))
    def _build_youth(self):
        bar=tk.Frame(self.tab_youth,bg="#111827"); bar.pack(fill="x",padx=8,pady=6)
        tk.Button(bar,text="Импорт полной выгрузки молодёжки",command=self.import_youth_db,bg="#1d4ed8",fg="white",relief="flat",padx=10).pack(side="left",padx=3)
        tk.Button(bar,text="Импорт CSV отчёта",command=self.import_youth,bg="#334155",fg="white",relief="flat",padx=10).pack(side="left",padx=3)
        tk.Button(bar,text="Шаблон отчёта",command=self.create_youth_template,bg="#334155",fg="white",relief="flat",padx=10).pack(side="left",padx=3)
        tk.Button(bar,text="Экспорт shortlist",command=self.export_youth_rank,bg="#365314",fg="white",relief="flat",padx=10).pack(side="left",padx=3)
        self.scout_summary=tk.Label(self.tab_youth,text="Скауты и миссии: импортируй WOLFSBURG_AI_SCOUTS.csv через полную Lua-выгрузку.",bg="#111827",fg="#cbd5e1",wraplength=1080,justify="left")
        self.scout_summary.pack(fill="x",padx=12,pady=4)
        split=ttk.Panedwindow(self.tab_youth,orient="vertical")
        split.pack(fill="both",expand=True,padx=8,pady=6)
        academy_frame=tk.Frame(split,bg="#111827")
        generated_frame=tk.Frame(split,bg="#111827")
        split.add(academy_frame,weight=3); split.add(generated_frame,weight=2)
        tk.Label(academy_frame,text="ТЕКУЩИЕ ИГРОКИ МОЛОДЁЖНОЙ АКАДЕМИИ",bg="#111827",fg="#a3e635",font=("Segoe UI",10,"bold")).pack(anchor="w",padx=4,pady=2)
        self.youth_tree=self._tree(academy_frame,[("name","Игрок",210),("pos","Поз.",60),("age","Возраст",65),("ovr","ОВР БД",65),("range","Потенциал",100),("mid","Запас роста",95),("verdict","Рекомендация",290)])
        tk.Label(generated_frame,text="СГЕНЕРИРОВАННЫЕ ИГРОКИ ИЗ PLAYERS DB — НЕ ГАРАНТИРОВАНО, ЧТО ЭТО АКТИВНЫЙ ОТЧЁТ СКАУТА",bg="#111827",fg="#fbbf24",font=("Segoe UI",9,"bold")).pack(anchor="w",padx=4,pady=2)
        self.generated_tree=self._tree(generated_frame,[("name","Игрок",210),("pos","Поз.",60),("age","Возраст",65),("ovr","ОВР БД",65),("pot","Потенциал",95),("team","Команда/статус",240)])
        self.youth_note=tk.Label(self.tab_youth,text="Подписание и отправка скаутов не выполняются автоматически: сначала проверяем соответствие кандидата активному отчёту в FIFA.",bg="#111827",fg="#fbbf24",wraplength=1080,justify="left")
        self.youth_note.pack(fill="x",padx=12,pady=(0,8))
    def _build_ops(self):
        self.ops_text=self._text(self.tab_ops)
        buttons=tk.Frame(self.tab_ops,bg="#111827"); buttons.pack(fill="x",padx=8,pady=(0,8))
        tk.Button(buttons,text="Скопировать Lua-выгрузку молодёжки",command=self.copy_youth_probe,bg="#1d4ed8",fg="white",relief="flat",padx=10).pack(side="left",padx=3)
        tk.Button(buttons,text="Открыть папку скриптов",command=lambda:self.open_path(APP_DIR),bg="#334155",fg="white",relief="flat",padx=10).pack(side="left",padx=3)
        tk.Button(buttons,text="Руководство Formation Editor",command=lambda:webbrowser.open("https://github-wiki-see.page/m/xAranaktu/FIFA-22-Live-Editor/wiki/Editing-Team-Formation"),bg="#334155",fg="white",relief="flat",padx=10).pack(side="left",padx=3)
        tk.Button(buttons,text="Руководство Youth Academy Cheat Table",command=lambda:webbrowser.open("https://github-wiki-see.page/m/xAranaktu/FIFA-22-CM-Cheat-Table/wiki/youth-academy"),bg="#334155",fg="white",relief="flat",padx=10).pack(side="left",padx=3)
        self._set_text(self.ops_text,
            "ЧТО УЖЕ АВТОМАТИЗИРОВАНО В ЭТОЙ ВЕРСИИ\n"
            "• Автоперечитывание экспортированных CSV каждые 3,5 секунды.\n"
            "• Расчёт стартового состава 4-2-3-1 и 7 замен с позиционным покрытием.\n"
            "• Рекомендации индивидуальных планов по атрибутам и позиции.\n"
            "• Ранжирование импортированных молодёжных кандидатов по диапазону потенциала.\n"
            "• Экспорт плана состава, развития и молодёжного шорт-листа в отдельные CSV/TXT.\n\n"
            "ЧТО МОЖЕТ ПИСАТЬ В ИГРУ\n"
            "Пока ничего. Экспортёр и диагностические скрипты работают ТОЛЬКО НА ЧТЕНИЕ. Перед применением любых действий нужен резервный слот сохранения.\n\n"
            "СОСТАВ И ТАКТИКА\n"
            "Live Editor Formation Editor умеет менять схему, позиции, инструкции и стартовый состав/скамейку. Но документированный Lua API не описывает стабильный вызов для программной отправки готового списка игроков в Formation Editor. Поэтому приложение формирует точный план, а применение выполняется через Teams Editor. Изменения состава там могут быть временными; тактическая схема и инструкции сохраняются отдельно.\n\n"
            "РАЗВИТИЕ И ТРЕНИРОВКИ\n"
            "PlayerHasDevelopementPlan только проверяет наличие записи. PlayerSetValueInDevelopementPlan меняет XP конкретного атрибута, а не выбирает название плана; мы не используем эту функцию для скрытого изменения сейва. Training Day упражнения остаются настраиваемыми в меню игры.\n\n"
            "МОЛОДЁЖНЫЕ СКАУТЫ\n"
            "В твоей сборке обнаружены career_scoutmission (миссии), career_scouts (скауты), career_youthplayers (игроки академии), career_youthplayerhistory и career_youthplayerattributes. Последняя таблица не содержит playerid, поэтому её строки нельзя считать отдельными кандидатами. youth_full_export.lua выгружает академию, скаутов, миссии и пул игроков с ID >= 280000. Этот пул не равен активному отчёту с гарантией.\n\n"
            "Отправка скаутов и генерация отчётов в FIFA 22 CM Cheat Table существуют как отдельные операции, но не как документированные функции Live Editor Lua API. В этой версии они не запускаются автоматически, чтобы не записать неверные поля в карьеру.\n\n"
            "ТРАНСФЕРЫ\n"
            "Не автоматизируются. Помощник только оценивает сделки; переговоры и подтверждение всегда остаются за тобой.\n")

    def choose_folder(self):
        p=filedialog.askdirectory(title="Папка CSV-экспорта FIFA 22")
        if p: self.folder.set(p); self.refresh(True)
    def _poll(self):
        self.refresh(False); self.after(3500,self._poll)
    def refresh(self,show_errors=True):
        folder=Path(os.path.expandvars(self.folder.get())).expanduser()
        rp=folder/FILES["roster"]; sp=folder/FILES["stats"]; mp=folder/FILES["meta"]
        if not rp.exists() or not mp.exists():
            self.status.set(f"Ожидается экспорт в {folder}. Выполни export_wolfsburg.lua через F11 → Lua Engine.")
            return
        try:
            roster=read_csv(rp); stats=read_csv(sp); meta_rows=read_csv(mp)
            meta={r.get("key",""):r.get("value","") for r in meta_rows if r.get("key")}
            if not roster: raise ValueError("Файл состава пуст")
            self.roster,self.stats,self.meta=roster,stats,meta
            self.club.set("Клуб: "+meta.get("club","—")); self.date.set("Дата карьеры: "+meta.get("career_date","—")); self.budget.set("Бюджет: "+fmt_money(meta.get("transfer_budget_eur")))
            self.update_derived()
            self._render_squad()
            self._render_overview()
            self.status.set(f"Загружено {len(roster)} игроков • статистика: {len(stats)} строк • экспорт: {meta.get('exported_at','время неизвестно')}")
        except Exception as e:
            self.status.set(f"Ошибка чтения экспорта: {e}")
            if show_errors: messagebox.showerror("Ошибка импорта",str(e))
    def update_derived(self):
        if not self.roster: return
        self.xi=recommend_lineup(self.roster); self.bench=recommend_bench(self.roster,self.xi,7); self.training=recommend_training(self.roster)
        if hasattr(self,"match_tree"):
            for i in self.match_tree.get_children(): self.match_tree.delete(i)
            for p in self.xi:
                self.match_tree.insert("","end",values=(p.get("role_label"),p.get("name"),p.get("position"),p.get("database_overall"),p.get("potential"),p.get("selection_note")))
            for p in self.bench:
                self.match_tree.insert("","end",values=("Скамейка: "+p.get("bench_role",""),p.get("name"),p.get("position"),p.get("database_overall"),p.get("potential"),p.get("selection_note")))
        if hasattr(self,"dev_tree"):
            for i in self.dev_tree.get_children(): self.dev_tree.delete(i)
            for p in self.training:
                self.dev_tree.insert("","end",values=(p["name"],p["position"],p["ovr"],p["potential"],p["focus"],p["reason"],"Есть" if p["plan_exists"] else "Не найдено"))
        if hasattr(self,"squad_tree"): self._render_squad()
    def _render_squad(self):
        if not hasattr(self,"squad_tree"): return
        for i in self.squad_tree.get_children(): self.squad_tree.delete(i)
        for p in sorted(self.roster,key=lambda x:safe_int(x.get("database_overall")),reverse=True):
            pace=(safe_int(p.get("acceleration"))+safe_int(p.get("sprint_speed")))//2
            self.squad_tree.insert("","end",values=(p.get("name"),p.get("position"),p.get("database_overall"),p.get("potential"),safe_int(p.get("potential"))-safe_int(p.get("database_overall")),p.get("stamina"),pace,"Есть" if str(p.get("has_development_plan","")).lower() in {"1","true"} else "—"))
    def _render_overview(self):
        if not hasattr(self,"over_text"): return
        top=sorted(self.roster,key=lambda p:safe_int(p.get("database_overall")),reverse=True)[:8]
        potentials=sorted(self.roster,key=lambda p:safe_int(p.get("potential")),reverse=True)[:8]
        lines=["КАРЬЕРА",f"Клуб: {self.meta.get('club','—')}",f"Дата: {self.meta.get('career_date','—')}",f"Трансферный бюджет: {fmt_money(self.meta.get('transfer_budget_eur'))}",f"Игроков: {len(self.roster)}", "",
               "ТОП ПО ОВР БД"]
        lines += [f"• {p.get('name')} — {p.get('database_overall')} (потенциал {p.get('potential')})" for p in top]
        lines += ["", "ТОП ПО ПОТЕНЦИАЛУ"]
        lines += [f"• {p.get('name')} — {p.get('potential')} (ОВР {p.get('database_overall')})" for p in potentials]
        lines += ["", "ПРЕДУПРЕЖДЕНИЯ", "• ОВР БД может отличаться от игрового ОВР при активном плане развития.", "• Атрибут stamina — базовая характеристика, не текущая усталость перед матчем.", "• На 01.07 нового сезона статистика может быть пустой до первых матчей."]
        self._set_text(self.over_text,"\n".join(lines))
    def import_youth_db(self):
        folder=Path(os.path.expandvars(self.folder.get())).expanduser()
        academy_path=folder/"WOLFSBURG_AI_YOUTH_ACADEMY.csv"
        pool_path=folder/"WOLFSBURG_AI_GENERATED_POOL.csv"
        scouts_path=folder/"WOLFSBURG_AI_SCOUTS.csv"
        missions_path=folder/"WOLFSBURG_AI_SCOUT_MISSIONS.csv"
        try:
            if not academy_path.exists():
                raise FileNotFoundError("Нет WOLFSBURG_AI_YOUTH_ACADEMY.csv. Запусти lua/youth_full_export.lua через F11 → Lua Engine.")
            academy_raw=read_csv(academy_path)
            pool=read_csv(pool_path)
            scouts=read_csv(scouts_path)
            missions=read_csv(missions_path)

            # The user's export contains placeholder rows (Player 0 / unresolved player IDs).
            # Only rows joined to a real youth player with a valid ID, position, OVR and potential are academy members.
            academy=[]
            for p in academy_raw:
                pid=safe_int(p.get("player_id"),0)
                name=(p.get("name") or "").strip()
                if pid < 280000 or not p.get("position") or name.startswith("Player "):
                    continue
                if not p.get("overall") or not p.get("potential"):
                    continue
                academy.append(p)

            self.academy_members=academy; self.scouts=scouts; self.missions=missions
            academy_prospects=[]
            for p in academy:
                pot=p.get("potential",""); ovr=p.get("overall","")
                academy_prospects.append({
                    "name":p.get("name",""),"position":p.get("position",""),
                    "age":p.get("age",""),"overall":ovr,"potential":pot,
                    "potential_min":pot,"potential_max":pot,
                    "player_id":p.get("player_id",""),"source":"Текущая академия",
                    "months_in_squad":p.get("months_in_squad",""),
                    "potential_variance":p.get("potential_variance",""),
                    "swing_low_potential":p.get("swing_low_potential",""),
                    "stamina":p.get("stamina",""),"acceleration":p.get("acceleration",""),
                    "sprintspeed":p.get("sprintspeed",""),"strength":p.get("strength","")
                })
            self.youth_ranked=rank_youth(academy_prospects)
            for i in self.youth_tree.get_children(): self.youth_tree.delete(i)
            for q in self.youth_ranked:
                gap=safe_int(q.get("potential"))-safe_int(q.get("overall"))
                age=q.get("age") if q.get("age") not in (None,"","nan") else "—"
                self.youth_tree.insert("","end",values=(q.get("name"),q.get("position"),age,q.get("overall"),q.get("potential"),gap,q.get("verdict")))

            # Generated pool is not an active scout report. Keep it explicitly separate and filter placeholders.
            self.generated_pool=[]
            academy_ids={str(p.get("player_id","")) for p in academy}
            pool_prospects=[]
            for p in pool:
                pid=safe_int(p.get("player_id"),0)
                name=(p.get("name") or "").strip()
                if pid < 280000 or str(pid) in academy_ids: continue
                if not p.get("position") or name.startswith("Player "): continue
                if not p.get("potential") or not p.get("overall"): continue
                pool_prospects.append(p)
            pool_prospects.sort(key=lambda p:(safe_int(p.get("potential")),safe_int(p.get("overall"))),reverse=True)
            self.generated_pool=pool_prospects
            for i in self.generated_tree.get_children(): self.generated_tree.delete(i)
            for q in pool_prospects[:40]:
                age=q.get("age") if q.get("age") not in (None,"","nan") else "—"
                team=q.get("team_name") or q.get("team_id") or "неизвестно"
                self.generated_tree.insert("","end",values=(q.get("name"),q.get("position"),age,q.get("overall"),q.get("potential"),team))

            active=sum(1 for s in scouts if str(s.get("on_mission","")).lower()=="yes")
            free=[s for s in scouts if str(s.get("on_mission","")).lower()!="yes"]
            scout_names=[f"{s.get('first_name','')} {s.get('last_name','')} (опыт {s.get('experience','?')}, знания {s.get('knowledge','?')})" for s in scouts]
            free_names=[f"{s.get('first_name','')} {s.get('last_name','')}".strip() for s in free]
            mission_by_id={str(m.get("scout_id","")):m for m in missions}
            scout_plan=[]
            for scout in scouts:
                sid=str(scout.get("scout_id",""))
                mission=mission_by_id.get(sid)
                status="На миссии" if mission else "Свободен — назначить в игре"
                scout_plan.append({"scout_id":sid,"name":(scout.get("first_name","")+" "+scout.get("last_name","")).strip(),
                    "experience":scout.get("experience",""),"knowledge":scout.get("knowledge",""),"state":scout.get("state",""),
                    "status":status,"returning_date_raw":(mission or {}).get("returning_date_raw",""),
                    "nationality_id_raw":(mission or {}).get("nationality_id_raw",""),"playertype_raw":(mission or {}).get("playertype_raw",""),
                    "duration_id_raw":(mission or {}).get("duration_id_raw","")})
            write_csv(folder/"WOLFSBURG_AI_SCOUT_ASSIGNMENT_PLAN.csv",scout_plan)
            shortlist=[]
            for q in self.youth_ranked:
                shortlist.append({"player_id":q.get("player_id"),"name":q.get("name"),"position":q.get("position"),
                    "overall":q.get("overall"),"potential_db":q.get("potential"),"growth_gap":safe_int(q.get("potential"))-safe_int(q.get("overall")),
                    "months_in_academy":q.get("months_in_squad"),"potential_variance_raw":q.get("potential_variance"),
                    "swing_low_potential_raw":q.get("swing_low_potential"),"recommendation":q.get("verdict")})
            write_csv(folder/"WOLFSBURG_AI_YOUTH_SHORTLIST.csv",shortlist)

            mission_notes=[]
            for m in missions:
                raw=str(m.get("returning_date_raw",""))
                date_label=raw
                if len(raw)==8 and raw.isdigit():
                    date_label=raw[6:8]+"."+raw[4:6]+"."+raw[0:4]
                mission_notes.append(f"{m.get('scout_name','Скаут')} — возврат {date_label}; коды типа/страны/срока: {m.get('playertype_raw','?')}/{m.get('nationality_id_raw','?')}/{m.get('duration_id_raw','?')}")
            self.scout_summary.configure(
                text=f"Скауты: {len(scouts)} • активные миссии: {len(missions)} • свободны: {', '.join(free_names) if free_names else 'нет'}. "
                     + "; ".join(scout_names) + ". " + "; ".join(mission_notes)
                     + ". Коды не переводятся без проверенной карты enum."
            )
            self.youth_note.configure(
                text=f"Распознано {len(academy)} игроков академии из {len(academy_raw)} строк таблицы. "
                     f"Возраст в этой выгрузке отсутствует; потенциал — DB-оценка, не гарантия. "
                     f"Пул остальных игроков DB ({len(pool_prospects)} строк) не подтверждён как активный отчёт скаута. "
                     "Подписание и отправка скаутов пока выполняются в игре после твоего подтверждения."
            )
            self.status.set(f"Молодёжка: академия {len(academy)} валидных игроков (из {len(academy_raw)} строк), скауты {len(scouts)}, миссии {len(missions)}, дополнительный пул DB {len(pool_prospects)} (не отчёт)")
            self.nb.select(self.tab_youth)
        except Exception as e:
            messagebox.showerror("Импорт молодёжной академии",str(e))

    def import_youth(self):
        p=filedialog.askopenfilename(filetypes=[("CSV отчёт","*.csv"),("Все файлы","*.*")],title="Выбери CSV отчёта молодёжного скаута")
        if not p:return
        try:
            self.prospects=read_csv(Path(p)); self.youth_ranked=rank_youth(self.prospects)
            for i in self.youth_tree.get_children(): self.youth_tree.delete(i)
            for q in self.youth_ranked:
                rang=f"{q.get('potential_min',q.get('potential','?'))}–{q.get('potential_max',q.get('potential','?'))}"
                self.youth_tree.insert("","end",values=(q.get("name","Без имени"),q.get("position","?"),q.get("age","?"),q.get("overall","?"),rang,q.get("potential_mid"),q.get("verdict")))
            self.status.set(f"Импортировано молодёжных кандидатов: {len(self.prospects)}")
            self.nb.select(self.tab_youth)
        except Exception as e: messagebox.showerror("Ошибка отчёта",str(e))
    def create_youth_template(self):
        p=filedialog.asksaveasfilename(defaultextension=".csv",initialfile="YOUTH_SCOUT_REPORT_TEMPLATE.csv",filetypes=[("CSV","*.csv")])
        if not p:return
        write_csv(Path(p),[{"name":"Example Prospect","position":"ST","age":16,"overall":58,"potential_min":72,"potential_max":88}],headers=["name","position","age","overall","potential_min","potential_max"])
        messagebox.showinfo("Шаблон","Шаблон создан. Заполни его данными из отчёта или используй после подключения прямого чтения молодёжных таблиц.")
    def export_youth_rank(self):
        if not self.youth_ranked: messagebox.showinfo("Нет данных","Сначала импортируй отчёт молодёжного скаута."); return
        p=filedialog.asksaveasfilename(defaultextension=".csv",initialfile="WOLFSBURG_AI_YOUTH_SHORTLIST.csv",filetypes=[("CSV","*.csv")])
        if p: write_csv(Path(p),self.youth_ranked); self.status.set("Список молодёжных кандидатов сохранён")
    def export_action_pack(self):
        if not self.roster: messagebox.showinfo("Нет состава","Сначала выполни экспорт из Live Editor."); return
        out=Path(self.folder.get())/"WOLFSBURG_AI_ACTION_PACK"; out.mkdir(parents=True,exist_ok=True)
        xi_rows=[]
        for i,p in enumerate(self.xi,1): xi_rows.append({"slot":i,"role":p.get("role_label"),"assigned_role":p.get("assigned_role"),"player_id":p.get("player_id"),"name":p.get("name"),"position":p.get("position"),"overall_db":p.get("database_overall"),"potential":p.get("potential"),"note":p.get("selection_note")})
        bench_rows=[]
        for i,p in enumerate(self.bench,1): bench_rows.append({"bench_slot":i,"role":p.get("bench_role"),"player_id":p.get("player_id"),"name":p.get("name"),"position":p.get("position"),"overall_db":p.get("database_overall"),"potential":p.get("potential")})
        write_csv(out/"MATCHDAY_XI_4-2-3-1.csv",xi_rows)
        write_csv(out/"MATCHDAY_BENCH.csv",bench_rows)
        write_csv(out/"DEVELOPMENT_RECOMMENDATIONS.csv",self.training)
        write_csv(out/"SCOUTING_DEPTH_PRIORITY.csv",scout_depth(self.roster))
        if self.youth_ranked: write_csv(out/"YOUTH_SHORTLIST.csv",self.youth_ranked)
        text=["WOLFSBURG AI MANAGER — ACTION PACK",f"Club: {self.meta.get('club','—')}",f"Career date: {self.meta.get('career_date','—')}","",
              "MATCHDAY XI (4-2-3-1)"]
        text += [f"{i}. {p.get('role_label')}: {p.get('name')} ({p.get('position')}, OVR DB {p.get('database_overall')}) — {p.get('selection_note')}" for i,p in enumerate(self.xi,1)]
        text += ["", "BENCH"]
        text += [f"{i}. {p.get('bench_role')}: {p.get('name')} ({p.get('position')}, OVR DB {p.get('database_overall')})" for i,p in enumerate(self.bench,1)]
        text += ["", "LIMITATIONS: this is a recommendation, not an applied in-game lineup. Verify injuries, suspensions, current fitness and match sharpness in FIFA before kickoff.",
                 "Training focus is an individual development recommendation, not an automatic selection of Training Day drills.",
                 "Transfers are deliberately not automated."]
        (out/"ACTION_PACK_README.txt").write_text("\n".join(text),encoding="utf-8")
        self.status.set(f"Пакет рекомендаций создан: {out}")
        messagebox.showinfo("Пакет готов",f"Состав, скамейка, развитие и скаутские приоритеты сохранены в:\n{out}")
    def copy_youth_probe(self):
        path=APP_DIR/"lua"/"youth_full_export.lua"
        try:
            data=path.read_text(encoding="utf-8")
            self.clipboard_clear(); self.clipboard_append(data); self.update()
            messagebox.showinfo("Скопировано","Полная Lua-выгрузка молодёжки скопирована. В FIFA 22: F11 → Lua Engine → вставить → Execute. Скрипт только читает данные.")
        except Exception as e: messagebox.showerror("Ошибка",str(e))
    def open_path(self,path):
        try: os.startfile(str(path))
        except AttributeError: webbrowser.open(path.as_uri())

if __name__ == "__main__":
    try: ManagerApp().mainloop()
    except Exception as exc:
        messagebox.showerror("Wolfsburg AI Manager",str(exc))
