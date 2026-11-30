from datetime import datetime, date
import calendar

MESES_PT = {
    1: "Jan", 2: "Fev", 3: "Mar", 4: "Abr",
    5: "Mai", 6: "Jun", 7: "Jul", 8: "Ago",
    9: "Set", 10: "Out", 11: "Nov", 12: "Dez"
}

def calcular_ciclo_bm(data_ref: date) -> str:
    """
    Regra BM: do dia 16 de um mês até o dia 15 do mês seguinte.
    Ex: 16/11/2026 -> BM Dez/2026 (16/11 a 15/12)
        10/12/2026 -> BM Dez/2026 (16/11 a 15/12)
    """
    if isinstance(data_ref, str):
        data_ref = datetime.strptime(data_ref, "%Y-%m-%d").date()

    dia = data_ref.day
    mes = data_ref.month
    ano = data_ref.year

    if dia >= 16:
        mes_bm = 1 if mes == 12 else mes + 1
        ano_bm = ano + 1 if mes == 12 else ano
        mes_ini, ano_ini = mes, ano
        mes_fim, ano_fim = mes_bm, ano_bm
    else:
        mes_bm = mes
        ano_bm = ano
        mes_ini = 12 if mes == 1 else mes - 1
        ano_ini = ano - 1 if mes == 1 else ano
        mes_fim, ano_fim = mes, ano

    return f"BM {MESES_PT[mes_bm]}/{ano_bm} (16/{mes_ini:02d} a 15/{mes_fim:02d})"

def calcular_duracao_horas(hora_inicio: str, hora_fim: str) -> float:
    """Calcula duração decimal entre HH:MM e HH:MM (aceita 24:00 como fim do dia)."""
    h1, m1 = map(int, hora_inicio.split(":"))
    if hora_fim == "24:00":
        h2, m2 = 24, 0
    else:
        h2, m2 = map(int, hora_fim.split(":"))

    min_ini = h1 * 60 + m1
    min_fim = h2 * 60 + m2

    if min_fim <= min_ini:
        raise ValueError("A hora final deve ser maior que a hora inicial.")

    return round((min_fim - min_ini) / 60.0, 2)

def validar_sobreposicao(eventos_dia: list, nova_ini: str, nova_fim: str) -> tuple[bool, str]:
    """Verifica se o novo intervalo sobrepõe algum horário já lançado no mesmo BDO."""
    def to_min(hhmm: str) -> int:
        if hhmm == "24:00":
            return 1440
        h, m = map(int, hhmm.split(":"))
        return h * 60 + m

    n_ini = to_min(nova_ini)
    n_fim = to_min(nova_fim)

    for ev in eventos_dia:
        e_ini = to_min(str(ev["hora_inicio"]))
        e_fim = to_min(str(ev["hora_fim"]))
        if max(n_ini, e_ini) < min(n_fim, e_fim):
            return False, f"Conflito de horário com evento existente ({ev['hora_inicio']} às {ev['hora_fim']})."

    return True, "OK"
