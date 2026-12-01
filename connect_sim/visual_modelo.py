"""Build the model the viewer draws for one flow or module. Read-only, no AWS call.

Order: blocks follow the path from StartAction, breadth first. Each block's branches
are followed in the order Success, Conditions, Errors. Blocks the path never reaches
come last, in file order, and get a warning, because nothing routes a contact to them.

Fields: the order and console labels come from perfis_blocos.json. A profiled field
shows even when the flow leaves it out. A field the flow sets but the profile does not
list goes after the profiled ones, sorted by key.

References: any UUID or ARN in a field value is looked up in the client config. A
match gives the config name and whether the resource is in the export folder. A miss
gives a warning, so a missing id reads as a config gap, not as a silent value.
"""

import json
import re
from collections import deque
from pathlib import Path

PERFIS_ARQUIVO = Path(__file__).with_name("perfis_blocos.json")
UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
ARQUIVO_EXPORT = {
    "module": "modulo-{}.json",
    "view": "view-{}.json",
    "template": "template-{}.json",
}


def carregar_perfis(caminho=PERFIS_ARQUIVO):
    """Return the block profiles keyed by Type."""
    raw = json.loads(Path(caminho).read_text(encoding="utf-8"))
    return raw.get("blocos", {})


PERFIS = carregar_perfis()


def monta(conteudo, origem, config=None, perfis=None, resolver_fluxo=None):
    """Return the model for one flow or module content dict.

    Args:
        conteudo: The flow JSON, with Actions and StartAction.
        origem: Where the content came from, shown in the viewer header.
        config: The client Config for the flow's environment, or None.
        perfis: Block profiles by Type. Defaults to PERFIS.

    Returns:
        A dict with origem, inicio, blocos (in path order) and problemas.
    """
    perfis = PERFIS if perfis is None else perfis
    acoes = [a for a in conteudo.get("Actions", []) if isinstance(a, dict)]
    por_id = {}
    for acao in acoes:
        por_id.setdefault(acao.get("Identifier"), acao)
    inicio = conteudo.get("StartAction")
    ordem, alcancados = _ordem(acoes, por_id, inicio)

    problemas = []
    if inicio not in por_id:
        problemas.append(_problema("error", "start_missing", f"StartAction {inicio} matches no block"))
    blocos = []
    for numero, ident in enumerate(ordem, start=1):
        blocos.append(_bloco(por_id[ident], numero, ident in alcancados, por_id, config, perfis, resolver_fluxo))
    posicoes = _posicoes_designer(conteudo)
    for bloco in blocos:
        bloco["posicao_designer"] = posicoes.get(bloco["id"])
    return {"origem": origem, "inicio": inicio, "blocos": blocos, "usos": _usos(blocos), "problemas": problemas}


def _posicoes_designer(conteudo):
    """Return {Identifier: {x, y}} from the canvas positions the designer saved in Metadata.ActionMetadata."""
    metadados = conteudo.get("Metadata") if isinstance(conteudo.get("Metadata"), dict) else {}
    brutas = metadados.get("ActionMetadata") if isinstance(metadados.get("ActionMetadata"), dict) else {}
    posicoes = {}
    for ident, meta in brutas.items():
        pos = meta.get("position") if isinstance(meta, dict) else None
        if isinstance(pos, dict) and isinstance(pos.get("x"), (int, float)) and isinstance(pos.get("y"), (int, float)):
            posicoes[ident] = {"x": pos["x"], "y": pos["y"]}
    return posicoes


def _destinos(acao):
    transicoes = acao.get("Transitions") if isinstance(acao.get("Transitions"), dict) else {}
    destinos = [transicoes.get("NextAction")]
    destinos += [c.get("NextAction") for c in transicoes.get("Conditions") or [] if isinstance(c, dict)]
    destinos += [e.get("NextAction") for e in transicoes.get("Errors") or [] if isinstance(e, dict)]
    return [d for d in destinos if d]


def _ordem(acoes, por_id, inicio):
    """Return (ids in display order, ids reached from StartAction)."""
    ordem, vistos = [], set()
    fila = deque([inicio])
    while fila:
        ident = fila.popleft()
        if ident in vistos or ident not in por_id:
            continue
        vistos.add(ident)
        ordem.append(ident)
        fila.extend(_destinos(por_id[ident]))
    alcancados = set(ordem)
    na_ordem = set(ordem)
    for acao in acoes:
        ident = acao.get("Identifier")
        if ident not in na_ordem and por_id.get(ident) is acao:
            ordem.append(ident)
            na_ordem.add(ident)
    return ordem, alcancados


LIGACOES_DE_FLUXO = ("UpdateContactEventHooks", "TransferToFlow")


def _bloco(acao, numero, alcancado, por_id, config, perfis, resolver_fluxo=None):
    tipo = acao.get("Type") or ""
    perfil = perfis.get(tipo)
    params = acao.get("Parameters") if isinstance(acao.get("Parameters"), dict) else {}
    problemas = []
    if perfil is None:
        problemas.append(_problema("info", "type_without_profile", f"{tipo} has no display profile; fields show by key"))
    if not alcancado:
        problemas.append(_problema("warning", "no_incoming_branch", "No branch reaches this block"))
    ligacoes = _ligacoes(acao, resolver_fluxo)
    for ligacao in ligacoes:
        if ligacao["situacao"] != "baixado":
            problemas.append(_problema("info", "flow_not_downloaded",
                                       f"{ligacao['rotulo']} points to a flow with no local snapshot"))
    return {
        "id": acao.get("Identifier"),
        "numero": numero,
        "tipo": tipo,
        "rotulo": perfil["rotulo"] if perfil else tipo,
        "descricao": perfil.get("descricao") if perfil else None,
        "categoria": perfil.get("categoria", "outro") if perfil else "outro",
        "identificador": _identificador(acao.get("Identifier")),
        "campos": _campos(params, perfil, config, problemas),
        "saidas": _saidas(acao, por_id, problemas),
        "ligacoes": ligacoes,
        "problemas": problemas,
    }


def _ligacoes(acao, resolver_fluxo):
    """Return the other flows a block hands the contact to: event hooks and transfers.

    Each link holds the flow ARN and, from resolver_fluxo, its name and whether its snapshot is local.
    Without a resolver there are no links.
    """
    if resolver_fluxo is None or acao.get("Type") not in LIGACOES_DE_FLUXO:
        return []
    params = acao.get("Parameters") if isinstance(acao.get("Parameters"), dict) else {}
    if acao.get("Type") == "UpdateContactEventHooks":
        hooks = params.get("EventHooks") if isinstance(params.get("EventHooks"), dict) else {}
        alvos = list(hooks.items())
    else:
        alvos = [("TransferToFlow", params.get("ContactFlowId"))]
    ligacoes = []
    for rotulo, valor in alvos:
        if not (isinstance(valor, str) and "contact-flow/" in valor):
            continue
        info = resolver_fluxo(valor)
        ligacoes.append({"rotulo": rotulo, "arn": valor, "nome": info["nome"], "situacao": info["situacao"]})
    return ligacoes


def _campos(params, perfil, config, problemas):
    spec = (perfil or {}).get("campos", [])
    listados = {c["chave"] for c in spec}
    campos = []
    for c in spec:
        chave = c["chave"]
        campos.append(_campo(chave, c.get("rotulo", chave), c.get("grupo", ""), params.get(chave),
                             chave in params, config, problemas, bool(c.get("revisar"))))
    for chave in sorted(k for k in params if k not in listados):
        campos.append(_campo(chave, chave, "Other", params[chave], True, config, problemas, False))
    return campos


def _campo(chave, rotulo, grupo, valor, presente, config, problemas, revisar):
    refs = _referencias(valor, config) if presente else []
    for ref in refs:
        if ref["situacao"] == "nao_mapeado":
            problemas.append(_problema("warning", "reference_not_in_config", f"{chave}: {ref['id']} is not in the config"))
        elif ref["situacao"] == "nao_baixado":
            problemas.append(_problema("info", "not_downloaded", f"{chave}: {ref['tipo']} {ref['nome']} is not in the local export"))
    return {
        "chave": chave,
        "rotulo": rotulo,
        "grupo": grupo,
        "presente": presente,
        "valor": valor if presente else None,
        "referencias": refs,
        "revisar": revisar,
    }


def _textos(valor):
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, dict):
        for item in valor.values():
            yield from _textos(item)
    elif isinstance(valor, list):
        for item in valor:
            yield from _textos(item)


def _ids_em(texto):
    # A flow ARN is a link to another flow, shown in "ligacoes", not a config reference.
    if "contact-flow/" in texto:
        return []
    # Only Connect and Lambda ARNs can be config references. Other ARNs (Wisdom, for example) are not checked.
    if texto.startswith("arn:"):
        return [texto] if texto.startswith(("arn:aws:connect:", "arn:aws:lambda:")) else []
    return UUID.findall(texto)


def _referencias(valor, config):
    refs, vistos = [], set()
    for texto in _textos(valor):
        for ident in _ids_em(texto):
            if ident not in vistos:
                vistos.add(ident)
                refs.append(_referencia(ident, config))
    return refs


def _referencia(ident, config):
    if config is None:
        return {"id": ident, "tipo": None, "nome": None, "situacao": "sem_config"}
    hit = config.ref_for(ident)
    if hit is None:
        return {"id": ident, "tipo": None, "nome": None, "situacao": "nao_mapeado"}
    tipo, nome, _sub = hit
    situacao = "config"
    if tipo in ARQUIVO_EXPORT:
        arquivo = config.export_path(ARQUIVO_EXPORT[tipo].format(nome))
        situacao = "baixado" if arquivo.is_file() else "nao_baixado"
    return {"id": ident, "tipo": tipo, "nome": nome, "situacao": situacao}


def _saidas(acao, por_id, problemas):
    transicoes = acao.get("Transitions") if isinstance(acao.get("Transitions"), dict) else {}
    saidas = []
    if transicoes.get("NextAction"):
        saidas.append({"rotulo": "Success", "valor": None, "destino": transicoes["NextAction"]})
    for cond in transicoes.get("Conditions") or []:
        if isinstance(cond, dict):
            saidas.append({"rotulo": "Condition", "valor": _condicao(cond.get("Condition")),
                           "destino": cond.get("NextAction")})
    for erro in transicoes.get("Errors") or []:
        if isinstance(erro, dict):
            saidas.append({"rotulo": "Error", "valor": erro.get("ErrorType"), "destino": erro.get("NextAction")})
    for saida in saidas:
        if saida["destino"] and saida["destino"] not in por_id:
            problemas.append(_problema("error", "target_missing", f"{saida['rotulo']} points to {saida['destino']}, which is not a block"))
    return saidas


def _condicao(cond):
    if not isinstance(cond, dict):
        return None
    operador = cond.get("Operator") or ""
    operandos = ", ".join(str(o) for o in cond.get("Operands") or [])
    return f"{operador} {operandos}".strip()


def _problema(nivel, codigo, texto):
    return {"nivel": nivel, "codigo": codigo, "texto": texto}


def _identificador(ident):
    """Return the designer's block name when the Identifier is a name, or None when it is only a UUID."""
    if not ident or UUID.fullmatch(str(ident)):
        return None
    return str(ident)


def _usos(blocos):
    """Return the distinct resources the flow uses: modules, views, lambdas, queues and other flows."""
    vistos = {}
    for bloco in blocos:
        for campo in bloco["campos"]:
            for ref in campo["referencias"]:
                if ref["tipo"]:
                    vistos.setdefault((ref["tipo"], ref["nome"]), ref["situacao"])
        for ligacao in bloco["ligacoes"]:
            vistos.setdefault(("flow", ligacao["nome"] or ligacao["arn"]), ligacao["situacao"])
    ordenados = sorted(vistos.items(), key=lambda item: (item[0][0], str(item[0][1])))
    return [{"tipo": tipo, "nome": nome, "situacao": situacao} for (tipo, nome), situacao in ordenados]
