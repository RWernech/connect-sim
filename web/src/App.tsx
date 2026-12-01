import { useEffect, useState } from "react";
import * as api from "./api";
import type { ItemFluxo, Modelo } from "./api";
import { Grafo } from "./Graph";
import { BotaoPedido, PainelBloco } from "./Panel";
import { SeletorFluxo } from "./Seletor";
import { IconeAtualizar, IconeVoltar } from "./icones";

const ARN_DE_FLUXO = /contact-flow\//;

const SITUACAO_TEXTO: Record<string, string> = {
  config: "in config",
  baixado: "local export",
  nao_baixado: "not downloaded",
  nao_mapeado: "not in config",
  sem_config: "no config loaded",
};

function rotuloDoNivel(m: Modelo): string {
  return m.origem.tipo === "flow" ? m.origem.nome : `Module ${m.origem.nome}`;
}

// Status chips of the flow from its describe fields, and the resources it uses. Resources not local are flagged.
function FaixaFluxo({ modelo }: { modelo: Modelo }) {
  const m = modelo.origem.metadados ?? {};
  const modificado = m.LastModifiedTime ? `Last modified ${String(m.LastModifiedTime).slice(0, 16).replace("T", " ")}` : null;
  const contagem = new Map<string, { total: number; faltam: number }>();
  modelo.usos.forEach((u) => {
    const atual = contagem.get(u.tipo) ?? { total: 0, faltam: 0 };
    atual.total += 1;
    if (u.situacao !== "baixado" && u.situacao !== "config") atual.faltam += 1;
    contagem.set(u.tipo, atual);
  });
  return (
    <div className="faixa">
      {m.Status && <span className={`chip ${m.Status === "PUBLISHED" ? "chip-ok" : ""}`}>{m.Status}</span>}
      {m.State && <span className="chip">{m.State}</span>}
      {m.Type && <span className="chip">{m.Type}</span>}
      {modificado && <span className="faixa-meta">{modificado}</span>}
      <details className="faixa-usos">
        <summary>
          {contagem.size === 0 && <span className="faixa-meta">Uses nothing</span>}
          {[...contagem.entries()].map(([tipo, c]) => (
            <span key={tipo} className={`chip chip-uso ${c.faltam ? "chip-alerta" : ""}`}>
              {c.total} {tipo}
              {c.total > 1 ? "s" : ""}
              {c.faltam ? ` · ${c.faltam} not local` : ""}
            </span>
          ))}
        </summary>
        <ul>
          {modelo.usos.map((u) => (
            <li key={`${u.tipo}:${u.nome}`} className={u.situacao}>
              {u.tipo}: {u.nome} <span className="ref-situacao">{SITUACAO_TEXTO[u.situacao]}</span>
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}

// First screen: the flows that have a local snapshot, as cards. Flows with only a summary are listed below.
function Inicio({
  fluxos,
  ocupado,
  onAbrir,
}: {
  fluxos: ItemFluxo[];
  ocupado: boolean;
  onAbrir: (arn: string) => void;
}) {
  const locais = fluxos.filter((f) => f.conteudo);
  const resumo = fluxos.filter((f) => !f.conteudo);
  return (
    <div className="inicio">
      <div className="inicio-cabeca">
        <h1>Open a flow</h1>
        <p>Everything is read from local files. No AWS call is made.</p>
      </div>
      <h3>Local flows</h3>
      <div className="cartoes">
        {locais.map((f) => (
          <button key={f.arn} className="cartao-flow" disabled={ocupado} onClick={() => onAbrir(f.arn)}>
            <span className="cartao-flow-nome">{f.nome}</span>
            <span className="cartao-flow-pasta">{f.arquivo.split("/").slice(0, -1).join(" / ")}</span>
          </button>
        ))}
        {locais.length === 0 && <p className="vazio">No flow snapshot found under the client folder.</p>}
      </div>
      {resumo.length > 0 && (
        <details className="inicio-resumo">
          <summary>{resumo.length} flows with only a summary locally</summary>
          <ul>
            {resumo.map((f) => (
              <li key={f.arn}>{f.nome}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

export function App() {
  const [fluxos, setFluxos] = useState<ItemFluxo[]>([]);
  // Stack of opened models: the first is the flow, later entries are modules or flows opened from it.
  const [pilha, setPilha] = useState<Modelo[]>([]);
  const [selecionado, setSelecionado] = useState<string | null>(null);
  const [arn, setArn] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  const modelo = pilha[pilha.length - 1];
  const ativo = selecionado ?? modelo?.inicio ?? modelo?.blocos[0]?.id ?? null;
  const bloco = modelo?.blocos.find((b) => b.id === ativo);
  // A flow with a local snapshot asks for an update; any other flow ARN asks for a download.
  const conhecido = fluxos.some((f) => f.arn === arn && f.conteudo);
  const raizFluxo = [...pilha].reverse().find((m) => m.origem.tipo === "flow");
  const primeiroFluxo = pilha.find((m) => m.origem.tipo === "flow");

  useEffect(() => {
    api.listarFluxos().then(setFluxos).catch((e: Error) => setErro(e.message));
  }, []);

  async function abrir(alvo: Promise<Modelo>, substituir: boolean) {
    setOcupado(true);
    setErro(null);
    try {
      const novo = await alvo;
      setPilha((atual) => (substituir ? [novo] : [...atual, novo]));
      setSelecionado(null);
    } catch (e) {
      setErro(e instanceof Error ? e.message : String(e));
    } finally {
      setOcupado(false);
    }
  }

  function abrirFluxo(alvoArn: string) {
    setArn(alvoArn);
    abrir(api.abrirFluxo(alvoArn), true);
  }

  // Opens a flow linked from the current block (hook or transfer) on top of the stack, so Back returns here.
  function abrirFluxoLigado(alvoArn: string) {
    setArn(alvoArn);
    abrir(api.abrirFluxo(alvoArn), false);
  }

  // Modules belong to the flow they were opened from: use the nearest flow in the stack.
  function abrirModulo(nome: string) {
    const raiz = raizFluxo?.origem.arn;
    if (raiz) abrir(api.abrirModulo(raiz, nome), false);
  }

  // Goes back to a level of the trail. Levels above it are dropped.
  function voltarPara(indice: number) {
    setPilha((p) => p.slice(0, indice + 1));
    setSelecionado(null);
  }

  async function atualizarLista() {
    setErro(null);
    try {
      setFluxos(await api.recarregar());
    } catch (e) {
      setErro(e instanceof Error ? e.message : String(e));
    }
  }

  return (
    <div className="app">
      <header className="topo">
        <div className="topo-marca">
          <span className="logo" aria-hidden="true" />
          <span className="nome-app">connect-sim</span>
          <span className="versao">ver</span>
        </div>

        <SeletorFluxo
          fluxos={fluxos}
          nomeAtual={primeiroFluxo?.origem.nome ?? null}
          ambiente={primeiroFluxo?.origem.ambiente ?? null}
          ocupado={ocupado}
          onAbrir={abrirFluxo}
        />

        {pilha.length > 1 && (
          <nav className="trilha" aria-label="Where you are">
            {pilha.map((m, i) => {
              const atual = i === pilha.length - 1;
              return (
                <span key={`${m.origem.tipo}-${m.origem.nome}-${i}`} className="trilha-item">
                  {i > 0 && <span className="trilha-sep">/</span>}
                  {atual ? (
                    <span className="trilha-atual">{rotuloDoNivel(m)}</span>
                  ) : (
                    <button className="btn btn-ghost btn-sm" onClick={() => voltarPara(i)}>
                      {rotuloDoNivel(m)}
                    </button>
                  )}
                </span>
              );
            })}
          </nav>
        )}

        <div className="topo-acoes">
          {pilha.length > 1 && (
            <button className="btn btn-ghost" onClick={() => voltarPara(pilha.length - 2)}>
              <IconeVoltar />
              Back
            </button>
          )}
          {ARN_DE_FLUXO.test(arn) && (
            <BotaoPedido
              rotulo={conhecido ? "Copy update request" : "Copy download request"}
              texto={conhecido ? `Atualizar o flow ${arn}.` : `Baixar o flow ${arn}.`}
            />
          )}
          <button className="btn btn-ghost" onClick={atualizarLista} title="Reload the flow list">
            <IconeAtualizar />
          </button>
        </div>
      </header>

      {erro && <div className="banner">{erro}</div>}
      {ocupado && <div className="carregando">Reading local files...</div>}

      {!modelo && !erro && <Inicio fluxos={fluxos} ocupado={ocupado} onAbrir={abrirFluxo} />}

      {modelo && (
        <main className="corpo">
          <section className="mapa">
            <FaixaFluxo modelo={modelo} />
            {modelo.problemas.map((p) => (
              <div className={`banner ${p.nivel}`} key={p.codigo}>
                {p.texto}
              </div>
            ))}
            <Grafo modelo={modelo} selecionado={ativo} onSelecionar={setSelecionado} onAbrirFluxo={abrirFluxoLigado} />
          </section>
          {bloco ? (
            <PainelBloco
              bloco={bloco}
              blocos={modelo.blocos}
              arnRaiz={raizFluxo?.origem.arn ?? ""}
              onIrPara={setSelecionado}
              onAbrirModulo={abrirModulo}
              onAbrirFluxo={abrirFluxoLigado}
            />
          ) : (
            <aside className="painel vazio">Select a block in the graph.</aside>
          )}
        </main>
      )}
    </div>
  );
}
