"""Tests for the one-backup rule and the flow-by-ARN download. Offline: the AWS client is a fake."""

import json

import pytest

from connect_sim import baixar, visual_indice
from connect_sim.config import Config, ConfigError

INST = "11111111-2222-3333-4444-555555555555"
FLOW_ID = "aaaaaaaa-0000-4000-8000-000000000001"
ARN = f"arn:aws:connect:us-east-1:111122223333:instance/{INST}/contact-flow/{FLOW_ID}"


class _FakeConnect:
    def __init__(self, nome="Fluxo Teste"):
        self.nome = nome
        self.chamadas = []

    def describe_contact_flow(self, InstanceId, ContactFlowId):
        self.chamadas.append((InstanceId, ContactFlowId))
        return {
            "ContactFlow": {"Arn": ARN, "Id": ContactFlowId, "Name": self.nome, "Content": "{}"},
            "ResponseMetadata": {"HTTPStatusCode": 200},
        }


def _cliente(tmp_path):
    base = tmp_path / "work" / "cli"
    (base / "config").mkdir(parents=True)
    (base / "config" / "env.json").write_text(json.dumps({
        "environment": "stg", "ssoProfile": "perfil-teste", "region": "us-east-1",
        "connect": {"instanceId": INST}, "cases": {"domainId": "dom"},
    }), encoding="utf-8")
    (base / "config" / "sim.json").write_text(json.dumps({
        "ambiente": "stg", "ambiente_arquivo": "env.json", "exportacao": "../00-inputs/aws-export/stg",
    }), encoding="utf-8")
    config = Config(base / "config" / "sim.json")
    env = baixar.load_ambiente(base / "config" / "env.json")
    return base, config, env


def _downloader(config, env, out, connect):
    dl = object.__new__(baixar.Downloader)
    dl.connect, dl.cases, dl.config, dl.env, dl.out = connect, None, config, env, out
    return dl


def test_save_guarda_so_a_versao_atual_e_uma_anterior(tmp_path):
    base, config, env = _cliente(tmp_path)
    out = base / "00-inputs" / "aws-export" / "stg"
    dl = _downloader(config, env, out, None)
    for versao in (1, 2, 3):
        dl.save("modulo-x.json", {"versao": versao})
    assert json.loads((out / "modulo-x.json").read_text(encoding="utf-8")) == {"versao": 3}
    assert json.loads((out / baixar.BKP_DIR / "modulo-x.json").read_text(encoding="utf-8")) == {"versao": 2}
    assert [p.name for p in (out / baixar.BKP_DIR).iterdir()] == ["modulo-x.json"]


def test_save_sem_versao_anterior_nao_cria_bkp(tmp_path):
    base, config, env = _cliente(tmp_path)
    out = base / "00-inputs" / "aws-export" / "stg"
    _downloader(config, env, out, None).save("modulo-y.json", {"v": 1})
    assert not (out / baixar.BKP_DIR).exists()


def test_flow_grava_snapshot_em_02_flows_baixados_e_o_indice_acha(tmp_path):
    base, config, env = _cliente(tmp_path)
    connect = _FakeConnect()
    out = base / baixar.FLOW_DIR
    _downloader(config, env, out, connect).flow(FLOW_ID)
    assert connect.chamadas == [(INST, FLOW_ID)]
    gravado = json.loads((out / f"{FLOW_ID}.json").read_text(encoding="utf-8"))
    assert "ResponseMetadata" not in gravado
    assert gravado["ContactFlow"]["Arn"] == ARN
    indice = visual_indice.varrer(base)
    assert indice.com_conteudo[ARN]["nome"] == "Fluxo Teste"


def test_flow_baixado_de_novo_fica_com_o_nome_novo_e_o_bkp_fica_fora_do_indice(tmp_path):
    base, config, env = _cliente(tmp_path)
    out = base / baixar.FLOW_DIR
    _downloader(config, env, out, _FakeConnect("ANTIGO")).flow(FLOW_ID)
    _downloader(config, env, out, _FakeConnect("NOVO")).flow(FLOW_ID)
    assert (out / baixar.BKP_DIR / f"{FLOW_ID}.json").is_file()
    indice = visual_indice.varrer(base)
    assert indice.com_conteudo[ARN]["nome"] == "NOVO"


def test_flow_ids_from_arn_aceita_arn_e_recusa_texto(tmp_path):
    assert baixar.flow_ids_from_arn(ARN) == (INST, FLOW_ID)
    with pytest.raises(ConfigError):
        baixar.flow_ids_from_arn("nao e um arn")


def test_run_flow_dry_run_nao_grava_nada(tmp_path, capsys):
    base, config, env = _cliente(tmp_path)
    assert baixar.run_flow(config, env, ARN, dry_run=True) == 0
    assert not (base / baixar.FLOW_DIR).exists()
    assert "sem chamar a AWS" in capsys.readouterr().out


def test_run_flow_recusa_arn_de_outra_instancia(tmp_path):
    _, config, env = _cliente(tmp_path)
    outra = ARN.replace(INST, "99999999-0000-4000-8000-000000000009")
    with pytest.raises(ConfigError):
        baixar.run_flow(config, env, outra, dry_run=True)
