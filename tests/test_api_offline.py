"""Testes do cliente da API sem acesso à rede (sessão simulada)."""
import pandas as pd
import pytest

from monitor_fertilizantes import api


class Resposta:
    def __init__(self, status, conteudo=None, texto=""):
        self.status_code = status
        self._conteudo = conteudo
        self.text = texto

    def json(self):
        if self._conteudo is None:
            raise ValueError("sem JSON")
        return self._conteudo


class Sessao:
    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.corpos = []

    def post(self, url, params=None, json=None, timeout=None):
        self.corpos.append(json)
        return self.respostas.pop(0)


def _lista(ano_ini, ano_fim, mes_ini, mes_fim):
    linhas = [
        {"year": str(a), "monthNumber": str(m), "country": "Rússia", "metricFOB": "10", "metricKG": "20"}
        for a in range(ano_ini, ano_fim + 1)
        for m in range(mes_ini, mes_fim + 1)
    ]
    return {"data": {"list": linhas}}


@pytest.fixture(autouse=True)
def sem_espera(monkeypatch):
    monkeypatch.setattr(api.time, "sleep", lambda s: None)


def test_consultar_divide_e_junta():
    s = Sessao([Resposta(200, _lista(2018, 2025, 1, 12)), Resposta(200, _lista(2026, 2026, 1, 11))])
    df = api.consultar({"chapter": ["31"]}, ["country"], "2018-01", "2026-11", sessao=s)
    assert [c["period"] for c in s.corpos] == [{"from": "2018-01", "to": "2025-12"}, {"from": "2026-01", "to": "2026-11"}]
    assert s.corpos[0]["filters"] == [{"filter": "chapter", "values": ["31"]}]
    assert len(df) == 8 * 12 + 11
    assert str(df["metricKG"].dtype) == "int64" and str(df["year"].dtype) == "int64"
    renomeado = df.rename(columns={"year": "ano", "monthNumber": "mes"})
    assert api.meses_ausentes(renomeado, "2018-01", "2026-11") == []


def test_mes_ausente_detectado():
    df = pd.DataFrame({"ano": [2025] * 11, "mes": list(range(1, 12))})
    assert api.meses_ausentes(df, "2025-01", "2025-12") == [(2025, 12)]


def test_repete_apos_429():
    s = Sessao([Resposta(429), Resposta(200, _lista(2025, 2025, 1, 2))])
    df = api.consultar({"ncm": ["31023000"]}, ["country"], "2025-01", "2025-02", sessao=s)
    assert len(df) == 2 and len(s.corpos) == 2


def test_erro_http_400():
    s = Sessao([Resposta(400, texto="Bad Request")])
    with pytest.raises(api.ErroComexStat):
        api.consultar({"chapter": ["31"]}, ["sh4"], "2025-01", "2025-02", sessao=s)


def test_desiste_apos_tentativas():
    s = Sessao([Resposta(503) for _ in range(4)])
    with pytest.raises(api.ErroComexStat):
        api.consultar({"chapter": ["31"]}, ["country"], "2025-01", "2025-02", sessao=s, tentativas=4)


def test_resposta_vazia():
    s = Sessao([Resposta(200, {"data": {"list": []}})])
    df = api.consultar({"ncm": ["31023000"]}, ["country"], "2026-05", "2026-06", sessao=s)
    assert df.empty
