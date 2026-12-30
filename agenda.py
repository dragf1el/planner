"""Planeamento: semana (horário, feriados e eventos), ano com grelha de pontos e aniversários."""

import calendar as cal_std
import datetime as dt
import html

import streamlit as st

import calendario
from calendario import DIAS_CURTOS, DIAS_SEMANA, MESES
from pessoal import BD, _bloco_remover, _data_pt, data_hoje

TIPOS_EVENTO = ["Feriado", "Teste/Exame", "Evento"]


def _esc(x) -> str:
    return html.escape(str(x or ""))


def _data(iso: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(iso)
    except (TypeError, ValueError):
        return None


def feriados_com_nome(db: BD, anos) -> dict[dt.date, str]:
    """Feriados nacionais e os marcados como «Feriado» (por exemplo o municipal)."""
    out: dict[dt.date, str] = {}
    for ano in anos:
        out.update(calendario.feriados_pt(ano))
    for e in db.query("SELECT dia, titulo FROM eventos WHERE tipo = ?", ("Feriado",)):
        d = _data(e["dia"])
        if d:
            out[d] = e["titulo"]
    return out


# ---------------------------------------------------------------------------
# Semana
# ---------------------------------------------------------------------------
def _mudar_semana(delta: int | None) -> None:
    st.session_state["sem_off"] = 0 if delta is None else st.session_state.get("sem_off", 0) + delta


def tab_semana(get_connection, ph: str) -> None:
    db = BD(get_connection, ph)
    st.subheader("📅 Planeamento semanal")
    hoje = data_hoje()
    off = st.session_state.get("sem_off", 0)
    segunda = hoje - dt.timedelta(days=hoje.weekday()) + dt.timedelta(weeks=off)
    domingo = segunda + dt.timedelta(days=6)

    c1, c2, c3 = st.columns(3)
    c1.button("◀ Anterior", key="sem_ant", on_click=_mudar_semana, args=(-1,), width="stretch")
    c2.button("Hoje", key="sem_hoje", on_click=_mudar_semana, args=(None,), width="stretch")
    c3.button("Seguinte ▶", key="sem_seg", on_click=_mudar_semana, args=(1,), width="stretch")
    st.markdown(
        f'<div class="semana-titulo">{segunda.day} {MESES[segunda.month - 1][:3]} – '
        f'{domingo.day} {MESES[domingo.month - 1][:3]} {domingo.year}</div>',
        unsafe_allow_html=True,
    )

    horario = db.query("SELECT * FROM horario ORDER BY inicio, id")
    eventos = db.query("SELECT * FROM eventos ORDER BY dia, id")
    aniversarios = db.query("SELECT * FROM aniversarios")
    objetivos = db.query("SELECT texto, prazo FROM objetivos WHERE concluido = 0 AND prazo <> ''")
    treino = db.query("SELECT dia, exercicio FROM treino_itens ORDER BY id")
    feriados = feriados_com_nome(db, {segunda.year, domingo.year})

    cartas = []
    for i in range(7):
        d = segunda + dt.timedelta(days=i)
        iso = d.isoformat()
        feriado = feriados.get(d)
        classes = "dia" + (" hoje" if d == hoje else "") + (" feriado" if feriado else "")
        itens = []
        if feriado:
            itens.append(f'<div class="tag feriado-tag">🎉 {_esc(feriado)}</div>')
        for a in aniversarios:
            if (a["dia"], a["mes"]) == (d.day, d.month):
                itens.append(f'<div class="tag aniv-tag">🎂 {_esc(a["nome"])}</div>')
        for e in eventos:
            if e["dia"] == iso and e["tipo"] != "Feriado":
                icone = "📝" if e["tipo"] == "Teste/Exame" else "📌"
                itens.append(f'<div class="tag evento-tag">{icone} {_esc(e["titulo"])}</div>')
        for o in objetivos:
            if o["prazo"] == iso:
                itens.append(f'<div class="tag prazo-tag">🎯 Prazo: {_esc(o["texto"])}</div>')
        for h in horario:
            if h["dia"] == i:
                local = f' <small>· {_esc(h["local"])}</small>' if h["local"] else ""
                riscado = " riscado" if feriado else ""
                itens.append(
                    f'<div class="aula{riscado}"><span class="hora">{_esc(h["inicio"])}–{_esc(h["fim"])}</span> '
                    f'{_esc(h["titulo"])}{local}</div>'
                )
        for t in treino:
            if t["dia"] == i:
                itens.append(f'<div class="tag treino-tag">💪 {_esc(t["exercicio"])}</div>')
        if not itens:
            itens.append('<div class="vazio">Livre ✨</div>')
        cartas.append(
            f'<div class="{classes}"><div class="dia-topo"><b>{DIAS_CURTOS[i]}</b><span>{d.day}</span></div>'
            + "".join(itens)
            + "</div>"
        )
    st.markdown(f'<div class="semana">{"".join(cartas)}</div>', unsafe_allow_html=True)

    ucs = db.query("SELECT id, nome FROM ucs ORDER BY nome")
    with st.expander("🕘 Horário de aulas", expanded=not horario):
        with st.form("horario_novo", clear_on_submit=True):
            dia = st.selectbox("Dia da semana", list(range(7)), format_func=lambda i: DIAS_SEMANA[i])
            col1, col2 = st.columns(2)
            inicio = col1.time_input("Início", value=dt.time(9, 0), step=900)
            fim = col2.time_input("Fim", value=dt.time(10, 0), step=900)
            nomes_uc = {0: "(sem UC)"} | {u["id"]: u["nome"] for u in ucs}
            uc_id = st.selectbox("Unidade curricular", list(nomes_uc.keys()), format_func=lambda i: nomes_uc[i])
            titulo = st.text_input("Título (se vazio, usa o nome da UC)")
            local = st.text_input("Sala ou local (opcional)")
            if st.form_submit_button("Adicionar ao horário", width="stretch"):
                nome = titulo.strip() or (nomes_uc[uc_id] if uc_id else "")
                if not nome:
                    st.error("Escolhe uma UC ou escreve um título.")
                elif fim <= inicio:
                    st.error("A hora de fim tem de ser depois da de início.")
                else:
                    db.exec(
                        "INSERT INTO horario (dia, inicio, fim, titulo, local, uc_id) VALUES (?, ?, ?, ?, ?, ?)",
                        (dia, inicio.strftime("%H:%M"), fim.strftime("%H:%M"), nome, local.strip(), uc_id or None),
                    )
                    st.rerun()
        if not ucs:
            st.caption("Dica: adiciona primeiro as UCs na página Faculdade para as poderes ligar ao horário.")
        _bloco_remover(
            db, "horario", sorted(horario, key=lambda h: (h["dia"], h["inicio"])),
            lambda h: f"{DIAS_CURTOS[h['dia']]} {h['inicio']}–{h['fim']} · {h['titulo']}", "horario",
        )

    with st.expander("📌 Feriados extra, testes e eventos"):
        st.caption("Os feriados nacionais já estão incluídos. Marca aqui o feriado municipal, testes, exames, etc.")
        with st.form("evento_novo", clear_on_submit=True):
            d_ev = st.date_input("Data", value=hoje, format="DD/MM/YYYY")
            t_ev = st.text_input("Título")
            tipo = st.selectbox("Tipo", TIPOS_EVENTO)
            if st.form_submit_button("Adicionar", width="stretch"):
                if t_ev.strip():
                    db.exec(
                        "INSERT INTO eventos (dia, titulo, tipo) VALUES (?, ?, ?)",
                        (d_ev.isoformat(), t_ev.strip(), tipo),
                    )
                    st.rerun()
                else:
                    st.error("Escreve o título.")
        _bloco_remover(db, "eventos", eventos, lambda e: f"{_data_pt(e['dia'])} · {e['tipo']} · {e['titulo']}", "eventos")


# ---------------------------------------------------------------------------
# Ano (grelha de pontos)
# ---------------------------------------------------------------------------
def _grelha_svg(ano: int, hoje: dt.date, marcas: dict[dt.date, tuple[str, str]]) -> str:
    inicio, fim = dt.date(ano, 1, 1), dt.date(ano, 12, 31)
    primeiro = inicio - dt.timedelta(days=inicio.weekday())
    passo, mx, my = 16, 10, 26
    semanas = (fim - primeiro).days // 7 + 1
    largura, altura = mx * 2 + semanas * passo, my + 7 * passo + 6
    partes = []
    for m in range(1, 13):
        col = (dt.date(ano, m, 1) - primeiro).days // 7
        partes.append(
            f'<text x="{mx + col * passo}" y="15" font-size="11" font-weight="700" fill="#5a7bb8">{MESES[m - 1][:3]}</text>'
        )
    d = inicio
    while d <= fim:
        col, linha = (d - primeiro).days // 7, d.weekday()
        cx, cy = mx + col * passo + passo / 2, my + linha * passo + passo / 2
        tipo, dica = marcas.get(d, ("", ""))
        if tipo:
            cls = f"pt-{tipo}"
        elif d == hoje:
            cls = "pt-hoje"
        elif d < hoje:
            cls = "pt-passado"
        else:
            cls = "pt-futuro"
        if d == hoje and tipo:
            cls += " pt-hoje-borda"
        titulo = calendario.data_longa(d) + (f" · {dica}" if dica else "")
        partes.append(f'<circle class="{cls}" cx="{cx}" cy="{cy}" r="5.6"><title>{_esc(titulo)}</title></circle>')
        d += dt.timedelta(days=1)
    return f'<svg viewBox="0 0 {largura} {altura}" xmlns="http://www.w3.org/2000/svg">{"".join(partes)}</svg>'


def tab_ano(get_connection, ph: str) -> None:
    db = BD(get_connection, ph)
    hoje = data_hoje()
    anos = list(range(hoje.year - 1, hoje.year + 3))
    padrao = 2027 if hoje.year <= 2027 else hoje.year
    ano = st.selectbox("Ano", anos, index=anos.index(padrao), label_visibility="collapsed")

    marcas: dict[dt.date, tuple[str, str]] = {}
    proximos: list[tuple[dt.date, str]] = []

    def marcar(d: dt.date, tipo: str, texto: str, rotulo: str) -> None:
        if d.year != ano:
            return
        if d not in marcas or tipo == "prazo" or (tipo == "aniv" and marcas[d][0] != "prazo"):
            marcas[d] = (tipo, texto)
        proximos.append((d, rotulo))

    for d, nome in feriados_com_nome(db, {ano}).items():
        marcar(d, "feriado", nome, f"🎉 {nome}")
    for a in db.query("SELECT nome, dia, mes FROM aniversarios"):
        try:
            marcar(dt.date(ano, a["mes"], a["dia"]), "aniv", f"Aniversário de {a['nome']}", f"🎂 {a['nome']}")
        except ValueError:
            pass
    for o in db.query("SELECT texto, prazo FROM objetivos WHERE concluido = 0 AND prazo <> ''"):
        d = _data(o["prazo"])
        if d:
            marcar(d, "prazo", f"Prazo: {o['texto']}", f"🎯 {o['texto']}")
    for e in db.query("SELECT dia, titulo, tipo FROM eventos WHERE tipo <> ?", ("Feriado",)):
        d = _data(e["dia"])
        if d:
            marcar(d, "evento", e["titulo"], f"{'📝' if e['tipo'] == 'Teste/Exame' else '📌'} {e['titulo']}")

    total = 366 if cal_std.isleap(ano) else 365
    if hoje.year < ano:
        passados = 0
    elif hoje.year > ano:
        passados = total
    else:
        passados = (hoje - dt.date(ano, 1, 1)).days + 1
    restantes = total - passados

    st.markdown(
        '<div class="ano-topo"><div class="orbe"></div>'
        f'<div><div class="ano-gigante">{ano}</div>'
        f'<div class="sub">{restantes} dias por viver neste ano · {passados} já passaram</div></div></div>',
        unsafe_allow_html=True,
    )
    pct = 100 * passados / total
    st.markdown(
        f'<div class="gcard"><div class="roda"><div class="xp-barra"><div class="xp-enche" style="width:{pct:.0f}%"></div></div>'
        f'<div class="xp-texto">{pct:.0f}% do ano</div></div>'
        f'<div class="grelha-ano">{_grelha_svg(ano, hoje, marcas)}</div>'
        '<div class="legenda-ano"><span><i class="pt-passado"></i>passado</span><span><i class="pt-futuro"></i>futuro</span>'
        '<span><i class="pt-hoje"></i>hoje</span><span><i class="pt-feriado"></i>feriado</span>'
        '<span><i class="pt-aniv"></i>aniversário</span><span><i class="pt-prazo"></i>prazo</span>'
        '<span><i class="pt-evento"></i>teste/evento</span></div></div>',
        unsafe_allow_html=True,
    )

    futuros = sorted((d, r) for d, r in proximos if d >= hoje)[:8]
    if futuros:
        linhas = "".join(
            f'<div class="hist"><span>{_esc(r)}</span><b>{calendario.data_longa(d)}</b></div>' for d, r in futuros
        )
        st.markdown(f'<div class="gcard"><h4>Próximos marcos</h4>{linhas}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Aniversários
# ---------------------------------------------------------------------------
def tab_aniversarios(get_connection, ph: str) -> None:
    db = BD(get_connection, ph)
    st.subheader("🎂 Aniversários")
    hoje = data_hoje()
    pessoas = db.query("SELECT * FROM aniversarios")

    with st.expander("➕ Novo aniversário", expanded=not pessoas):
        with st.form("aniv_novo", clear_on_submit=True):
            nome = st.text_input("Nome")
            data = st.date_input(
                "Data de nascimento",
                value=dt.date(2000, 1, 1), min_value=dt.date(1920, 1, 1), max_value=hoje, format="DD/MM/YYYY",
            )
            sem_ano = st.checkbox("Não sei o ano (só o dia e o mês)")
            if st.form_submit_button("Guardar", width="stretch"):
                if nome.strip():
                    db.exec(
                        "INSERT INTO aniversarios (nome, dia, mes, ano_nasc) VALUES (?, ?, ?, ?)",
                        (nome.strip(), data.day, data.month, None if sem_ano else data.year),
                    )
                    st.rerun()
                else:
                    st.error("Escreve o nome.")

    if not pessoas:
        st.info("Ainda não registaste nenhum aniversário.")
        return

    lista = sorted(
        ((calendario.proximo_aniversario(p["dia"], p["mes"], hoje), p) for p in pessoas),
        key=lambda x: (x[0], x[1]["nome"]),
    )
    cartas = []
    for quando, p in lista:
        dias = (quando - hoje).days
        idade = f" · faz {quando.year - p['ano_nasc']} anos" if p["ano_nasc"] else ""
        if dias == 0:
            estado, classe = "🎉 É hoje!", " hoje"
        elif dias == 1:
            estado, classe = "amanhã", ""
        else:
            estado, classe = f"em {dias} dias", ""
        cartas.append(
            f'<div class="aniv{classe}"><div class="aniv-bolo">🎂</div><div class="aniv-info"><b>{_esc(p["nome"])}</b>'
            f'<div class="sub">{p["dia"]} de {MESES[p["mes"] - 1]}{idade}</div></div><div class="chip">{estado}</div></div>'
        )
    st.markdown(f'<div class="gcard">{"".join(cartas)}</div>', unsafe_allow_html=True)
    _bloco_remover(
        db, "aniversarios", pessoas,
        lambda p: f"{p['nome']} ({p['dia']:02d}/{p['mes']:02d})", "aniv",
    )
