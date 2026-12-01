"""Tests for the links a block hands the contact to: event hooks and transfers to other flows. Offline."""

import test_visual as tv
from connect_sim import visual_modelo, visual_servidor

HUB_ID = "992d619a-9091-43b2-aea2-dfe5671342ed"
HUB_ARN = tv.ARN.replace(tv.FLOW_ID, HUB_ID)


def _fluxo_com_hook(arn_destino):
    return {"StartAction": "h", "Actions": [
        {"Identifier": "h", "Type": "UpdateContactEventHooks",
         "Parameters": {"EventHooks": {"DefaultAgentUI": arn_destino}}, "Transitions": {"NextAction": "f"}},
        {"Identifier": "f", "Type": "DisconnectParticipant", "Parameters": {}, "Transitions": {}},
    ]}


def test_hook_para_flow_com_snapshot_vira_ligacao_baixada(tmp_path):
    _, config = tv._cliente(tmp_path)
    resolver = lambda arn: {"nome": "Fluxo Teste", "situacao": "baixado"}
    modelo = visual_modelo.monta(_fluxo_com_hook(HUB_ARN), {"tipo": "flow"}, config, resolver_fluxo=resolver)
    bloco = modelo["blocos"][0]
    assert bloco["ligacoes"] == [{"rotulo": "DefaultAgentUI", "arn": HUB_ARN, "nome": "Fluxo Teste", "situacao": "baixado"}]
    assert not any(p["codigo"] == "reference_not_in_config" for p in bloco["problemas"])


def test_hook_para_flow_sem_snapshot_gera_aviso(tmp_path):
    _, config = tv._cliente(tmp_path)
    resolver = lambda arn: {"nome": None, "situacao": "nao_baixado"}
    modelo = visual_modelo.monta(_fluxo_com_hook(HUB_ARN), {"tipo": "flow"}, config, resolver_fluxo=resolver)
    bloco = modelo["blocos"][0]
    assert bloco["ligacoes"][0]["situacao"] == "nao_baixado"
    assert any(p["codigo"] == "flow_not_downloaded" for p in bloco["problemas"])


def test_sem_resolver_nao_ha_ligacoes(tmp_path):
    _, config = tv._cliente(tmp_path)
    modelo = visual_modelo.monta(_fluxo_com_hook(HUB_ARN), {"tipo": "flow"}, config)
    assert modelo["blocos"][0]["ligacoes"] == []


def test_transfer_to_flow_vira_ligacao(tmp_path):
    _, config = tv._cliente(tmp_path)
    flow = {"StartAction": "t", "Actions": [
        {"Identifier": "t", "Type": "TransferToFlow", "Parameters": {"ContactFlowId": HUB_ARN}, "Transitions": {}}]}
    resolver = lambda arn: {"nome": "Fluxo Teste", "situacao": "baixado"}
    ligacao = visual_modelo.monta(flow, {"tipo": "flow"}, config, resolver_fluxo=resolver)["blocos"][0]["ligacoes"][0]
    assert ligacao["rotulo"] == "TransferToFlow" and ligacao["arn"] == HUB_ARN


def test_visualizador_resolve_flow_com_e_sem_snapshot(tmp_path):
    base, config = tv._cliente(tmp_path)
    tv._snapshot(base)
    app = visual_servidor.Visualizador([config], raiz=base)
    assert app._resolve_fluxo(tv.ARN) == {"nome": "Fluxo Teste", "situacao": "baixado"}
    assert app._resolve_fluxo(HUB_ARN) == {"nome": None, "situacao": "nao_baixado"}
