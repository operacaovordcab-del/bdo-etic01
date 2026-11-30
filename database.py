import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

@st.cache_resource
def get_gsheet_client():
    creds_dict = dict(st.secrets["gcp_service_account"])
    creds = Credentials.from_service_account_info(creds_dict, scopes=SCOPES)
    return gspread.authorize(creds)

def get_spreadsheet():
    client = get_gsheet_client()
    return client.open_by_key(st.secrets["sheets"]["spreadsheet_id"])

@st.cache_data(ttl=45)
def carregar_aba(nome_aba: str) -> pd.DataFrame:
    sh = get_spreadsheet()
    ws = sh.worksheet(nome_aba)
    dados = ws.get_all_records()
    return pd.DataFrame(dados)

def limpar_cache():
    carregar_aba.clear()

def inserir_linha(nome_aba: str, valores: list):
    sh = get_spreadsheet()
    ws = sh.worksheet(nome_aba)
    ws.append_row(valores, value_input_option="USER_ENTERED")
    limpar_cache()

def excluir_linha_por_id(nome_aba: str, coluna_id: str, valor_id: str) -> bool:
    sh = get_spreadsheet()
    ws = sh.worksheet(nome_aba)
    registros = ws.get_all_records()
    for idx, row in enumerate(registros, start=2):  # linha 1 é cabeçalho
        if str(row.get(coluna_id)) == str(valor_id):
            ws.delete_rows(idx)
            limpar_cache()
            return True
    return False
