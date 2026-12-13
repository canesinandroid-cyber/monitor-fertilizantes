"""Cliente mínimo da API pública do Comex Stat (Ministério do Desenvolvimento,
Indústria, Comércio e Serviços - MDIC).

Atenção ao período: a API aplica o intervalo de meses pedido a todos os anos
do período. Uma consulta de 2018-01 a 2026-11 devolve só os meses de janeiro a
novembro de cada ano e perde todos os dezembros. Por isso :func:`consultar`
divide o período em blocos (meses do primeiro ano, anos completos e meses do
último ano), consulta um bloco por vez e junta o resultado.
"""
from __future__ import annotations

import time
from typing import Iterable, Mapping, Optional, Sequence

import pandas as pd
import requests

URL_GERAL = "https://api-comexstat.mdic.gov.br/general"
URL_TABELAS = "https://api-comexstat.mdic.gov.br/tables"
METRICAS_PADRAO = ("metricFOB", "metricKG")
STATUS_REPETIR = {429, 500, 502, 503, 504}


class ErroComexStat(RuntimeError):
    """A API recusou a consulta ou não respondeu."""


def _ano_mes(texto: str) -> tuple[int, int]:
    try:
        ano_txt, mes_txt = str(texto).split("-")
        ano, mes = int(ano_txt), int(mes_txt)
    except ValueError as exc:
        raise ValueError(f"Período inválido: {texto!r}. Use o formato AAAA-MM.") from exc
    if not 1 <= mes <= 12:
        raise ValueError(f"Mês inválido em {texto!r}.")
    return ano, mes


def dividir_periodo(inicio: str, fim: str) -> list[tuple[str, str]]:
    """Divide o período [inicio, fim] (AAAA-MM) em blocos que a API devolve sem perder meses.

    >>> dividir_periodo("2018-01", "2026-11")
    [('2018-01', '2025-12'), ('2026-01', '2026-11')]
    >>> dividir_periodo("2018-03", "2019-02")
    [('2018-03', '2018-12'), ('2019-01', '2019-02')]
    """
    a0, m0 = _ano_mes(inicio)
    a1, m1 = _ano_mes(fim)
    if (a1, m1) < (a0, m0):
        raise ValueError("O fim do período é anterior ao início.")
    if a0 == a1:
        return [(f"{a0}-{m0:02d}", f"{a1}-{m1:02d}")]
    blocos: list[tuple[str, str]] = []
    if m0 != 1:
        blocos.append((f"{a0}-{m0:02d}", f"{a0}-12"))
    primeiro_completo = a0 if m0 == 1 else a0 + 1
    ultimo_completo = a1 if m1 == 12 else a1 - 1
    if primeiro_completo <= ultimo_completo:
        blocos.append((f"{primeiro_completo}-01", f"{ultimo_completo}-12"))
    if m1 != 12:
        blocos.append((f"{a1}-01", f"{a1}-{m1:02d}"))
    return blocos


def meses_do_periodo(inicio: str, fim: str) -> list[tuple[int, int]]:
    """Lista os pares (ano, mês) do período, inclusive nas duas pontas."""
    a0, m0 = _ano_mes(inicio)
    a1, m1 = _ano_mes(fim)
    saida = []
    ano, mes = a0, m0
    while (ano, mes) <= (a1, m1):
        saida.append((ano, mes))
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    return saida


def montar_corpo(
    filtros: Mapping[str, Sequence],
    detalhes: Iterable[str],
    de: str,
    ate: str,
    *,
    fluxo: str = "import",
    mensal: bool = True,
    metricas: Iterable[str] = METRICAS_PADRAO,
) -> dict:
    """Monta o corpo JSON de uma consulta ao endpoint /general."""
    return {
        "flow": fluxo,
        "monthDetail": bool(mensal),
        "period": {"from": de, "to": ate},
        "filters": [{"filter": nome, "values": list(valores)} for nome, valores in filtros.items()],
        "details": list(detalhes),
        "metrics": list(metricas),
    }


def _postar(sessao, corpo: dict, idioma: str, tentativas: int, tempo_limite: float, pausa: float) -> pd.DataFrame:
    ultimo_erro = ""
    for tentativa in range(tentativas):
        try:
            resposta = sessao.post(URL_GERAL, params={"language": idioma}, json=corpo, timeout=tempo_limite)
        except (requests.ConnectionError, requests.Timeout) as exc:
            ultimo_erro = repr(exc)
            time.sleep(pausa * 2 ** tentativa)
            continue
        if resposta.status_code in STATUS_REPETIR:
            ultimo_erro = f"HTTP {resposta.status_code}"
            time.sleep(pausa * 2 ** tentativa)
            continue
        if resposta.status_code >= 400:
            raise ErroComexStat(f"A API recusou a consulta (HTTP {resposta.status_code}): {resposta.text[:300]}")
        try:
            dados = resposta.json().get("data", {})
        except ValueError as exc:
            raise ErroComexStat("A API devolveu uma resposta que não é JSON.") from exc
        lista = dados.get("list", []) if isinstance(dados, dict) else dados
        return pd.DataFrame(lista or [])
    raise ErroComexStat(f"A API não respondeu após {tentativas} tentativas ({ultimo_erro}).")


def _ajustar_tipos(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for coluna in ("year", "monthNumber"):
        if coluna in df.columns:
            df[coluna] = pd.to_numeric(df[coluna]).astype("int64")
    for coluna in ("metricFOB", "metricKG", "metricFreight", "metricInsurance", "metricCIF", "metricStatistic"):
        if coluna in df.columns:
            valores = pd.to_numeric(df[coluna])
            inteiros = valores.notna().all() and bool((valores % 1 == 0).all())
            df[coluna] = valores.round().astype("int64") if inteiros else valores
    return df


def consultar(
    filtros: Mapping[str, Sequence],
    detalhes: Iterable[str],
    inicio: str,
    fim: str,
    *,
    fluxo: str = "import",
    mensal: bool = True,
    metricas: Iterable[str] = METRICAS_PADRAO,
    idioma: str = "pt",
    pausa: float = 2.0,
    tentativas: int = 4,
    tempo_limite: float = 180.0,
    sessao: Optional[requests.Session] = None,
) -> pd.DataFrame:
    """Consulta o Comex Stat por blocos de período e devolve as linhas com as colunas da API.

    ``filtros`` é um dicionário como ``{"chapter": ["31"]}`` ou ``{"ncm": ["31023000"]}``;
    ``detalhes`` é a lista de aberturas, como ``["country"]`` ou ``["country", "heading"]``.
    """
    sessao = sessao or requests.Session()
    partes = []
    for i, (de, ate) in enumerate(dividir_periodo(inicio, fim)):
        if i:
            time.sleep(pausa)
        corpo = montar_corpo(filtros, detalhes, de, ate, fluxo=fluxo, mensal=mensal, metricas=metricas)
        partes.append(_postar(sessao, corpo, idioma, tentativas, tempo_limite, pausa))
    if not partes:
        return pd.DataFrame()
    return _ajustar_tipos(pd.concat(partes, ignore_index=True))


def meses_ausentes(df: pd.DataFrame, inicio: str, fim: str, coluna_ano: str = "ano", coluna_mes: str = "mes") -> list[tuple[int, int]]:
    """Meses do período que não aparecem em ``df``.

    Só faz sentido para consultas em que todo mês tem registro (por exemplo, o
    capítulo 31 inteiro). Para um país ou produto de importação irregular, um mês
    ausente pode significar apenas que não houve importação.
    """
    presentes = set(zip(df[coluna_ano].astype(int), df[coluna_mes].astype(int)))
    return [am for am in meses_do_periodo(inicio, fim) if am not in presentes]


def tabela_ncm(idioma: str = "pt", tempo_limite: float = 120.0, sessao: Optional[requests.Session] = None) -> pd.DataFrame:
    """Baixa a tabela de códigos NCM do Comex Stat (colunas coNcm, noNCM, unit)."""
    sessao = sessao or requests.Session()
    resposta = sessao.get(f"{URL_TABELAS}/ncm", params={"language": idioma}, timeout=tempo_limite)
    if resposta.status_code >= 400:
        raise ErroComexStat(f"A API recusou a consulta (HTTP {resposta.status_code}).")
    return pd.DataFrame(resposta.json().get("data", {}).get("list", []))
