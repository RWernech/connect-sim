"""Tests for the read-only viewer: flow index, model building and the local API. Offline."""

import json

import pytest

from connect_sim import visual_indice, visual_modelo, visual_servidor
from connect_sim.config import Config, ConfigError

INST = "11111111-2222-3333-4444-555555555555"
FLOW_ID = "aaaaaaaa-0000-4000-8000-000000000001"
MOD_ID = "bbbbbbbb-0000-4000-8000-000000000002"
VIEW_ID = "cccccccc-0000-4000-8000-000000000003"
ARN = f"arn:aws:connect:us-east-1:111122223333:instance/{INST}/contact-flow/{FLOW_ID}"
DESCONHECIDO = "dddddddd-0000-4000-8000-000000000004"


def _flow():
    return {
        "StartAction": "a1",
        "Actions": [
            {"Identifier": "a1", "Type": "UpdateContactAttributes",
             "Parameters": {"Attributes": {"canal": "chat"}, "TargetContact": "Current"},
             "Transitions": {"NextAction": "a2", "Errors": [{"NextAction": "a3", "ErrorType": "NoMatchingError"}]}},
            {"Identifier": "a2", "Type": "InvokeFlowModule", "Parameters": {"FlowModuleId": MOD_ID},
             "Transitions": {"NextAction": "a4", "Errors": [{"NextAction": "a3", "ErrorType": "NoMatchingError"}]}},
            {"Identifier": "a3", "Type": "DisconnectParticipant", "Parameters": {}, "Transitions": {}},
            {"Identifier": "a4", "Type": "Compare", "Parameters": {"ComparisonValue": "$.Attributes.canal"},
             "Transitions": {
                 "NextAction": "a9",
                 "Conditions": [{"NextAction": "a3", "Condition": {"Operator": "Equals", "Operands": ["chat"]}}],
                 "Errors": [{"NextAction": "a7", "ErrorType": "NoMatchingCondition"}]}},
            {"Identifier": "orfa", "Type": "DisconnectParticipant", "Parameters": {}, "Transitions": {}},
        ],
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
        "modules": {"filaUm": {"id": MOD_ID}}, "views": {"hub": {"id": VIEW_ID}},
    }), encoding="utf-8")
    return base, Config(base / "config" / "sim.json")


def _snapshot(base, pasta="rd", nome="Fluxo Teste", arn=ARN):
    pasta_flows = base / "02-flows" / pasta
    pasta_flows.mkdir(parents=True, exist_ok=True)
    doc = {"ContactFlow": {"Arn": arn, "Id": FLOW_ID, "Name": nome, "Content": json.dumps(_flow())}}
    (pasta_flows / "describe.json").write_text(json.dumps(doc), encoding="utf-8")


def _bloco(modelo, ident):
    return next(b for b in modelo["blocos"] if b["id"] == ident)


def test_ordem_segue_o_caminho_e_bloco_orfao_vai_para_o_fim(tmp_path):
    base, config = _cliente(tmp_path)
    modelo = visual_modelo.monta(_flow(), {"tipo": "flow"}, config)
    assert [b["id"] for b in modelo["blocos"]] == ["a1", "a2", "a3", "a4", "orfa"]
    orfao = _bloco(modelo, "orfa")
    assert any(p["codigo"] == "no_incoming_branch" for p in orfao["problemas"])


def test_campos_seguem_a_ordem_do_perfil(tmp_path):
    _, config = _cliente(tmp_path)
    modelo = visual_modelo.monta(_flow(), {"tipo": "flow"}, config)
    bloco = _bloco(modelo, "a1")
    assert bloco["rotulo"] == "Set contact attributes"
    assert [c["chave"] for c in bloco["campos"]] == ["Attributes", "TargetContact"]


def test_campo_sem_perfil_vai_depois_em_ordem_de_chave(tmp_path):
    _, config = _cliente(tmp_path)
    flow = {"StartAction": "x", "Actions": [
        {"Identifier": "x", "Type": "TipoSemPerfil", "Parameters": {"zeta": 1, "alfa": 2}, "Transitions": {}}]}
    modelo = visual_modelo.monta(flow, {"tipo": "flow"}, config)
    bloco = modelo["blocos"][0]
    assert bloco["rotulo"] == "TipoSemPerfil"
    assert [(c["chave"], c["grupo"]) for c in bloco["campos"]] == [("alfa", "Other"), ("zeta", "Other")]
    assert any(p["codigo"] == "type_without_profile" for p in bloco["problemas"])


def test_campo_do_perfil_ausente_aparece_como_nao_definido(tmp_path):
    _, config = _cliente(tmp_path)
    flow = {"StartAction": "v", "Actions": [
        {"Identifier": "v", "Type": "ShowView", "Parameters": {}, "Transitions": {}}]}
    bloco = visual_modelo.monta(flow, {"tipo": "flow"}, config)["blocos"][0]
    assert [c["chave"] for c in bloco["campos"]] == ["ViewResource", "ViewData", "InvocationTimeLimitSeconds"]
    assert all(c["presente"] is False for c in bloco["campos"])


def test_referencia_de_modulo_nao_baixado_gera_aviso_de_export(tmp_path):
    _, config = _cliente(tmp_path)
    modelo = visual_modelo.monta(_flow(), {"tipo": "flow"}, config)
    campo = _bloco(modelo, "a2")["campos"][0]
    assert campo["referencias"] == [{"id": MOD_ID, "tipo": "module", "nome": "filaUm", "situacao": "nao_baixado"}]
    assert any(p["codigo"] == "not_downloaded" for p in _bloco(modelo, "a2")["problemas"])


def test_referencia_de_modulo_baixado_fica_marcada_como_baixado(tmp_path):
    base, config = _cliente(tmp_path)
    export = base / "00-inputs" / "aws-export" / "stg"
    export.mkdir(parents=True)
    (export / "modulo-filaUm.json").write_text(json.dumps(_flow()), encoding="utf-8")
    modelo = visual_modelo.monta(_flow(), {"tipo": "flow"}, config)
    assert _bloco(modelo, "a2")["campos"][0]["referencias"][0]["situacao"] == "baixado"


def test_id_fora_do_config_gera_aviso(tmp_path):
    _, config = _cliente(tmp_path)
    flow = {"StartAction": "x", "Actions": [
        {"Identifier": "x", "Type": "InvokeFlowModule", "Parameters": {"FlowModuleId": DESCONHECIDO}, "Transitions": {}}]}
    bloco = visual_modelo.monta(flow, {"tipo": "flow"}, config)["blocos"][0]
    assert bloco["campos"][0]["referencias"][0]["situacao"] == "nao_mapeado"
    assert any(p["codigo"] == "reference_not_in_config" for p in bloco["problemas"])


def test_sem_config_nao_inventa_referencia(tmp_path):
    flow = {"StartAction": "x", "Actions": [
        {"Identifier": "x", "Type": "InvokeFlowModule", "Parameters": {"FlowModuleId": MOD_ID}, "Transitions": {}}]}
    bloco = visual_modelo.monta(flow, {"tipo": "flow"}, None)["blocos"][0]
    assert bloco["campos"][0]["referencias"][0]["situacao"] == "sem_config"


def test_destino_que_nao_existe_gera_erro(tmp_path):
    _, config = _cliente(tmp_path)
    modelo = visual_modelo.monta(_flow(), {"tipo": "flow"}, config)
    erros = [p for p in _bloco(modelo, "a4")["problemas"] if p["codigo"] == "target_missing"]
    assert len(erros) == 2


def test_indice_acha_flow_por_arn_e_ignora_backup(tmp_path):
    base, _ = _cliente(tmp_path)
    _snapshot(base)
    _snapshot(base, pasta="backup-2026-11-27", nome="ANTIGO")
    indice = visual_indice.varrer(base)
    assert indice.com_conteudo[ARN]["nome"] == "Fluxo Teste"
    assert [item["arn"] for item in indice.lista()] == [ARN]


def test_flow_so_com_resumo_nao_tem_conteudo(tmp_path):
    base, _ = _cliente(tmp_path)
    pasta = base / "02-flows" / "resumo"
    pasta.mkdir(parents=True)
    arn_resumo = ARN.replace(FLOW_ID, "eeeeeeee-0000-4000-8000-000000000005")
    (pasta / "list-contact-flows.json").write_text(
        json.dumps({"ContactFlowSummaryList": [{"Arn": arn_resumo, "Name": "So resumo"}]}), encoding="utf-8")
    indice = visual_indice.varrer(base)
    item = next(i for i in indice.lista() if i["arn"] == arn_resumo)
    assert item["conteudo"] is False


def test_visualizador_abre_flow_e_modulo_e_rejeita_o_que_nao_existe(tmp_path):
    base, config = _cliente(tmp_path)
    _snapshot(base)
    app = visual_servidor.Visualizador([config], raiz=base)
    modelo = app.fluxo(ARN)
    assert modelo["inicio"] == "a1"
    # The ARN must map to the config, so the module reference is checked against it, not reported as sem_config.
    assert _bloco(modelo, "a2")["campos"][0]["referencias"][0]["situacao"] == "nao_baixado"
    with pytest.raises(ConfigError):
        app.modulo(ARN, "naoExiste")
    with pytest.raises(ConfigError):
        app.modulo(ARN, "filaUm")
    with pytest.raises(ConfigError):
        app.fluxo(ARN.replace(FLOW_ID, "ffffffff-0000-4000-8000-000000000006"))


def test_visualizador_abre_modulo_baixado(tmp_path):
    base, config = _cliente(tmp_path)
    _snapshot(base)
    export = base / "00-inputs" / "aws-export" / "stg"
    export.mkdir(parents=True)
    (export / "modulo-filaUm.json").write_text(json.dumps(_flow()), encoding="utf-8")
    app = visual_servidor.Visualizador([config], raiz=base)
    modulo = app.modulo(ARN, "filaUm")
    assert modulo["origem"]["tipo"] == "module"
    assert modulo["origem"]["nome"] == "filaUm"
    assert modulo["origem"]["arquivo"] == "modulo-filaUm.json"
    assert modulo["origem"]["ambiente"] == "stg"
    assert _bloco(modulo, "a2")["campos"][0]["referencias"][0]["situacao"] == "baixado"


def test_visualizador_escolhe_config_pela_instancia_do_arn(tmp_path):
    base, config = _cliente(tmp_path)
    _snapshot(base)
    app = visual_servidor.Visualizador([config], raiz=base)
    outra = ARN.replace(INST, "99999999-0000-4000-8000-000000000009")
    with pytest.raises(ConfigError):
        app.modulo(outra, "filaUm")
