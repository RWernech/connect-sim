"""Index of the flows that have a local snapshot, keyed by ARN. Read-only, no AWS call.

Flow content is not in the export folder. It sits in snapshots under the client
folder, written by describe-contact-flow:
{"ContactFlow": {"Arn", "Id", "Name", "Content"}}, where Content is the flow JSON
as a string. A list-contact-flows snapshot ({"ContactFlowSummaryList": [...]})
gives names and ARNs without content, so it can say that a flow exists but cannot
draw it.

When several snapshots hold the same ARN, the newest file wins. Folders whose name
starts with "backup" are skipped, because they hold old copies of the same flows.
"""

import json
from pathlib import Path

SCAN_DIRS = ("02-flows", "00-inputs")
# Fields of the describe-contact-flow output that the viewer shows in the flow header.
METADADOS = ("Status", "State", "Type", "Description", "LastModifiedTime", "LastModifiedRegion", "FlowContentSha256")
MAX_BYTES = 20 * 1024 * 1024
SKIP_PREFIXES = ("backup", ".", "_")


class Indice:
    """Flows found under the client folder. Build with varrer()."""

    def __init__(self, raiz):
        self.raiz = Path(raiz)
        self.com_conteudo = {}
        self.so_resumo = {}

    def lista(self):
        """Return one dict per known flow, sorted by name, for the flow picker."""
        itens = []
        for arn, entry in self.com_conteudo.items():
            itens.append({"arn": arn, "nome": entry["nome"], "conteudo": True, "arquivo": entry["arquivo"]})
        for arn, entry in self.so_resumo.items():
            if arn not in self.com_conteudo:
                itens.append({"arn": arn, "nome": entry["nome"], "conteudo": False, "arquivo": entry["arquivo"]})
        return sorted(itens, key=lambda item: (str(item["nome"]).casefold(), item["arn"]))


def _ignorado(rel):
    return any(part.startswith(SKIP_PREFIXES) for part in rel.parts)


def varrer(raiz):
    """Scan the flow folders under the client root and return an Indice."""
    indice = Indice(raiz)
    for pasta in SCAN_DIRS:
        base = indice.raiz / pasta
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.json")):
            rel = path.relative_to(indice.raiz)
            if _ignorado(rel) or path.stat().st_size > MAX_BYTES:
                continue
            try:
                doc = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(doc, dict):
                continue
            if isinstance(doc.get("ContactFlow"), dict):
                _guarda_descricao(indice, doc["ContactFlow"], path, rel)
            elif isinstance(doc.get("ContactFlowSummaryList"), list):
                _guarda_resumos(indice, doc["ContactFlowSummaryList"], rel)
    return indice


def _guarda_descricao(indice, flow, path, rel):
    arn = flow.get("Arn")
    if not arn:
        return
    try:
        conteudo = json.loads(flow.get("Content") or "null")
    except ValueError:
        conteudo = None
    if not isinstance(conteudo, dict):
        return
    atual = indice.com_conteudo.get(arn)
    mais_novo = path.stat().st_mtime
    if atual is not None and atual["mtime"] >= mais_novo:
        return
    indice.com_conteudo[arn] = {
        "nome": flow.get("Name") or path.stem,
        "conteudo": conteudo,
        "arquivo": rel.as_posix(),
        "metadados": {chave: flow.get(chave) for chave in METADADOS},
        "mtime": mais_novo,
    }


def _guarda_resumos(indice, itens, rel):
    for item in itens:
        arn = item.get("Arn")
        if arn and arn not in indice.so_resumo:
            indice.so_resumo[arn] = {"nome": item.get("Name") or arn, "arquivo": rel.as_posix()}
