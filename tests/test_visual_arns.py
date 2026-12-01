"""Only Connect and Lambda ARNs are checked against the config. Other ARNs are not flagged. Offline."""

import test_visual as tv
from connect_sim import visual_modelo


def test_arn_do_wisdom_nao_vira_referencia(tmp_path):
    _, config = tv._cliente(tmp_path)
    arn_wisdom = "arn:aws:wisdom:us-east-1:111122223333:assistant/0e931eb6-01a1-4fa7-b50d-29557f16b788"
    flow = {"StartAction": "c", "Actions": [
        {"Identifier": "c", "Type": "DisconnectParticipant",
         "Parameters": {"WisdomAssistantArn": arn_wisdom}, "Transitions": {}}]}
    bloco = visual_modelo.monta(flow, {"tipo": "flow"}, config)["blocos"][0]
    assert bloco["campos"][0]["referencias"] == []
    assert not any(p["codigo"] == "reference_not_in_config" for p in bloco["problemas"])


def test_arn_de_lambda_continua_sendo_conferido(tmp_path):
    _, config = tv._cliente(tmp_path)
    flow = {"StartAction": "l", "Actions": [
        {"Identifier": "l", "Type": "InvokeLambdaFunction",
         "Parameters": {"LambdaFunctionARN": "arn:aws:lambda:us-east-1:111122223333:function:nao-existe"},
         "Transitions": {}}]}
    bloco = visual_modelo.monta(flow, {"tipo": "flow"}, config)["blocos"][0]
    assert bloco["campos"][0]["referencias"][0]["situacao"] == "nao_mapeado"
