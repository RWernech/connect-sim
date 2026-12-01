"""Local read-only viewer: a JSON API over the local files, and the built React front.

Listens on 127.0.0.1 only. Every route reads local files. Nothing here calls AWS.
Flows come from the snapshot index (visual_indice). Modules come from the export
folder of the flow's environment. The environment is picked by the instance id in
the flow's ARN, matched against each config's ambiente_arquivo.

Routes:
  GET /api/flows                       flows known from the local snapshots
  GET /api/flow?arn=<arn>              model of one flow
  GET /api/modulo?arn=<arn>&nome=<n>   model of a module, from the export folder
  GET /api/recarregar                  scan the flow folders again
  GET /<other>                         files from web/dist (the built front)
"""

import json
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import baixar, visual_indice, visual_modelo
from .config import ConfigError

WEB_DIST = Path(__file__).resolve().parents[1] / "web" / "dist"
PORTA_PADRAO = 8765
INSTANCIA = re.compile(r"instance/([0-9a-fA-F-]{36})/")
SEM_FRONT = (
    "<!doctype html><meta charset='utf-8'><title>connect-sim ver</title>"
    "<p>The front is not built. In tools/connect-sim/web run npm install, then npm run build.</p>"
)


def _instancia_do_config(config):
    raw = json.loads(config.path.read_text(encoding="utf-8"))
    arquivo = raw.get("ambiente_arquivo")
    if not arquivo:
        raise ConfigError(f"config sem 'ambiente_arquivo': nao sei a instancia de {config.path}")
    return baixar.load_ambiente(config.base_dir / arquivo)["instance"].lower()


class Visualizador:
    """Holds the configs (one per environment) and the flow index. Safe to call from several threads."""

    def __init__(self, configs, raiz):
        self.raiz = Path(raiz)
        self.configs = {}
        for config in configs:
            self.configs[_instancia_do_config(config)] = config
        self.indice = visual_indice.varrer(self.raiz)

    def recarregar(self):
        self.indice = visual_indice.varrer(self.raiz)

    def lista(self):
        return self.indice.lista()

    def _config_do_arn(self, arn):
        hit = INSTANCIA.search(arn or "")
        if not hit:
            raise ConfigError(f"ARN sem instance/<id>: {arn!r}")
        config = self.configs.get(hit.group(1).lower())
        if config is None:
            raise ConfigError(f"nenhum config carregado para a instancia {hit.group(1)}")
        return config

    def fluxo(self, arn):
        entry = self.indice.com_conteudo.get(arn)
        if entry is None:
            if arn in self.indice.so_resumo:
                raise ConfigError("flow existe no resumo local, mas sem conteudo: falta o describe-contact-flow dele")
            raise ConfigError("flow nao encontrado nos snapshots locais")
        config = self._config_ou_none(arn)
        origem = {"tipo": "flow", "nome": entry["nome"], "arn": arn, "arquivo": entry["arquivo"],
                  "metadados": entry.get("metadados", {}), "ambiente": config.ambiente if config else None}
        return visual_modelo.monta(entry["conteudo"], origem, config, resolver_fluxo=self._resolve_fluxo)

    def _config_ou_none(self, arn):
        try:
            return self._config_do_arn(arn)
        except ConfigError:
            return None

    def _resolve_fluxo(self, arn):
        """Say whether a flow ARN has a local snapshot, so a hook or transfer can link to it."""
        if arn in self.indice.com_conteudo:
            return {"nome": self.indice.com_conteudo[arn]["nome"], "situacao": "baixado"}
        if arn in self.indice.so_resumo:
            return {"nome": self.indice.so_resumo[arn]["nome"], "situacao": "nao_baixado"}
        return {"nome": None, "situacao": "nao_baixado"}

    def modulo(self, arn, nome):
        config = self._config_do_arn(arn)
        if nome not in config.modules:
            raise ConfigError(f"modulo '{nome}' nao esta no config")
        caminho = config.export_path(f"modulo-{nome}.json")
        if not caminho.is_file():
            raise ConfigError(f"modulo '{nome}' nao baixado: falta {caminho.name} no export local")
        conteudo = json.loads(caminho.read_text(encoding="utf-8"))
        origem = {"tipo": "module", "nome": nome, "arquivo": caminho.name, "ambiente": config.ambiente}
        return visual_modelo.monta(conteudo, origem, config, resolver_fluxo=self._resolve_fluxo)


class _Handler(BaseHTTPRequestHandler):
    server_version = "connect-sim-ver"

    def do_GET(self):
        url = urlparse(self.path)
        query = {chave: valores[0] for chave, valores in parse_qs(url.query).items()}
        app = self.server.app
        try:
            if url.path == "/api/flows":
                return self._json(app.lista())
            if url.path == "/api/flow":
                return self._json(app.fluxo(query.get("arn", "")))
            if url.path == "/api/modulo":
                return self._json(app.modulo(query.get("arn", ""), query.get("nome", "")))
            if url.path == "/api/recarregar":
                app.recarregar()
                return self._json(app.lista())
        except ConfigError as exc:
            return self._json({"erro": str(exc)}, status=422)
        if url.path.startswith("/api/"):
            return self._json({"erro": "rota desconhecida"}, status=404)
        return self._arquivo(url.path)

    def _json(self, dado, status=200):
        corpo = json.dumps(dado, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _arquivo(self, caminho):
        if not WEB_DIST.is_dir():
            return self._bytes(SEM_FRONT.encode("utf-8"), "text/html; charset=utf-8")
        base = WEB_DIST.resolve()
        relativo = "index.html" if caminho in ("", "/") else caminho.lstrip("/")
        alvo = (base / relativo).resolve()
        if base not in alvo.parents or not alvo.is_file():
            return self._json({"erro": "arquivo nao existe"}, status=404)
        tipo = mimetypes.guess_type(str(alvo))[0] or "application/octet-stream"
        return self._bytes(alvo.read_bytes(), tipo)

    def _bytes(self, corpo, tipo):
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, formato, *args):
        return


def servir(app, porta=PORTA_PADRAO):
    """Serve until Ctrl+C. Binds to 127.0.0.1 only."""
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), _Handler)
    servidor.app = app
    print(f"Visualizador em http://127.0.0.1:{porta}  (Ctrl+C para sair)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    return 0
