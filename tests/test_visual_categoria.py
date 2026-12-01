"""Every block gets a category the viewer can color by. Offline."""

import test_visual as tv
from connect_sim import visual_modelo

CATEGORIAS_VALIDAS = {"interacao", "logica", "integracao", "fluxo", "fim", "outro"}


def test_bloco_recebe_a_categoria_do_perfil(tmp_path):
    _, config = tv._cliente(tmp_path)
    flow = {"StartAction": "v", "Actions": [
        {"Identifier": "v", "Type": "ShowView", "Parameters": {}, "Transitions": {}}]}
    assert visual_modelo.monta(flow, {"tipo": "flow"}, config)["blocos"][0]["categoria"] == "interacao"


def test_tipo_sem_perfil_cai_em_outro(tmp_path):
    _, config = tv._cliente(tmp_path)
    flow = {"StartAction": "x", "Actions": [
        {"Identifier": "x", "Type": "TipoSemPerfil", "Parameters": {}, "Transitions": {}}]}
    assert visual_modelo.monta(flow, {"tipo": "flow"}, config)["blocos"][0]["categoria"] == "outro"


def test_todo_perfil_tem_categoria_valida():
    for tipo, perfil in visual_modelo.carregar_perfis().items():
        assert perfil.get("categoria") in CATEGORIAS_VALIDAS, tipo
