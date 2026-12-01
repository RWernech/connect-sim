"""The viewer reports which environment a flow belongs to, so the front can show it. Offline."""

import test_visual as tv
from connect_sim import visual_servidor


def test_origem_do_flow_traz_o_ambiente_do_config(tmp_path):
    base, config = tv._cliente(tmp_path)
    tv._snapshot(base)
    app = visual_servidor.Visualizador([config], raiz=base)
    assert app.fluxo(tv.ARN)["origem"]["ambiente"] == "stg"


def test_origem_do_flow_sem_config_fica_sem_ambiente(tmp_path):
    base, config = tv._cliente(tmp_path)
    tv._snapshot(base)
    app = visual_servidor.Visualizador([config], raiz=base)
    arn_sem_config = tv.ARN.replace(tv.INST, "99999999-0000-4000-8000-000000000009")
    app.indice.com_conteudo[arn_sem_config] = app.indice.com_conteudo[tv.ARN]
    assert app.fluxo(arn_sem_config)["origem"]["ambiente"] is None
