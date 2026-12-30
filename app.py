import base64
import hashlib
import html
import hmac
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

import streamlit as st

try:  # o PostgreSQL é opcional: sem a biblioteca, a app usa SQLite
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    psycopg = None
    dict_row = None

import agenda
import apoio
import jogo
import pessoal
import saude
import tema


def _obter_config(chave: str, secao: str | None = None, default: str = "") -> str:
    try:
        if secao and secao in st.secrets and chave in st.secrets[secao]:
            return str(st.secrets[secao][chave]).strip()
        if chave in st.secrets:
            return str(st.secrets[chave]).strip()
    except Exception:
        pass
    return os.getenv(chave, default).strip()


DB_URL = _obter_config("DATABASE_URL", default="")
SQLITE_PATH = Path(__file__).with_name("diario_leitura.db")
USAR_POSTGRES = bool(DB_URL)

if USAR_POSTGRES and psycopg is None:
    st.error("Falta a biblioteca `psycopg`. Acrescenta `psycopg[binary]` ao requirements.txt.")
    st.stop()
PH = "%s" if USAR_POSTGRES else "?"  # placeholder das queries

LIVROS_POR_PRATELEIRA = 8
NOME_APP = "PortoTimão Lê"  # muda aqui o nome que aparece na barra lateral


# ---------------------------------------------------------------------------
# Autenticação e PWA
# ---------------------------------------------------------------------------
def exigir_autenticacao() -> None:
    senha_correta = _obter_config("password", secao="auth") or _obter_config("APP_PASSWORD")

    if not senha_correta:
        st.error(
            "A autenticação não está configurada. Define `APP_PASSWORD` nas variáveis de ambiente "
            "ou `[auth] password` nos `secrets`."
        )
        st.stop()

    if st.session_state.get("autenticado", False):
        return

    st.title("🔐 Dragf1el Lê")
    st.caption("Acesso privado ao diário de leitura")

    with st.form("login_form"):
        senha_inserida = st.text_input("Palavra-passe", type="password")
        entrar = st.form_submit_button("Entrar", width="stretch")

        if entrar:
            if hmac.compare_digest(senha_inserida, senha_correta):
                st.session_state["autenticado"] = True
                st.rerun()
            else:
                st.error("Palavra-passe incorreta.")

    st.stop()


def botao_sair() -> None:
    if st.button("Terminar sessão", width="stretch"):
        st.session_state["autenticado"] = False
        st.rerun()


def injetar_manifest_pwa() -> None:
    manifest_path = Path(__file__).with_name("manifest.json")
    if manifest_path.exists():
        try:
            manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_b64 = base64.b64encode(
                json.dumps(manifest_data).encode("utf-8")
            ).decode("utf-8")
            st.markdown(
                f'<link rel="manifest" href="data:application/manifest+json;base64,{manifest_b64}">',
                unsafe_allow_html=True,
            )
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Base de dados
# ---------------------------------------------------------------------------
def get_connection():
    if USAR_POSTGRES:
        return psycopg.connect(DB_URL, row_factory=dict_row)
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        with closing(conn.cursor()) as cur:
            if USAR_POSTGRES:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS leituras (
                        id SERIAL PRIMARY KEY,
                        titulo TEXT NOT NULL,
                        autor TEXT NOT NULL,
                        estado TEXT NOT NULL,
                        pagina_atual INTEGER DEFAULT 0,
                        notas TEXT,
                        capa_url TEXT
                    )
                    """
                )
                cur.execute("ALTER TABLE leituras ADD COLUMN IF NOT EXISTS capa_url TEXT")
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS estantes (
                        id SERIAL PRIMARY KEY,
                        nome TEXT NOT NULL
                    )
                    """
                )
                cur.execute("ALTER TABLE leituras ADD COLUMN IF NOT EXISTS estante_id INTEGER")
            else:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS leituras (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        titulo TEXT NOT NULL,
                        autor TEXT NOT NULL,
                        estado TEXT NOT NULL,
                        pagina_atual INTEGER DEFAULT 0,
                        notas TEXT,
                        capa_url TEXT
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS estantes (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        nome TEXT NOT NULL
                    )
                    """
                )
                cur.execute("PRAGMA table_info(leituras)")
                colunas = {row["name"] for row in cur.fetchall()}
                if "capa_url" not in colunas:
                    cur.execute("ALTER TABLE leituras ADD COLUMN capa_url TEXT")
                if "estante_id" not in colunas:
                    cur.execute("ALTER TABLE leituras ADD COLUMN estante_id INTEGER")
        conn.commit()


def preparar_capa(ficheiro_upload, url_imagem: str) -> str:
    if ficheiro_upload is not None:
        dados = ficheiro_upload.getvalue()
        mime = ficheiro_upload.type or "image/jpeg"
        b64 = base64.b64encode(dados).decode("utf-8")
        return f"data:{mime};base64,{b64}"

    url_limpa = url_imagem.strip()
    if url_limpa.startswith(("http://", "https://")):
        return url_limpa
    return ""


def adicionar_leitura(
    titulo: str,
    autor: str,
    estado: str,
    pagina_atual: int,
    notas: str,
    capa_url: str,
    estante_id: int | None = None,
) -> None:
    with get_connection() as conn:
        with closing(conn.cursor()) as cur:
            cur.execute(
                f"""
                INSERT INTO leituras (titulo, autor, estado, pagina_atual, notas, capa_url, estante_id)
                VALUES ({PH}, {PH}, {PH}, {PH}, {PH}, {PH}, {PH})
                """,
                (
                    titulo.strip(),
                    autor.strip(),
                    estado,
                    pagina_atual,
                    notas.strip(),
                    capa_url.strip(),
                    estante_id,
                ),
            )
        conn.commit()


def listar_leituras():
    with get_connection() as conn:
        with closing(conn.cursor()) as cur:
            cur.execute("SELECT * FROM leituras ORDER BY id DESC")
            return cur.fetchall()


# --- estantes --------------------------------------------------------------
def listar_estantes():
    with get_connection() as conn:
        with closing(conn.cursor()) as cur:
            cur.execute("SELECT * FROM estantes ORDER BY id")
            return cur.fetchall()


def criar_estante(nome: str) -> None:
    with get_connection() as conn:
        with closing(conn.cursor()) as cur:
            cur.execute(f"INSERT INTO estantes (nome) VALUES ({PH})", (nome.strip(),))
        conn.commit()


def renomear_estante(estante_id: int, nome: str) -> None:
    with get_connection() as conn:
        with closing(conn.cursor()) as cur:
            cur.execute(
                f"UPDATE estantes SET nome = {PH} WHERE id = {PH}",
                (nome.strip(), estante_id),
            )
        conn.commit()


def apagar_estante(estante_id: int) -> None:
    """Apaga a estante; os livros ficam guardados, apenas sem estante."""
    with get_connection() as conn:
        with closing(conn.cursor()) as cur:
            cur.execute(
                f"UPDATE leituras SET estante_id = NULL WHERE estante_id = {PH}",
                (estante_id,),
            )
            cur.execute(f"DELETE FROM estantes WHERE id = {PH}", (estante_id,))
        conn.commit()


def definir_livros_da_estante(estante_id: int, ids_livros: list[int]) -> None:
    """Põe exatamente estes livros na estante (move-os de outras estantes se for preciso)."""
    with get_connection() as conn:
        with closing(conn.cursor()) as cur:
            cur.execute(
                f"UPDATE leituras SET estante_id = NULL WHERE estante_id = {PH}",
                (estante_id,),
            )
            for livro_id in ids_livros:
                cur.execute(
                    f"UPDATE leituras SET estante_id = {PH} WHERE id = {PH}",
                    (estante_id, livro_id),
                )
        conn.commit()


# ---------------------------------------------------------------------------
# Visual da estante
# ---------------------------------------------------------------------------
CSS_ESTANTE = """
<style>
.prateleira{display:flex;align-items:flex-end;gap:4px;padding:14px 14px 0 14px;
  min-height:150px;overflow-x:auto;background:linear-gradient(rgba(255,255,255,.6),rgba(196,219,255,.75));
  border-radius:8px 8px 0 0;box-shadow:inset 0 6px 12px rgba(47,111,228,.18);}
.tabua{height:16px;margin-bottom:22px;border-radius:0 0 8px 8px;
  background:linear-gradient(#ffffff,#8fb2f2);box-shadow:0 5px 8px rgba(31,76,160,.25);}
.livro{flex:0 0 auto;position:relative;border-radius:3px 3px 1px 1px;
  box-shadow:inset -3px 0 5px rgba(0,0,0,.35),inset 2px 0 2px rgba(255,255,255,.12),1px 0 2px rgba(0,0,0,.4);
  transition:transform .15s ease;cursor:default;}
.livro:hover{transform:translateY(-8px);}
.livro.lombada{display:flex;align-items:center;justify-content:center;overflow:hidden;
  border-top:4px solid rgba(255,255,255,.25);}
.livro.lombada span{writing-mode:vertical-rl;transform:rotate(180deg);color:#fff;
  font-size:12px;font-weight:600;letter-spacing:.3px;max-height:92%;overflow:hidden;
  text-overflow:ellipsis;white-space:nowrap;text-shadow:0 1px 1px rgba(0,0,0,.5);}
.livro.capa{width:74px;height:112px;overflow:hidden;}
.livro.capa img{width:100%;height:100%;object-fit:cover;display:block;}
.livro.capa.a-ler::after,.livro.lombada.a-ler::after{content:"";position:absolute;top:0;right:5px;
  width:8px;height:22px;background:#d9534f;clip-path:polygon(0 0,100% 0,100% 100%,50% 75%,0 100%);}
.estante-vazia{color:#5a7bb8;font-size:13px;padding:0 0 18px 4px;align-self:center;}
</style>
"""


def _dimensoes_e_cor(titulo: str) -> tuple[int, int, int]:
    """Altura, largura e tom da lombada, estáveis para o mesmo título."""
    h = hashlib.md5(titulo.encode("utf-8")).digest()
    altura = 108 + h[0] % 36
    largura = 34 + h[1] % 16
    tom = int.from_bytes(h[2:4], "big") % 360
    return altura, largura, tom


def _html_livro(item) -> str:
    titulo = item["titulo"] or ""
    autor = item["autor"] or ""
    estado = item["estado"] or ""
    capa = item["capa_url"] if "capa_url" in item.keys() else None
    dica = html.escape(f"{titulo} — {autor} ({estado})", quote=True)
    extra = " a-ler" if estado == "A ler" else ""

    if capa:
        return (
            f'<div class="livro capa{extra}" title="{dica}">'
            f'<img src="{html.escape(capa, quote=True)}" alt="{dica}"></div>'
        )

    altura, largura, tom = _dimensoes_e_cor(titulo)
    return (
        f'<div class="livro lombada{extra}" title="{dica}" '
        f'style="height:{altura}px;width:{largura}px;background:hsl({tom},42%,34%);">'
        f"<span>{html.escape(titulo)}</span></div>"
    )


def desenhar_estante(livros: list) -> None:
    """Desenha os livros em prateleiras de madeira, LIVROS_POR_PRATELEIRA por prateleira."""
    if not livros:
        st.markdown(
            '<div class="prateleira"><div class="estante-vazia">Estante vazia.</div></div>'
            '<div class="tabua"></div>',
            unsafe_allow_html=True,
        )
        return

    blocos = []
    for i in range(0, len(livros), LIVROS_POR_PRATELEIRA):
        grupo = livros[i : i + LIVROS_POR_PRATELEIRA]
        blocos.append(
            '<div class="prateleira">'
            + "".join(_html_livro(item) for item in grupo)
            + '</div><div class="tabua"></div>'
        )
    st.markdown("".join(blocos), unsafe_allow_html=True)


def rotulo_livro(item) -> str:
    return f"{item['titulo']} — {item['autor']}"


# ---------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title=NOME_APP,
    page_icon="📖",
    layout="wide",
    initial_sidebar_state="collapsed",
)

injetar_manifest_pwa()
tema.aplicar()
exigir_autenticacao()
init_db()
pessoal.iniciar_tabelas(get_connection, USAR_POSTGRES)

st.markdown(CSS_ESTANTE, unsafe_allow_html=True)

PAGINAS = [
    ("🏠", "Hoje"),
    ("📅", "Semana"),
    ("🌌", "Ano"),
    ("🎯", "Objetivos"),
    ("🎓", "Faculdade"),
    ("💶", "Gastos"),
    ("📚", "Livros"),
    ("🗄️", "Estantes"),
    ("🏋️", "Treino"),
    ("💧", "Água"),
    ("💊", "Medicação"),
    ("🎂", "Aniversários"),
    ("📎", "Apoio"),
    ("🏅", "Conquistas"),
]
ICONES = dict((nome, icone) for icone, nome in PAGINAS)

with st.sidebar:
    st.markdown(
        f'<div class="marca"><div class="logo">📖</div><div>{NOME_APP}</div></div>',
        unsafe_allow_html=True,
    )
    botao_sair()
    st.caption(
        "Modo cloud ativo (PostgreSQL)"
        if USAR_POSTGRES
        else "Modo local ativo (SQLite: os dados perdem-se se a app reiniciar)"
    )

# barra de navegação flutuante, em baixo
with st.container(key="dock"):
    pagina = st.radio(
        "Navegar",
        [nome for _, nome in PAGINAS],
        horizontal=True,
        label_visibility="collapsed",
        key="nav",
        format_func=lambda n: f"{ICONES[n]}  \n{n}",
    )

db_jogo = pessoal.BD(get_connection, PH)
saude.sincronizar_tudo(db_jogo)
jogo.verificar_bonus(db_jogo)
if pagina not in ("Hoje", "Conquistas"):
    jogo.hud_compacto(db_jogo)

estantes = listar_estantes()
leituras = listar_leituras()
nomes_estantes = {0: "Sem estante"} | {e["id"]: e["nome"] for e in estantes}


# ------------------------------ Página: Livros ------------------------------
if pagina == "Livros":
    st.markdown('<h1 class="titulo-jogo">📚 Livros</h1>', unsafe_allow_html=True)
    with st.form("novo_livro", clear_on_submit=True):
        st.subheader("Adicionar livro")
        titulo = st.text_input("Título")
        autor = st.text_input("Autor")

        col1, col2 = st.columns(2)
        with col1:
            estado = st.selectbox("Estado", ["A ler", "Concluído", "Por ler"])
        with col2:
            pagina_atual = st.number_input("Página atual", min_value=0, step=1, value=0)

        estante_escolhida = st.selectbox(
            "Estante",
            options=list(nomes_estantes.keys()),
            format_func=lambda k: nomes_estantes[k],
        )

        st.markdown("**Imagem da capa** (escolhe um ficheiro ou cola um link)")
        col_img1, col_img2 = st.columns(2)
        with col_img1:
            ficheiro_capa = st.file_uploader(
                "Carregar imagem",
                type=["png", "jpg", "jpeg", "webp"],
            )
        with col_img2:
            url_capa = st.text_input("Ou URL da capa", placeholder="https://...")

        notas = st.text_area("Notas / Resumo")
        submitted = st.form_submit_button("Guardar leitura", width="stretch")

        if submitted:
            if titulo.strip() and autor.strip():
                capa_final = preparar_capa(ficheiro_capa, url_capa)
                adicionar_leitura(
                    titulo,
                    autor,
                    estado,
                    int(pagina_atual),
                    notas,
                    capa_final,
                    estante_escolhida or None,
                )
                pessoal.ganhar_xp(db_jogo, "livro", pessoal.XP_LIVRO)
                st.success("Leitura guardada!")
                st.rerun()
            else:
                st.error("Preenche pelo menos o título e o autor.")

    st.divider()
    st.subheader("Os meus livros")

    if not leituras:
        st.info("Ainda não tens livros registados.")
    else:
        for item in leituras:
            capa = item["capa_url"] if "capa_url" in item.keys() else None
            nome_estante = nomes_estantes.get(item["estante_id"]) if item["estante_id"] else None
            with st.container(border=True, key=f"livro_{item['id']}"):
                if capa:
                    col_capa, col_info = st.columns([1, 3])
                    with col_capa:
                        st.image(capa, width="stretch")
                    with col_info:
                        st.markdown(f"**{item['titulo']}** — *{item['autor']}*")
                        st.write(f"Estado: **{item['estado']}** | Página: **{item['pagina_atual']}**")
                        if nome_estante:
                            st.caption(f"🗄️ {nome_estante}")
                        if item["notas"]:
                            st.write(item["notas"])
                else:
                    st.markdown(f"**{item['titulo']}** — *{item['autor']}*")
                    st.write(f"Estado: **{item['estado']}** | Página: **{item['pagina_atual']}**")
                    if nome_estante:
                        st.caption(f"🗄️ {nome_estante}")
                    if item["notas"]:
                        st.write(item["notas"])

# ----------------------------- Página: Estantes -----------------------------
if pagina == "Estantes":
    st.markdown('<h1 class="titulo-jogo">🗄️ Estantes</h1>', unsafe_allow_html=True)
    with st.form("nova_estante", clear_on_submit=True):
        st.subheader("Criar estante")
        nome_estante_novo = st.text_input("Nome da estante", placeholder="Ex.: Ficção, Favoritos 2026…")
        criar = st.form_submit_button("Criar estante", width="stretch")
        if criar:
            if nome_estante_novo.strip():
                criar_estante(nome_estante_novo)
                st.rerun()
            else:
                st.error("Escreve um nome para a estante.")

    st.divider()

    if not estantes:
        st.info("Ainda não tens estantes. Cria a primeira acima e depois escolhe os livros que lhe pertencem.")

    opcoes_livros = {item["id"]: rotulo_livro(item) for item in leituras}

    for est in estantes:
        livros_da_estante = [l for l in leituras if l["estante_id"] == est["id"]]
        st.subheader(f"🗄️ {est['nome']} ({len(livros_da_estante)})")
        desenhar_estante(livros_da_estante)

        with st.expander("Gerir estante"):
            if opcoes_livros:
                escolhidos = st.multiselect(
                    "Livros nesta estante",
                    options=list(opcoes_livros.keys()),
                    default=[l["id"] for l in livros_da_estante],
                    format_func=lambda k: opcoes_livros[k],
                    key=f"livros_estante_{est['id']}",
                    help="Um livro só pode estar numa estante. Se o escolheres aqui, sai da outra.",
                )
                if st.button("Guardar livros", key=f"guardar_{est['id']}", width="stretch"):
                    definir_livros_da_estante(est["id"], escolhidos)
                    st.rerun()
            else:
                st.caption("Adiciona livros no separador Livros para os pôr aqui.")

            novo_nome = st.text_input("Mudar o nome", value=est["nome"], key=f"nome_{est['id']}")
            if st.button("Guardar nome", key=f"renomear_{est['id']}", width="stretch"):
                if novo_nome.strip():
                    renomear_estante(est["id"], novo_nome)
                    st.rerun()

            confirmar = st.checkbox(
                "Quero apagar esta estante (os livros não são apagados)",
                key=f"confirmar_{est['id']}",
            )
            if st.button("Apagar estante", key=f"apagar_{est['id']}", disabled=not confirmar):
                apagar_estante(est["id"])
                st.rerun()

    livros_soltos = [l for l in leituras if not l["estante_id"] or l["estante_id"] not in nomes_estantes]
    if livros_soltos:
        st.subheader(f"📦 Sem estante ({len(livros_soltos)})")
        desenhar_estante(livros_soltos)

# ------------------------------ Outras páginas ------------------------------
if pagina == "Hoje":
    jogo.pagina_hoje(db_jogo)
elif pagina == "Semana":
    agenda.tab_semana(get_connection, PH)
elif pagina == "Ano":
    agenda.tab_ano(get_connection, PH)
elif pagina == "Objetivos":
    pessoal.tab_objetivos(get_connection, PH)
elif pagina == "Faculdade":
    pessoal.tab_faculdade(get_connection, PH)
elif pagina == "Gastos":
    pessoal.tab_gastos(get_connection, PH)
elif pagina == "Treino":
    pessoal.tab_treino(get_connection, PH)
elif pagina == "Água":
    saude.tab_agua(get_connection, PH)
elif pagina == "Medicação":
    saude.tab_medicacao(get_connection, PH)
elif pagina == "Aniversários":
    agenda.tab_aniversarios(get_connection, PH)
elif pagina == "Apoio":
    apoio.tab_apoio(get_connection, PH)
elif pagina == "Conquistas":
    jogo.pagina_conquistas(db_jogo)
    jogo.pagina_conquistas(db_jogo)
