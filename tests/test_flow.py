from connect_sim.config import Config
from connect_sim.flow import Flow, check, unused_entries
from helpers import compare_module, dump, end_action, flow_with


def run_check(cliente, actions, start="A"):
    path = dump(cliente.root / "flows" / "f.json", flow_with(actions, start))
    return check(Flow(path), Config(cliente.config))


def messages(report, level):
    return [f.message for f in report.findings if f.level == level]


def test_clean_flow_has_no_errors(cliente):
    report = run_check(cliente, [
        {"Identifier": "A", "Type": "UpdateContactAttributes",
         "Parameters": {"Attributes": {"Canal": "chat"}, "TargetContact": "Current"},
         "Transitions": {"NextAction": "Fim"}},
        end_action(),
    ])
    assert report.errors == []


def test_unknown_action_type_is_an_error(cliente):
    report = run_check(cliente, [
        {"Identifier": "A", "Type": "NaoExiste", "Parameters": {}, "Transitions": {"NextAction": "Fim"}},
        end_action(),
    ])
    assert any("NaoExiste" in m for m in messages(report, "ERROR"))


def test_dangling_next_action_is_an_error(cliente):
    report = run_check(cliente, [
        {"Identifier": "A", "Type": "UpdateContactAttributes",
         "Parameters": {"Attributes": {}, "TargetContact": "Current"},
         "Transitions": {"NextAction": "Sumiu"}},
        end_action(),
    ])
    assert any("Sumiu" in m for m in messages(report, "ERROR"))


def test_show_view_condition_must_be_an_action_the_view_answers(cliente):
    report = run_check(cliente, [
        {"Identifier": "A", "Type": "ShowView",
         "Parameters": {"ViewResource": {"Id": "{{view.hub.id}}", "Version": "latest"}, "ViewData": {}},
         "Transitions": {
             "Conditions": [{"Condition": {"Operator": "Equals", "Operands": ["Salvar Errado"]}, "NextAction": "Fim"}],
             "Errors": [{"ErrorType": "NoMatchingCondition", "NextAction": "Fim"}]}},
        end_action(),
    ])
    assert any("Salvar Errado" in m and "view 'hub'" in m for m in messages(report, "ERROR"))


def test_show_view_placeholder_action_is_accepted(cliente):
    report = run_check(cliente, [
        {"Identifier": "A", "Type": "ShowView",
         "Parameters": {"ViewResource": {"Id": "{{view.hub.id}}", "Version": "latest"}, "ViewData": {}},
         "Transitions": {
             "Conditions": [{"Condition": {"Operator": "Equals", "Operands": ["{{view.hub.acao_salvar}}"]}, "NextAction": "Fim"}],
             "Errors": [{"ErrorType": "NoMatchingCondition", "NextAction": "Fim"}]}},
        end_action(),
    ])
    assert not [m for m in messages(report, "ERROR") if "view 'hub'" in m]


def test_compare_option_with_only_accent_difference_gets_a_hint(cliente):
    report = run_check(cliente, [
        {"Identifier": "A", "Type": "Compare", "Parameters": {"ComparisonValue": "$.Attributes.TIMotivo"},
         "Transitions": {
             "Conditions": [{"Condition": {"Operator": "Equals", "Operands": ["Erro Ok"]}, "NextAction": "Fim"}],
             "Errors": [{"ErrorType": "NoMatchingCondition", "NextAction": "Fim"}]}},
        end_action(),
    ])
    errors = messages(report, "ERROR")
    assert any("'Erro Ok'" in m and "so acento ou caixa" in m for m in errors)


def test_compare_inactive_option_is_a_warning(cliente):
    report = run_check(cliente, [
        {"Identifier": "A", "Type": "Compare", "Parameters": {"ComparisonValue": "$.Attributes.TIMotivo"},
         "Transitions": {
             "Conditions": [{"Condition": {"Operator": "Equals", "Operands": ["Antiga"]}, "NextAction": "Fim"}],
             "Errors": [{"ErrorType": "NoMatchingCondition", "NextAction": "Fim"}]}},
        end_action(),
    ])
    assert any("INATIVA" in m for m in messages(report, "WARN"))
    assert not report.errors


def test_called_module_is_checked_too(cliente):
    # The module compares against a value that is not an active option.
    dump(cliente.modulo, compare_module(operand="Nao existe"))
    report = run_check(cliente, [
        {"Identifier": "A", "Type": "InvokeFlowModule",
         "Parameters": {"FlowModuleId": "{{module.modulo}}"},
         "Transitions": {"NextAction": "Fim", "Errors": [{"ErrorType": "NoMatchingError", "NextAction": "Fim"}]}},
        end_action(),
    ])
    errors = [f for f in report.findings if f.level == "ERROR"]
    assert any(f.where.startswith("modulo:") and "Nao existe" in f.message for f in errors)


def test_malformed_placeholder_is_an_error(cliente):
    report = run_check(cliente, [
        {"Identifier": "A", "Type": "UpdateContactAttributes",
         "Parameters": {"Attributes": {"x": "{{view.hub"}, "TargetContact": "Current"},
         "Transitions": {"NextAction": "Fim"}},
        end_action(),
    ])
    assert any("mal formado" in m for m in messages(report, "ERROR"))


# Referencias reais: IDs e ARNs como os exports da conta trazem. Dados inventados.
REAL_ACCOUNT = "111122223333"
REAL_INSTANCE = "66666666-6666-4666-8666-666666666666"
REAL_VIEW = "11111111-1111-4111-8111-111111111111"
REAL_TEMPLATE = "22222222-2222-4222-8222-222222222222"
REAL_FIELD = "33333333-3333-4333-8333-333333333333"
REAL_MODULE = "44444444-4444-4444-8444-444444444444"


def real_arn(resource):
    return f"arn:aws:connect:us-east-1:{REAL_ACCOUNT}:instance/{REAL_INSTANCE}/{resource}"


def run_real(cliente, actions, extra_templates=None, start="A"):
    """Check a flow whose config holds real IDs. Return (report, config)."""
    templates = {"caso": {"id": REAL_TEMPLATE, "fields": {"motivo": {"id": REAL_FIELD}}}}
    templates.update(extra_templates or {})
    config_path = dump(cliente.root / "config" / "real.json", {
        "ambiente": "stg",
        "exportacao": "../00-inputs/aws-export/stg",
        "views": {"hub": {"id": REAL_VIEW, "acao_salvar": "Salvar Tabulacao", "actions": ["Salvar Tabulacao"]}},
        "templates": templates,
        "lambdas": {"lookup": {"arn": f"arn:aws:lambda:us-east-1:{REAL_ACCOUNT}:function:fake-lookup"}},
        "modules": {"modulo": {"id": REAL_MODULE, "file": "../modulos/modulo.json"}},
        "opcoes": {"motivo": {"atributo": "TIMotivo", "campo_id": REAL_FIELD, "view": "hub"}},
        "agente_teste": {"usuario": "", "nome": "Agente", "sobrenome": "Teste"},
    })
    config = Config(config_path)
    flow_path = dump(cliente.root / "flows" / "real.json", flow_with(actions, start))
    return check(Flow(flow_path), config), config


def show_view_real(operand, next_action="Fim"):
    return {"Identifier": "A", "Type": "ShowView",
            "Parameters": {"ViewResource": {"Id": real_arn(f"view/{REAL_VIEW}:$LATEST")}, "ViewData": {}},
            "Transitions": {
                "Conditions": [{"Condition": {"Operator": "Equals", "Operands": [operand]}, "NextAction": next_action}],
                "Errors": [{"ErrorType": "NoMatchingCondition", "NextAction": next_action}]}}


def test_real_show_view_without_version_is_accepted(cliente):
    report, _ = run_real(cliente, [show_view_real("Salvar Tabulacao"), end_action()])
    assert report.errors == []


def test_real_view_arn_checks_the_actions_the_view_answers(cliente):
    report, _ = run_real(cliente, [show_view_real("Acao Inexistente"), end_action()])
    assert any("Acao Inexistente" in m and "view 'hub'" in m for m in messages(report, "ERROR"))


def test_real_template_marks_its_fields_as_used(cliente):
    report, _ = run_real(cliente, [
        {"Identifier": "A", "Type": "CreateCase",
         "Parameters": {"CaseTemplateId": REAL_TEMPLATE, "CaseRequestFields": {REAL_FIELD: "Valor"}},
         "Transitions": {"NextAction": "Fim", "Errors": [{"ErrorType": "NoMatchingError", "NextAction": "Fim"}]}},
        end_action(),
    ])
    assert ("template", "caso", "id") in report.used
    assert ("field", "caso", "motivo") in report.used


def test_real_module_arn_is_checked_recursively(cliente):
    dump(cliente.modulo, compare_module(operand="Nao existe"))
    report, _ = run_real(cliente, [
        {"Identifier": "A", "Type": "InvokeFlowModule",
         "Parameters": {"FlowModuleId": real_arn(f"flow-module/{REAL_MODULE}:$LATEST")},
         "Transitions": {"NextAction": "Fim", "Errors": [{"ErrorType": "NoMatchingError", "NextAction": "Fim"}]}},
        end_action(),
    ])
    assert any("Nao existe" in f.message for f in report.errors)


def test_unused_entries_do_not_list_real_references(cliente):
    report, config = run_real(cliente, [
        show_view_real("Salvar Tabulacao", next_action="B"),
        {"Identifier": "B", "Type": "CreateCase",
         "Parameters": {"CaseTemplateId": REAL_TEMPLATE, "CaseRequestFields": {REAL_FIELD: "Valor"}},
         "Transitions": {"NextAction": "Fim", "Errors": [{"ErrorType": "NoMatchingError", "NextAction": "Fim"}]}},
        end_action(),
    ])
    unused = unused_entries(config, report.used)
    assert "view.hub" not in unused
    assert "template.caso" not in unused
    assert "field.caso.motivo" not in unused
    assert "lambda.lookup" in unused


def test_unconfigured_real_arn_is_info_not_error(cliente):
    report, _ = run_real(cliente, [
        {"Identifier": "A", "Type": "InvokeLambdaFunction",
         "Parameters": {"LambdaFunctionARN": f"arn:aws:lambda:us-east-1:{REAL_ACCOUNT}:function:outra-funcao",
                        "InvocationTimeLimitSeconds": "8",
                        "ResponseValidation": {"ResponseType": "STRING_MAP"}},
         "Transitions": {"NextAction": "Fim", "Errors": [{"ErrorType": "NoMatchingError", "NextAction": "Fim"}]}},
        end_action(),
    ])
    assert report.errors == []
    assert any("outra-funcao" in m for m in messages(report, "INFO"))


def test_duplicate_template_id_in_config_is_a_warning(cliente):
    report, _ = run_real(cliente, [end_action("Fim")], extra_templates={"outro": {"id": REAL_TEMPLATE, "fields": {}}},
                         start="Fim")
    assert any("aparece em template.caso e template.outro" in m for m in messages(report, "WARN"))
