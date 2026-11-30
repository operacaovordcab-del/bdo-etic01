import time
from io import BytesIO
from datetime import date
import streamlit as st
import pandas as pd
import plotly.express as px

from database import carregar_aba, inserir_linha, excluir_linha_por_id, limpar_cache
from utils import calcular_ciclo_bm, calcular_duracao_horas, validar_sobreposicao
from pdf_generator import gerar_pdf_bdo

st.set_page_config(
    page_title="Sistema BDO — Sonda ETIC-01",
    page_icon="🛢️",
    layout="wide"
)

# ---------------------------------------------------------
# AUTENTICAÇÃO E CONTROLE DE PERFIS
# ---------------------------------------------------------
def autenticar_usuario(login: str, senha: str):
    df_users = carregar_aba("usuarios")
    if df_users.empty:
        return None
    df_users["login"] = df_users["login"].astype(str).str.strip().str.lower()
    df_users["senha"] = df_users["senha"].astype(str).str.strip()
    df_users["ativo"] = df_users["ativo"].astype(str).str.strip().str.upper()

    match = df_users[
        (df_users["login"] == login.strip().lower()) &
        (df_users["senha"] == senha.strip()) &
        (df_users["ativo"] == "SIM")
    ]
    if not match.empty:
        return match.iloc[0].to_dict()
    return None

if "usuario" not in st.session_state:
    st.session_state["usuario"] = None

if st.session_state["usuario"] is None:
    col_l, col_c, col_r = st.columns([1, 1.2, 1])
    with col_c:
        st.title("🛢️ Gestão de BDO — ETIC-01")
        st.caption("Grupo VORDCAB • Operações de Workover")
        with st.form("form_login"):
            login_in = st.text_input("Usuário")
            senha_in = st.text_input("Senha", type="password")
            entrar = st.form_submit_button("Acessar Sistema", use_container_width=True)
            if entrar:
                user_data = autenticar_usuario(login_in, senha_in)
                if user_data:
                    st.session_state["usuario"] = user_data
                    st.rerun()
                else:
                    st.error("Usuário ou senha inválidos, ou acesso inativo.")
    st.stop()

user = st.session_state["usuario"]
perfil = str(user["perfil"]).strip().lower()  # criador | editor | visualizador

# ---------------------------------------------------------
# BARRA LATERAL E NAVEGAÇÃO POR PERFIL
# ---------------------------------------------------------
with st.sidebar:
    st.markdown(f"### 👤 {user['nome']}")
    st.caption(f"Perfil: **{perfil.upper()}**")
    st.divider()

    if perfil == "criador":
        paginas = ["📊 Dashboard & KPIs", "📝 Lançamento de BDO", "🗂️ Auditoria & Exportação", "👥 Gestão de Usuários"]
    elif perfil == "editor":
        paginas = ["📝 Lançamento de BDO", "📊 Dashboard & KPIs"]
    else:  # visualizador
        paginas = ["📊 Dashboard & KPIs"]

    pagina_atual = st.radio("Navegação", paginas)
    st.divider()
    if st.button("🔄 Atualizar Dados", use_container_width=True):
        limpar_cache()
        st.rerun()
    if st.button("🚪 Sair", use_container_width=True):
        st.session_state["usuario"] = None
        st.rerun()

# Carregamento das bases
df_cab = carregar_aba("bdo_cabecalho")
df_ev = carregar_aba("bdo_eventos")

if not df_ev.empty:
    for col_num in ["duracao_horas", "qtd_tubos", "qtd_hastes"]:
        df_ev[col_num] = pd.to_numeric(df_ev[col_num], errors="coerce").fillna(0)

# ---------------------------------------------------------
# PÁGINA 1: DASHBOARD EXECUTIVO & KPIS (TODOS OS PERFIS)
# ---------------------------------------------------------
if pagina_atual == "📊 Dashboard & KPIs":
    st.title("📊 Painel Operacional de BDO — Sonda ETIC-01")

    if df_cab.empty or df_ev.empty:
        st.info("Ainda não existem registros de BDO lançados no banco de dados.")
        st.stop()

    f1, f2, f3, f4 = st.columns([1.2, 1.5, 1.2, 1.2])
    with f1:
        modo_periodo = st.selectbox("Agrupamento de Período", ["Ciclo BM (16 a 15)", "Mês Civil (01 a 31)"])

    if modo_periodo == "Ciclo BM (16 a 15)":
        opcoes_periodo = ["Todos"] + sorted(df_cab["ciclo_bm"].dropna().unique().tolist(), reverse=True)
        with f2:
            periodo_sel = st.selectbox("Selecione o Ciclo BM", opcoes_periodo)
        cab_filt = df_cab if periodo_sel == "Todos" else df_cab[df_cab["ciclo_bm"] == periodo_sel]
    else:
        opcoes_periodo = ["Todos"] + sorted(df_cab["mes_civil"].dropna().unique().tolist(), reverse=True)
        with f2:
            periodo_sel = st.selectbox("Selecione o Mês Civil", opcoes_periodo)
        cab_filt = df_cab if periodo_sel == "Todos" else df_cab[df_cab["mes_civil"] == periodo_sel]

    with f3:
        campos = ["Todos"] + sorted(cab_filt["campo"].dropna().unique().tolist())
        campo_sel = st.selectbox("Campo", campos)
        if campo_sel != "Todos":
            cab_filt = cab_filt[cab_filt["campo"] == campo_sel]

    with f4:
        pocos = ["Todos"] + sorted(cab_filt["poco"].dropna().unique().tolist())
        poco_sel = st.selectbox("Poço", pocos)
        if poco_sel != "Todos":
            cab_filt = cab_filt[cab_filt["poco"] == poco_sel]

    ids_validos = set(cab_filt["id_bdo"].astype(str))
    ev_filt = df_ev[df_ev["id_bdo"].astype(str).isin(ids_validos)].copy()

    pocos_concluidos = cab_filt[cab_filt["status_poco"] == "Concluído"]["poco"].nunique()
    pocos_intervencionados = cab_filt["poco"].nunique()

    horas_totais = ev_filt["duracao_horas"].sum()
    h_op = ev_filt[ev_filt["categoria"] == "Operação"]["duracao_horas"].sum()
    h_dtm = ev_filt[ev_filt["categoria"] == "DTM"]["duracao_horas"].sum()
    h_tnf = ev_filt[ev_filt["categoria"] == "TNF"]["duracao_horas"].sum()
    h_stb = ev_filt[ev_filt["categoria"] == "Stand-by"]["duracao_horas"].sum()

    ev_tubos = ev_filt[ev_filt["qtd_tubos"] > 0]
    taxa_tubos_geral = (ev_tubos["qtd_tubos"].sum() / ev_tubos["duracao_horas"].sum()) if ev_tubos["duracao_horas"].sum() > 0 else 0.0

    ev_tubos_desc = ev_tubos[ev_tubos["sentido_manobra"] == "Descida"]
    taxa_tubos_desc = (ev_tubos_desc["qtd_tubos"].sum() / ev_tubos_desc["duracao_horas"].sum()) if ev_tubos_desc["duracao_horas"].sum() > 0 else 0.0

    ev_hastes = ev_filt[ev_filt["qtd_hastes"] > 0]
    taxa_hastes_geral = (ev_hastes["qtd_hastes"].sum() / ev_hastes["duracao_horas"].sum()) if ev_hastes["duracao_horas"].sum() > 0 else 0.0

    ev_hastes_desc = ev_hastes[ev_hastes["sentido_manobra"] == "Descida"]
    taxa_hastes_desc = (ev_hastes_desc["qtd_hastes"].sum() / ev_hastes_desc["duracao_horas"].sum()) if ev_hastes_desc["duracao_horas"].sum() > 0 else 0.0

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Poços Concluídos", f"{pocos_concluidos}", f"{pocos_intervencionados} intervencionados")
    k2.metric("Horas Operação", f"{h_op:.1f} h", f"{(h_op/horas_totais*100 if horas_totais else 0):.1f}%")
    k3.metric("Horas DTM", f"{h_dtm:.1f} h", f"{(h_dtm/horas_totais*100 if horas_totais else 0):.1f}%")
    k4.metric("Horas TNF", f"{h_tnf:.1f} h", f"{(h_tnf/horas_totais*100 if horas_totais else 0):.1f}%", delta_color="inverse")
    k5.metric("Horas Stand-by", f"{h_stb:.1f} h", f"{(h_stb/horas_totais*100 if horas_totais else 0):.1f}%")
    k6.metric("Total Apontado", f"{horas_totais:.1f} h")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Tubos / Hora (Geral)", f"{taxa_tubos_geral:.1f} un/h", f"{int(ev_tubos['qtd_tubos'].sum())} tubos totais")
    m2.metric("Descida de Tubos / h", f"{taxa_tubos_desc:.1f} un/h", f"{int(ev_tubos_desc['qtd_tubos'].sum())} tubos descidos")
    m3.metric("Hastes / Hora (Geral)", f"{taxa_hastes_geral:.1f} un/h", f"{int(ev_hastes['qtd_hastes'].sum())} hastes totais")
    m4.metric("Descida de Hastes / h", f"{taxa_hastes_desc:.1f} un/h", f"{int(ev_hastes_desc['qtd_hastes'].sum())} hastes descidas")

    st.divider()

    g1, g2 = st.columns(2)
    with g1:
        st.subheader("Distribuição de Horas por Categoria")
        df_cat = ev_filt.groupby("categoria", as_index=False)["duracao_horas"].sum()
        fig_cat = px.pie(
            df_cat, names="categoria", values="duracao_horas", hole=0.45,
            color="categoria",
            color_discrete_map={
                "Operação": "#10B981",
                "DTM": "#3B82F6",
                "TNF": "#EF4444",
                "Stand-by": "#F59E0B"
            }
        )
        st.plotly_chart(fig_cat, use_container_width=True)

    with g2:
        st.subheader("Poços Concluídos por Período")
        col_grupo = "ciclo_bm" if modo_periodo == "Ciclo BM (16 a 15)" else "mes_civil"
        df_pocos_grp = (
            df_cab[df_cab["status_poco"] == "Concluído"]
            .groupby(col_grupo, as_index=False)["poco"]
            .nunique()
            .rename(columns={"poco": "Qtd_Pocos"})
        )
        fig_pocos = px.bar(df_pocos_grp, x=col_grupo, y="Qtd_Pocos", text_auto=True, color_discrete_sequence=["#2563EB"])
        st.plotly_chart(fig_pocos, use_container_width=True)

    g3, g4 = st.columns(2)
    with g3:
        st.subheader("Pareto de TNF por Sistema (Foco Manutenção)")
        df_tnf = ev_filt[ev_filt["categoria"] == "TNF"]
        if not df_tnf.empty:
            df_pareto = df_tnf.groupby("sistema_afetado", as_index=False)["duracao_horas"].sum().sort_values(by="duracao_horas", ascending=False)
            fig_tnf = px.bar(df_pareto, x="sistema_afetado", y="duracao_horas", text_auto=".1f", color_discrete_sequence=["#DC2626"])
            st.plotly_chart(fig_tnf, use_container_width=True)
        else:
            st.success("Nenhuma hora de TNF registrada no filtro selecionado.")

    with g4:
        st.subheader("Detalhamento de Horas por Subcategoria")
        df_sub = ev_filt.groupby(["categoria", "subcategoria"], as_index=False)["duracao_horas"].sum().sort_values(by="duracao_horas", ascending=True)
        fig_sub = px.bar(df_sub, x="duracao_horas", y="subcategoria", color="categoria", orientation="h", text_auto=".1f")
        st.plotly_chart(fig_sub, use_container_width=True)

# ---------------------------------------------------------
# PÁGINA 2: LANÇAMENTO DE BDO (CRIADOR E EDITOR)
# ---------------------------------------------------------
elif pagina_atual == "📝 Lançamento de BDO":
    st.title("📝 Apontamento Diário de Operação (BDO)")

    aba_abrir, aba_eventos = st.tabs(["1️⃣ Abrir / Selecionar BDO do Dia", "2️⃣ Lançar Horários & Gerar PDF"])

    with aba_abrir:
        with st.form("form_novo_bdo"):
            c1, c2, c3 = st.columns(3)
            data_op = c1.date_input("Data da Operação", value=date.today())
            poco_in = c2.text_input("Poço (ex: CAM-1042)").strip().upper()
            campo_in = c3.text_input("Campo (ex: Canto do Amaro)").strip()

            c4, c5, c6 = st.columns(3)
            sonda_in = c4.text_input("Sonda", value="ETIC-01")
            status_in = c5.selectbox("Status do Poço no Dia", ["Iniciado", "Em Andamento", "Concluído"])
            encarregado_in = c6.text_input("Encarregado de Sonda").strip()

            ciclo_calc = calcular_ciclo_bm(data_op)
            st.info(f"📅 Ciclo de Medição Automático: **{ciclo_calc}**")

            salvar_cab = st.form_submit_button("Criar Cabeçalho do BDO", type="primary")
            if salvar_cab:
                if not poco_in or not encarregado_in:
                    st.error("Preencha obrigatoriamente o Poço e o Encarregado.")
                else:
                    seq = len(df_cab) + 1 if not df_cab.empty else 1
                    id_bdo_novo = f"BDO-{data_op.strftime('%Y%m%d')}-{seq:03d}"
                    mes_civil_str = data_op.strftime("%Y-%m")
                    inserir_linha("bdo_cabecalho", [
                        id_bdo_novo, data_op.strftime("%Y-%m-%d"), ciclo_calc,
                        mes_civil_str, sonda_in, poco_in, campo_in,
                        status_in, encarregado_in, user["login"]
                    ])
                    st.success(f"BDO **{id_bdo_novo}** criado! Vá para a aba '2️⃣ Lançar Horários & Gerar PDF'.")
                    st.rerun()

    with aba_eventos:
        if df_cab.empty:
            st.warning("Crie primeiro um cabeçalho de BDO na aba anterior.")
            st.stop()

        df_cab_ord = df_cab.sort_values(by="data", ascending=False)
        opcoes_bdo = {
            f"{r['id_bdo']} | {r['data']} | Poço: {r['poco']} ({r['status_poco']})": r.to_dict()
            for _, r in df_cab_ord.iterrows()
        }
        sel_label = st.selectbox("Selecione o BDO ativo para lançamento:", list(opcoes_bdo.keys()))
        bdo_ativo = opcoes_bdo[sel_label]

        ev_bdo = df_ev[df_ev["id_bdo"].astype(str) == str(bdo_ativo["id_bdo"])].copy() if not df_ev.empty else pd.DataFrame()
        horas_preenchidas = ev_bdo["duracao_horas"].sum() if not ev_bdo.empty else 0.0

        st.progress(min(horas_preenchidas / 24.0, 1.0), text=f"Preenchimento das 24h do dia: {horas_preenchidas:.2f} h / 24.00 h")

        with st.form("form_evento_bdo"):
            e1, e2, e3, e4 = st.columns([1, 1, 1.3, 1.7])
            h_ini = e1.text_input("Hora Início (HH:MM)", value="00:00")
            h_fim = e2.text_input("Hora Fim (HH:MM)", value="04:00")
            cat_in = e3.selectbox("Categoria", ["Operação", "DTM", "TNF", "Stand-by"])

            subcategorias_map = {
                "Operação": ["Manobra de Tubos", "Manobra de Hastes", "Pistoneio", "Circulação", "Teste de Pressão", "Montagem/Desmontagem BOP", "Outras Operações"],
                "DTM": ["Rig-down", "Deslocamento", "Patolamento", "Rig-up"],
                "TNF": ["Falha Mecânica", "Falha Hidráulica", "Falha Elétrica", "Falha Mastro/Sonda", "Aguardando Manutenção"],
                "Stand-by": ["Aguardando Ordem Brava", "Condições Climáticas", "Aguardando Caminhão/Apoio"]
            }
            sub_in = e4.selectbox("Subcategoria / Atividade", subcategorias_map[cat_in])

            m1, m2, m3, m4 = st.columns(4)
            sentido_in = m1.selectbox("Sentido Manobra", ["N/A", "Descida", "Retirada"])
            tubos_in = m2.number_input("Qtd. Tubos", min_value=0, step=1, value=0)
            hastes_in = m3.number_input("Qtd. Hastes", min_value=0, step=1, value=0)
            sistema_in = m4.selectbox("Sistema Afetado (TNF)", ["N/A", "Mecânico", "Hidráulico", "Elétrico", "Mastro/Sonda"])

            obs_in = st.text_input("Observação Técnica")
            add_ev = st.form_submit_button("➕ Adicionar Linha ao BDO", type="primary")

            if add_ev:
                try:
                    duracao = calcular_duracao_horas(h_ini.strip(), h_fim.strip())
                    ok, msg = validar_sobreposicao(ev_bdo.to_dict("records") if not ev_bdo.empty else [], h_ini.strip(), h_fim.strip())
                    if not ok:
                        st.error(msg)
                    elif horas_preenchidas + duracao > 24.01:
                        st.error("A soma das horas do dia ultrapassa 24,00 horas.")
                    else:
                        id_ev = f"EVT-{int(time.time())}"
                        inserir_linha("bdo_eventos", [
                            id_ev, bdo_ativo["id_bdo"], bdo_ativo["data"], bdo_ativo["ciclo_bm"],
                            bdo_ativo["poco"], h_ini.strip(), h_fim.strip(), duracao,
                            cat_in, sub_in, sentido_in, int(tubos_in), int(hastes_in),
                            sistema_in, obs_in
                        ])
                        st.success("Evento registrado com sucesso!")
                        st.rerun()
                except Exception as e:
                    st.error(f"Erro no horário informado: {e}")

        if not ev_bdo.empty:
            st.subheader("Linha do Tempo Lançada")
            ev_bdo_ord = ev_bdo.sort_values(by="hora_inicio")
            st.dataframe(
                ev_bdo_ord[["id_evento", "hora_inicio", "hora_fim", "duracao_horas", "categoria", "subcategoria", "sentido_manobra", "qtd_tubos", "qtd_hastes", "sistema_afetado", "observacao"]],
                use_container_width=True,
                hide_index=True
            )

            col_pdf, col_del = st.columns([1.2, 2])
            with col_pdf:
                pdf_bytes = gerar_pdf_bdo(bdo_ativo, ev_bdo_ord)
                st.download_button(
                    label="📄 Baixar PDF Oficial do BDO",
                    data=pdf_bytes,
                    file_name=f"{bdo_ativo['id_bdo']}_{bdo_ativo['poco']}.pdf",
                    mime="application/pdf",
                    use_container_width=True
                )

            if perfil == "criador":
                with col_del:
                    with st.expander("🗑️ Excluir Evento Incorreto (Acesso Criador)"):
                        ev_para_excluir = st.selectbox("Selecione o ID do evento:", ev_bdo_ord["id_evento"].tolist())
                        if st.button("Confirmar Exclusão do Evento"):
                            excluir_linha_por_id("bdo_eventos", "id_evento", ev_para_excluir)
                            st.warning("Evento removido.")
                            st.rerun()

# ---------------------------------------------------------
# PÁGINA 3: AUDITORIA & EXPORTAÇÃO (APENAS CRIADOR)
# ---------------------------------------------------------
elif pagina_atual == "🗂️ Auditoria & Exportação" and perfil == "criador":
    st.title("🗂️ Auditoria Completa e Exportação Excel")
    if not df_ev.empty:
        st.dataframe(df_ev, use_container_width=True, hide_index=True)

        buffer_xlsx = BytesIO()
        with pd.ExcelWriter(buffer_xlsx, engine="openpyxl") as writer:
            df_cab.to_excel(writer, sheet_name="Cabecalhos_BDO", index=False)
            df_ev.to_excel(writer, sheet_name="Eventos_BDO", index=False)

        st.download_button(
            label="📥 Exportar Base Completa (.xlsx)",
            data=buffer_xlsx.getvalue(),
            file_name=f"Base_BDO_ETIC01_{date.today().strftime('%Y%m%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

# ---------------------------------------------------------
# PÁGINA 4: GESTÃO DE USUÁRIOS (APENAS CRIADOR)
# ---------------------------------------------------------
elif pagina_atual == "👥 Gestão de Usuários" and perfil == "criador":
    st.title("👥 Controle de Acessos (Criador / Editor / Visualizador)")
    df_users = carregar_aba("usuarios")
    st.dataframe(df_users[["login", "nome", "perfil", "ativo"]], use_container_width=True, hide_index=True)

    st.subheader("Cadastrar Novo Usuário")
    with st.form("form_novo_usuario"):
        u1, u2, u3, u4 = st.columns(4)
        novo_login = u1.text_input("Login (sem espaços)").strip().lower()
        novo_nome = u2.text_input("Nome Completo").strip()
        nova_senha = u3.text_input("Senha", type="password").strip()
        novo_perfil = u4.selectbox("Perfil de Acesso", ["editor", "visualizador", "criador"])

        if st.form_submit_button("Cadastrar Usuário", type="primary"):
            if novo_login and novo_nome and nova_senha:
                inserir_linha("usuarios", [novo_login, novo_nome, nova_senha, novo_perfil, "SIM"])
                st.success(f"Usuário **{novo_nome}** cadastrado como **{novo_perfil}**!")
                st.rerun()
            else:
                st.error("Preencha todos os campos do usuário.")
