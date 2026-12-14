import os
import math
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Estacionamento Rotativo", layout="wide")

# ---- CSS: tema claro + header fixo no topo ----
st.markdown("""
<style>
.stApp { background-color: #ffffff; }

/* conteúdo abaixo do header fixo */
[data-testid="stMain"] .block-container { padding-top: 6.5rem !important; }

/* letras escuras no corpo, mesmo no modo escuro do SO */
[data-testid="stMain"] h1, [data-testid="stMain"] h2, [data-testid="stMain"] h3 { color: #2c4468 !important; }
[data-testid="stMain"] p, [data-testid="stMain"] label, [data-testid="stMain"] li { color: #1f2937 !important; }
[data-testid="stMetric"] * { color: #1f2937 !important; }
[data-testid="stMetric"] { background-color: #f1f5f9; border-left: 5px solid #3d5a80; padding: 10px 15px; }

/* campos claros, letra escura */
[data-testid="stNumberInputContainer"], [data-testid="stTextInputRootElement"], [data-testid="stSelectbox"] div:has(> input) {
    background-color: #f1f5f9 !important; border: 1px solid #cbd5e1 !important;
}
[data-testid="stNumberInputField"], [data-testid="stTextInputField"], [data-testid="stSelectbox"] input {
    background-color: #f1f5f9 !important; color: #1f2937 !important;
    -webkit-text-fill-color: #1f2937 !important;
}
[data-testid="stNumberInputStepUp"], [data-testid="stNumberInputStepDown"] { background-color: #e2e8f0 !important; color: #1f2937 !important; }
[data-testid="stSelectbox"] svg { color: #1f2937 !important; fill: #1f2937 !important; }

/* alerts */
[data-testid="stAlertContainer"] * { color: #1f2937 !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) { background-color: #dcfce7 !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) { background-color: #dbeafe !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) { background-color: #fef9c3 !important; }
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) { background-color: #fee2e2 !important; }

/* botões azuis */
.stButton button, [data-testid="stFormSubmitButton"] button { background-color: #3d5a80; border: none; }
.stButton button p, [data-testid="stFormSubmitButton"] button p { color: white !important; }

/* ---- HEADER FIXO ---- */
.est-header {
    position: fixed; top: 0; left: 0; right: 0; z-index: 999;
    background: #ffffff; border-bottom: 1px solid #e2e8f0;
}
.est-topbar { height: 6px; background: #3d5a80; }
.est-nav {
    display: flex; align-items: center; justify-content: space-between;
    max-width: 1400px; margin: 0 auto; padding: 0.75rem 1.25rem;
}
.est-brand { font-size: 1.15rem; font-weight: 700; color: #2c4468; letter-spacing: .2px; }
.est-items { display: flex; gap: .25rem; }
.est-item {
    display: inline-block; padding: .55rem .9rem; border-radius: 6px;
    color: #1f2937; text-decoration: none; font-weight: 500;
    border-bottom: 2px solid transparent;
}
.est-item:hover { background: #f1f5f9; }
.est-item.active { background: #f1f5f9; border-bottom: 2px solid #3d5a80; color: #2c4468; font-weight: 700; }

/* popover no header */
div[data-testid="stPopover"] { margin: 0; }
div[data-testid="stPopover"] > button { background: #f1f5f9; border: 1px solid #cbd5e1; color: #1f2937; padding: .35rem .7rem; }
</style>
""", unsafe_allow_html=True)

ARQ_VAGAS = "estacionamento_vagas.csv"
ARQ_PATIO = "estacionamento_patio.csv"
ARQ_HISTORICO = "estacionamento_historico.csv"
FORMATO = "%d/%m/%Y %H:%M:%S"
TOLERANCIA = 15  # até 15 minutos não paga nada

TARIFAS = {
    "Carro": {"primeira": 8.00, "adicional": 4.00},
    "Moto":  {"primeira": 5.00, "adicional": 2.50},
}


# ---- CSV ----
def carregar_csv(caminho):
    return pd.read_csv(caminho).to_dict(orient="records") if os.path.exists(caminho) else []


def salvar_csv(caminho, lista, colunas):
    pd.DataFrame(lista, columns=colunas).to_csv(caminho, index=False)


# ---- SESSION STATE ----
if "vagas" not in st.session_state:
    d = carregar_csv(ARQ_VAGAS)
    st.session_state.vagas = {"Carro": int(d[0]["Carro"]), "Moto": int(d[0]["Moto"])} if d else {"Carro": 20, "Moto": 10}
if "patio" not in st.session_state:
    st.session_state.patio = carregar_csv(ARQ_PATIO)
if "historico" not in st.session_state:
    st.session_state.historico = carregar_csv(ARQ_HISTORICO)
if "pagina" not in st.session_state:
    st.session_state.pagina = "Entrada"


# ---- REGRAS ----
def limpar_placa(t):
    return t.replace("-", "").replace(" ", "").upper()


def placa_valida(p):
    return (len(p) == 7 and p[:3].isalpha() and p[3].isdigit()
            and p[4].isalnum() and p[5:].isdigit())


def contar_ocupadas(tipo):
    return sum(1 for v in st.session_state.patio if v["tipo"] == tipo)


def minutos_passados(entrada, agora):
    return max((agora - datetime.strptime(entrada, FORMATO)).total_seconds() / 60, 0)


def filtrar(lista, busca, tipo):
    b = limpar_placa(busca)
    return [i for i in lista
            if (tipo == "Todos" or i["tipo"] == tipo) and b in i["placa"]]


def calcular_valor(tipo, minutos):
    if minutos <= TOLERANCIA:
        return 0, 0.0
    horas = math.ceil(minutos / 60)
    t = TARIFAS[tipo]
    return horas, t["primeira"] + (horas - 1) * t["adicional"]


# ---- HEADER (faixa fina + nav horizontal + popover de Configuração) ----
def montar_header():
    st.markdown('<div class="est-header"><div class="est-topbar"></div></div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns([3, 6, 1])
    with c1:
        st.markdown('<div class="est-brand">Estacionamento Rotativo</div>', unsafe_allow_html=True)
    with c2:
        cols = st.columns(4)
        for col, nome in zip(cols, ["Entrada", "Pátio", "Saída", "Relatório"]):
            with col:
                if st.button(nome, key=f"nav_{nome}", use_container_width=True):
                    st.session_state.pagina = nome
                    st.rerun()
    with c3:
        with st.popover("..."):
            if st.button("Configurações", key="abrir_cfg", use_container_width=True):
                st.session_state.pagina = "Configuração"
                st.rerun()

    # destaca o item ativo via CSS injetado (marca o botão correspondente)
    if st.session_state.pagina in ("Entrada", "Pátio", "Saída", "Relatório"):
        st.markdown(f"""
        <style>
        button[key="nav_{st.session_state.pagina}"] {{
            background: #f1f5f9 !important; border-bottom: 2px solid #3d5a80 !important;
        }}
        button[key="nav_{st.session_state.pagina}"] p {{ color: #2c4468 !important; font-weight: 700; }}
        </style>
        """, unsafe_allow_html=True)


montar_header()
pagina = st.session_state.pagina


# ---- TELA: CONFIGURAÇÃO ----
if pagina == "Configuração":
    st.title("Configuração")
    st.caption("Defina quantas vagas o estacionamento tem.")

    vc = st.number_input("Vagas de carro", min_value=0, step=1, value=st.session_state.vagas["Carro"])
    vm = st.number_input("Vagas de moto",  min_value=0, step=1, value=st.session_state.vagas["Moto"])

    if st.button("Salvar"):
        if vc + vm <= 0:
            st.error("O estacionamento precisa ter pelo menos uma vaga.")
        elif vc < contar_ocupadas("Carro") or vm < contar_ocupadas("Moto"):
            st.error("Não dá para ter menos vagas do que veículos que já estão no pátio.")
        else:
            st.session_state.vagas = {"Carro": int(vc), "Moto": int(vm)}
            salvar_csv(ARQ_VAGAS, [st.session_state.vagas], ["Carro", "Moto"])
            st.success("Vagas salvas!")

    st.subheader("Tabela de preços")
    st.write(f"Até {TOLERANCIA} minutos: grátis")
    for tipo in TARIFAS:
        st.write(f"{tipo}: R$ {TARIFAS[tipo]['primeira']:.2f} na 1ª hora e R$ {TARIFAS[tipo]['adicional']:.2f} por hora adicional")


# ---- TELA: ENTRADA ----
elif pagina == "Entrada":
    st.title("Entrada de Veículo")
    st.caption("Digite a placa e escolha o tipo. O horário de entrada é marcado sozinho.")

    col1, col2 = st.columns(2)
    col1.metric("Vagas livres (carros)", st.session_state.vagas["Carro"] - contar_ocupadas("Carro"))
    col2.metric("Vagas livres (motos)",  st.session_state.vagas["Moto"]  - contar_ocupadas("Moto"))

    with st.form("form_entrada", clear_on_submit=True):
        placa_digitada = st.text_input("Placa", max_chars=8, placeholder="ABC1D23 ou ABC-1234")
        tipo = st.selectbox("Tipo de veículo", ["Carro", "Moto"])
        teste = st.number_input("Minutos já estacionado (só para teste, deixe 0)", min_value=0, step=1)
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
            st.session_state.patio.append({"placa": placa, "tipo": tipo, "entrada": entrada.strftime(FORMATO)})
            salvar_csv(ARQ_PATIO, st.session_state.patio, ["placa", "tipo", "entrada"])
            st.success(f"Entrada registrada: {placa} ({tipo}).")


# ---- TELA: PÁTIO ----
elif pagina == "Pátio":
    st.title("Pátio em Tempo Real")
    st.caption("Veículos que estão dentro agora. Clique em atualizar para recalcular os tempos.")
    st.button("Atualizar")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Carros no pátio", contar_ocupadas("Carro"))
    c2.metric("Vagas restantes (carros)", st.session_state.vagas["Carro"] - contar_ocupadas("Carro"))
    c3.metric("Motos no pátio", contar_ocupadas("Moto"))
    c4.metric("Vagas restantes (motos)", st.session_state.vagas["Moto"] - contar_ocupadas("Moto"))

    ca, cb = st.columns(2)
    busca = ca.text_input("Buscar por placa")
    filtro = cb.selectbox("Tipo", ["Todos", "Carro", "Moto"])

    agora = datetime.now()
    linhas = []
    for v in filtrar(st.session_state.patio, busca, filtro):
        m = minutos_passados(v["entrada"], agora)
        _, valor = calcular_valor(v["tipo"], m)
        linhas.append({
            "Placa": v["placa"], "Tipo": v["tipo"], "Entrada": v["entrada"],
            "Permanência (min)": int(m), "Valor até agora (R$)": round(valor, 2),
        })
    if linhas:
        st.dataframe(linhas)
    else:
        st.info("Nenhum veículo encontrado.")


# ---- TELA: SAÍDA ----
elif pagina == "Saída":
    st.title("Saída e Cobrança")
    st.caption("Escolha a placa, confira o valor e confirme para liberar a vaga.")

    if not st.session_state.patio:
        st.info("Não há veículos no pátio.")
    else:
        escolha = st.selectbox("Placa", [v["placa"] for v in st.session_state.patio])
        veiculo = next(v for v in st.session_state.patio if v["placa"] == escolha)

        agora = datetime.now()
        m = minutos_passados(veiculo["entrada"], agora)
        horas, valor = calcular_valor(veiculo["tipo"], m)

        st.write(f"Tipo: **{veiculo['tipo']}** | Entrada: **{veiculo['entrada']}**")
        st.write(f"Permanência: **{int(m)} minutos** | Horas cobradas: **{horas}**")
        if valor == 0:
            st.info(f"Dentro da tolerância de {TOLERANCIA} minutos, não cobra nada.")
        st.subheader(f"Total a pagar: R$ {valor:.2f}")

        if st.button("Confirmar saída"):
            st.session_state.historico.append({
                "placa": veiculo["placa"], "tipo": veiculo["tipo"],
                "entrada": veiculo["entrada"], "saida": agora.strftime(FORMATO),
                "minutos": int(m), "valor": round(valor, 2),
            })
            st.session_state.patio.remove(veiculo)
            salvar_csv(ARQ_HISTORICO, st.session_state.historico,
                       ["placa", "tipo", "entrada", "saida", "minutos", "valor"])
            salvar_csv(ARQ_PATIO, st.session_state.patio, ["placa", "tipo", "entrada"])
            st.success(f"Saída registrada. Vaga liberada e R$ {valor:.2f} no caixa.")


# ---- TELA: RELATÓRIO ----
elif pagina == "Relatório":
    st.title("Painel de Resumo")

    caixa = sum(h["valor"] for h in st.session_state.historico)
    ocupadas = len(st.session_state.patio)
    total = st.session_state.vagas["Carro"] + st.session_state.vagas["Moto"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Veículos atendidos", len(st.session_state.historico))
    c2.metric("Vagas ocupadas", f"{ocupadas} de {total}")
    c3.metric("Vagas livres", total - ocupadas)
    c4.metric("Saldo em caixa", f"R$ {caixa:.2f}")

    st.subheader("Histórico de saídas")
    ca, cb = st.columns(2)
    busca = ca.text_input("Buscar placa")
    filtro = cb.selectbox("Tipo", ["Todos", "Carro", "Moto"])

    linhas = [{
        "Placa": h["placa"], "Tipo": h["tipo"], "Entrada": h["entrada"],
        "Saída": h["saida"], "Permanência (min)": h["minutos"], "Valor pago (R$)": h["valor"],
    } for h in filtrar(st.session_state.historico, busca, filtro)]

    if linhas:
        st.dataframe(linhas)
    else:
        st.info("Nenhuma saída encontrada.")