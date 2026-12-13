"""monitor-fertilizantes: importações brasileiras de fertilizantes e de nitrato de amônio
a partir da API pública do Comex Stat, com indicadores de dependência e concentração."""

__version__ = "1.0.0"

from .api import ErroComexStat, consultar, dividir_periodo, meses_ausentes, tabela_ncm  # noqa: E402
from .consultas import baixar_conjunto_padrao  # noqa: E402
from .indicadores import calcular_indicadores, hhi, participacoes  # noqa: E402

__all__ = [
    "__version__",
    "ErroComexStat",
    "consultar",
    "dividir_periodo",
    "meses_ausentes",
    "tabela_ncm",
    "baixar_conjunto_padrao",
    "calcular_indicadores",
    "hhi",
    "participacoes",
]
