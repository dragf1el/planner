"""Saúde: água e medicação."""

import datetime as dt
import re

import pandas as pd
import streamlit as st

from pessoal import (
    BD,
    XP_AGUA,
    XP_MEDICACAO,
    _gravar_config,
    _ler_config,
    data_hoje,
    ganhar_xp,
)

META_PADRAO = 2000
HORA_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


# ---------------------------------------------------------------------------
# Água
# ---------------------------------------------------------------------------
def meta_agua(db: BD) -> int:
    valor = _ler_config(db, "meta_agua_ml")
    return int(valor) if valor.isdigit() and int(valor) > 0 else META_PADRAO


def agua_hoje(db: BD) -> int:
    linhas = db.query("SELECT COALESCE(SUM(ml), 0) AS n FROM agua WHERE dia = ?", (data_hoje().isoformat(),))
    return int(linhas[0]["n"]) if linhas else 0


def _xp_liquido_hoje(db: BD, motivo: str) -> int:
    linhas = db.query(
        "SELECT COALESCE(SUM(pontos), 0) AS n FROM xp_log WHERE dia = ? AND motivo = ?",
        (data_hoje().isoformat(), motivo),
    )
    return int(linhas[0]["n"]) if linhas else 0


def _sincronizar(db: BD, motivo: str, cumprido: bool, pontos: int) -> None:
    """Dá o XP uma vez por dia quando o objetivo está cumprido e retira-o se deixar de estar."""
    liquido = _xp_liquido_hoje(db, motivo)
    if cumprido and liquido <= 0:
        ganhar_xp(db, motivo, pontos)
    elif not cumprido and liquido > 0:
        ganhar_xp(db, motivo, -pontos)


def sincronizar_tudo(db: BD) -> None:
    _sincronizar(db, "agua", agua_hoje(db) >= meta_agua(db), XP_AGUA)
    doses, tomadas = _doses_hoje(db)
    if doses:
        _sincronizar(db, "medicacao", tomadas >= doses, XP_MEDICACAO)
    else:
        _sincronizar(db, "medicacao", False, XP_MEDICACAO)


def _copo_svg(pct: float) -> str:
    p = max(0.0, min(1.0, pct))
    y = 164 - 148 * p
    return (
        '<svg viewBox="0 0 180 180" xmlns="http://www.w3.org/2000/svg">'
        '<defs><clipPath id="agc"><circle cx="90" cy="90" r="76"/></clipPath>'
        '<linearGradient id="agg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#9ccbff"/>'
        '<stop offset="1" stop-color="#2f6fe4"/></linearGradient></defs>'
        '<circle cx="90" cy="90" r="82" fill="rgba(255,255,255,.55)" stroke="#fff" stroke-width="4"/>'
        '<g clip-path="url(#agc)">'
        f'<path class="onda" d="M-90,{y:.1f} Q-67.5,{y - 8:.1f} -45,{y:.1f} T0,{y:.1f} T45,{y:.1f} T90,{y:.1f} '
        f'T135,{y:.1f} T180,{y:.1f} T225,{y:.1f} V190 H-90 Z" fill="url(#agg)"/></g>'
        '<ellipse cx="62" cy="52" rx="20" ry="9" fill="rgba(255,255,255,.55)" transform="rotate(-30 62 52)"/>'
        f'<text x="90" y="100" text-anchor="middle" font-size="34" font-weight="700" font-family="Fredoka, sans-serif" '
        f'fill="{"#ffffff" if p > .55 else "#12305f"}">{round(p * 100)}%</text></svg>'
    )


def _beber(db: BD, ml: int) -> None:
    db.exec("INSERT INTO agua (dia, ml) VALUES (?, ?)", (data_hoje().isoformat(), int(ml)))


def _desfazer(db: BD) -> None:
    ultimo = db.query("SELECT id FROM agua WHERE dia = ? ORDER BY id DESC LIMIT 1", (data_hoje().isoformat(),))
    if ultimo:
        db.exec("DELETE FROM agua WHERE id = ?", (ultimo[0]["id"],))


def tab_agua(get_connection, ph: str) -> None:
    db = BD(get_connection, ph)
    st.subheader("💧 Beber água")
    meta, total = meta_agua(db), agua_hoje(db)

    esq, dir_ = st.columns([1, 1.2])
    with esq:
        st.markdown(
            f'<div class="gcard agua"><div class="copo">{_copo_svg(total / meta)}</div>'
            f'<div class="grande">{total} / {meta} ml</div>'
            f'<div class="sub">{"🎉 Meta de hoje cumprida!" if total >= meta else f"Faltam {meta - total} ml"}</div></div>',
            unsafe_allow_html=True,
        )
    with dir_:
        st.markdown("**Registar**")
        colunas = st.columns(4)
        for col, ml in zip(colunas, (150, 250, 500, 1000)):
            col.button(f"+{ml}", key=f"agua_{ml}", on_click=_beber, args=(db, ml), width="stretch")
        outro = st.number_input("Outra quantidade (ml)", min_value=0, max_value=3000, step=50, value=0, key="agua_outro")
        if st.button("Adicionar quantidade", key="agua_add", width="stretch"):
            if outro > 0:
                _beber(db, outro)
                st.rerun()
        st.button("↩️ Desfazer o último registo", key="agua_undo", on_click=_desfazer, args=(db,), width="stretch")

    hoje = data_hoje()
    dias = [hoje - dt.timedelta(days=i) for i in range(6, -1, -1)]
    linhas = db.query("SELECT dia, SUM(ml) AS n FROM agua WHERE dia >= ? GROUP BY dia", (dias[0].isoformat(),))
    por_dia = {l["dia"]: int(l["n"]) for l in linhas}
    serie = pd.Series({d.strftime("%d/%m"): por_dia.get(d.isoformat(), 0) for d in dias}, name="ml")
    st.markdown("**Últimos 7 dias**")
    st.bar_chart(serie)

    with st.expander("⚙️ Meta diária"):
        with st.form("meta_agua_form"):
            nova = st.number_input("Meta por dia (ml)", min_value=500, max_value=6000, step=100, value=meta)
            if st.form_submit_button("Guardar meta", width="stretch"):
                _gravar_config(db, "meta_agua_ml", str(int(nova)))
                st.rerun()


# ---------------------------------------------------------------------------
# Medicação
# ---------------------------------------------------------------------------
def _horas_de(med) -> list[str]:
    return [h for h in (med["horas"] or "").split(",") if h]


def _doses_hoje(db: BD) -> tuple[int, int]:
    meds = db.query("SELECT id, horas FROM medicamentos WHERE ativo = 1")
    doses = sum(len(_horas_de(m)) for m in meds)
    tomas = db.query("SELECT COUNT(*) AS n FROM tomas WHERE dia = ?", (data_hoje().isoformat(),))
    return doses, min(int(tomas[0]["n"]) if tomas else 0, doses)


def _normalizar_horas(texto: str) -> list[str] | None:
    partes = [p for p in re.split(r"[,;\s]+", texto.strip()) if p]
    horas = []
    for p in partes:
        m = HORA_RE.match(p)
        if not m:
            return None
        horas.append(f"{int(m.group(1)):02d}:{m.group(2)}")
    return sorted(set(horas)) or None


def _cb_toma(db: BD, med_id: int, hora: str, chave: str) -> None:
    dia = data_hoje().isoformat()
    db.exec("DELETE FROM tomas WHERE med_id = ? AND dia = ? AND hora = ?", (med_id, dia, hora))
    if st.session_state[chave]:
        db.exec("INSERT INTO tomas (med_id, dia, hora) VALUES (?, ?, ?)", (med_id, dia, hora))


def tab_medicacao(get_connection, ph: str) -> None:
    db = BD(get_connection, ph)
    st.subheader("💊 Medicação")
    st.caption("Lembrete pessoal. Segue sempre as indicações do teu médico ou farmacêutico.")
    meds = db.query("SELECT * FROM medicamentos WHERE ativo = 1 ORDER BY nome")
    hoje = data_hoje().isoformat()
    tomas = {(t["med_id"], t["hora"]) for t in db.query("SELECT med_id, hora FROM tomas WHERE dia = ?", (hoje,))}

    doses = sorted(((h, m) for m in meds for h in _horas_de(m)), key=lambda x: (x[0], x[1]["nome"]))
    if doses:
        feitas = sum(1 for h, m in doses if (m["id"], h) in tomas)
        st.progress(feitas / len(doses), text=f"Hoje: {feitas} de {len(doses)} tomas")
        for hora, m in doses:
            chave = f"toma_{hoje}_{m['id']}_{hora.replace(':', '')}"
            dose = f" ({m['dose']})" if m["dose"] else ""
            st.checkbox(
                f"**{hora}** · {m['nome']}{dose}",
                value=(m["id"], hora) in tomas,
                key=chave,
                on_change=_cb_toma,
                args=(db, m["id"], hora, chave),
            )
        ultimos = [(data_hoje() - dt.timedelta(days=i)).isoformat() for i in range(7)]
        n = db.query("SELECT COUNT(*) AS n FROM tomas WHERE dia >= ?", (ultimos[-1],))
        total_7 = int(n[0]["n"]) if n else 0
        st.caption(f"Últimos 7 dias: {total_7} tomas registadas (o plano atual tem {len(doses) * 7}).")
    else:
        st.info("Ainda não tens medicação no plano.")

    with st.expander("➕ Adicionar medicamento", expanded=not meds):
        with st.form("med_novo", clear_on_submit=True):
            nome = st.text_input("Nome")
            dose = st.text_input("Dose (opcional)", placeholder="Ex.: 1 comprimido")
            horas = st.text_input("Horas das tomas", placeholder="Ex.: 08:00, 20:00")
            if st.form_submit_button("Guardar", width="stretch"):
                lista = _normalizar_horas(horas)
                if not nome.strip():
                    st.error("Escreve o nome.")
                elif lista is None:
                    st.error("Escreve as horas no formato 08:00, 20:00.")
                else:
                    db.exec(
                        "INSERT INTO medicamentos (nome, dose, horas) VALUES (?, ?, ?)",
                        (nome.strip(), dose.strip(), ",".join(lista)),
                    )
                    st.rerun()

    if meds:
        with st.expander("🗑️ Remover medicamento"):
            rotulos = {m["id"]: f"{m['nome']} ({', '.join(_horas_de(m))})" for m in meds}
            escolha = st.selectbox("Medicamento", list(rotulos.keys()), format_func=lambda i: rotulos[i], key="med_rem_sel")
            if st.button("Remover", key="med_rem_btn"):
                db.exec("DELETE FROM tomas WHERE med_id = ?", (escolha,))
                db.exec("DELETE FROM medicamentos WHERE id = ?", (escolha,))
                st.rerun()
