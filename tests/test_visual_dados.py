"""Tests for the data the viewer shows beyond the graph: block names, flow metadata and resource usage. Offline."""

import test_visual as tv
from connect_sim import visual_modelo, visual_servidor

GUID = "cccccccc-0000-4000-8000-000000000003"


def _fluxo(acoes):
    return {"StartAction": acoes[0]["Identifier"], "Actions": acoes}


def test_identificador_e_o_nome_do_designer_quando_nao_e_guid(tmp_path):
    _, config = tv._cliente(tmp_path)
    flow = _fluxo([
        {"Identifier": "Bloco Nomeado", "Type": "DisconnectParticipant", "Parameters": {}, "Transitions": {}}])
    assert visual_modelo.monta(flow, {"tipo": "flow"}, config)["blocos"][0]["identificador"] == "Bloco Nomeado"


def test_identificador_fica_vazio_quando_o_id_e_um_guid(tmp_path):
    _, config = tv._cliente(tmp_path)
    flow = _fluxo([
        {"Identifier": GUID, "Type": "DisconnectParticipant", "Parameters": {}, "Transitions": {}}])
    assert visual_modelo.monta(flow, {"tipo": "flow"}, config)["blocos"][0]["identificador"] is None


def test_usos_lista_cada_recurso_uma_vez(tmp_path):
    _, config = tv._cliente(tmp_path)
    flow = _fluxo([
        {"Identifier": "a", "Type": "InvokeFlowModule", "Parameters": {"FlowModuleId": tv.MOD_ID}, "Transitions": {"NextAction": "b"}},
        {"Identifier": "b", "Type": "InvokeFlowModule", "Parameters": {"FlowModuleId": tv.MOD_ID}, "Transitions": {}},
    ])
    usos = visual_modelo.monta(flow, {"tipo": "flow"}, config)["usos"]
    assert usos == [{"tipo": "module", "nome": "filaUm", "situacao": "nao_baixado"}]


def test_origem_do_flow_traz_metadados_do_describe(tmp_path):
    base, config = tv._cliente(tmp_path)
    tv._snapshot(base)
    app = visual_servidor.Visualizador([config], raiz=base)
    metadados = app.fluxo(tv.ARN)["origem"]["metadados"]
    assert set(metadados) == {"Status", "State", "Type", "Description", "LastModifiedTime",
                              "LastModifiedRegion", "FlowContentSha256"}
