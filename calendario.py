"""Datas: Páscoa, feriados nacionais de Portugal e aniversários."""

import datetime as dt

DIAS_SEMANA = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
DIAS_CURTOS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
         "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def pascoa(ano: int) -> dt.date:
    """Domingo de Páscoa (algoritmo de Meeus/Jones/Butcher)."""
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = (h + l - 7 * m + 114) % 31 + 1
    return dt.date(ano, mes, dia)


def feriados_pt(ano: int) -> dict[dt.date, str]:
    p = pascoa(ano)
    um_dia = dt.timedelta(days=1)
    return {
        dt.date(ano, 1, 1): "Ano Novo",
        p - 2 * um_dia: "Sexta-feira Santa",
        p: "Páscoa",
        dt.date(ano, 4, 25): "Dia da Liberdade",
        dt.date(ano, 5, 1): "Dia do Trabalhador",
        p + 60 * um_dia: "Corpo de Deus",
        dt.date(ano, 6, 10): "Dia de Portugal",
        dt.date(ano, 8, 15): "Assunção de Nossa Senhora",
        dt.date(ano, 10, 5): "Implantação da República",
        dt.date(ano, 11, 1): "Todos os Santos",
        dt.date(ano, 12, 1): "Restauração da Independência",
        dt.date(ano, 12, 8): "Imaculada Conceição",
        dt.date(ano, 12, 25): "Natal",
    }


def proximo_aniversario(dia: int, mes: int, hoje: dt.date) -> dt.date:
    """Próxima data (hoje inclusive) em que calha este dia e mês. 29/02 passa a 28/02 em anos não bissextos."""
    for ano in (hoje.year, hoje.year + 1):
        try:
            d = dt.date(ano, mes, dia)
        except ValueError:
            d = dt.date(ano, 2, 28)
        if d >= hoje:
            return d
    return dt.date(hoje.year + 1, mes, min(dia, 28))


def data_longa(d: dt.date) -> str:
    return f"{DIAS_CURTOS[d.weekday()]}, {d.day} {MESES[d.month - 1][:3]} {d.year}"
