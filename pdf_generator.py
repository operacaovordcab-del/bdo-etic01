from io import BytesIO
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

def gerar_pdf_bdo(cabecalho: dict, df_eventos: pd.DataFrame) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=24,
        rightMargin=24,
        topMargin=24,
        bottomMargin=24
    )
    styles = getSampleStyleSheet()
    elementos = []

    titulo = Paragraph(
        f"<b>BOLETIM DIÁRIO DE OPERAÇÃO (BDO) — SONDA {cabecalho.get('sonda', 'ETIC-01')}</b>",
        styles["Title"]
    )
    elementos.append(titulo)
    elementos.append(Spacer(1, 8))

    dados_cab = [
        ["ID BDO:", cabecalho.get("id_bdo", ""), "Data:", cabecalho.get("data", ""), "Ciclo BM:", cabecalho.get("ciclo_bm", "")],
        ["Poço:", cabecalho.get("poco", ""), "Campo:", cabecalho.get("campo", ""), "Status Poço:", cabecalho.get("status_poco", "")],
        ["Encarregado:", cabecalho.get("encarregado", ""), "Lançado por:", cabecalho.get("criado_por", ""), "Total Horas:", f"{df_eventos['duracao_horas'].sum():.2f} h"]
    ]
    tabela_cab = Table(dados_cab, colWidths=[75, 175, 75, 175, 85, 205])
    tabela_cab.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8EEF5")),
        ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#E8EEF5")),
        ("BACKGROUND", (4, 0), (4, -1), colors.HexColor("#E8EEF5")),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    elementos.append(tabela_cab)
    elementos.append(Spacer(1, 14))

    resumo_cat = df_eventos.groupby("categoria")["duracao_horas"].sum().to_dict()
    dados_resumo = [[
        f"Operação: {resumo_cat.get('Operação', 0.0):.2f} h",
        f"DTM: {resumo_cat.get('DTM', 0.0):.2f} h",
        f"TNF: {resumo_cat.get('TNF', 0.0):.2f} h",
        f"Stand-by: {resumo_cat.get('Stand-by', 0.0):.2f} h",
        f"Tubos: {int(df_eventos['qtd_tubos'].sum())}",
        f"Hastes: {int(df_eventos['qtd_hastes'].sum())}"
    ]]
    tabela_resumo = Table(dados_resumo, colWidths=[131.6] * 6)
    tabela_resumo.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#1F2937")),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elementos.append(tabela_resumo)
    elementos.append(Spacer(1, 12))

    cab_ev = ["Início", "Fim", "Dur.(h)", "Categoria", "Subcategoria", "Sentido", "Tubos", "Hastes", "Sistema TNF", "Observação Técnica"]
    linhas_ev = [cab_ev]

    df_ord = df_eventos.sort_values(by="hora_inicio")
    for _, r in df_ord.iterrows():
        linhas_ev.append([
            str(r["hora_inicio"]),
            str(r["hora_fim"]),
            f"{float(r['duracao_horas']):.2f}",
            str(r["categoria"]),
            str(r["subcategoria"]),
            str(r["sentido_manobra"]),
            str(int(r["qtd_tubos"])),
            str(int(r["qtd_hastes"])),
            str(r["sistema_afetado"]),
            str(r["observacao"])[:65]
        ])

    tabela_ev = Table(linhas_ev, colWidths=[42, 42, 45, 65, 110, 55, 42, 42, 75, 272])
    tabela_ev.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (0, 0), (2, -1), "CENTER"),
        ("ALIGN", (6, 0), (7, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    elementos.append(tabela_ev)

    doc.build(elementos)
    return buffer.getvalue()
