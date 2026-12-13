"""Indicadores de dependência e concentração calculados a partir dos arquivos do monitor.

Definições usadas:

* participação de uma categoria (país, porto, UF) = peso líquido da categoria /
  peso líquido total do ano, em %;
* índice de Herfindahl-Hirschman (HHI) = soma dos quadrados das participações
  percentuais de todas as categorias do ano (de perto de 0 a 10.000);
* valor médio = valor FOB total / peso total, em dólares por tonelada.
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd

ORIGENS_PADRAO = ("Rússia", "China", "Canadá", "Marrocos", "Belarus", "Estados Unidos")


def _slug(texto: str) -> str:
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
    return "".join(c if c.isalnum() else "_" for c in sem_acento.lower()).strip("_")


def participacoes(df: pd.DataFrame, por: str = "pais", valor: str = "peso_liquido_kg", ano: str = "ano") -> pd.DataFrame:
    """Participação (%) de cada categoria no total de cada ano; linhas = anos, colunas = categorias."""
    tabela = df.groupby([ano, por])[valor].sum().unstack(fill_value=0)
    return tabela.div(tabela.sum(axis=1), axis=0) * 100


def hhi(participacoes_pct: pd.DataFrame) -> pd.Series:
    """Índice de Herfindahl-Hirschman a partir de participações em %."""
    return (participacoes_pct ** 2).sum(axis=1)


def _resumo_concentracao(df: pd.DataFrame, por: str, plural: str, singular: str) -> pd.DataFrame:
    pct = participacoes(df, por=por)
    return pd.DataFrame({
        f"{plural}_com_registro": (pct > 0).sum(axis=1),
        f"hhi_{plural}": hhi(pct),
        f"maior_{singular}": pct.idxmax(axis=1),
        f"part_maior_{singular}_pct": pct.max(axis=1),
    })


def resumo_capitulo31(df_pais: pd.DataFrame, origens: Iterable[str] = ORIGENS_PADRAO) -> pd.DataFrame:
    """Totais anuais do capítulo 31, HHI das origens e participação de origens selecionadas."""
    porano = df_pais.groupby("ano")
    saida = pd.DataFrame({
        "meses_com_dados": porano["mes"].nunique(),
        "peso_mil_t": porano["peso_liquido_kg"].sum() / 1e6,
        "valor_fob_milhoes_usd": porano["valor_fob_usd"].sum() / 1e6,
    })
    saida = saida.join(_resumo_concentracao(df_pais, "pais", "origens", "origem"))
    pct = participacoes(df_pais)
    for origem in origens:
        saida[f"part_{_slug(origem)}_pct"] = pct[origem] if origem in pct.columns else 0.0
    return saida.reset_index()


def resumo_sh4(df_sh4: pd.DataFrame, pais_foco: str = "Rússia") -> pd.DataFrame:
    """Por ano e posição SH4: peso total, participação do país em foco e maior origem."""
    linhas = []
    for (ano, sh4), grupo in df_sh4.groupby(["ano", "sh4_codigo"]):
        por_pais = grupo.groupby("pais")["peso_liquido_kg"].sum()
        total = por_pais.sum()
        pct = por_pais / total * 100 if total else por_pais * 0
        linhas.append({
            "ano": ano,
            "sh4_codigo": sh4,
            "sh4_descricao": grupo["sh4_descricao"].iloc[0],
            "peso_mil_t": total / 1e6,
            f"part_{_slug(pais_foco)}_pct": float(pct.get(pais_foco, 0.0)),
            "maior_origem": pct.idxmax() if len(pct) else None,
            "part_maior_origem_pct": float(pct.max()) if len(pct) else None,
            "hhi_origens": float((pct ** 2).sum()),
        })
    return pd.DataFrame(linhas)


def resumo_ncm(
    df_pais_anual: pd.DataFrame,
    pais_foco: str = "Rússia",
    df_urf: Optional[pd.DataFrame] = None,
    df_uf: Optional[pd.DataFrame] = None,
    df_sh4: Optional[pd.DataFrame] = None,
    posicao: Optional[str] = "3102",
) -> pd.DataFrame:
    """Indicadores anuais de um subitem NCM: peso, valor, valor médio, origens, portos e UFs."""
    porano = df_pais_anual.groupby("ano")
    peso = porano["peso_liquido_kg"].sum()
    fob = porano["valor_fob_usd"].sum()
    foco = df_pais_anual[df_pais_anual["pais"] == pais_foco].groupby("ano")["peso_liquido_kg"].sum().reindex(peso.index, fill_value=0)
    saida = pd.DataFrame({
        "peso_mil_t": peso / 1e6,
        "valor_fob_milhoes_usd": fob / 1e6,
        "valor_medio_usd_por_t": fob / (peso / 1e3),
        f"peso_{_slug(pais_foco)}_mil_t": foco / 1e6,
        f"part_{_slug(pais_foco)}_pct": foco / peso * 100,
        "peso_demais_origens_mil_t": (peso - foco) / 1e6,
    })
    saida = saida.join(_resumo_concentracao(df_pais_anual, "pais", "origens", "origem"))
    if df_sh4 is not None and posicao is not None:
        posicao_total = df_sh4[df_sh4["sh4_codigo"].astype(str) == str(posicao)].groupby("ano")["peso_liquido_kg"].sum()
        saida[f"part_na_posicao_{posicao}_pct"] = peso / posicao_total.reindex(peso.index) * 100
    if df_urf is not None:
        saida = saida.join(_resumo_concentracao(df_urf, "unidade_receita_federal", "unidades_rf", "unidade_rf"))
    if df_uf is not None:
        saida = saida.join(_resumo_concentracao(df_uf, "uf_importador", "ufs", "uf"))
    return saida.reset_index()


def _anos_parciais(manifesto: dict) -> set[int]:
    inicio, fim = manifesto["periodo"]["inicio"], manifesto["periodo"]["fim"]
    parciais = set()
    if int(inicio[5:7]) != 1:
        parciais.add(int(inicio[:4]))
    if int(fim[5:7]) != 12:
        parciais.add(int(fim[:4]))
    return parciais


def calcular_indicadores(pasta_dados: str | Path, pasta_saida: str | Path, pais_foco: str = "Rússia") -> dict[str, Path]:
    """Lê os arquivos baixados (via ``manifesto.json``) e grava três tabelas de indicadores."""
    pasta_dados, pasta_saida = Path(pasta_dados), Path(pasta_saida)
    pasta_saida.mkdir(parents=True, exist_ok=True)
    manifesto = json.loads((pasta_dados / "manifesto.json").read_text(encoding="utf-8"))
    nomes = {k: v["arquivo"] for k, v in manifesto["arquivos"].items()}
    ler = lambda chave: pd.read_csv(pasta_dados / nomes[chave], encoding="utf-8-sig")
    parciais = _anos_parciais(manifesto)
    sh4 = ler("capitulo31_pais_sh4_mensal")
    tabelas = {
        "indicadores_capitulo31_anuais.csv": resumo_capitulo31(ler("capitulo31_pais_mensal")),
        "indicadores_capitulo31_por_SH4_anuais.csv": resumo_sh4(sh4, pais_foco=pais_foco),
        f"indicadores_ncm_{manifesto['ncm']}_anuais.csv": resumo_ncm(
            ler("ncm_pais_anual"), pais_foco=pais_foco, df_urf=ler("ncm_urf_anual"), df_uf=ler("ncm_uf_anual"), df_sh4=sh4,
            posicao=str(manifesto["ncm"])[:4],
        ),
    }
    caminhos = {}
    for nome, tabela in tabelas.items():
        tabela.insert(1, "ano_completo", ~tabela["ano"].isin(parciais))
        caminho = pasta_saida / nome
        tabela.round(2).to_csv(caminho, index=False, encoding="utf-8-sig")
        caminhos[nome] = caminho
    return caminhos


__all__ = ["participacoes", "hhi", "resumo_capitulo31", "resumo_sh4", "resumo_ncm", "calcular_indicadores"]
