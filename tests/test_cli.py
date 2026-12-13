import datetime as dt
import json

import pandas as pd
import pytest

from monitor_fertilizantes import __version__
from monitor_fertilizantes.cli import _mes_anterior, criar_parser, main
from monitor_fertilizantes.consultas import nomes_dos_arquivos


def test_versao(capsys):
    with pytest.raises(SystemExit):
        criar_parser().parse_args(["--version"])
    assert __version__ in capsys.readouterr().out


def test_mes_anterior():
    assert _mes_anterior(dt.date(2026, 1, 15)) == "2025-12"
    assert _mes_anterior(dt.date(2026, 12, 12)) == "2026-11"


def test_nomes_iguais_aos_da_base_publicada():
    n = nomes_dos_arquivos("2018-01", "2026-11")
    assert n["capitulo31_pais_mensal"] == "ComexStat_importacoes_cap31_fertilizantes_por_pais_mensal_2018-2026.csv"
    assert n["ncm_urf_anual"] == "ComexStat_importacoes_nitrato_de_amonio_31023000_por_porto_URF_anual_2018-2026.csv"
    assert n["pais_capitulos"] == "ComexStat_importacoes_originarias_da_Russia_por_capitulo_2025.csv"


@pytest.fixture
def base_ficticia(tmp_path):
    """Uma base mínima com os sete arquivos e o manifesto, para testar sem rede."""
    nomes = nomes_dos_arquivos("2025-01", "2026-02")
    linhas = [(a, m) for a in (2025, 2026) for m in range(1, 13) if (a, m) <= (2026, 2)]
    cap = pd.DataFrame([(a, m, p, 10, k) for a, m in linhas for p, k in (("Rússia", 600), ("China", 400))],
                       columns=["ano", "mes", "pais", "valor_fob_usd", "peso_liquido_kg"])
    sh4 = cap.assign(sh4_codigo=3102, sh4_descricao="Adubos nitrogenados")[["ano", "mes", "pais", "sh4_codigo", "sh4_descricao", "valor_fob_usd", "peso_liquido_kg"]]
    an_m = cap.assign(peso_liquido_kg=cap.peso_liquido_kg // 10)
    an_a = an_m.groupby(["ano", "pais"], as_index=False)[["valor_fob_usd", "peso_liquido_kg"]].sum()
    urf = an_a.rename(columns={"pais": "unidade_receita_federal"}).replace({"Rússia": "0817600 - PORTO DE SANTOS", "China": "0917800 - PORTO DE PARANAGUA"})
    uf = an_a.rename(columns={"pais": "uf_importador"}).replace({"Rússia": "São Paulo", "China": "Paraná"})
    capitulos = pd.DataFrame({"ano": [2025], "capitulo_codigo": ["31"], "capitulo_descricao": ["Adubos"], "valor_fob_usd": [1], "peso_liquido_kg": [1]})
    tabelas = {"capitulo31_pais_mensal": cap, "capitulo31_pais_sh4_mensal": sh4, "ncm_pais_anual": an_a, "ncm_pais_mensal": an_m,
               "ncm_urf_anual": urf, "ncm_uf_anual": uf, "pais_capitulos": capitulos}
    for chave, tabela in tabelas.items():
        tabela.to_csv(tmp_path / nomes[chave], index=False, encoding="utf-8-sig")
    manifesto = {"periodo": {"inicio": "2025-01", "fim": "2026-02"}, "ncm": "31023000",
                 "arquivos": {k: {"arquivo": v} for k, v in nomes.items()}}
    (tmp_path / "manifesto.json").write_text(json.dumps(manifesto), encoding="utf-8")
    return tmp_path


def test_indicadores_e_graficos_sem_rede(base_ficticia, tmp_path):
    saida = tmp_path / "resultados"
    assert main(["indicadores", "--dados", str(base_ficticia), "--saida", str(saida)]) == 0
    cap = pd.read_csv(saida / "indicadores_capitulo31_anuais.csv", encoding="utf-8-sig").set_index("ano")
    assert cap.loc[2025, "part_russia_pct"] == 60 and cap.loc[2025, "hhi_origens"] == 5200
    assert bool(cap.loc[2025, "ano_completo"]) and not bool(cap.loc[2026, "ano_completo"])
    an = pd.read_csv(saida / "indicadores_ncm_31023000_anuais.csv", encoding="utf-8-sig").set_index("ano")
    assert an.loc[2025, "maior_unidade_rf"] == "0817600 - PORTO DE SANTOS" and an.loc[2025, "maior_uf"] == "São Paulo"
    assert main(["graficos", "--dados", str(base_ficticia), "--saida", str(saida)]) == 0
    assert (saida / "origens_capitulo31.png").stat().st_size > 0
    assert (saida / "chegadas_mensais_ncm_31023000.png").stat().st_size > 0
