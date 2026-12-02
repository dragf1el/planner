"""Stitch FC · Planner — versão Streamlit com sincronização (Supabase)."""
import calendar
import hashlib
import time
import uuid
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="Stitch FC · Planner", page_icon="⚽", layout="wide")

# ---------------------------------------------------------------- ligação
URL = st.secrets["SUPABASE_URL"].rstrip("/") + "/rest/v1/planner"
KEY = st.secrets["SUPABASE_SERVICE_KEY"]
HDR = {"apikey": KEY, "Content-Type": "application/json"}
if not KEY.startswith("sb_"):  # chaves novas (sb_secret_...) só usam o apikey
    HDR["Authorization"] = f"Bearer {KEY}"

if "xxxx" in URL or "a_tua" in KEY or not KEY.strip():
    st.error("Os Secrets ainda têm os valores de exemplo. Em Manage app > Settings > Secrets, "
             "cola o Project URL e a chave service_role verdadeiros do teu projeto Supabase.")
    st.stop()

RANKS = ["Reserva", "Titular", "Craque", "Capitão", "Lenda"]
AVATARS = ["👟", "⚽", "🥅", "👽", "🏆"]
MOODS = ["😄", "🙂", "😐", "😕", "😢"]
MONTHS = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
          "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
BADGES = [
    ("⚽", "Primeiro golo", lambda s: s["tasks"] >= 1),
    ("🔥", "Hat-trick (3 dias)", lambda s: s["streak"] >= 3),
    ("🥅", "7 jornadas seguidas", lambda s: s["streak"] >= 7),
    ("👟", "10 jogadas", lambda s: s["tasks"] >= 10),
    ("🏆", "50 jogadas", lambda s: s["tasks"] >= 50),
    ("🎯", "Primeiro objetivo", lambda s: s["goals"] >= 1),
    ("💖", "Objetivo pessoal", lambda s: s["pessoal"] >= 1),
    ("🎓", "Objetivo da faculdade", lambda s: s["faculdade"] >= 1),
    ("🧠", "Treino 7 dias", lambda s: s["habit_max"] >= 7),
    ("👑", "Capitão (nível 5)", lambda s: s["level"] >= 5),
]

st.markdown("""<style>
.hero{background:linear-gradient(135deg,#2a86f0,#0b3a8a);color:#fff;border-radius:22px;
 padding:16px 20px 20px;position:relative;overflow:hidden;box-shadow:0 6px 18px rgba(31,111,216,.35)}
.hero::after{content:"";position:absolute;left:0;right:0;bottom:0;height:6px;
 background:repeating-linear-gradient(90deg,#2bb673 0 24px,#25a566 24px 48px)}
.hero small{opacity:.85;letter-spacing:.08em;font-weight:700}
.hero .big{font-size:1.5rem;font-weight:800}
.hero .av{font-size:3rem;float:right}
div[data-testid="stCheckbox"] label p{font-size:1.02rem}
</style>""", unsafe_allow_html=True)


# ----------------------------------------------------------------- dados
def default_data():
    return {"xp": 0, "tasks": [], "goals": [], "mood": {},
            "habits": [{"id": uuid.uuid4().hex[:6], "name": n, "d": {}}
                       for n in ("Beber água 💧", "Estudar 1h 📚", "Exercício 🏃")]}


def default_att():
    """Controlo de faltas 2026/2027 (importado do ficheiro Controlo_Faltas_Faculdade-v3)."""
    ucs1 = [("Sistemas de Informação", "2ª e 4ª"), ("Sistemas Operativos", "3ª e 5ª"),
            ("Gestão de Projetos", "2ª e 5ª"), ("Análise e Desenho de Sistemas", "3ª e 6ª"),
            ("Cadeira 5 (1º Semestre)", "4ª e 6ª")]
    ucs2 = [(f"Cadeira {i} (2º Semestre)", dd) for i, dd in
            zip(range(1, 6), ["2ª e 4ª", "3ª e 5ª", "2ª e 5ª", "3ª e 6ª", "4ª e 6ª"])]
    hol = [("2026-10-05", "Implantação da República"), ("2026-12-01", "Restauração da Independência"),
           ("2026-12-08", "Imaculada Conceição"), ("2027-03-22", "Férias da Páscoa"),
           ("2027-03-23", "Férias da Páscoa"), ("2027-03-24", "Férias da Páscoa"),
           ("2027-03-25", "Férias da Páscoa"), ("2027-03-26", "Férias da Páscoa / Sexta-feira Santa"),
           ("2027-03-29", "Férias da Páscoa"), ("2027-05-03", "Queima das Fitas"),
           ("2027-05-04", "Queima das Fitas"), ("2027-05-05", "Queima das Fitas"),
           ("2027-05-06", "Queima das Fitas"), ("2027-05-07", "Queima das Fitas"),
           ("2027-05-27", "Corpo de Deus")]
    log = [("2026-10-12", "Sistemas de Informação", "Teórico-Prática", "Injustificada", "Atraso nos transportes — Rever slides Aula 4"),
           ("2026-10-20", "Sistemas Operativos", "Prática / Lab", "Justificada", "Consulta médica (comprovativo entregue)"),
           ("2026-11-05", "Gestão de Projetos", "Teórica", "Injustificada", "Preparação de entrega — Pedir apontamentos")]
    return {"hours_week": 4, "margin": 30,
            "sems": {"1º Semestre": {"start": "2026-09-15", "end": "2026-12-18"},
                     "2º Semestre": {"start": "2027-02-01", "end": "2027-05-29"}},
            "ucs": {"1º Semestre": [{"name": n, "days": dd} for n, dd in ucs1],
                    "2º Semestre": [{"name": n, "days": dd} for n, dd in ucs2]},
            "holidays": [{"date": a, "why": b} for a, b in hol],
            "log": [{"id": uuid.uuid4().hex[:8], "date": a, "sem": "1º Semestre", "uc": b, "hours": 2.0,
                     "type": c, "state": e, "why": f} for a, b, c, e, f in log]}


def load_remote(key):
    r = requests.get(URL, headers=HDR, params={"user_key": f"eq.{key}", "select": "data"}, timeout=10)
    if not r.ok:
        raise RuntimeError(f"Erro {r.status_code} do Supabase: {r.text[:300]}")
    rows = r.json()
    return rows[0]["data"] if rows else None


def save():
    try:
        r = requests.post(
            URL, headers={**HDR, "Prefer": "resolution=merge-duplicates"},
            params={"on_conflict": "user_key"},
            json={"user_key": st.session_state.key, "data": st.session_state.data,
                  "updated_at": datetime.now(timezone.utc).isoformat()}, timeout=10)
        r.raise_for_status()
        st.session_state.sync_ok = True
    except Exception:
        st.session_state.sync_ok = False


def reload_data():
    data = load_remote(st.session_state.key)
    if data:
        st.session_state.data = data
    st.session_state.ver += 1          # força os widgets a lerem os dados novos
    st.session_state.loaded_at = time.time()


def K(*parts):
    return "_".join(str(p) for p in parts) + f"_{st.session_state.ver}"


# ------------------------------------------------------------------ login
if "key" not in st.session_state:
    st.title("⚽ Stitch FC · Planner")
    st.caption("Usa o mesmo código secreto no PC, no tablet e no telemóvel para veres os mesmos dados.")
    code = st.text_input("Código secreto (mínimo 8 caracteres)", type="password")
    if st.button("Entrar", type="primary"):
        if len(code) < 8:
            st.error("O código tem de ter pelo menos 8 caracteres.")
        else:
            key = hashlib.sha256(("stitchfc:" + code).encode()).hexdigest()
            try:
                data = load_remote(key)
            except Exception as e:
                st.error("Não consegui ligar à base de dados. Verifica os «secrets» no Streamlit.")
                st.code(f"{type(e).__name__}: {e}")
                st.stop()
            st.session_state.update(key=key, data=data or default_data(), ver=0,
                                    loaded_at=time.time(), sync_ok=True)
            if not data:
                save()
            st.rerun()
    st.stop()

if time.time() - st.session_state.loaded_at > 30:   # apanha alterações de outros aparelhos
    try:
        reload_data()
    except Exception:
        st.session_state.sync_ok = False

d = st.session_state.data
if "att" not in d:
    d["att"] = default_att()
    save()


# --------------------------------------------------------------- lógica
def gain(n):
    before = d["xp"] // 100
    d["xp"] = max(0, d["xp"] + n)
    if n > 0 and d["xp"] // 100 > before:
        st.toast(f"🎉 Subiste de nível! Nível {d['xp'] // 100 + 1}")
    elif n > 0:
        st.toast(f"+{n} XP ✨")


def active_days():
    days = {t["on"] for t in d["tasks"] if t["done"] and t.get("on")}
    for h in d["habits"]:
        days |= {k for k, v in h["d"].items() if v}
    return days


def streak():
    days, cur, n = active_days(), date.today(), 0
    if cur.isoformat() not in days:
        cur = date.fromordinal(cur.toordinal() - 1)
    while cur.isoformat() in days:
        n += 1
        cur = date.fromordinal(cur.toordinal() - 1)
    return n


def stats():
    gd = [g for g in d["goals"] if g["done"]]
    return {"tasks": sum(t["done"] for t in d["tasks"]), "goals": len(gd),
            "pessoal": sum(g["type"] == "pessoal" for g in gd),
            "faculdade": sum(g["type"] == "faculdade" for g in gd),
            "streak": streak(), "level": d["xp"] // 100 + 1,
            "habit_max": max([sum(1 for v in h["d"].values() if v) for h in d["habits"]] + [0])}


def att_calc(sem):
    a = d["att"]
    p = a["sems"][sem]
    hol = [h["date"] for h in a["holidays"]]
    end = (date.fromisoformat(p["end"]) + timedelta(days=1)).isoformat()
    days = int(np.busday_count(p["start"], end, holidays=hol))
    planned = round(days / 5 * a["hours_week"], 1)
    mx = round(planned * a["margin"] / 100, 1)
    rows = []
    for uc in a["ucs"][sem]:
        mine = [l for l in a["log"] if l["sem"] == sem and l["uc"] == uc["name"]]
        inj = sum(l["hours"] for l in mine if l["state"] == "Injustificada")
        jus = sum(l["hours"] for l in mine if l["state"] == "Justificada")
        rem = round(mx - inj, 1)
        rows.append({"Unidade Curricular": uc["name"], "Aulas": uc["days"], "Horas previstas": planned,
                     "Máx. faltas (h)": mx, "Injustificadas (h)": inj, "Justificadas (h)": jus,
                     "Restantes (h)": rem, "Assiduidade": round((planned - inj) / planned * 100, 1) if planned else 100.0,
                     "Estado": "🔴 Reprovado por faltas" if rem < 0 else ("🟡 Atenção (≤ 2h)" if rem <= 2 else "🟢 Regular")})
    return days, planned, mx, rows


def cb_del_falta(fid):
    d["att"]["log"] = [x for x in d["att"]["log"] if x["id"] != fid]
    save()


def cb_habit(hid, day):
    h = next(x for x in d["habits"] if x["id"] == hid)
    if st.session_state[K("hb", hid, day)]:
        h["d"][day] = True
        gain(5)
    else:
        h["d"].pop(day, None)
        gain(-5)
    save()


def cb_task(tid):
    t = next(x for x in d["tasks"] if x["id"] == tid)
    t["done"] = st.session_state[K("tk", tid)]
    if t["done"]:
        t["on"] = date.today().isoformat()
        gain(10)
    else:
        t.pop("on", None)
        gain(-10)
    save()


def cb_goal(gid):
    g = next(x for x in d["goals"] if x["id"] == gid)
    g["done"] = st.session_state[K("gk", gid)]
    gain(50 if g["done"] else -50)
    save()


def cb_del_task(tid):
    t = next(x for x in d["tasks"] if x["id"] == tid)
    if t["done"]:
        gain(-10)
    d["tasks"] = [x for x in d["tasks"] if x["id"] != tid]
    save()


def cb_del_goal(gid):
    g = next(x for x in d["goals"] if x["id"] == gid)
    if g["done"]:
        gain(-50)
    d["goals"] = [x for x in d["goals"] if x["id"] != gid]
    save()


def cb_mood(day):
    d["mood"][day] = st.session_state[K("mood", day)]
    save()


# ------------------------------------------------------------------ topo
s = stats()
lvl = s["level"]
st.markdown(
    f"""<div class="hero"><span class="av">{AVATARS[min(lvl - 1, 4)]}</span>
    <small>⚽ STITCH FC · PLANNER</small>
    <div class="big">Nível {lvl} · {RANKS[min(lvl - 1, 4)]}</div>
    <div>🔥 {s['streak']} jornadas seguidas · {d['xp']} XP</div></div>""",
    unsafe_allow_html=True)
st.progress((d["xp"] % 100) / 100, text=f"{d['xp'] % 100} / 100 XP para o próximo nível")

with st.sidebar:
    st.write("☁️ Sincronizado" if st.session_state.sync_ok else "⚠️ Sem ligação à base de dados")
    if st.button("🔄 Atualizar dados"):
        reload_data()
        st.rerun()
    if st.button("Sair"):
        st.session_state.clear()
        st.rerun()

tab_hoje, tab_metas, tab_cal, tab_att, tab_conq = st.tabs(
    ["🏠 Hoje", "🥅 Metas", "📅 Calendário", "📚 Assiduidade", "🏆 Conquistas"])

# ------------------------------------------------------------------ Hoje
with tab_hoje:
    sel = st.date_input("Dia", value=date.today(), format="DD/MM/YYYY", key="sel").isoformat()
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("🏃 Treino diário (+5 XP)")
        for h in d["habits"]:
            st.checkbox(h["name"], value=bool(h["d"].get(sel)), key=K("hb", h["id"], sel),
                        on_change=cb_habit, args=(h["id"], sel))
        with st.form("f_hab", clear_on_submit=True):
            name = st.text_input("Novo treino", max_chars=40)
            if st.form_submit_button("Adicionar treino") and name.strip():
                d["habits"].append({"id": uuid.uuid4().hex[:6], "name": name.strip(), "d": {}})
                save()
                st.rerun()
        cur = d["mood"].get(sel)
        st.radio("Como me sinto?", MOODS, index=MOODS.index(cur) if cur in MOODS else None,
                 horizontal=True, key=K("mood", sel), on_change=cb_mood, args=(sel,))
    with c2:
        st.subheader("⚽ Jogadas do dia (+10 XP)")
        todays = [t for t in d["tasks"] if t["date"] == sel]
        if not todays:
            st.caption("Ainda sem jogadas. Marca a primeira!")
        for t in todays:
            a, b = st.columns([6, 1])
            a.checkbox(t["text"], value=t["done"], key=K("tk", t["id"]), on_change=cb_task, args=(t["id"],))
            b.button("🗑️", key=K("dt", t["id"]), on_click=cb_del_task, args=(t["id"],))
        with st.form("f_task", clear_on_submit=True):
            txt = st.text_input("Nova jogada", max_chars=80)
            if st.form_submit_button("Adicionar jogada") and txt.strip():
                d["tasks"].append({"id": uuid.uuid4().hex[:8], "text": txt.strip(), "date": sel, "done": False})
                save()
                st.rerun()

# ----------------------------------------------------------------- Metas
with tab_metas:
    kind = st.radio("Tipo", ["💖 Pessoais", "🎓 Faculdade"], horizontal=True, label_visibility="collapsed")
    gtype = "pessoal" if kind.startswith("💖") else "faculdade"
    goals = [g for g in d["goals"] if g["type"] == gtype]
    ndone = sum(g["done"] for g in goals)
    st.progress(ndone / len(goals) if goals else 0.0,
                text=f"{ndone} de {len(goals)} metas concluídas (+50 XP cada)")
    for g in goals:
        a, b = st.columns([8, 1])
        label = g["text"] + (f"  ·  até {datetime.fromisoformat(g['by']).strftime('%d/%m/%Y')}" if g.get("by") else "")
        a.checkbox(label, value=g["done"], key=K("gk", g["id"]), on_change=cb_goal, args=(g["id"],))
        b.button("🗑️", key=K("dg", g["id"]), on_click=cb_del_goal, args=(g["id"],))
    with st.form("f_goal", clear_on_submit=True):
        gtxt = st.text_input("Nova meta " + ("pessoal" if gtype == "pessoal" else "da faculdade"), max_chars=100)
        by = st.date_input("Prazo (opcional)", value=None, format="DD/MM/YYYY")
        if st.form_submit_button("Adicionar meta") and gtxt.strip():
            d["goals"].append({"id": uuid.uuid4().hex[:8], "text": gtxt.strip(), "type": gtype,
                               "done": False, "by": by.isoformat() if by else ""})
            save()
            st.rerun()

# ------------------------------------------------------------ Calendário
with tab_cal:
    today = date.today()
    c1, c2 = st.columns(2)
    year = c1.selectbox("Ano", list(range(today.year - 1, today.year + 4)), index=1)
    month = c2.selectbox("Mês", list(range(1, 13)), index=today.month - 1, format_func=lambda i: MONTHS[i - 1])
    has = {t["date"] for t in d["tasks"]}
    rows = ["| Seg | Ter | Qua | Qui | Sex | Sáb | Dom |", "|:-:|:-:|:-:|:-:|:-:|:-:|:-:|"]
    for week in calendar.monthcalendar(year, month):
        cells = []
        for n in week:
            if n == 0:
                cells.append("")
                continue
            iso = date(year, month, n).isoformat()
            txt = f"**{n}**" if iso == today.isoformat() else str(n)
            cells.append(txt + (" •" if iso in has else ""))
        rows.append("| " + " | ".join(cells) + " |")
    st.markdown("\n".join(rows))
    st.caption("• = dia com jogadas. Para adicionar ou ver, escolhe o dia no separador «Hoje».")
    month_tasks = sorted((t for t in d["tasks"] if t["date"].startswith(f"{year}-{month:02d}")),
                         key=lambda t: t["date"])
    for t in month_tasks:
        st.write(("✅ " if t["done"] else "⬜ ") + datetime.fromisoformat(t["date"]).strftime("%d/%m") + " — " + t["text"])

# ----------------------------------------------------------- Assiduidade
with tab_att:
    a = d["att"]
    sem = st.radio("Semestre", list(a["sems"]), horizontal=True, key="att_sem")
    days, planned, mx, rows = att_calc(sem)
    m = st.columns(4)
    m[0].metric("Dias letivos", days)
    m[1].metric("Semanas equivalentes", round(days / 5, 1))
    m[2].metric("Horas previstas por UC", planned)
    m[3].metric(f"Máx. faltas por UC ({a['margin']}%)", f"{mx} h")
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", column_config={
        "Assiduidade": st.column_config.ProgressColumn("Assiduidade", min_value=0, max_value=100, format="%.0f%%")})
    for r in rows:
        if r["Estado"].startswith("🔴"):
            st.error(f"{r['Unidade Curricular']}: passaste o limite de faltas.")
        elif r["Estado"].startswith("🟡"):
            st.warning(f"{r['Unidade Curricular']}: só te restam {r['Restantes (h)']} h de faltas.")

    st.subheader("➕ Registar falta")
    with st.form("f_falta", clear_on_submit=True):
        f1, f2, f3 = st.columns(3)
        fd = f1.date_input("Data", value=date.today(), format="DD/MM/YYYY")
        fuc = f2.selectbox("Unidade curricular", [u["name"] for u in a["ucs"][sem]])
        fh = f3.number_input("Duração (h)", min_value=0.5, max_value=8.0, value=2.0, step=0.5)
        g1, g2 = st.columns(2)
        ft = g1.selectbox("Tipo de aula", ["Teórica", "Teórico-Prática", "Prática / Lab", "Seminário"])
        fs = g2.selectbox("Estado", ["Injustificada", "Justificada"])
        fw = st.text_input("Motivo / matéria a recuperar", max_chars=120)
        if st.form_submit_button("Registar falta"):
            a["log"].append({"id": uuid.uuid4().hex[:8], "date": fd.isoformat(), "sem": sem, "uc": fuc,
                             "hours": float(fh), "type": ft, "state": fs, "why": fw.strip()})
            save()
            st.rerun()

    st.subheader("📋 Registo de faltas")
    mine = sorted((l for l in a["log"] if l["sem"] == sem), key=lambda l: l["date"], reverse=True)
    if not mine:
        st.caption("Sem faltas registadas neste semestre. Assim é que é!")
    for l in mine:
        c = st.columns([1.2, 3, 0.8, 1.6, 1.6, 4, 0.6])
        c[0].write(datetime.fromisoformat(l["date"]).strftime("%d/%m/%Y"))
        c[1].write(l["uc"])
        c[2].write(f"{l['hours']:g} h")
        c[3].write(l["type"])
        c[4].write(("🔴 " if l["state"] == "Injustificada" else "🟢 ") + l["state"])
        c[5].write(l["why"])
        c[6].button("🗑️", key=K("dl", l["id"]), on_click=cb_del_falta, args=(l["id"],))

    with st.expander("⚙️ Configurar semestre, UCs e feriados"):
        k1, k2 = st.columns(2)
        hw = k1.number_input("Horas por semana e por UC", 1.0, 20.0, float(a["hours_week"]), 0.5, key=K("hw"))
        mg = k2.number_input("Margem de faltas (%)", 1, 100, int(a["margin"]), key=K("mg"))
        p = a["sems"][sem]
        k3, k4 = st.columns(2)
        sd = k3.date_input("Início do semestre", date.fromisoformat(p["start"]), format="DD/MM/YYYY", key=K("sd", sem))
        ed = k4.date_input("Fim do semestre", date.fromisoformat(p["end"]), format="DD/MM/YYYY", key=K("ed", sem))
        st.caption("Unidades curriculares deste semestre")
        ucs = st.data_editor(pd.DataFrame(a["ucs"][sem]).rename(columns={"name": "Unidade Curricular", "days": "Dias das aulas"}),
                             num_rows="dynamic", hide_index=True, width="stretch", key=K("ucs", sem))
        st.caption("Feriados e pausas (dias úteis descontados)")
        hol = st.data_editor(pd.DataFrame([{"Data": date.fromisoformat(h["date"]), "Motivo": h["why"]} for h in a["holidays"]]),
                             num_rows="dynamic", hide_index=True, width="stretch", key=K("hol"),
                             column_config={"Data": st.column_config.DateColumn("Data", format="DD/MM/YYYY")})
        if st.button("Guardar configuração", type="primary"):
            a["hours_week"], a["margin"] = hw, mg
            a["sems"][sem] = {"start": sd.isoformat(), "end": ed.isoformat()}
            a["ucs"][sem] = [{"name": str(r["Unidade Curricular"]).strip(), "days": str(r["Dias das aulas"]) if pd.notna(r["Dias das aulas"]) else ""}
                             for _, r in ucs.iterrows() if pd.notna(r["Unidade Curricular"]) and str(r["Unidade Curricular"]).strip()]
            a["holidays"] = [{"date": pd.Timestamp(r["Data"]).date().isoformat(), "why": str(r["Motivo"]) if pd.notna(r["Motivo"]) else ""}
                             for _, r in hol.iterrows() if pd.notna(r["Data"])]
            save()
            st.session_state.ver += 1
            st.rerun()

# ------------------------------------------------------------ Conquistas
with tab_conq:
    m = st.columns(4)
    m[0].metric("Nível", s["level"])
    m[1].metric("XP total", d["xp"])
    m[2].metric("🔥 Jornadas seguidas", s["streak"])
    m[3].metric("Jogadas feitas", s["tasks"])
    st.subheader("🏅 Conquistas")
    cols = st.columns(5)
    for i, (emoji, name, rule) in enumerate(BADGES):
        ok = rule(s)
        cols[i % 5].markdown(f"<div style='text-align:center;{'' if ok else 'filter:grayscale(1);opacity:.4'}'>"
                             f"<div style='font-size:2.2rem'>{emoji}</div><small>{name}</small></div>",
                             unsafe_allow_html=True)
