"""Consultas prontas ao Comex Stat e o conjunto padrão de arquivos do monitor."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Callable, Optional

import pandas as pd

from . import __version__
from .api import URL_GERAL, consultar, dividir_periodo, meses_ausentes

RENOMEAR = {
    "year": "ano",
    "monthNumber": "mes",
    "country": "pais",
    "headingCode": "sh4_codigo",
    "heading": "sh4_descricao",
    "urf": "unidade_receita_federal",
    "state": "uf_importador",
    "chapterCode": "capitulo_codigo",
    "chapter": "capitulo_descricao",
    "metricFOB": "valor_fob_usd",
    "metricKG": "peso_liquido_kg",
}
METRICAS = ["valor_fob_usd", "peso_liquido_kg"]
NCM_NITRATO_DE_AMONIO = "31023000"
CODIGO_RUSSIA = 676  # código do país no Comex Stat
ROTULOS_NCM = {NCM_NITRATO_DE_AMONIO: "nitrato_de_amonio_31023000"}
NOMES_PAIS = {CODIGO_RUSSIA: "Russia"}


def _arrumar(df: pd.DataFrame, chaves: list[str], ordem: Optional[list[str]] = None, decrescente: Optional[list[bool]] = None) -> pd.DataFrame:
    df = df.rename(columns=RENOMEAR)
    if df.empty:
        return pd.DataFrame(columns=chaves + METRICAS)
    colunas = [c for c in chaves if c in df.columns] + [c for c in METRICAS if c in df.columns]
    df = df[colunas]
    ordem = ordem or [c for c in chaves if c in df.columns]
    return df.sort_values(ordem, ascending=[not d for d in decrescente] if decrescente else True).reset_index(drop=True)


def capitulo31_por_pais(inicio: str, fim: str, **opcoes) -> pd.DataFrame:
    """Importações do capítulo 31 (adubos e fertilizantes) por país de origem e mês."""
    df = consultar({"chapter": ["31"]}, ["country"], inicio, fim, mensal=True, **opcoes)
    return _arrumar(df, ["ano", "mes", "pais"])


def capitulo31_por_pais_e_sh4(inicio: str, fim: str, **opcoes) -> pd.DataFrame:
    """Importações do capítulo 31 por país de origem, posição SH4 (3101 a 3105) e mês."""
    df = consultar({"chapter": ["31"]}, ["country", "heading"], inicio, fim, mensal=True, **opcoes)
    return _arrumar(df, ["ano", "mes", "pais", "sh4_codigo", "sh4_descricao"], ["ano", "mes", "pais", "sh4_codigo"])


def ncm_por_pais(ncm: str, inicio: str, fim: str, mensal: bool = False, **opcoes) -> pd.DataFrame:
    """Importações de um subitem NCM por país de origem, por ano ou por mês."""
    df = consultar({"ncm": [ncm]}, ["country"], inicio, fim, mensal=mensal, **opcoes)
    if mensal:
        return _arrumar(df, ["ano", "mes", "pais"])
    return _arrumar(df, ["ano", "pais"], ["ano", "peso_liquido_kg"], [False, True])


def ncm_por_urf(ncm: str, inicio: str, fim: str, **opcoes) -> pd.DataFrame:
    """Importações anuais de um subitem NCM por unidade da Receita Federal de despacho."""
    df = consultar({"ncm": [ncm]}, ["urf"], inicio, fim, mensal=False, **opcoes)
    return _arrumar(df, ["ano", "unidade_receita_federal"], ["ano", "peso_liquido_kg"], [False, True])


def ncm_por_uf(ncm: str, inicio: str, fim: str, **opcoes) -> pd.DataFrame:
    """Importações anuais de um subitem NCM por unidade da Federação do importador."""
    df = consultar({"ncm": [ncm]}, ["state"], inicio, fim, mensal=False, **opcoes)
    return _arrumar(df, ["ano", "uf_importador"], ["ano", "peso_liquido_kg"], [False, True])


def pais_por_capitulo(codigo_pais: int, ano: int, **opcoes) -> pd.DataFrame:
    """Todas as importações originárias de um país num ano, por capítulo SH2."""
    df = consultar({"country": [codigo_pais]}, ["chapter"], f"{ano}-01", f"{ano}-12", mensal=False, **opcoes)
    df = _arrumar(df, ["ano", "capitulo_codigo", "capitulo_descricao"])
    return df.sort_values("valor_fob_usd", ascending=False).reset_index(drop=True)


def nomes_dos_arquivos(inicio: str, fim: str, ncm: str = NCM_NITRATO_DE_AMONIO, codigo_pais: int = CODIGO_RUSSIA, ano_capitulos: Optional[int] = None) -> dict[str, str]:
    """Nomes dos arquivos do conjunto padrão para um período."""
    a0, a1 = inicio[:4], fim[:4]
    rotulo = ROTULOS_NCM.get(ncm, f"ncm_{ncm}")
    pais = NOMES_PAIS.get(int(codigo_pais), f"pais_{codigo_pais}")
    ano_cap = ano_capitulos or ultimo_ano_completo(fim)
    return {
        "capitulo31_pais_mensal": f"ComexStat_importacoes_cap31_fertilizantes_por_pais_mensal_{a0}-{a1}.csv",
        "capitulo31_pais_sh4_mensal": f"ComexStat_importacoes_cap31_fertilizantes_por_pais_e_SH4_mensal_{a0}-{a1}.csv",
        "ncm_pais_anual": f"ComexStat_importacoes_{rotulo}_por_pais_anual_{a0}-{a1}.csv",
        "ncm_pais_mensal": f"ComexStat_importacoes_{rotulo}_por_pais_mensal_{a0}-{a1}.csv",
        "ncm_urf_anual": f"ComexStat_importacoes_{rotulo}_por_porto_URF_anual_{a0}-{a1}.csv",
        "ncm_uf_anual": f"ComexStat_importacoes_{rotulo}_por_UF_anual_{a0}-{a1}.csv",
        "pais_capitulos": f"ComexStat_importacoes_originarias_da_{pais}_por_capitulo_{ano_cap}.csv",
    }


def ultimo_ano_completo(fim: str) -> int:
    """Último ano com os 12 meses dentro do período que termina em ``fim``."""
    ano, mes = int(fim[:4]), int(fim[5:7])
    return ano if mes == 12 else ano - 1


def _sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def baixar_conjunto_padrao(
    inicio: str,
    fim: str,
    pasta: str | Path,
    *,
    ncm: str = NCM_NITRATO_DE_AMONIO,
    codigo_pais: int = CODIGO_RUSSIA,
    ano_capitulos: Optional[int] = None,
    pausa: float = 2.0,
    avisar: Callable[[str], None] = print,
) -> Path:
    """Baixa os sete arquivos do conjunto padrão e grava um manifesto com a proveniência.

    Devolve o caminho do manifesto (``manifesto.json``).
    """
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    nomes = nomes_dos_arquivos(inicio, fim, ncm, codigo_pais, ano_capitulos)
    ano_cap = ano_capitulos or ultimo_ano_completo(fim)
    tarefas = {
        "capitulo31_pais_mensal": lambda: capitulo31_por_pais(inicio, fim, pausa=pausa),
        "capitulo31_pais_sh4_mensal": lambda: capitulo31_por_pais_e_sh4(inicio, fim, pausa=pausa),
        "ncm_pais_anual": lambda: ncm_por_pais(ncm, inicio, fim, mensal=False, pausa=pausa),
        "ncm_pais_mensal": lambda: ncm_por_pais(ncm, inicio, fim, mensal=True, pausa=pausa),
        "ncm_urf_anual": lambda: ncm_por_urf(ncm, inicio, fim, pausa=pausa),
        "ncm_uf_anual": lambda: ncm_por_uf(ncm, inicio, fim, pausa=pausa),
        "pais_capitulos": lambda: pais_por_capitulo(codigo_pais, ano_cap, pausa=pausa),
    }
    registro = {}
    for chave, tarefa in tarefas.items():
        avisar(f"Baixando {nomes[chave]} ...")
        df = tarefa()
        caminho = pasta / nomes[chave]
        df.to_csv(caminho, index=False, encoding="utf-8-sig")
        registro[chave] = {"arquivo": nomes[chave], "linhas": int(len(df)), "sha256": _sha256(caminho)}
    capitulo = pd.read_csv(pasta / nomes["capitulo31_pais_mensal"], encoding="utf-8-sig")
    faltando = meses_ausentes(capitulo, inicio, fim)
    if faltando:
        avisar("Atenção: meses sem nenhum registro no capítulo 31: " + ", ".join(f"{a}-{m:02d}" for a, m in faltando))
    manifesto = {
        "programa": "monitor-fertilizantes",
        "versao": __version__,
        "fonte": "Comex Stat (MDIC), " + URL_GERAL,
        "consultado_em_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "periodo": {"inicio": inicio, "fim": fim, "blocos_consultados": dividir_periodo(inicio, fim)},
        "ncm": ncm,
        "pais_dos_capitulos": {"codigo": int(codigo_pais), "ano": int(ano_cap)},
        "meses_sem_registro_no_capitulo31": [f"{a}-{m:02d}" for a, m in faltando],
        "arquivos": registro,
    }
    caminho_manifesto = pasta / "manifesto.json"
    caminho_manifesto.write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")
    return caminho_manifesto
