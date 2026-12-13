import pandas as pd

from monitor_fertilizantes.indicadores import hhi, participacoes, resumo_capitulo31, resumo_ncm, resumo_sh4


def _df():
    return pd.DataFrame({
        "ano": [2024, 2024, 2025, 2025, 2025],
        "mes": [1, 2, 1, 1, 2],
        "pais": ["A", "B", "A", "B", "B"],
        "valor_fob_usd": [100, 300, 50, 50, 100],
        "peso_liquido_kg": [600, 400, 500, 250, 250],
    })


def test_participacoes_e_hhi():
    pct = participacoes(_df())
    assert pct.loc[2024, "A"] == 60 and pct.loc[2024, "B"] == 40
    assert hhi(pct).loc[2024] == 60 ** 2 + 40 ** 2
    assert hhi(pct).loc[2025] == 50 ** 2 + 50 ** 2


def test_resumo_capitulo31():
    r = resumo_capitulo31(_df(), origens=("A", "C")).set_index("ano")
    assert r.loc[2024, "peso_mil_t"] == 1000 / 1e6
    assert r.loc[2024, "part_a_pct"] == 60 and r.loc[2024, "part_c_pct"] == 0
    assert r.loc[2024, "meses_com_dados"] == 2
    assert r.loc[2024, "maior_origem"] == "A" and r.loc[2024, "hhi_origens"] == 5200
    assert r.loc[2025, "origens_com_registro"] == 2


def test_resumo_sh4():
    df = _df().assign(sh4_codigo=[3102, 3102, 3102, 3104, 3104], sh4_descricao="x")
    r = resumo_sh4(df, pais_foco="A").set_index(["ano", "sh4_codigo"])
    assert r.loc[(2024, 3102), "part_a_pct"] == 60
    assert r.loc[(2025, 3104), "part_a_pct"] == 0 and r.loc[(2025, 3104), "maior_origem"] == "B"


def test_resumo_ncm_valor_medio_e_foco():
    df = pd.DataFrame({
        "ano": [2025, 2025],
        "pais": ["Rússia", "Suécia"],
        "valor_fob_usd": [300_000, 20_000],
        "peso_liquido_kg": [1_000_000, 100_000],
    })
    r = resumo_ncm(df, pais_foco="Rússia").set_index("ano")
    assert abs(r.loc[2025, "valor_medio_usd_por_t"] - 320_000 / 1_100) < 1e-9
    assert abs(r.loc[2025, "part_russia_pct"] - 1_000_000 / 1_100_000 * 100) < 1e-9
    assert abs(r.loc[2025, "peso_demais_origens_mil_t"] - 0.1) < 1e-12
