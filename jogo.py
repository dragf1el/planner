"""Camada de jogo da app: XP, níveis, sequência, missões, medalhas e roda da vida."""

import datetime as dt
import html
import math

import streamlit as st

import agenda
import calendario
import pessoal
import saude
from pessoal import (
    BD,
    NOTA_MINIMA,
    XP_AGUA,
    XP_GASTO,
    XP_LIVRO,
    XP_MEDICACAO,
    XP_NOTA,
    XP_OBJETIVO,
    XP_TREINO,
    agora,
    data_hoje,
)

TITULOS = ["Aprendiz", "Explorador", "Estudante", "Guerreiro", "Mestre", "Campeão", "Lenda"]
MISSOES_BASE = [
    ("treino", "💪", "Fazer um treino", XP_TREINO),
    ("agua", "💧", "Atingir a meta de água", XP_AGUA),
    ("objetivo", "🎯", "Cumprir um objetivo", XP_OBJETIVO),
    ("gasto", "💶", "Registar um gasto", XP_GASTO),
    ("livro", "📖", "Adicionar um livro", XP_LIVRO),
]
MISSAO_MEDICACAO = ("medicacao", "💊", "Tomar a medicação", XP_MEDICACAO)
BONUS_XP = 20
MOTIVOS = {
    "treino": "💪 Treino feito",
    "objetivo": "🎯 Objetivo cumprido",
    "gasto": "💶 Gasto registado",
    "livro": "📖 Livro adicionado",
    "nota": "🎓 Avaliação registada",
    "agua": "💧 Meta de água cumprida",
    "medicacao": "💊 Medicação do dia tomada",
    "bonus": "🎉 Bónus das missões",
}
CORES_RODA = ["#2f6fe4", "#5b9bff", "#1d4fb8", "#7fb8ff", "#3a86ff"]


# ---------------------------------------------------------------------------
# Nível, sequência e missões
# ---------------------------------------------------------------------------
def _limiar(n: int) -> int:
    """XP total necessário para chegar ao nível n."""
    return 50 * n * (n - 1)


def nivel_info(xp: int) -> tuple[int, int, int, str]:
    """(nível, XP dentro do nível, XP que o nível pede, título)."""
    xp = max(0, int(xp))
    n = 1
    while xp >= _limiar(n + 1):
        n += 1
    base, prox = _limiar(n), _limiar(n + 1)
    return n, xp - base, prox - base, TITULOS[min(n - 1, len(TITULOS) - 1)]


def sequencia(db: BD) -> int:
    """Dias seguidos com XP ganho (conta até ontem se hoje ainda não fizeste nada)."""
    linhas = db.query("SELECT dia FROM xp_log GROUP BY dia HAVING SUM(pontos) > 0")
    dias = {l["dia"] for l in linhas}
    d = data_hoje()
    if d.isoformat() not in dias:
        d -= dt.timedelta(days=1)
    n = 0
    while d.isoformat() in dias:
        n += 1
        d -= dt.timedelta(days=1)
    return n


def missoes_ativas(db: BD) -> list:
    """A missão da medicação só aparece se houver medicação no plano."""
    lista = list(MISSOES_BASE)
    linhas = db.query("SELECT COUNT(*) AS n FROM medicamentos WHERE ativo = 1")
    if linhas and linhas[0]["n"] > 0:
        lista.insert(2, MISSAO_MEDICACAO)
    return lista


def missoes_hoje(db: BD):
    linhas = db.query(
        "SELECT motivo, SUM(pontos) AS soma FROM xp_log WHERE dia = ? GROUP BY motivo",
        (data_hoje().isoformat(),),
    )
    soma = {l["motivo"]: l["soma"] for l in linhas}
    lista = [(m, soma.get(m[0], 0) > 0) for m in missoes_ativas(db)]
    return lista, soma.get("bonus", 0) > 0


def verificar_bonus(db: BD) -> None:
    """Dá o bónus uma vez por dia quando as missões todas estão feitas."""
    lista, bonus_dado = missoes_hoje(db)
    if not bonus_dado and all(feita for _, feita in lista):
        pessoal.ganhar_xp(db, "bonus", BONUS_XP)


# ---------------------------------------------------------------------------
# Estatísticas, roda da vida e medalhas
# ---------------------------------------------------------------------------
def _um(db: BD, sql: str, params=(), padrao=0):
    try:
        linhas = db.query(sql, params)
    except Exception:
        return padrao
    if not linhas or linhas[0]["n"] is None:
        return padrao
    return linhas[0]["n"]


def _media_geral(db: BD) -> float | None:
    media, _ = pessoal.media_geral(db.query("SELECT id, ects FROM ucs"), db.query("SELECT * FROM avaliacoes"))
    return media


def estatisticas(db: BD) -> dict:
    mes = data_hoje().strftime("%Y-%m")
    orc_linha = db.query("SELECT valor FROM config WHERE chave = ?", ("orcamento_mensal",))
    try:
        orcamento = float(orc_linha[0]["valor"]) if orc_linha else 0.0
    except (TypeError, ValueError):
        orcamento = 0.0
    xp = pessoal.xp_total(db)
    return {
        "xp": xp,
        "nivel": nivel_info(xp)[0],
        "streak": sequencia(db),
        "treinos_total": int(_um(db, "SELECT SUM(pontos) AS n FROM xp_log WHERE motivo = ?", ("treino",)) // XP_TREINO),
        "treino_itens": int(_um(db, "SELECT COUNT(*) AS n FROM treino_itens")),
        "treino_feitos": int(_um(db, "SELECT COUNT(*) AS n FROM treino_itens WHERE feito = 1")),
        "obj_total": int(_um(db, "SELECT COUNT(*) AS n FROM objetivos")),
        "obj_feitos": int(_um(db, "SELECT COUNT(*) AS n FROM objetivos WHERE concluido = 1")),
        "agua": saude.agua_hoje(db),
        "meta_agua": saude.meta_agua(db),
        "dias_agua": int(_um(db, "SELECT COUNT(*) AS n FROM (SELECT dia FROM xp_log WHERE motivo = 'agua' GROUP BY dia HAVING SUM(pontos) > 0) t")),
        "aniversarios": int(_um(db, "SELECT COUNT(*) AS n FROM aniversarios")),
        "recursos": int(_um(db, "SELECT COUNT(*) AS n FROM recursos")),
        "aulas_horario": int(_um(db, "SELECT COUNT(*) AS n FROM horario")),
        "livros": int(_um(db, "SELECT COUNT(*) AS n FROM leituras")),
        "livros_lidos": int(_um(db, "SELECT COUNT(*) AS n FROM leituras WHERE estado = ?", ("Concluído",))),
        "media": _media_geral(db),
        "orcamento": orcamento,
        "gasto_mes": float(_um(db, "SELECT SUM(valor) AS n FROM gastos WHERE data_gasto LIKE ?", (f"{mes}%",), 0.0)),
    }


def areas_da_vida(e: dict) -> list[tuple[str, str, float | None]]:
    def pct(a, b):
        return None if not b else 100.0 * a / b

    dinheiro = None
    if e["orcamento"] > 0:
        dinheiro = max(0.0, min(100.0, 100.0 * (1 - e["gasto_mes"] / e["orcamento"])))
    return [
        ("Treino", "💪", pct(e["treino_feitos"], e["treino_itens"])),
        ("Objetivos", "🎯", pct(e["obj_feitos"], e["obj_total"])),
        ("Faculdade", "🎓", None if e["media"] is None else min(100.0, e["media"] / 20 * 100)),
        ("Dinheiro", "💶", dinheiro),
        ("Leitura", "📖", pct(e["livros_lidos"], e["livros"])),
        ("Água", "💧", min(100.0, 100.0 * e["agua"] / e["meta_agua"])),
    ]


def medalhas(e: dict) -> list[tuple[str, str, str, bool]]:
    return [
        ("🚀", "Primeiro passo", "Ganha o teu primeiro XP", e["xp"] > 0),
        ("🔥", "Chama de 3", "3 dias seguidos ativo", e["streak"] >= 3),
        ("🌋", "Chama de 7", "7 dias seguidos ativo", e["streak"] >= 7),
        ("💪", "Atleta", "Marca 10 treinos", e["treinos_total"] >= 10),
        ("🎯", "Foco", "Cumpre 3 objetivos", e["obj_feitos"] >= 3),
        ("📖", "Leitor", "Regista o primeiro livro", e["livros"] >= 1),
        ("📚", "Biblioteca", "Regista 5 livros", e["livros"] >= 5),
        ("🎓", "Aluno de mérito", f"Média geral acima de 14", e["media"] is not None and e["media"] >= 14),
        ("💰", "Poupado", "Fica dentro do orçamento do mês", e["orcamento"] > 0 and 0 < e["gasto_mes"] <= e["orcamento"]),
        ("💧", "Hidratado", "Cumpre a meta de água em 7 dias", e["dias_agua"] >= 7),
        ("🎂", "Bom amigo", "Regista 3 aniversários", e["aniversarios"] >= 3),
        ("🧠", "Curioso", "Guarda 3 recursos de apoio", e["recursos"] >= 3),
        ("🗓️", "Organizado", "Põe 5 aulas no horário", e["aulas_horario"] >= 5),
        ("⭐", "Nível 5", "Chega ao nível 5", e["nivel"] >= 5),
    ]


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------
def _barra(pct: float) -> str:
    return f'<div class="xp-barra"><div class="xp-enche" style="width:{max(0, min(100, pct)):.0f}%"></div></div>'


def _hero(xp: int, seq: int) -> str:
    nivel, atual, falta, titulo = nivel_info(xp)
    return (
        '<div class="gcard hero">'
        f'<div class="nivel"><small>NÍVEL</small><b>{nivel}</b></div>'
        f'<div class="meio"><div class="titulo-nivel">{titulo}</div>{_barra(100 * atual / falta)}'
        f'<div class="xp-texto">{atual} / {falta} XP para o nível {nivel + 1} · {xp} XP no total</div></div>'
        f'<div class="chip">🔥 {seq} {"dia" if seq == 1 else "dias"}</div>'
        "</div>"
    )


def hud_compacto(db: BD) -> None:
    xp = pessoal.xp_total(db)
    nivel, atual, falta, titulo = nivel_info(xp)
    st.markdown(
        '<div class="gcard hud">'
        f'<div class="nivel mini"><small>NV</small><b>{nivel}</b></div>'
        f'<div class="meio"><div class="linha"><span>{titulo}</span><span>{atual}/{falta} XP</span></div>{_barra(100 * atual / falta)}</div>'
        f'<div class="chip">🔥 {sequencia(db)}</div>'
        "</div>",
        unsafe_allow_html=True,
    )


def _roda_svg(areas, pontuacao: int) -> str:
    cx = cy = 140
    raio, centro = 100, 36
    n = len(areas)
    passo = 360 / n
    folga = 4

    def ponto(r, graus):
        a = math.radians(graus)
        return cx + r * math.cos(a), cy + r * math.sin(a)

    def setor(r, g0, g1, cor, titulo=""):
        x0, y0 = ponto(r, g0)
        x1, y1 = ponto(r, g1)
        return (
            f'<path d="M{cx},{cy} L{x0:.1f},{y0:.1f} A{r:.1f},{r:.1f} 0 0 1 {x1:.1f},{y1:.1f} Z" fill="{cor}">'
            f"<title>{titulo}</title></path>"
        )

    partes = []
    for i, (nome, emoji, valor) in enumerate(areas):
        g0 = -90 + i * passo + folga / 2
        g1 = -90 + (i + 1) * passo - folga / 2
        partes.append(setor(raio, g0, g1, "rgba(150,185,240,.38)"))
        v = 0 if valor is None else valor
        r = centro + (raio - centro) * v / 100
        txt = "sem dados" if valor is None else f"{valor:.0f}%"
        partes.append(setor(r, g0, g1, CORES_RODA[i % len(CORES_RODA)], f"{nome}: {txt}"))
        lx, ly = ponto(raio + 22, (g0 + g1) / 2)
        partes.append(f'<text x="{lx:.1f}" y="{ly + 7:.1f}" text-anchor="middle" font-size="20">{emoji}</text>')
    partes.append(f'<circle cx="{cx}" cy="{cy}" r="{centro}" fill="#ffffff"/>')
    partes.append(
        f'<text x="{cx}" y="{cy + 6}" text-anchor="middle" font-size="26" font-weight="700" '
        f'font-family="Fredoka, sans-serif" fill="#12305f">{pontuacao}</text>'
    )
    partes.append(
        f'<text x="{cx}" y="{cy + 22}" text-anchor="middle" font-size="9" letter-spacing="1.5" fill="#5a7bb8">VIDA</text>'
    )
    return f'<svg viewBox="0 0 280 280" xmlns="http://www.w3.org/2000/svg">{"".join(partes)}</svg>'


def _saudacao() -> str:
    h = agora().hour
    return "Bom dia" if 5 <= h < 12 else "Boa tarde" if 12 <= h < 20 else "Boa noite"


# ---------------------------------------------------------------------------
# Páginas
# ---------------------------------------------------------------------------
def _contagem_ano(hoje: dt.date) -> str:
    if hoje.year < 2027:
        n = (dt.date(2027, 1, 1) - hoje).days
        return f"{n} {'dia' if n == 1 else 'dias'} para 2027"
    return f"dia {(hoje - dt.date(hoje.year, 1, 1)).days + 1} de {hoje.year}"


def _card(titulo: str, grande: str, sub: str, pct: float | None = None) -> str:
    barra = "" if pct is None else _barra(pct)
    return f'<div class="gcard"><h4>{titulo}</h4><div class="grande">{grande}</div><div class="sub">{sub}</div>{barra}</div>'


def pagina_hoje(db: BD) -> None:
    e = estatisticas(db)
    areas = areas_da_vida(e)
    com_dados = [v for _, _, v in areas if v is not None]
    pontuacao = round(sum(com_dados) / len(com_dados)) if com_dados else 0
    hoje = data_hoje()

    st.markdown(
        '<div class="hoje-topo"><div class="orbe"></div><div>'
        f'<h1 class="titulo-jogo">{_saudacao()}! ✨</h1>'
        f'<div class="sub">{calendario.data_longa(hoje)} · {_contagem_ano(hoje)}</div></div></div>',
        unsafe_allow_html=True,
    )
    st.markdown(_hero(e["xp"], e["streak"]), unsafe_allow_html=True)

    esq, dir_ = st.columns([1.15, 1])
    with esq:
        lista, bonus_dado = missoes_hoje(db)
        feitas = sum(1 for _, f in lista if f)
        linhas = "".join(
            f'<div class="missao{" feita" if feita else ""}"><span class="mi">{emoji}</span>'
            f'<span>{texto}</span><span class="xp">{"✅" if feita else f"+{xp} XP"}</span></div>'
            for (_, emoji, texto, xp), feita in lista
        )
        rodape = (
            f"🎉 Bónus de +{BONUS_XP} XP conquistado!"
            if bonus_dado
            else f"Completa as {len(lista)} para ganhar +{BONUS_XP} XP de bónus"
        )
        st.markdown(
            f'<div class="gcard"><h4>⚔️ Missões de hoje ({feitas}/{len(lista)})</h4>{linhas}'
            f'<div class="bonus">{rodape}</div></div>',
            unsafe_allow_html=True,
        )
    with dir_:
        legenda = "".join(
            f'<span>{emoji} {"—" if v is None else f"{v:.0f}%"}</span>' for _, emoji, v in areas
        )
        st.markdown(
            f'<div class="gcard roda"><h4>🧭 Roda da vida</h4>{_roda_svg(areas, pontuacao)}'
            f'<div class="legenda-roda">{legenda}</div></div>',
            unsafe_allow_html=True,
        )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        pct = 100 * e["treino_feitos"] / e["treino_itens"] if e["treino_itens"] else 0
        st.markdown(_card("🏋️ Treino", f'{e["treino_feitos"]}/{e["treino_itens"]}', "feitos esta semana", pct), unsafe_allow_html=True)
    with c2:
        prox = db.query(
            "SELECT texto, prazo FROM objetivos WHERE concluido = 0 AND prazo <> '' ORDER BY prazo LIMIT 1"
        )
        extra = (
            f'{html.escape(prox[0]["texto"])} · {pessoal._contagem(prox[0]["prazo"], hoje)}'
            if prox
            else "sem prazos a chegar"
        )
        pct = 100 * e["obj_feitos"] / e["obj_total"] if e["obj_total"] else 0
        st.markdown(_card("🎯 Objetivos", f'{e["obj_feitos"]}/{e["obj_total"]}', extra, pct), unsafe_allow_html=True)
    with c3:
        media = "—" if e["media"] is None else pessoal._num(e["media"], 2)
        pct = 0 if e["media"] is None else e["media"] / 20 * 100
        estado = "" if e["media"] is None else (" ✅" if e["media"] >= NOTA_MINIMA else " ⚠️")
        st.markdown(_card("🎓 Média geral", f"{media}{estado}", "escala 0-20", pct), unsafe_allow_html=True)
    with c4:
        if e["orcamento"] > 0:
            sub, pct = f'de {pessoal._eur(e["orcamento"])}', 100 * e["gasto_mes"] / e["orcamento"]
        else:
            sub, pct = "sem orçamento definido", 0
        st.markdown(_card("💶 Gastos do mês", pessoal._eur(e["gasto_mes"]), sub, pct), unsafe_allow_html=True)

    d1, d2, d3, d4 = st.columns(4)
    with d1:
        st.markdown(
            _card("💧 Água", f'{e["agua"]} ml', f'meta: {e["meta_agua"]} ml', min(100, 100 * e["agua"] / e["meta_agua"])),
            unsafe_allow_html=True,
        )
    with d2:
        doses, tomadas = saude._doses_hoje(db)
        if doses:
            st.markdown(_card("💊 Medicação", f"{tomadas}/{doses}", "tomas de hoje", 100 * tomadas / doses), unsafe_allow_html=True)
        else:
            st.markdown(_card("💊 Medicação", "—", "sem plano definido"), unsafe_allow_html=True)
    with d3:
        marcos = []
        pessoas = db.query("SELECT nome, dia, mes FROM aniversarios")
        if pessoas:
            quando, p = min(
                ((calendario.proximo_aniversario(x["dia"], x["mes"], hoje), x) for x in pessoas),
                key=lambda t: t[0],
            )
            dias = (quando - hoje).days
            marcos.append(f'🎂 {html.escape(p["nome"])} · {"hoje!" if dias == 0 else f"em {dias} dias"}')
        feriados = agenda.feriados_com_nome(db, {hoje.year, hoje.year + 1})
        futuros = sorted((d, n) for d, n in feriados.items() if d >= hoje)
        if futuros:
            d, n = futuros[0]
            marcos.append(f'🎉 {html.escape(n)} · {calendario.data_longa(d)}')
        st.markdown(
            _card("📌 Próximos marcos", "", "<br>".join(marcos) if marcos else "nada marcado"),
            unsafe_allow_html=True,
        )
    with d4:
        feriado_hoje = feriados.get(hoje)
        aulas = db.query("SELECT inicio, titulo FROM horario WHERE dia = ? ORDER BY inicio", (hoje.weekday(),))
        if feriado_hoje:
            corpo = f"🎉 {html.escape(feriado_hoje)}<br>sem aulas"
        elif aulas:
            corpo = "<br>".join(f'{a["inicio"]} {html.escape(a["titulo"])}' for a in aulas[:4])
        else:
            corpo = "sem aulas hoje"
        st.markdown(_card("🕘 Hoje no horário", "", corpo), unsafe_allow_html=True)


def pagina_conquistas(db: BD) -> None:
    e = estatisticas(db)
    st.markdown('<h1 class="titulo-jogo">🏅 Conquistas</h1>', unsafe_allow_html=True)
    st.markdown(_hero(e["xp"], e["streak"]), unsafe_allow_html=True)

    lista = medalhas(e)
    desbloqueadas = sum(1 for *_, ok in lista if ok)
    cartas = "".join(
        f'<div class="medalha{"" if ok else " bloq"}"><div class="ico">{emoji}</div>'
        f'<div class="nome">{nome}</div><div class="desc">{desc}</div></div>'
        for emoji, nome, desc, ok in lista
    )
    st.markdown(
        f'<div class="gcard"><h4>Medalhas ({desbloqueadas}/{len(lista)})</h4><div class="medalhas">{cartas}</div></div>',
        unsafe_allow_html=True,
    )

    esq, dir_ = st.columns(2)
    with esq:
        como = "".join(
            f'<div class="hist"><span>{rot}</span><b>+{xp} XP</b></div>'
            for rot, xp in [
                (MOTIVOS["treino"], XP_TREINO),
                (MOTIVOS["agua"], XP_AGUA),
                (MOTIVOS["medicacao"], XP_MEDICACAO),
                (MOTIVOS["objetivo"], XP_OBJETIVO),
                (MOTIVOS["nota"], XP_NOTA),
                (MOTIVOS["livro"], XP_LIVRO),
                (MOTIVOS["gasto"], XP_GASTO),
                (MOTIVOS["bonus"], BONUS_XP),
            ]
        )
        st.markdown(f'<div class="gcard"><h4>Como ganhar XP</h4>{como}</div>', unsafe_allow_html=True)
    with dir_:
        recentes = db.query("SELECT dia, motivo, pontos FROM xp_log ORDER BY id DESC LIMIT 10")
        if recentes:
            linhas = "".join(
                f'<div class="hist"><span>{MOTIVOS.get(r["motivo"], r["motivo"])} · {pessoal._data_pt(r["dia"])[:5]}</span>'
                f'<b>{"+" if r["pontos"] > 0 else ""}{r["pontos"]} XP</b></div>'
                for r in recentes
            )
        else:
            linhas = '<div class="sub">Ainda sem atividade. Marca um treino ou cumpre um objetivo!</div>'
        st.markdown(f'<div class="gcard"><h4>Últimas ações</h4>{linhas}</div>', unsafe_allow_html=True)
