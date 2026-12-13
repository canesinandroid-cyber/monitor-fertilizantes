"""Linha de comando: ``monitor-fertilizantes baixar | indicadores | graficos | tudo``."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

from . import __version__
from .consultas import CODIGO_RUSSIA, NCM_NITRATO_DE_AMONIO, baixar_conjunto_padrao
from .indicadores import _anos_parciais, calcular_indicadores


def _mes_anterior(hoje: dt.date | None = None) -> str:
    hoje = hoje or dt.date.today()
    ano, mes = (hoje.year - 1, 12) if hoje.month == 1 else (hoje.year, hoje.month - 1)
    return f"{ano}-{mes:02d}"


def _baixar(args) -> Path:
    manifesto = baixar_conjunto_padrao(args.inicio, args.fim, args.dados, ncm=args.ncm, codigo_pais=args.pais_codigo, pausa=args.pausa)
    print(f"Arquivos e manifesto gravados em {Path(args.dados).resolve()}")
    return manifesto


def _indicadores(args) -> None:
    caminhos = calcular_indicadores(args.dados, args.saida, pais_foco=args.pais_foco)
    for caminho in caminhos.values():
        print(f"Indicadores gravados em {caminho}")


def _graficos(args) -> None:
    from .graficos import grafico_chegadas_mensais, grafico_origens

    pasta = Path(args.dados)
    manifesto = json.loads((pasta / "manifesto.json").read_text(encoding="utf-8"))
    arquivos = {k: pasta / v["arquivo"] for k, v in manifesto["arquivos"].items()}
    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)
    capitulo = pd.read_csv(arquivos["capitulo31_pais_mensal"], encoding="utf-8-sig")
    mensal = pd.read_csv(arquivos["ncm_pais_mensal"], encoding="utf-8-sig")
    g1 = grafico_origens(capitulo, saida / "origens_capitulo31.png", anos_parciais=_anos_parciais(manifesto))
    g2 = grafico_chegadas_mensais(mensal, saida / f"chegadas_mensais_ncm_{manifesto['ncm']}.png", pais=args.pais_foco,
                                  titulo=f"NCM {manifesto['ncm']}: chegadas mensais")
    print(f"Gráficos gravados em {g1} e {g2}")


def criar_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="monitor-fertilizantes",
        description="Baixa do Comex Stat as importações brasileiras de fertilizantes e calcula indicadores de dependência e concentração.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="comando", required=True)

    def comuns(sp, baixa: bool, calcula: bool):
        sp.add_argument("--dados", default="dados", help="pasta dos arquivos baixados (padrão: dados)")
        if baixa:
            sp.add_argument("--inicio", default="2018-01", help="primeiro mês, AAAA-MM (padrão: 2018-01)")
            sp.add_argument("--fim", default=_mes_anterior(), help="último mês, AAAA-MM (padrão: mês anterior ao de hoje)")
            sp.add_argument("--ncm", default=NCM_NITRATO_DE_AMONIO, help="subitem NCM detalhado (padrão: 31023000, nitrato de amônio)")
            sp.add_argument("--pais-codigo", type=int, default=CODIGO_RUSSIA, help="código Comex Stat do país cujas importações são abertas por capítulo (padrão: 676, Rússia)")
            sp.add_argument("--pausa", type=float, default=2.0, help="segundos entre consultas à API (padrão: 2)")
        if calcula:
            sp.add_argument("--saida", default="resultados", help="pasta dos indicadores e gráficos (padrão: resultados)")
            sp.add_argument("--pais-foco", default="Rússia", help="origem destacada nos indicadores (padrão: Rússia)")

    comuns(sub.add_parser("baixar", help="baixa os sete arquivos do conjunto padrão e grava manifesto.json"), True, False)
    comuns(sub.add_parser("indicadores", help="calcula os indicadores anuais a partir dos arquivos baixados"), False, True)
    comuns(sub.add_parser("graficos", help="desenha dois gráficos simples a partir dos arquivos baixados"), False, True)
    comuns(sub.add_parser("tudo", help="baixa, calcula os indicadores e desenha os gráficos"), True, True)
    return p


def main(argv: list[str] | None = None) -> int:
    args = criar_parser().parse_args(argv)
    if args.comando in ("baixar", "tudo"):
        _baixar(args)
    if args.comando in ("indicadores", "tudo"):
        _indicadores(args)
    if args.comando in ("graficos", "tudo"):
        _graficos(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
