# monitor-fertilizantes

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25140913.svg)](https://doi.org/10.5281/zenodo.25140913)

Programa em Python que baixa da API pública do **Comex Stat** (Ministério do Desenvolvimento, Indústria, Comércio e Serviços – MDIC) as importações brasileiras de adubos e fertilizantes (capítulo 31 da NCM) e de um subitem detalhado – por padrão, o **nitrato de amônio** (NCM 3102.30.00) – e calcula indicadores anuais de dependência e de concentração:

- participação de cada país de origem no peso importado;
- índice de Herfindahl-Hirschman (HHI) das origens, das unidades da Receita Federal de despacho e das unidades da Federação importadoras;
- participação de uma origem em foco (por padrão, a Rússia) no total e em cada posição SH4 (3101 a 3105);
- valor médio FOB por tonelada.

Desenvolvido no âmbito do Mestrado Profissional em Governança, Tecnologia e Inovação (MGTI) da Universidade Católica de Brasília (UCB).

*English summary: Python tool that downloads Brazilian fertilizer imports (NCM chapter 31) and ammonium nitrate imports from the public Comex Stat API and computes yearly dependence and concentration indicators (origin shares, Herfindahl-Hirschman index of origins, ports and importing states, unit FOB value). It splits the requested period so that no month is lost, records a provenance manifest and keeps stable file names for monthly updates.*

## Por que usar

1. **Nenhum mês se perde.** A API do Comex Stat aplica a janela de meses do período a todos os anos pedidos: uma consulta de 2018-01 a 2026-11 feita de uma só vez volta sem nenhum mês de dezembro. O programa divide o período em blocos (meses do primeiro ano, anos completos e meses do último ano), consulta um bloco por vez e confere se todos os meses do capítulo 31 chegaram.
2. **Proveniência registrada.** Cada download grava um `manifesto.json` com o período, os blocos consultados, a data e a hora da consulta, a versão do programa, o número de linhas e a soma SHA-256 de cada arquivo.
3. **Atualização mensal comparável.** Os nomes de arquivo e as colunas são estáveis, de modo que a base pode ser atualizada todo mês e comparada com as versões anteriores.

## Instalação

Requer Python 3.9 ou mais recente.

```bash
pip install .            # na pasta do programa
pip install .[testes]    # inclui o pytest
```

## Uso

```bash
# baixa os arquivos, calcula os indicadores e desenha dois gráficos
monitor-fertilizantes tudo --inicio 2018-01 --fim 2026-11 --dados dados --saida resultados

# ou por etapas
monitor-fertilizantes baixar --inicio 2018-01 --fim 2026-11 --dados dados
monitor-fertilizantes indicadores --dados dados --saida resultados
monitor-fertilizantes graficos --dados dados --saida resultados
```

Opções principais: `--ncm` (subitem detalhado; padrão 31023000), `--pais-codigo` (país cujas importações totais são abertas por capítulo; padrão 676, Rússia), `--pais-foco` (origem destacada nos indicadores; padrão Rússia) e `--pausa` (segundos entre consultas; padrão 2). Sem `--fim`, o programa usa o mês anterior ao de hoje.

Também é possível usar as funções diretamente:

```python
import monitor_fertilizantes as mf

an = mf.consultar({"ncm": ["31023000"]}, ["country"], "2018-01", "2026-11", mensal=True)
print(mf.dividir_periodo("2018-01", "2026-11"))  # [('2018-01', '2025-12'), ('2026-01', '2026-11')]
```

## Arquivos produzidos

`baixar` grava sete arquivos CSV (UTF-8 com BOM, separador vírgula) e o `manifesto.json`. Os nomes abaixo são os do período 2018-01 a 2026-11:

| Arquivo | Conteúdo | Colunas |
|---|---|---|
| `ComexStat_importacoes_cap31_fertilizantes_por_pais_mensal_2018-2026.csv` | capítulo 31 por país de origem e mês | ano, mes, pais, valor_fob_usd, peso_liquido_kg |
| `ComexStat_importacoes_cap31_fertilizantes_por_pais_e_SH4_mensal_2018-2026.csv` | capítulo 31 por país, posição SH4 e mês | ano, mes, pais, sh4_codigo, sh4_descricao, valor_fob_usd, peso_liquido_kg |
| `ComexStat_importacoes_nitrato_de_amonio_31023000_por_pais_anual_2018-2026.csv` | subitem por país e ano | ano, pais, valor_fob_usd, peso_liquido_kg |
| `ComexStat_importacoes_nitrato_de_amonio_31023000_por_pais_mensal_2018-2026.csv` | subitem por país e mês | ano, mes, pais, valor_fob_usd, peso_liquido_kg |
| `ComexStat_importacoes_nitrato_de_amonio_31023000_por_porto_URF_anual_2018-2026.csv` | subitem por unidade da Receita Federal de despacho e ano | ano, unidade_receita_federal, valor_fob_usd, peso_liquido_kg |
| `ComexStat_importacoes_nitrato_de_amonio_31023000_por_UF_anual_2018-2026.csv` | subitem por UF do importador e ano | ano, uf_importador, valor_fob_usd, peso_liquido_kg |
| `ComexStat_importacoes_originarias_da_Russia_por_capitulo_2025.csv` | todas as importações de um país num ano, por capítulo SH2 | ano, capitulo_codigo, capitulo_descricao, valor_fob_usd, peso_liquido_kg |

`indicadores` grava `indicadores_capitulo31_anuais.csv`, `indicadores_capitulo31_por_SH4_anuais.csv` e `indicadores_ncm_31023000_anuais.csv`. A coluna `ano_completo` indica se o ano tem os doze meses no período baixado.

`graficos` grava `origens_capitulo31.png` (participação de origens selecionadas e HHI) e `chegadas_mensais_ncm_31023000.png` (peso mensal da origem em foco nos dois últimos anos).

## Definições

- **Participação** de uma categoria = peso líquido da categoria / peso líquido total do ano, em %.
- **HHI** = soma dos quadrados das participações percentuais de todas as categorias do ano (de perto de 0 a 10.000).
- **Valor médio** = valor FOB total / peso total, em dólares por tonelada.

## Limites

- As estatísticas registram a chegada da mercadoria ao Brasil, não o embarque na origem.
- Os valores são FOB e não incluem frete nem seguro.
- O subitem 3102.30.00 não separa o nitrato de amônio de grau técnico do de grau fertilizante.
- O MDIC pode revisar os dados dos meses mais recentes; o manifesto registra a data de cada download.
- Um mês sem registro de uma origem ou de um subitem pode significar apenas que não houve importação; a conferência de meses é feita no capítulo 31 inteiro.

O programa usa apenas dados públicos do Comex Stat. Ao publicar resultados, cite a fonte dos dados (Comex Stat/MDIC) e este programa.

## Testes

```bash
pip install .[testes]
pytest
```

Os testes não acessam a rede: simulam as respostas da API e conferem a divisão do período, a junção dos blocos, as novas tentativas após erro temporário e o cálculo dos indicadores.

## Como citar

CANESIN, Carlos Henrique; EVANGELHO, Rodrigo Borges Lins. **monitor-fertilizantes: importações brasileiras de fertilizantes e de nitrato de amônio a partir do Comex Stat**. Versão 1.0.0. [S. l.]: Zenodo, 2026. Programa de computador. DOI: [10.5281/zenodo.25140913](https://doi.org/10.5281/zenodo.25140913).

Os mesmos dados estão em `CITATION.cff`. A base de dados gerada com esta versão em 12/12/2026 está depositada no Zenodo: DOI [10.5281/zenodo.25140967](https://doi.org/10.5281/zenodo.25140967).

## Autores

- Carlos Henrique Canesin – Universidade Católica de Brasília (UCB) – ORCID [0000-0001-6956-7548](https://orcid.org/0000-0001-6956-7548)
- Rodrigo Borges Lins Evangelho – Universidade Católica de Brasília (UCB) – ORCID [0009-0003-1374-1393](https://orcid.org/0009-0003-1374-1393)

Produto acadêmico; não expressa posição institucional das organizações a que os autores estão vinculados.

## Licença

MIT. Veja o arquivo `LICENSE`.
