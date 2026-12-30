"""Tema azul e branco (vidro + jogo) para toda a app."""

import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fredoka:wght@400;500;600;700&family=Nunito:wght@400;600;700;800&display=swap');

:root{--azul:#2f6fe4;--azul-esc:#12305f;--azul-cl:#7fb0ff;--vidro:rgba(255,255,255,.66);--borda:rgba(255,255,255,.9);}

.stApp{
  background:
    radial-gradient(ellipse 380px 110px at 8% 103%,rgba(255,255,255,.95),rgba(255,255,255,0) 72%),
    radial-gradient(ellipse 560px 140px at 34% 108%,rgba(255,255,255,.9),rgba(255,255,255,0) 72%),
    radial-gradient(ellipse 470px 120px at 68% 104%,rgba(255,255,255,.92),rgba(255,255,255,0) 72%),
    radial-gradient(ellipse 400px 115px at 98% 108%,rgba(255,255,255,.95),rgba(255,255,255,0) 72%),
    radial-gradient(900px 520px at 6% -6%,rgba(255,255,255,.98),rgba(255,255,255,0) 62%),
    radial-gradient(800px 520px at 100% 8%,rgba(196,219,255,.95),rgba(255,255,255,0) 60%),
    linear-gradient(165deg,#eaf2ff 0%,#bcd5ff 48%,#86adf5 100%);
  background-attachment:fixed;
  color:var(--azul-esc);
}
[data-testid="stHeader"]{background:transparent;}
.stApp .stMarkdown,.stApp .stMarkdown p,.stApp label,.stApp li,.stApp input,.stApp textarea,
.stApp button p,.stApp [data-baseweb="select"] div{font-family:'Nunito',sans-serif;}
.stApp h1,.stApp h2,.stApp h3,.stApp h4,.titulo-jogo{font-family:'Fredoka','Nunito',sans-serif !important;
  color:var(--azul-esc);letter-spacing:.2px;}
.block-container{padding-top:2.2rem;max-width:1180px;padding-bottom:130px !important;}

/* barra lateral */
[data-testid="stSidebar"]{background:linear-gradient(180deg,rgba(255,255,255,.82),rgba(205,224,255,.78));
  backdrop-filter:blur(14px);border-right:1px solid var(--borda);}
.marca{display:flex;align-items:center;gap:10px;padding:6px 4px 14px 4px;font-family:'Fredoka',sans-serif;
  font-size:22px;font-weight:700;color:var(--azul-esc);}
.marca .logo{width:40px;height:40px;border-radius:14px;display:flex;align-items:center;justify-content:center;
  background:linear-gradient(145deg,#6fb0ff,#2f6fe4);box-shadow:0 6px 14px rgba(47,111,228,.35);font-size:22px;}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]{
  width:100%;padding:10px 14px;margin:3px 0;border-radius:16px;background:rgba(255,255,255,.6);
  border:1px solid rgba(255,255,255,.95);transition:transform .12s ease,box-shadow .12s ease;}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:hover{transform:translateX(3px);}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child{display:none;}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked){
  background:linear-gradient(135deg,#4f9bff,#2f6fe4);box-shadow:0 8px 18px rgba(47,111,228,.38);}
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) *{
  color:#fff !important;font-weight:800;}

/* cartões de vidro */
.gcard{background:var(--vidro);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);
  border:1px solid var(--borda);border-radius:22px;padding:16px 18px;
  box-shadow:0 10px 30px rgba(31,76,160,.16);margin-bottom:14px;}
.gcard h4{margin:0 0 8px 0;font-size:18px;font-family:'Fredoka',sans-serif;}
.gcard .sub{font-size:13px;opacity:.75;}
.gcard .grande{font-family:'Fredoka',sans-serif;font-size:30px;font-weight:600;line-height:1.1;}
[data-testid="stExpander"],[data-testid="stForm"],[data-testid="stMetric"],
[class*="st-key-uc_"],[class*="st-key-livro_"],[class*="st-key-recurso_"]{
  background:var(--vidro) !important;backdrop-filter:blur(10px);border:1px solid var(--borda) !important;
  border-radius:20px !important;box-shadow:0 8px 24px rgba(31,76,160,.12);}
[data-testid="stMetric"]{padding:12px 16px;}
[data-testid="stExpander"] details{border:none !important;}

/* botões 3D */
.stButton > button,[data-testid="stFormSubmitButton"] > button{
  border-radius:999px;border:1px solid rgba(47,111,228,.4);font-weight:800;color:var(--azul-esc);
  background:linear-gradient(180deg,#ffffff,#dfeaff);box-shadow:0 4px 0 rgba(47,111,228,.35);
  transition:transform .08s ease,box-shadow .08s ease;}
.stButton > button:hover,[data-testid="stFormSubmitButton"] > button:hover{
  transform:translateY(-1px);border-color:var(--azul);color:var(--azul);}
.stButton > button:active,[data-testid="stFormSubmitButton"] > button:active{
  transform:translateY(3px);box-shadow:0 1px 0 rgba(47,111,228,.35);}
div[data-baseweb="input"],div[data-baseweb="select"] > div,div[data-baseweb="textarea"]{
  border-radius:14px !important;background:rgba(255,255,255,.88) !important;}

/* XP, nível e sequência */
.xp-barra{height:16px;border-radius:999px;background:rgba(255,255,255,.8);
  border:1px solid rgba(47,111,228,.28);overflow:hidden;}
.xp-enche{height:100%;border-radius:999px;position:relative;overflow:hidden;
  background:linear-gradient(90deg,#69b0ff,#2f6fe4);transition:width .6s ease;}
.xp-enche::after{content:"";position:absolute;inset:0;
  background:linear-gradient(120deg,transparent 30%,rgba(255,255,255,.6) 50%,transparent 70%);
  animation:brilho 2.6s infinite;}
@keyframes brilho{0%{transform:translateX(-100%)}100%{transform:translateX(100%)}}
.nivel{flex:0 0 auto;width:68px;height:68px;border-radius:50%;display:flex;flex-direction:column;
  align-items:center;justify-content:center;color:#fff;font-family:'Fredoka',sans-serif;
  background:linear-gradient(145deg,#7fbaff,#2f6fe4);box-shadow:0 0 0 4px #fff,0 8px 18px rgba(47,111,228,.4);}
.nivel small{font-size:9px;letter-spacing:1.4px;opacity:.9;}
.nivel b{font-size:26px;line-height:1;}
.nivel.mini{width:46px;height:46px;box-shadow:0 0 0 3px #fff,0 5px 12px rgba(47,111,228,.35);}
.nivel.mini b{font-size:18px;}.nivel.mini small{font-size:7px;}
.chip{flex:0 0 auto;display:inline-flex;align-items:center;gap:6px;padding:7px 14px;border-radius:999px;
  background:#fff;border:1px solid rgba(47,111,228,.25);font-weight:800;box-shadow:0 3px 0 rgba(47,111,228,.2);}
.hero{display:flex;align-items:center;gap:16px;flex-wrap:wrap;}
.hero .meio{flex:1 1 220px;min-width:200px;}
.hero .titulo-nivel{font-family:'Fredoka',sans-serif;font-size:22px;font-weight:600;}
.xp-texto{font-size:12.5px;opacity:.8;margin-top:5px;}
.hud{display:flex;align-items:center;gap:14px;padding:10px 16px;}
.hud .meio{flex:1;min-width:0;}
.hud .linha{display:flex;justify-content:space-between;font-size:13px;font-weight:800;margin-bottom:4px;}

/* missões */
.missao{display:flex;align-items:center;gap:12px;padding:11px 14px;margin:8px 0;border-radius:16px;
  background:rgba(255,255,255,.78);border:1px solid rgba(255,255,255,.95);font-weight:700;}
.missao .mi{font-size:22px;}
.missao .xp{margin-left:auto;font-weight:800;color:var(--azul);}
.missao.feita{background:linear-gradient(135deg,#d5e6ff,#b6d3ff);}
.missao.feita span:nth-child(2){text-decoration:line-through;opacity:.7;}
.bonus{margin-top:6px;font-size:13px;font-weight:700;text-align:center;opacity:.85;}

/* medalhas */
.medalhas{display:grid;grid-template-columns:repeat(auto-fill,minmax(135px,1fr));gap:12px;}
.medalha{text-align:center;padding:16px 8px;border-radius:20px;background:rgba(255,255,255,.8);
  border:1px solid #fff;box-shadow:0 6px 18px rgba(31,76,160,.12);transition:transform .15s ease;}
.medalha:hover{transform:translateY(-4px) rotate(-1deg);}
.medalha .ico{font-size:38px;}
.medalha .nome{font-family:'Fredoka',sans-serif;font-weight:600;margin-top:4px;}
.medalha .desc{font-size:12px;opacity:.75;margin-top:2px;}
.medalha.bloq{filter:grayscale(1);opacity:.5;}

/* roda da vida */
.roda{display:flex;flex-direction:column;align-items:center;}
.roda svg{width:100%;max-width:290px;height:auto;}
.legenda-roda{display:flex;flex-wrap:wrap;justify-content:center;gap:6px 14px;font-size:13px;font-weight:700;margin-top:4px;}

/* histórico */
.hist{display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px dashed rgba(47,111,228,.25);font-size:14px;}
.hist:last-child{border-bottom:none;}

/* barra de navegação flutuante */
.st-key-dock{position:fixed !important;left:50%;bottom:14px;transform:translateX(-50%);z-index:1000;
  width:max-content;max-width:96vw;padding:6px 8px;border-radius:999px;overflow-x:auto;scrollbar-width:none;
  background:rgba(255,255,255,.76);backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);
  border:1px solid rgba(255,255,255,.95);box-shadow:0 14px 36px rgba(31,76,160,.3);}
.st-key-dock::-webkit-scrollbar{display:none;}
.st-key-dock [role="radiogroup"]{flex-direction:row !important;flex-wrap:nowrap !important;gap:4px !important;}
.st-key-dock label[data-baseweb="radio"]{margin:0 !important;padding:6px 12px !important;border-radius:999px;
  white-space:nowrap;text-align:center;transition:background .15s ease,transform .15s ease;}
.st-key-dock label[data-baseweb="radio"]:hover{transform:translateY(-3px);}
.st-key-dock label[data-baseweb="radio"] > div:first-child{display:none;}
.st-key-dock label[data-baseweb="radio"] p{font-size:11.5px;font-weight:800;line-height:1.25;margin:0;}
.st-key-dock label[data-baseweb="radio"]:has(input:checked){
  background:linear-gradient(135deg,#4f9bff,#2f6fe4);box-shadow:0 6px 16px rgba(47,111,228,.4);}
.st-key-dock label[data-baseweb="radio"]:has(input:checked) *{color:#fff !important;}

/* esfera de vidro e título do ano */
.orbe{flex:0 0 auto;width:84px;height:84px;border-radius:50%;animation:flutuar 4.5s ease-in-out infinite;
  background:radial-gradient(circle at 32% 28%,#fff 0 7%,rgba(255,255,255,.72) 8% 20%,rgba(160,200,255,.68) 42%,rgba(47,111,228,.8) 100%);
  box-shadow:inset -10px -12px 20px rgba(20,60,160,.4),inset 8px 8px 16px rgba(255,255,255,.6),0 16px 34px rgba(47,111,228,.35);}
@keyframes flutuar{0%,100%{transform:translateY(0)}50%{transform:translateY(-8px)}}
.hoje-topo,.ano-topo{display:flex;align-items:center;gap:18px;margin-bottom:10px;flex-wrap:wrap;}
.hoje-topo h1{margin:0;}
.hoje-topo .sub,.ano-topo .sub{font-size:14px;opacity:.8;font-weight:700;}
.ano-gigante{font-family:'Fredoka',sans-serif;font-size:84px;font-weight:700;line-height:1;
  background:linear-gradient(180deg,#ffffff 0%,#a9caff 55%,#2f6fe4 100%);-webkit-background-clip:text;
  background-clip:text;color:transparent;-webkit-text-stroke:2px rgba(255,255,255,.92);
  filter:drop-shadow(0 6px 10px rgba(31,76,160,.3));}

/* semana */
.semana-titulo{font-family:'Fredoka',sans-serif;font-size:20px;font-weight:600;margin:8px 0 10px;text-align:center;}
.semana{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:8px 0 16px;}
.dia{background:var(--vidro);backdrop-filter:blur(12px);border:1px solid var(--borda);border-radius:20px;
  padding:12px;box-shadow:0 8px 22px rgba(31,76,160,.14);min-height:150px;}
.dia.hoje{border:2px solid var(--azul);box-shadow:0 0 0 4px rgba(47,111,228,.18),0 10px 26px rgba(31,76,160,.22);}
.dia.feriado{background:linear-gradient(160deg,rgba(255,244,214,.88),rgba(255,255,255,.7));}
.dia-topo{display:flex;justify-content:space-between;align-items:baseline;font-family:'Fredoka',sans-serif;margin-bottom:8px;}
.dia-topo span{font-size:26px;font-weight:600;}
.aula{font-size:13px;padding:6px 8px;border-radius:12px;background:rgba(47,111,228,.12);margin:5px 0;}
.aula .hora{font-weight:800;color:var(--azul);}
.aula.riscado{text-decoration:line-through;opacity:.5;}
.tag{font-size:12.5px;font-weight:700;padding:5px 9px;border-radius:12px;margin:5px 0;}
.feriado-tag{background:#ffe9a8;}.aniv-tag{background:#ffd3e3;}.evento-tag{background:#e3dcff;}
.prazo-tag{background:#ffd5d8;}.treino-tag{background:#d3e8ff;}
.vazio{font-size:12px;opacity:.55;margin-top:6px;}

/* ano em pontos */
.grelha-ano{overflow-x:auto;padding:4px 0;}
.grelha-ano svg{width:100%;min-width:640px;height:auto;display:block;}
.pt-passado{fill:#2f6fe4;opacity:.85;}
.pt-futuro{fill:rgba(255,255,255,.92);stroke:#a9c6f8;stroke-width:1;}
.pt-hoje{fill:#fff;stroke:#2f6fe4;stroke-width:3;transform-box:fill-box;transform-origin:center;animation:pulsa 1.6s ease-in-out infinite;}
.pt-hoje-borda{stroke:#2f6fe4;stroke-width:3;}
.pt-feriado{fill:#ffb703;}.pt-aniv{fill:#ff7aa8;}.pt-prazo{fill:#e63946;}.pt-evento{fill:#7c5cff;}
@keyframes pulsa{0%,100%{transform:scale(1)}50%{transform:scale(1.35)}}
.legenda-ano{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:12.5px;font-weight:700;margin-top:10px;}
.legenda-ano i{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:5px;vertical-align:-1px;border:1px solid #a9c6f8;}
.legenda-ano .pt-passado{background:#2f6fe4;}.legenda-ano .pt-futuro{background:#fff;}
.legenda-ano .pt-hoje{background:#fff;border:2px solid #2f6fe4;animation:none;}
.legenda-ano .pt-feriado{background:#ffb703;}.legenda-ano .pt-aniv{background:#ff7aa8;}
.legenda-ano .pt-prazo{background:#e63946;}.legenda-ano .pt-evento{background:#7c5cff;}

/* aniversários */
.aniv{display:flex;align-items:center;gap:14px;padding:10px 8px;border-bottom:1px dashed rgba(47,111,228,.22);}
.aniv:last-child{border-bottom:none;}
.aniv-bolo{font-size:28px;}.aniv-info{flex:1;}
.aniv.hoje{background:linear-gradient(135deg,#dcebff,#ffffff);border-radius:16px;}

/* água */
.agua{text-align:center;}
.agua .copo svg{width:100%;max-width:210px;}
.onda{animation:onda 3.2s linear infinite;}
@keyframes onda{from{transform:translateX(0)}to{transform:translateX(90px)}}
</style>
"""


def aplicar() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
