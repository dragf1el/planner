"""Apoio: documentos, links e notas de IA e cursos."""

import base64
import html

import streamlit as st

from pessoal import BD, data_hoje

CATEGORIAS = ["IA", "Curso", "Faculdade", "Outro"]
ICONES = {"IA": "🤖", "Curso": "🎓", "Faculdade": "🏫", "Outro": "📌"}
TIPOS_FICHEIRO = ["pdf", "docx", "pptx", "xlsx", "txt", "md", "csv", "png", "jpg", "jpeg"]
MAX_MB = 3


def _link_valido(texto: str) -> str:
    t = texto.strip()
    if not t:
        return ""
    return t if t.startswith(("http://", "https://")) else f"https://{t}"


def _cb_progresso(db: BD, rid: int, chave: str) -> None:
    db.exec("UPDATE recursos SET progresso = ? WHERE id = ?", (int(st.session_state[chave]), rid))


def tab_apoio(get_connection, ph: str) -> None:
    db = BD(get_connection, ph)
    st.subheader("📎 Apoio: IA e cursos")
    st.caption("Guarda aqui links, notas e documentos de apoio (até 3 MB por ficheiro).")

    with st.expander("➕ Novo recurso", expanded=False):
        with st.form("recurso_novo", clear_on_submit=True):
            titulo = st.text_input("Título")
            categoria = st.selectbox("Categoria", CATEGORIAS, format_func=lambda c: f"{ICONES[c]} {c}")
            link = st.text_input("Link (opcional)", placeholder="https://…")
            notas = st.text_area("Notas (opcional)")
            progresso = st.slider("Progresso (para cursos e leituras)", 0, 100, 0, step=5)
            ficheiro = st.file_uploader("Documento (opcional)", type=TIPOS_FICHEIRO)
            if st.form_submit_button("Guardar", width="stretch"):
                if not titulo.strip():
                    st.error("Escreve um título.")
                elif ficheiro is not None and ficheiro.size > MAX_MB * 1024 * 1024:
                    st.error(f"O ficheiro tem mais de {MAX_MB} MB.")
                else:
                    b64 = base64.b64encode(ficheiro.getvalue()).decode("ascii") if ficheiro else None
                    db.exec(
                        "INSERT INTO recursos (titulo, categoria, link, notas, progresso, ficheiro_nome, ficheiro_b64, criado) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            titulo.strip(), categoria, _link_valido(link), notas.strip(), int(progresso),
                            ficheiro.name if ficheiro else None, b64, data_hoje().isoformat(),
                        ),
                    )
                    st.rerun()

    recursos = db.query(
        "SELECT id, titulo, categoria, link, notas, progresso, ficheiro_nome, criado FROM recursos ORDER BY id DESC"
    )
    if not recursos:
        st.info("Ainda não guardaste nenhum recurso.")
        return

    c1, c2 = st.columns([1, 2])
    filtro = c1.selectbox("Categoria", ["Todas"] + CATEGORIAS, key="apoio_filtro")
    busca = c2.text_input("Procurar", key="apoio_busca", placeholder="título ou notas…").strip().lower()
    mostrados = [
        r for r in recursos
        if (filtro == "Todas" or r["categoria"] == filtro)
        and (not busca or busca in r["titulo"].lower() or busca in (r["notas"] or "").lower())
    ]
    if not mostrados:
        st.caption("Nada encontrado com esses filtros.")

    for r in mostrados:
        with st.container(border=True, key=f"recurso_{r['id']}"):
            st.markdown(f"**{ICONES.get(r['categoria'], '📌')} {html.escape(r['titulo'])}**  ·  _{r['categoria']}_")
            if r["notas"]:
                st.write(r["notas"])
            chave = f"prog_{r['id']}"
            st.slider(
                "Progresso", 0, 100, int(r["progresso"]), step=5, key=chave,
                on_change=_cb_progresso, args=(db, r["id"], chave),
            )
            if r["link"]:
                st.link_button("🔗 Abrir link", r["link"])
            if r["ficheiro_nome"]:
                if st.session_state.get("apoio_dl") == r["id"]:
                    linha = db.query("SELECT ficheiro_b64 FROM recursos WHERE id = ?", (r["id"],))
                    if linha and linha[0]["ficheiro_b64"]:
                        st.download_button(
                            f"📥 Descarregar {r['ficheiro_nome']}",
                            data=base64.b64decode(linha[0]["ficheiro_b64"]),
                            file_name=r["ficheiro_nome"],
                            key=f"dl_{r['id']}",
                        )
                else:
                    if st.button(f"📄 {r['ficheiro_nome']}", key=f"prep_{r['id']}"):
                        st.session_state["apoio_dl"] = r["id"]
                        st.rerun()
            with st.expander("Gerir"):
                confirmar = st.checkbox("Quero apagar este recurso", key=f"rec_conf_{r['id']}")
                if st.button("Apagar", key=f"rec_del_{r['id']}", disabled=not confirmar):
                    db.exec("DELETE FROM recursos WHERE id = ?", (r["id"],))
                    st.rerun()
