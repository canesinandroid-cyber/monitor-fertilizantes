"""Gráficos simples a partir dos arquivos do monitor (matplotlib, sem pyplot)."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable, Optional, Sequence

import pandas as pd
from matplotlib.figure import Figure

from .indicadores import ORIGENS_PADRAO, hhi, participacoes

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def _rotulos_anos(anos: Sequence[int], parciais: Iterable[int]) -> list[str]:
    parciais = set(parciais)
    return [f"{a}*" if a in parciais else str(a) for a in anos]


def grafico_origens(df_pais: pd.DataFrame, arquivo: str | Path, origens: Iterable[str] = ORIGENS_PADRAO[:4], anos_parciais: Iterable[int] = ()) -> Path:
    """Participação anual de origens selecionadas (%) e HHI das origens."""
    pct = participacoes(df_pais)
    anos = list(pct.index)
    fig = Figure(figsize=(9, 3.6), layout="constrained")
    ax, bx = fig.subplots(1, 2, gridspec_kw={"width_ratios": [1.8, 1]})
    for origem in origens:
        if origem in pct.columns:
            ax.plot(range(len(anos)), pct[origem].values, marker="o", label=origem)
    ax.set_xticks(range(len(anos)), _rotulos_anos(anos, anos_parciais))
    ax.set_ylabel("Participação no peso importado (%)")
    ax.set_title("Origens selecionadas", loc="left")
    ax.legend(frameon=False, ncol=2)
    bx.plot(range(len(anos)), hhi(pct).values, marker="o", color="black")
    bx.set_xticks(range(len(anos)), _rotulos_anos(anos, anos_parciais), rotation=45)
    bx.set_ylabel("Índice HHI")
    bx.set_title("Concentração entre origens", loc="left")
    for eixo in (ax, bx):
        eixo.spines[["top", "right"]].set_visible(False)
    fig.text(0.01, -0.02, "Fonte: Comex Stat (MDIC). * ano incompleto.", fontsize=8)
    arquivo = Path(arquivo)
    fig.savefig(arquivo, dpi=200, bbox_inches="tight")
    return arquivo


def grafico_chegadas_mensais(df_mensal: pd.DataFrame, arquivo: str | Path, pais: str = "Rússia", anos: Optional[Sequence[int]] = None, titulo: str = "Chegadas mensais") -> Path:
    """Peso mensal (mil t) de uma origem, um traço por ano."""
    dados = df_mensal[df_mensal["pais"] == pais]
    anos = list(anos) if anos else sorted(dados["ano"].unique())[-2:]
    fig = Figure(figsize=(6.5, 3.6), layout="constrained")
    ax = fig.subplots()
    for ano in anos:
        serie = dados[dados["ano"] == ano].groupby("mes")["peso_liquido_kg"].sum().reindex(range(1, 13))
        if ano == max(dados["ano"]):
            ultimo = int(df_mensal.loc[df_mensal["ano"] == ano, "mes"].max())
            serie = serie.loc[:ultimo]
        ax.plot(serie.index, serie.fillna(0).values / 1e6, marker="o", label=str(ano))
    ax.set_xticks(range(1, 13), MESES)
    ax.set_ylabel(f"Mil toneladas (origem: {pais})")
    ax.set_title(titulo, loc="left")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.text(0.01, -0.03, "Fonte: Comex Stat (MDIC). Meses sem registro valem zero.", fontsize=8)
    arquivo = Path(arquivo)
    fig.savefig(arquivo, dpi=200, bbox_inches="tight")
    return arquivo
