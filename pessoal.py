"""Separadores pessoais da app: treino semanal, objetivos, faculdade (faltas e média) e gastos."""

import datetime as dt
from contextlib import closing
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import calendario

DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
UCS_SEMESTRE = [
    "Sistemas Operativos",
    "Sistemas de Informação",
    "Análise e Desenho de Sistemas",
    "Gestão de Projetos",
    "Programação",
    "Álgebra",
]
CATEGORIAS = ["Alimentação", "Transportes", "Casa", "Lazer", "Saúde", "Estudos", "Roupa", "Outros"]
NOTA_MINIMA = 9.5  # nota mínima para aprovar (escala 0-20)

# Pontos de experiência (XP) de cada ação
XP_TREINO = 10
XP_OBJETIVO = 30
XP_GASTO = 5
XP_NOTA = 15
XP_LIVRO = 10
XP_AGUA = 10
XP_MEDICACAO = 5


def agora() -> dt.datetime:
    return dt.datetime.now(ZoneInfo("Europe/Lisbon"))


def data_hoje() -> dt.date:
    return agora().date()


# ---------------------------------------------------------------------------
# Acesso à base de dados (SQLite ou PostgreSQL, como o resto da app)
# ---------------------------------------------------------------------------
class BD:
    def __init__(self, get_connection, ph: str):
        self.get_connection = get_connection
        self.ph = ph

    def exec(self, sql: str, params=()) -> None:
        with self.get_connection() as conn:
            with closing(conn.cursor()) as cur:
                cur.execute(sql.replace("?", self.ph), params)
            conn.commit()

    def query(self, sql: str, params=()):
        with self.get_connection() as conn:
            with closing(conn.cursor()) as cur:
                cur.execute(sql.replace("?", self.ph), params)
                return cur.fetchall()


def iniciar_tabelas(get_connection, usar_postgres: bool) -> None:
    pk = "SERIAL PRIMARY KEY" if usar_postgres else "INTEGER PRIMARY KEY AUTOINCREMENT"
    flt = "DOUBLE PRECISION" if usar_postgres else "REAL"
    tabelas = [
        f"""CREATE TABLE IF NOT EXISTS treino_itens (
            id {pk}, dia INTEGER NOT NULL, exercicio TEXT NOT NULL,
            detalhe TEXT, feito INTEGER NOT NULL DEFAULT 0)""",
        f"""CREATE TABLE IF NOT EXISTS objetivos (
            id {pk}, texto TEXT NOT NULL, tipo TEXT NOT NULL,
            prazo TEXT NOT NULL DEFAULT '', concluido INTEGER NOT NULL DEFAULT 0)""",
        f"""CREATE TABLE IF NOT EXISTS ucs (
            id {pk}, nome TEXT NOT NULL, max_faltas INTEGER NOT NULL DEFAULT 0,
            faltas INTEGER NOT NULL DEFAULT 0)""",
        f"""CREATE TABLE IF NOT EXISTS avaliacoes (
            id {pk}, uc_id INTEGER NOT NULL, nome TEXT NOT NULL,
            nota {flt}, peso {flt} NOT NULL DEFAULT 0)""",
        f"""CREATE TABLE IF NOT EXISTS gastos (
            id {pk}, data_gasto TEXT NOT NULL, categoria TEXT NOT NULL,
            descricao TEXT, valor {flt} NOT NULL)""",
        "CREATE TABLE IF NOT EXISTS config (chave TEXT PRIMARY KEY, valor TEXT)",
        f"""CREATE TABLE IF NOT EXISTS horario (
            id {pk}, dia INTEGER NOT NULL, inicio TEXT NOT NULL, fim TEXT NOT NULL,
            titulo TEXT NOT NULL, local TEXT, uc_id INTEGER)""",
        f"""CREATE TABLE IF NOT EXISTS eventos (
            id {pk}, dia TEXT NOT NULL, titulo TEXT NOT NULL, tipo TEXT NOT NULL)""",
        f"""CREATE TABLE IF NOT EXISTS agua (
            id {pk}, dia TEXT NOT NULL, ml INTEGER NOT NULL)""",
        f"""CREATE TABLE IF NOT EXISTS medicamentos (
            id {pk}, nome TEXT NOT NULL, dose TEXT, horas TEXT NOT NULL,
            ativo INTEGER NOT NULL DEFAULT 1)""",
        f"""CREATE TABLE IF NOT EXISTS tomas (
            id {pk}, med_id INTEGER NOT NULL, dia TEXT NOT NULL, hora TEXT NOT NULL)""",
        f"""CREATE TABLE IF NOT EXISTS aniversarios (
            id {pk}, nome TEXT NOT NULL, dia INTEGER NOT NULL, mes INTEGER NOT NULL, ano_nasc INTEGER)""",
        f"""CREATE TABLE IF NOT EXISTS recursos (
            id {pk}, titulo TEXT NOT NULL, categoria TEXT NOT NULL, link TEXT, notas TEXT,
            progresso INTEGER NOT NULL DEFAULT 0, ficheiro_nome TEXT, ficheiro_b64 TEXT,
            criado TEXT NOT NULL)""",
        f"""CREATE TABLE IF NOT EXISTS faltas_registo (
            id {pk}, uc_id INTEGER NOT NULL, data_falta TEXT NOT NULL,
            justificada INTEGER NOT NULL DEFAULT 0)""",
        f"""CREATE TABLE IF NOT EXISTS xp_log (
            id {pk}, dia TEXT NOT NULL, motivo TEXT NOT NULL, pontos INTEGER NOT NULL)""",
    ]
    with get_connection() as conn:
        with closing(conn.cursor()) as cur:
            for sql in tabelas:
                cur.execute(sql)
            # colunas novas em tabelas que já existiam (não perde dados)
            novas = [
                ("ucs", "aulas_semana", "INTEGER NOT NULL DEFAULT 0"),
                ("ucs", "pct_max", "INTEGER NOT NULL DEFAULT 25"),
                ("ucs", "ects", "INTEGER NOT NULL DEFAULT 6"),
            ]
            for tabela, coluna, definicao in novas:
                if usar_postgres:
                    cur.execute(f"ALTER TABLE {tabela} ADD COLUMN IF NOT EXISTS {coluna} {definicao}")
                else:
                    cur.execute(f"PRAGMA table_info({tabela})")
                    if coluna not in {r["name"] for r in cur.fetchall()}:
                        cur.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao}")
        conn.commit()


# ---------------------------------------------------------------------------
# Utilitários
# ---------------------------------------------------------------------------
def _num(x: float, casas: int = 1) -> str:
    return f"{x:.{casas}f}".replace(".", ",")


def _eur(x: float) -> str:
    return f"{x:,.2f}".replace(",", " ").replace(".", ",") + " €"


def _data_pt(iso: str) -> str:
    try:
        return dt.date.fromisoformat(iso).strftime("%d/%m/%Y")
    except ValueError:
        return iso


def ganhar_xp(db: BD, motivo: str, pontos: int) -> None:
    db.exec(
        "INSERT INTO xp_log (dia, motivo, pontos) VALUES (?, ?, ?)",
        (data_hoje().isoformat(), motivo, int(pontos)),
    )


def xp_total(db: BD) -> int:
    linhas = db.query("SELECT COALESCE(SUM(pontos), 0) AS total FROM xp_log")
    return max(0, int(linhas[0]["total"])) if linhas else 0


def _cb_marcar(db: BD, tabela: str, item_id: int, chave: str) -> None:
    marcado = bool(st.session_state[chave])
    campo = "feito" if tabela == "treino_itens" else "concluido"
    db.exec(f"UPDATE {tabela} SET {campo} = ? WHERE id = ?", (int(marcado), item_id))
    motivo, pontos = ("treino", XP_TREINO) if tabela == "treino_itens" else ("objetivo", XP_OBJETIVO)
    ganhar_xp(db, motivo, pontos if marcado else -pontos)  # desmarcar retira o XP, para não haver batota


def _bloco_remover(db: BD, tabela: str, linhas, rotulo, chave: str) -> None:
    if not linhas:
        return
    rotulos = {l["id"]: rotulo(l) for l in linhas}
    with st.expander("🗑️ Remover"):
        escolha = st.selectbox(
            "Escolhe o que remover",
            list(rotulos.keys()),
            format_func=lambda i: rotulos[i],
            key=f"rem_sel_{chave}",
        )
        if st.button("Remover", key=f"rem_btn_{chave}"):
            db.exec(f"DELETE FROM {tabela} WHERE id = ?", (escolha,))
            st.rerun()


# ---------------------------------------------------------------------------
# Treino semanal
# ---------------------------------------------------------------------------
def tab_treino(get_connection, ph: str) -> None:
    db = BD(get_connection, ph)
    st.subheader("🏋️ Plano de treino semanal")
    hoje = data_hoje().weekday()
    itens = db.query("SELECT * FROM treino_itens ORDER BY dia, id")

    if itens:
        feitos = sum(1 for i in itens if i["feito"])
        st.progress(feitos / len(itens), text=f"Esta semana: {feitos} de {len(itens)} feitos")

    with st.expander("➕ Adicionar exercício", expanded=not itens):
        with st.form("treino_novo", clear_on_submit=True):
            dia = st.selectbox("Dia", list(range(7)), index=hoje, format_func=lambda i: DIAS[i])
            exercicio = st.text_input("Exercício ou treino", placeholder="Ex.: Corrida, Peito e tríceps…")
            detalhe = st.text_input("Detalhes (opcional)", placeholder="Ex.: 4x10, 30 min…")
            if st.form_submit_button("Adicionar", width="stretch"):
                if exercicio.strip():
                    db.exec(
                        "INSERT INTO treino_itens (dia, exercicio, detalhe) VALUES (?, ?, ?)",
                        (dia, exercicio.strip(), detalhe.strip()),
                    )
                    st.rerun()
                else:
                    st.error("Escreve o nome do exercício.")

    for d in range(7):
        do_dia = [i for i in itens if i["dia"] == d]
        titulo = f"{DIAS[d]}{' · hoje' if d == hoje else ''} ({len(do_dia)})"
        with st.expander(titulo, expanded=(d == hoje)):
            if not do_dia:
                st.caption("Sem treino neste dia (descanso).")
            for it in do_dia:
                texto = f"**{it['exercicio']}**" + (f" — {it['detalhe']}" if it["detalhe"] else "")
                chave = f"treino_feito_{it['id']}"
                st.checkbox(
                    texto,
                    value=bool(it["feito"]),
                    key=chave,
                    on_change=_cb_marcar,
                    args=(db, "treino_itens", it["id"], chave),
                )

    if itens:
        def _nova_semana():
            db.exec("UPDATE treino_itens SET feito = 0")
            for i in itens:
                st.session_state.pop(f"treino_feito_{i['id']}", None)

        st.button("🔄 Nova semana (desmarcar tudo)", on_click=_nova_semana, width="stretch")
        _bloco_remover(
            db, "treino_itens", itens,
            lambda l: f"{DIAS[l['dia']]} — {l['exercicio']}", "treino",
        )


# ---------------------------------------------------------------------------
# Objetivos (2027 e escolares, com data limite)
# ---------------------------------------------------------------------------
GRUPOS_OBJETIVOS = [("Pessoal", "🌌 Objetivos de 2027"), ("Faculdade", "🎓 Objetivos escolares")]


def _contagem(prazo: str, hoje: dt.date) -> str:
    try:
        dias = (dt.date.fromisoformat(prazo) - hoje).days
    except ValueError:
        return ""
    if dias > 1:
        return f"faltam {dias} dias"
    if dias == 1:
        return "falta 1 dia"
    if dias == 0:
        return "é hoje!"
    return f"⚠️ passou há {-dias} {'dia' if dias == -1 else 'dias'}"


def tab_objetivos(get_connection, ph: str) -> None:
    db = BD(get_connection, ph)
    st.subheader("🎯 Objetivos")
    objetivos = db.query(
        "SELECT * FROM objetivos ORDER BY concluido, "
        "CASE WHEN prazo = '' THEN 1 ELSE 0 END, prazo, id"
    )

    if objetivos:
        feitos = sum(1 for o in objetivos if o["concluido"])
        st.progress(feitos / len(objetivos), text=f"{feitos} de {len(objetivos)} objetivos concluídos")

    with st.expander("➕ Novo objetivo", expanded=not objetivos):
        with st.form("objetivo_novo", clear_on_submit=True):
            texto = st.text_input("Objetivo")
            tipo = st.selectbox(
                "Lista", [g[0] for g in GRUPOS_OBJETIVOS],
                format_func=lambda t: dict(GRUPOS_OBJETIVOS)[t],
            )
            prazo = st.date_input("Data limite", value=dt.date(2027, 12, 31), format="DD/MM/YYYY")
            sem_prazo = st.checkbox("Sem data limite")
            if st.form_submit_button("Adicionar", width="stretch"):
                if texto.strip():
                    db.exec(
                        "INSERT INTO objetivos (texto, tipo, prazo) VALUES (?, ?, ?)",
                        (texto.strip(), tipo, "" if (sem_prazo or not prazo) else prazo.isoformat()),
                    )
                    st.rerun()
                else:
                    st.error("Escreve o objetivo.")

    hoje = data_hoje()
    for tipo, titulo in GRUPOS_OBJETIVOS:
        lista = [o for o in objetivos if o["tipo"] == tipo]
        if not lista:
            continue
        st.markdown(f"**{titulo}**")
        for o in lista:
            texto = f"~~{o['texto']}~~" if o["concluido"] else o["texto"]
            if o["prazo"]:
                extra = "" if o["concluido"] else f" · {_contagem(o['prazo'], hoje)}"
                texto += f" · até {_data_pt(o['prazo'])}{extra}"
            chave = f"obj_{o['id']}"
            st.checkbox(
                texto,
                value=bool(o["concluido"]),
                key=chave,
                on_change=_cb_marcar,
                args=(db, "objetivos", o["id"], chave),
            )

    _bloco_remover(db, "objetivos", objetivos, lambda l: f"{dict(GRUPOS_OBJETIVOS)[l['tipo']]} — {l['texto']}", "objetivos")


# ---------------------------------------------------------------------------
# Faculdade: faltas e média (tudo calculado automaticamente)
# ---------------------------------------------------------------------------
def _media_uc(avaliacoes) -> tuple[float | None, float]:
    """Média ponderada das avaliações com nota. Devolve (média, peso já avaliado)."""
    com_nota = [a for a in avaliacoes if a["nota"] is not None]
    if not com_nota:
        return None, 0.0
    peso = sum(a["peso"] for a in com_nota)
    if peso <= 0:
        return sum(a["nota"] for a in com_nota) / len(com_nota), 0.0
    return sum(a["nota"] * a["peso"] for a in com_nota) / peso, peso


def media_geral(ucs, avaliacoes) -> tuple[float | None, int]:
    """Média geral ponderada pelos ECTS (ou simples, se não houver ECTS). Devolve (média, nº de UCs com nota)."""
    pares = []
    for uc in ucs:
        m, _ = _media_uc([a for a in avaliacoes if a["uc_id"] == uc["id"]])
        if m is not None:
            pares.append((m, uc["ects"]))
    if not pares:
        return None, 0
    total_ects = sum(e for _, e in pares)
    if total_ects > 0:
        return sum(m * e for m, e in pares) / total_ects, len(pares)
    return sum(m for m, _ in pares) / len(pares), len(pares)


def _nota_necessaria(avaliacoes) -> str | None:
    """Quanto falta tirar nas avaliações que ainda não têm nota para chegar à nota mínima (peso total = 100%)."""
    com_nota = [a for a in avaliacoes if a["nota"] is not None and a["peso"] > 0]
    if not com_nota:
        return None
    peso_feito = sum(a["peso"] for a in com_nota)
    resta = 100 - peso_feito
    if resta <= 0:
        return None
    precisa = (NOTA_MINIMA * 100 - sum(a["nota"] * a["peso"] for a in com_nota)) / resta
    if precisa <= 0:
        return "✅ Já tens a aprovação garantida, mesmo com 0 no resto."
    if precisa > 20:
        return f"⚠️ Mesmo com 20 no resto ({_num(resta, 0)}% do peso), já não chegas a {_num(NOTA_MINIMA, 1)}."
    return f"🎯 Para chegares a {_num(NOTA_MINIMA, 1)} precisas de **{_num(precisa, 1)}** nas restantes avaliações ({_num(resta, 0)}% do peso)."


def conjunto_feriados(db: BD, d0: dt.date | None, d1: dt.date | None) -> set[dt.date]:
    """Feriados nacionais mais os dias marcados como «Feriado» (por exemplo o municipal)."""
    if not d0 or not d1:
        return set()
    datas = set()
    for ano in range(d0.year, d1.year + 1):
        datas |= set(calendario.feriados_pt(ano))
    for e in db.query("SELECT dia FROM eventos WHERE tipo = ?", ("Feriado",)):
        try:
            datas.add(dt.date.fromisoformat(e["dia"]))
        except ValueError:
            pass
    return datas


def _contar_aulas(dias_semana: list[int], d0: dt.date, d1: dt.date, feriados: set[dt.date]) -> int:
    total, d = 0, d0
    while d <= d1:
        if d not in feriados:
            total += dias_semana.count(d.weekday())
        d += dt.timedelta(days=1)
    return total


def _plano_aulas(uc, horario_uc, inicio, fim, hoje, feriados):
    """Aulas previstas, dadas e limite de faltas. Usa o horário (sem feriados); se a UC não estiver no
    horário, usa «aulas por semana». Devolve None se faltar informação."""
    if inicio is None or fim is None or fim <= inicio:
        return None
    if horario_uc:
        dias = [h["dia"] for h in horario_uc]
        previstas = _contar_aulas(dias, inicio, fim, feriados)
        decorridas = _contar_aulas(dias, inicio, min(hoje, fim), feriados) if hoje >= inicio else 0
    elif uc["aulas_semana"] > 0:
        semanas = (fim - inicio).days / 7
        previstas = round(uc["aulas_semana"] * semanas)
        decorridas = int(uc["aulas_semana"] * min(max((hoje - inicio).days, 0) / 7, semanas))
    else:
        return None
    return {
        "previstas": previstas,
        "decorridas": decorridas,
        "limite": int(previstas * uc["pct_max"] / 100),
        "do_horario": bool(horario_uc),
    }


def _ler_config(db: BD, chave: str) -> str:
    linhas = db.query("SELECT valor FROM config WHERE chave = ?", (chave,))
    return linhas[0]["valor"] if linhas and linhas[0]["valor"] else ""


def _gravar_config(db: BD, chave: str, valor: str) -> None:
    db.exec(
        "INSERT INTO config (chave, valor) VALUES (?, ?) "
        "ON CONFLICT (chave) DO UPDATE SET valor = excluded.valor",
        (chave, valor),
    )


def _data_config(db: BD, chave: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(_ler_config(db, chave))
    except ValueError:
        return None


def tab_faculdade(get_connection, ph: str) -> None:
    db = BD(get_connection, ph)
    st.subheader("🎓 Faculdade: faltas e média")

    ucs = db.query("SELECT * FROM ucs ORDER BY nome")
    avaliacoes = db.query("SELECT * FROM avaliacoes ORDER BY id")
    registos = db.query("SELECT * FROM faltas_registo ORDER BY data_falta DESC, id DESC")
    por_uc: dict[int, list] = {}
    for a in avaliacoes:
        por_uc.setdefault(a["uc_id"], []).append(a)
    faltas_por_uc: dict[int, list] = {}
    for f in registos:
        faltas_por_uc.setdefault(f["uc_id"], []).append(f)

    inicio = _data_config(db, "sem_inicio")
    fim = _data_config(db, "sem_fim")
    hoje = data_hoje()
    horario = db.query("SELECT * FROM horario ORDER BY dia, inicio")
    feriados = conjunto_feriados(db, inicio, fim)

    geral, com_nota = media_geral(ucs, avaliacoes)
    if ucs:
        st.metric("Média geral (automática)", _num(geral, 2) if geral is not None else "—")
        st.caption(f"{com_nota} de {len(ucs)} unidades curriculares já têm nota. Média ponderada pelos ECTS de cada UC.")

    with st.expander("📅 Semestre (para contar as aulas e as faltas sozinho)", expanded=not (inicio and fim)):
        with st.form("semestre_form"):
            d_ini = st.date_input("Início das aulas", value=inicio, format="DD/MM/YYYY")
            d_fim = st.date_input("Fim das aulas", value=fim, format="DD/MM/YYYY")
            if st.form_submit_button("Guardar semestre", width="stretch"):
                if d_ini and d_fim and d_fim > d_ini:
                    _gravar_config(db, "sem_inicio", d_ini.isoformat())
                    _gravar_config(db, "sem_fim", d_fim.isoformat())
                    st.rerun()
                else:
                    st.error("Escolhe as duas datas, com o fim depois do início.")

    with st.expander("➕ Adicionar unidade curricular", expanded=not ucs):
        with st.form("uc_nova", clear_on_submit=True):
            nome = st.text_input("Nome da UC")
            if st.form_submit_button("Adicionar", width="stretch"):
                if nome.strip():
                    db.exec("INSERT INTO ucs (nome) VALUES (?)", (nome.strip(),))
                    st.rerun()
                else:
                    st.error("Escreve o nome da UC.")
        existentes = {u["nome"] for u in ucs}
        em_falta = [n for n in UCS_SEMESTRE if n not in existentes]
        if em_falta and st.button("Adicionar as UCs do semestre", key="uc_semestre", width="stretch"):
            for n in em_falta:
                db.exec("INSERT INTO ucs (nome) VALUES (?)", (n,))
            st.rerun()
        st.caption("O horário e os feriados da página Semana são usados para contar as aulas e o limite de faltas.")

    for uc in ucs:
        avs = por_uc.get(uc["id"], [])
        regs = faltas_por_uc.get(uc["id"], [])
        media, peso_avaliado = _media_uc(avs)
        total_faltas = uc["faltas"] + sum(1 for f in regs if not f["justificada"])
        justificadas = sum(1 for f in regs if f["justificada"])
        plano = _plano_aulas(uc, [h for h in horario if h["uc_id"] == uc["id"]], inicio, fim, hoje, feriados)

        with st.container(border=True, key=f"uc_{uc['id']}"):
            st.markdown(f"**{uc['nome']}**")

            # ---- média (automática) ----
            if media is None:
                st.write("Média: sem notas ainda")
            else:
                estado = "✅" if media >= NOTA_MINIMA else "⚠️"
                extra = f" (com {_num(peso_avaliado, 0)}% do peso avaliado)" if peso_avaliado else ""
                st.write(f"Média: **{_num(media, 2)}** {estado}{extra}")
                necessaria = _nota_necessaria(avs)
                if necessaria:
                    st.caption(necessaria)

            # ---- faltas (automáticas) ----
            if plano:
                limite = plano["limite"]
                restam = limite - total_faltas
                st.write(f"Faltas: **{total_faltas}** de {limite} permitidas ({uc['pct_max']}% de {plano['previstas']} aulas"
                         f"{', sem feriados' if plano['do_horario'] else ''})")
                st.progress(min(total_faltas / limite, 1.0) if limite > 0 else 1.0)
                if restam > 0:
                    st.caption(f"Ainda podes faltar a {restam} {'aula' if restam == 1 else 'aulas'}.")
                else:
                    st.warning("Atingiste ou passaste o limite de faltas.")
                if plano["decorridas"] > 0:
                    assid = 100 * (plano["decorridas"] - total_faltas) / plano["decorridas"]
                    st.caption(f"Assiduidade até hoje: {_num(max(assid, 0), 0)}% ({plano['decorridas']} aulas dadas)")
            elif uc["max_faltas"] > 0:
                limite = uc["max_faltas"]
                st.write(f"Faltas: **{total_faltas}** de {limite}")
                st.progress(min(total_faltas / limite, 1.0))
                if total_faltas >= limite:
                    st.warning("Atingiste o limite de faltas.")
            else:
                st.write(f"Faltas: **{total_faltas}**")
                if inicio and fim:
                    st.caption("Põe esta UC no horário (página Semana) para eu contar as aulas e o limite sozinho.")
            if justificadas:
                st.caption(f"+ {justificadas} justificada(s), que não contam.")

            def _falta_hoje(uc_id=uc["id"]):
                db.exec(
                    "INSERT INTO faltas_registo (uc_id, data_falta, justificada) VALUES (?, ?, 0)",
                    (uc_id, data_hoje().isoformat()),
                )

            st.button("➕ Faltei hoje", key=f"falta_hoje_{uc['id']}", on_click=_falta_hoje, width="stretch")

            for a in avs:
                nota = "sem nota" if a["nota"] is None else _num(a["nota"], 1)
                st.caption(f"• {a['nome']}: {nota} (peso {_num(a['peso'], 0)}%)")

            with st.expander("Configurar e gerir"):
                with st.form(f"uc_cfg_{uc['id']}"):
                    st.markdown("**Horário e limite de faltas**")
                    aulas = st.number_input("Aulas por semana (só se a UC não estiver no horário)", min_value=0, step=1, value=int(uc["aulas_semana"]), key=f"aps_{uc['id']}")
                    pct = st.number_input("Máximo de faltas (% das aulas)", min_value=0, max_value=100, step=5, value=int(uc["pct_max"]), key=f"pct_{uc['id']}")
                    ects = st.number_input("ECTS da UC", min_value=0, max_value=60, step=1, value=int(uc["ects"]), key=f"ects_{uc['id']}")
                    anteriores = st.number_input("Faltas que já tinha antes de usar a app", min_value=0, step=1, value=int(uc["faltas"]), key=f"ant_{uc['id']}")
                    manual = st.number_input("Limite de faltas manual (só se não houver horário nem aulas por semana)", min_value=0, step=1, value=int(uc["max_faltas"]), key=f"man_{uc['id']}")
                    if st.form_submit_button("Guardar configuração", width="stretch"):
                        db.exec(
                            "UPDATE ucs SET aulas_semana = ?, pct_max = ?, ects = ?, faltas = ?, max_faltas = ? WHERE id = ?",
                            (int(aulas), int(pct), int(ects), int(anteriores), int(manual), uc["id"]),
                        )
                        st.rerun()

                with st.form(f"falta_data_{uc['id']}", clear_on_submit=True):
                    st.markdown("**Registar falta noutro dia**")
                    d_falta = st.date_input("Dia da falta", value=hoje, format="DD/MM/YYYY", key=f"dfalta_{uc['id']}")
                    justificada = st.checkbox("Falta justificada (não conta para o limite)", key=f"just_{uc['id']}")
                    if st.form_submit_button("Registar falta", width="stretch"):
                        db.exec(
                            "INSERT INTO faltas_registo (uc_id, data_falta, justificada) VALUES (?, ?, ?)",
                            (uc["id"], d_falta.isoformat(), int(justificada)),
                        )
                        st.rerun()

                if regs:
                    rot_f = {f["id"]: f"{_data_pt(f['data_falta'])}{' (justificada)' if f['justificada'] else ''}" for f in regs}
                    esc_f = st.selectbox("Remover falta", list(rot_f.keys()), format_func=lambda i: rot_f[i], key=f"falta_rem_sel_{uc['id']}")
                    if st.button("Remover falta", key=f"falta_rem_btn_{uc['id']}"):
                        db.exec("DELETE FROM faltas_registo WHERE id = ?", (esc_f,))
                        st.rerun()

                with st.form(f"av_nova_{uc['id']}", clear_on_submit=True):
                    st.markdown("**Nova avaliação**")
                    nome_av = st.text_input("Avaliação", placeholder="Ex.: Teste 1, Projeto…")
                    sem_nota = st.checkbox("Ainda sem nota")
                    nota = st.number_input("Nota (0-20)", min_value=0.0, max_value=20.0, step=0.1, value=10.0)
                    peso = st.number_input("Peso (%)", min_value=0.0, max_value=100.0, step=5.0, value=0.0)
                    if st.form_submit_button("Adicionar avaliação", width="stretch"):
                        if nome_av.strip():
                            db.exec(
                                "INSERT INTO avaliacoes (uc_id, nome, nota, peso) VALUES (?, ?, ?, ?)",
                                (uc["id"], nome_av.strip(), None if sem_nota else float(nota), float(peso)),
                            )
                            ganhar_xp(db, "nota", XP_NOTA)
                            st.rerun()
                        else:
                            st.error("Escreve o nome da avaliação.")

                if avs:
                    ids = {a["id"]: f"{a['nome']} ({'sem nota' if a['nota'] is None else _num(a['nota'], 1)})" for a in avs}
                    escolha = st.selectbox(
                        "Remover avaliação", list(ids.keys()),
                        format_func=lambda i: ids[i], key=f"av_rem_sel_{uc['id']}",
                    )
                    if st.button("Remover avaliação", key=f"av_rem_btn_{uc['id']}"):
                        db.exec("DELETE FROM avaliacoes WHERE id = ?", (escolha,))
                        st.rerun()

                confirmar = st.checkbox("Quero apagar esta UC, as suas notas e faltas", key=f"uc_conf_{uc['id']}")
                if st.button("Apagar UC", key=f"uc_apagar_{uc['id']}", disabled=not confirmar):
                    db.exec("DELETE FROM avaliacoes WHERE uc_id = ?", (uc["id"],))
                    db.exec("DELETE FROM faltas_registo WHERE uc_id = ?", (uc["id"],))
                    db.exec("UPDATE horario SET uc_id = NULL WHERE uc_id = ?", (uc["id"],))
                    db.exec("DELETE FROM ucs WHERE id = ?", (uc["id"],))
                    st.rerun()


# ---------------------------------------------------------------------------
# Gastos mensais
# ---------------------------------------------------------------------------
def tab_gastos(get_connection, ph: str) -> None:
    db = BD(get_connection, ph)
    st.subheader("💶 Gastos mensais")

    linha = db.query("SELECT valor FROM config WHERE chave = ?", ("orcamento_mensal",))
    try:
        orcamento = float(linha[0]["valor"]) if linha else 0.0
    except (ValueError, TypeError):
        orcamento = 0.0

    with st.expander("➕ Novo gasto", expanded=True):
        with st.form("gasto_novo", clear_on_submit=True):
            data = st.date_input("Data", value=data_hoje(), format="DD/MM/YYYY")
            categoria = st.selectbox("Categoria", CATEGORIAS)
            descricao = st.text_input("Descrição (opcional)")
            valor = st.number_input("Valor (€)", min_value=0.0, step=0.5, format="%.2f")
            if st.form_submit_button("Guardar gasto", width="stretch"):
                if valor > 0:
                    db.exec(
                        "INSERT INTO gastos (data_gasto, categoria, descricao, valor) VALUES (?, ?, ?, ?)",
                        (data.isoformat(), categoria, descricao.strip(), float(valor)),
                    )
                    ganhar_xp(db, "gasto", XP_GASTO)
                    st.rerun()
                else:
                    st.error("O valor tem de ser maior que zero.")

    gastos = db.query("SELECT * FROM gastos ORDER BY data_gasto DESC, id DESC")
    mes_atual = data_hoje().strftime("%Y-%m")
    meses = sorted({g["data_gasto"][:7] for g in gastos} | {mes_atual}, reverse=True)
    mes = st.selectbox("Mês", meses, format_func=lambda m: f"{m[5:7]}/{m[:4]}")
    do_mes = [g for g in gastos if g["data_gasto"].startswith(mes)]
    total = sum(g["valor"] for g in do_mes)

    st.metric("Total do mês", _eur(total))
    if orcamento > 0:
        restante = orcamento - total
        st.progress(min(total / orcamento, 1.0), text=f"{_eur(total)} de {_eur(orcamento)}")
        if restante >= 0:
            st.caption(f"Ainda tens {_eur(restante)} do orçamento.")
        else:
            st.warning(f"Passaste o orçamento em {_eur(-restante)}.")

    if do_mes:
        por_categoria: dict[str, float] = {}
        for g in do_mes:
            por_categoria[g["categoria"]] = por_categoria.get(g["categoria"], 0.0) + g["valor"]
        st.markdown("**Por categoria**")
        st.bar_chart(pd.Series(por_categoria, name="€"))

        st.markdown("**Movimentos**")
        tabela = pd.DataFrame(
            {
                "Data": [_data_pt(g["data_gasto"]) for g in do_mes],
                "Categoria": [g["categoria"] for g in do_mes],
                "Descrição": [g["descricao"] or "" for g in do_mes],
                "Valor": [_eur(g["valor"]) for g in do_mes],
            }
        )
        st.dataframe(tabela, hide_index=True, width="stretch")
    else:
        st.info("Ainda não há gastos neste mês.")

    _bloco_remover(
        db, "gastos", do_mes,
        lambda g: f"{_data_pt(g['data_gasto'])} — {g['categoria']} — {_eur(g['valor'])}", "gastos",
    )

    if len(meses) > 1:
        with st.expander("📊 Total por mês"):
            totais: dict[str, float] = {}
            for g in gastos:
                totais[g["data_gasto"][:7]] = totais.get(g["data_gasto"][:7], 0.0) + g["valor"]
            serie = pd.Series({f"{m[5:7]}/{m[:4]}": v for m, v in sorted(totais.items())}, name="€")
            st.bar_chart(serie)

    with st.expander("⚙️ Orçamento mensal"):
        with st.form("orcamento_form"):
            novo = st.number_input("Orçamento por mês (€, 0 = sem orçamento)", min_value=0.0, step=10.0, value=orcamento, format="%.2f")
            if st.form_submit_button("Guardar orçamento", width="stretch"):
                db.exec(
                    "INSERT INTO config (chave, valor) VALUES (?, ?) "
                    "ON CONFLICT (chave) DO UPDATE SET valor = excluded.valor",
                    ("orcamento_mensal", str(float(novo))),
                )
                st.rerun()
