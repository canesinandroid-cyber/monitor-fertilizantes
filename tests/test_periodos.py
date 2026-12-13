import pytest

from monitor_fertilizantes.api import dividir_periodo, meses_do_periodo


@pytest.mark.parametrize(
    "inicio,fim,esperado",
    [
        ("2018-01", "2026-11", [("2018-01", "2025-12"), ("2026-01", "2026-11")]),
        ("2018-01", "2025-12", [("2018-01", "2025-12")]),
        ("2018-03", "2025-12", [("2018-03", "2018-12"), ("2019-01", "2025-12")]),
        ("2018-03", "2019-02", [("2018-03", "2018-12"), ("2019-01", "2019-02")]),
        ("2025-05", "2025-08", [("2025-05", "2025-08")]),
        ("2018-12", "2019-01", [("2018-12", "2018-12"), ("2019-01", "2019-01")]),
        ("2018-06", "2021-06", [("2018-06", "2018-12"), ("2019-01", "2020-12"), ("2021-01", "2021-06")]),
    ],
)
def test_dividir_periodo(inicio, fim, esperado):
    assert dividir_periodo(inicio, fim) == esperado


@pytest.mark.parametrize("inicio,fim", [("2018-01", "2026-11"), ("2018-03", "2025-07"), ("2019-12", "2020-01"), ("2020-02", "2020-02"), ("2017-11", "2022-02")])
def test_blocos_cobrem_cada_mes_uma_vez(inicio, fim):
    """Simula a regra da API (meses do bloco aplicados a todos os anos do bloco)."""
    cobertos = []
    for de, ate in dividir_periodo(inicio, fim):
        a0, m0 = map(int, de.split("-"))
        a1, m1 = map(int, ate.split("-"))
        cobertos += [(a, m) for a in range(a0, a1 + 1) for m in range(m0, m1 + 1)]
    assert sorted(cobertos) == meses_do_periodo(inicio, fim)


def test_consulta_unica_perderia_dezembro():
    """Documenta o problema que a divisão evita: um bloco 2018-01..2026-11 não tem nenhum dezembro."""
    cobertos = [(a, m) for a in range(2018, 2027) for m in range(1, 12)]
    assert not any(m == 12 for _, m in cobertos)
    assert (2025, 12) in meses_do_periodo("2018-01", "2026-11")


@pytest.mark.parametrize("inicio,fim", [("2018-13", "2019-01"), ("2018-01", "x"), ("2020-05", "2020-04")])
def test_periodo_invalido(inicio, fim):
    with pytest.raises(ValueError):
        dividir_periodo(inicio, fim)
