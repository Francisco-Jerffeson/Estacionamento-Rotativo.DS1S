import os
import math
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Estacionamento Rotativo", layout="wide")

# ---------- CSS ----------
st.markdown("""
<style>
.stApp { background-color: #ffffff; }
[data-testid="stMain"] h1, [data-testid="stMain"] h2, [data-testid="stMain"] h3 { color: #2c4468 !important; }
[data-testid="stMain"] p, [data-testid="stMain"] label, [data-testid="stMain"] li { color: #1f2937 !important; }
[data-testid="stMetric"] * { color: #1f2937 !important; }
[data-testid="stMetric"] { background-color: #f1f5f9; border-left: 5px solid #3d5a80; padding: 10px 15px; }
[data-testid="stNumberInputContainer"], [data-testid="stTextInputRootElement"], [data-testid="stSelectbox"] div:has(> input) {
    background-color: #f1f5f9 !important; border: 1px solid #cbd5e1 !important;
}
[data-testid="stNumberInputField"], [data-testid="stTextInputField"], [data-testid="stSelectbox"] input {
    background-color: #f1f5f9 !important; color: #1f2937 !important; -webkit-text-fill-color: #1f2937 !important;
}
[data-testid="stNumberInputStepUp"], [data-testid="stNumberInputStepDown"] { background-color: #e2e8f0 !important; color: #1f2937 !important; }
[data-testid="stSelectbox"] svg { color: #1f2937 !important; fill: #1f2937 !important; }
[data-testid="stAlertContainer"] * { color: #1f2937 !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) { background-color: #dcfce7 !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) { background-color: #dbeafe !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) { background-color: #fef9c3 !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) { background-color: #fee2e2 !important; }
.stButton button, [data-testid="stFormSubmitButton"] button { background-color: #3d5a80; border: none; }
.stButton button p, [data-testid="stFormSubmitButton"] button p { color: white !important; }

/* ---- barra superior ---- */
.topo-faixa {
    background: #3d5a80; color: #ffffff; font-size: 12px;
    padding: 6px 24px; margin: -1rem -1rem 0 -1rem;
}
.topo-marca {
    color: #2c4468 !important; font-weight: 700; font-size: 20px;
    white-space: nowrap; padding-top: 6px;
}
/* botões do menu: sem fundo azul, só destaque no ativo */
div[data-testid="stHorizontalBlock"] .stButton > button {
    background: transparent !important; border: 1px solid transparent !important;
    padding: 6px 14px !important; min-height: 38px;
}
div[data-testid="stHorizontalBlock"] .stButton > button p {
    color: #1f2937 !important; font-weight: 500;
}
div[data-testid="stHorizontalBlock"] .stButton > button:hover {
    background: #f1f5f9 !important;
}
div[data-testid="stHorizontalBlock"] .stButton > button[kind="primary"] {
    background: #f1f5f9 !important; border-color: #3d5a80 !important;
}
div[data-testid="stHorizontalBlock"] .stButton > button[kind="primary"] p {
    color: #2c4468 !important; font-weight: 700;
}
/* popover "..." sem virar quadrado preto */
div[data-testid="stPopover"] button {
    background: transparent !important; border: 1px solid #cbd5e1 !important;
    color: #1f2937 !important; min-height: 38px;
}
div[data-testid="stPopover"] button svg { fill: #1f2937 !important; }
</style>
""", unsafe_allow_html=True)

ARQ_VAGAS = "estacionamento_vagas.csv"
ARQ_PATIO = "estacionamento_patio.csv"
ARQ_HISTORICO = "estacionamento_historico.csv"

FORMATO = "%d/%m/%Y %H:%M:%S"
TOLERANCIA = 15

TARIFAS = {
    "Carro": {"primeira": 8.00, "adicional": 4.00},
    "Moto": {"primeira": 5.00, "adicional": 2.50},
}


# ---------- CSV ----------
def carregar_csv(caminho):
    if os.path.exists(caminho):
        return pd.read_csv(caminho).to_dict(orient="records")
    return []


def salvar_csv(caminho, lista, colunas):
    pd.DataFrame(lista, columns=colunas).to_csv(caminho, index=False)


# ---------- SESSION STATE (inicializa UMA vez) ----------
if "vagas" not in st.session_state:
    dados = carregar_csv(ARQ_VAGAS)
    if len(dados) > 0:
        st.session_state.vagas = {"Carro": int(dados[0]["Carro"]), "Moto": int(dados[0]["Moto"])}
    else:
        st.session_state.vagas = {"Carro": 20, "Moto": 10}
if "patio" not in st.session_state:
    st.session_state.patio = carregar_csv(ARQ_PATIO)
if "historico" not in st.session_state:
    st.session_state.historico = carregar_csv(ARQ_HISTORICO)
if "pagina" not in st.session_state:
    st.session_state.pagina = "Entrada"


# ---------- REGRAS ----------
def limpar_placa(texto):
    return texto.replace("-", "").replace(" ", "").upper()


def placa_valida(placa):
    if len(placa) != 7:
        return False
    if not placa[:3].isalpha():
        return False
    if not placa[3].isdigit():
        return False
    if not placa[4].isalnum():
        return False
    if not placa[5:].isdigit():
        return False
    return True


def contar_ocupadas(tipo):
    return sum(1 for v in st.session_state.patio if v["tipo"] == tipo)


def vagas_livres(tipo):
    return st.session_state.vagas[tipo] - contar_ocupadas(tipo)


def minutos_passados(entrada, agora):
    inicio = datetime.strptime(entrada, FORMATO)
    return max((agora - inicio).total_seconds() / 60, 0)


def filtrar(lista, busca, tipo):
    b = limpar_placa(busca)
    return [
        item for item in lista
        if (tipo == "Todos" or item["tipo"] == tipo) and b in item["placa"]
    ]


def calcular_valor(tipo, minutos):
    if minutos <= TOLERANCIA:
        return 0, 0.0
    horas = math.ceil(minutos / 60)
    t = TARIFAS[tipo]
    return horas, t["primeira"] + (horas - 1) * t["adicional"]


def ir_para(pagina):
    st.session_state.pagina = pagina
    st.rerun()


# ---------- BARRA SUPERIOR ----------
st.markdown('<div class="topo-faixa">Estacionamento Rotativo</div>', unsafe_allow_html=True)

cols = st.columns([4, 1, 1, 1, 1, 0.7])
cols[0].markdown('<div class="topo-marca">Estacionamento Rotativo</div>', unsafe_allow_html=True)

for i, nome in enumerate(["Entrada", "Pátio", "Saída", "Relatório"]):
    ativo = st.session_state.pagina == nome
    if cols[i + 1].button(
        nome,
        key=f"nav_{nome}",
        use_container_width=True,
        type="primary" if ativo else "secondary",
    ):
        ir_para(nome)

with cols[5]:
    with st.popover("...", use_container_width=True):
        st.write("Configurações")
        if st.button("Abrir configurações", key="abrir_config"):
            ir_para("Configuração")


# ---------- TELAS ----------
pagina = st.session_state.pagina

if pagina == "Configuração":
    st.title("Configuração")
    st.caption("Defina quantas vagas o estacionamento tem.")

    vagas_carros = st.number_input("Vagas de carro", min_value=0, step=1,
                                   value=st.session_state.vagas["Carro"])
    vagas_motos = st.number_input("Vagas de moto", min_value=0, step=1,
                                  value=st.session_state.vagas["Moto"])

    if st.button("Salvar", key="salvar_vagas"):
        if vagas_carros + vagas_motos <= 0:
            st.error("O estacionamento precisa ter pelo menos uma vaga.")
        elif vagas_carros < contar_ocupadas("Carro") or vagas_motos < contar_ocupadas("Moto"):
            st.error("Não dá para ter menos vagas do que veículos que já estão no pátio.")
        else:
            st.session_state.vagas = {"Carro": int(vagas_carros), "Moto": int(vagas_motos)}
            salvar_csv(ARQ_VAGAS, [st.session_state.vagas], ["Carro", "Moto"])
            st.success("Vagas salvas!")

    st.subheader("Tabela de preços")
    st.write(f"Até {TOLERANCIA} minutos: grátis")
    for tipo in TARIFAS:
        st.write(f"{tipo}: R$ {TARIFAS[tipo]['primeira']:.2f} na 1ª hora e "
                 f"R$ {TARIFAS[tipo]['adicional']:.2f} por hora adicional")


elif pagina == "Entrada":
    st.title("Entrada de Veículo")
    st.caption("Digite a placa e escolha o tipo. O horário de entrada é marcado sozinho.")

    with st.form("form_entrada", clear_on_submit=True):
        placa_digitada = st.text_input("Placa", max_chars=8, placeholder="ABC1D23 ou ABC-1234")
        tipo = st.selectbox("Tipo de veículo", ["Carro", "Moto"])
        teste = st.number_input("Minutos já estacionado (só para teste, deixe 0)",
                                min_value=0, step=1)
        enviado = st.form_submit_button("Registrar entrada")

    if enviado:
        placa = limpar_placa(placa_digitada)
        if placa == "":
            st.error("Digite a placa do veículo.")
        elif not placa_valida(placa):
            st.error("Placa inválida. Use o formato ABC1234 ou ABC1D23.")
        elif any(v["placa"] == placa for v in st.session_state.patio):
            st.error("Essa placa já está dentro do estacionamento.")
        elif contar_ocupadas(tipo) >= st.session_state.vagas[tipo]:
            st.error(f"Não há vagas livres para {tipo.lower()}. Entrada bloqueada.")
        else:
            entrada = datetime.now() - timedelta(minutes=int(teste))
            st.session_state.patio.append({
                "placa": placa, "tipo": tipo, "entrada": entrada.strftime(FORMATO)
            })
            salvar_csv(ARQ_PATIO, st.session_state.patio, ["placa", "tipo", "entrada"])
            st.success(f"Entrada registrada: {placa} ({tipo}).")
            st.rerun()

    # métricas DEPOIS do form/append (corrige o bug da contagem dupla)
    col1, col2 = st.columns(2)
    col1.metric("Vagas livres (carros)", vagas_livres("Carro"))
    col2.metric("Vagas livres (motos)", vagas_livres("Moto"))


elif pagina == "Pátio":
    st.title("Pátio em Tempo Real")
    st.caption("Veículos que estão dentro agora.")
    if st.button("Atualizar", key="atualizar_patio"):
        st.rerun()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Carros no pátio", contar_ocupadas("Carro"))
    col2.metric("Vagas restantes (carros)", vagas_livres("Carro"))
    col3.metric("Motos no pátio", contar_ocupadas("Moto"))
    col4.metric("Vagas restantes (motos)", vagas_livres("Moto"))

    col_a, col_b = st.columns(2)
    busca = col_a.text_input("Buscar por placa", key="busca_patio")
    filtro = col_b.selectbox("Tipo", ["Todos", "Carro", "Moto"], key="filtro_patio")

    agora = datetime.now()
    linhas = []
    for v in filtrar(st.session_state.patio, busca, filtro):
        minutos = minutos_passados(v["entrada"], agora)
        _, valor = calcular_valor(v["tipo"], minutos)
        linhas.append({
            "Placa": v["placa"],
            "Tipo": v["tipo"],
            "Entrada": v["entrada"],
            "Permanência (min)": int(minutos),
            "Valor até agora (R$)": round(valor, 2),
        })

    if linhas:
        st.dataframe(linhas, use_container_width=True)
    else:
        st.info("Nenhum veículo encontrado.")


elif pagina == "Saída":
    st.title("Saída e Cobrança")
    st.caption("Escolha a placa, confira o valor e confirme para liberar a vaga.")

    if not st.session_state.patio:
        st.info("Não há veículos no pátio.")
    else:
        escolha = st.selectbox("Placa", [v["placa"] for v in st.session_state.patio],
                               key="saida_placa")
        veiculo = next(v for v in st.session_state.patio if v["placa"] == escolha)

        agora = datetime.now()
        minutos = minutos_passados(veiculo["entrada"], agora)
        horas, valor = calcular_valor(veiculo["tipo"], minutos)

        st.write(f"Tipo: **{veiculo['tipo']}** | Entrada: **{veiculo['entrada']}**")
        st.write(f"Permanência: **{int(minutos)} minutos** | Horas cobradas: **{horas}**")
        if valor == 0:
            st.info(f"Dentro da tolerância de {TOLERANCIA} minutos, não cobra nada.")
        st.subheader(f"Total a pagar: R$ {valor:.2f}")

        if st.button("Confirmar saída", key="confirmar_saida"):
            st.session_state.historico.append({
                "placa": veiculo["placa"],
                "tipo": veiculo["tipo"],
                "entrada": veiculo["entrada"],
                "saida": agora.strftime(FORMATO),
                "minutos": int(minutos),
                "valor": round(valor, 2),
            })
            st.session_state.patio.remove(veiculo)
            salvar_csv(ARQ_HISTORICO, st.session_state.historico,
                       ["placa", "tipo", "entrada", "saida", "minutos", "valor"])
            salvar_csv(ARQ_PATIO, st.session_state.patio, ["placa", "tipo", "entrada"])
            st.success(f"Saída registrada. Vaga liberada e R$ {valor:.2f} no caixa.")
            st.rerun()


elif pagina == "Relatório":
    st.title("Painel de Resumo")

    caixa = sum(h["valor"] for h in st.session_state.historico)
    ocupadas = len(st.session_state.patio)
    total = st.session_state.vagas["Carro"] + st.session_state.vagas["Moto"]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Veículos atendidos", len(st.session_state.historico))
    col2.metric("Vagas ocupadas", f"{ocupadas} de {total}")
    col3.metric("Vagas livres", total - ocupadas)
    col4.metric("Saldo em caixa", f"R$ {caixa:.2f}")

    st.subheader("Histórico de saídas")
    col_a, col_b = st.columns(2)
    busca = col_a.text_input("Buscar placa", key="busca_hist")
    filtro = col_b.selectbox("Tipo", ["Todos", "Carro", "Moto"], key="filtro_hist")

    linhas = []
    for h in filtrar(st.session_state.historico, busca, filtro):
        linhas.append({
            "Placa": h["placa"], "Tipo": h["tipo"], "Entrada": h["entrada"],
            "Saída": h["saida"], "Permanência (min)": h["minutos"],
            "Valor pago (R$)": h["valor"],
        })

    if linhas:
        st.dataframe(linhas, use_container_width=True)
    else:
        st.info("Nenhuma saída encontrada.")