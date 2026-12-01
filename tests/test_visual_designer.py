"""Tests for the designer canvas positions and the block descriptions the viewer shows. Offline."""

import json

import test_visual as tv
from connect_sim import visual_modelo


def _flow_com_posicoes(posicoes):
    return {
        "StartAction": "a",
        "Metadata": {"ActionMetadata": posicoes},
        "Actions": [
            {"Identifier": "a", "Type": "DisconnectParticipant", "Parameters": {}, "Transitions": {}},
            {"Identifier": "b", "Type": "DisconnectParticipant", "Parameters": {}, "Transitions": {}},
        ],
    }


def test_posicao_do_designer_vem_do_metadata(tmp_path):
    _, config = tv._cliente(tmp_path)
    flow = _flow_com_posicoes({"a": {"position": {"x": 271.2, "y": 99.2}}})
    blocos = {b["id"]: b for b in visual_modelo.monta(flow, {"tipo": "flow"}, config)["blocos"]}
    assert blocos["a"]["posicao_designer"] == {"x": 271.2, "y": 99.2}
    assert blocos["b"]["posicao_designer"] is None


def test_posicao_ignora_entrada_sem_coordenadas_numericas(tmp_path):
    _, config = tv._cliente(tmp_path)
    flow = _flow_com_posicoes({"a": {"position": {"x": "1", "y": None}}, "b": "lixo"})
    blocos = {b["id"]: b for b in visual_modelo.monta(flow, {"tipo": "flow"}, config)["blocos"]}
    assert blocos["a"]["posicao_designer"] is None
    assert blocos["b"]["posicao_designer"] is None


def test_descricao_vem_do_perfil(tmp_path):
    _, config = tv._cliente(tmp_path)
    flow = {"StartAction": "q", "Actions": [
        {"Identifier": "q", "Type": "UpdateContactTargetQueue", "Parameters": {}, "Transitions": {}}]}
    bloco = visual_modelo.monta(flow, {"tipo": "flow"}, config)["blocos"][0]
    assert bloco["descricao"].startswith("Specifies the queue")


def test_descricao_fica_vazia_para_tipo_sem_perfil(tmp_path):
    _, config = tv._cliente(tmp_path)
    flow = {"StartAction": "x", "Actions": [
        {"Identifier": "x", "Type": "TipoSemPerfil", "Parameters": {}, "Transitions": {}}]}
    assert visual_modelo.monta(flow, {"tipo": "flow"}, config)["blocos"][0]["descricao"] is None


def test_perfis_tem_descricao_para_cada_tipo():
    perfis = visual_modelo.carregar_perfis()
    assert all(p.get("descricao") for p in perfis.values())
    assert json.dumps(perfis)  # serializable, so the API can send it
