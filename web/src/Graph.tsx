import { useEffect, useMemo, useState } from "react";
import { Background, Controls, MarkerType, MiniMap, ReactFlow, useNodesState, useReactFlow } from "@xyflow/react";
import type { Edge, Node } from "@xyflow/react";
import type { Bloco, Ligacao, Modelo, Saida } from "./api";
import { ALTURA, ALTURA_LIGACAO, LARGURA, LARGURA_LIGACAO, posicoes } from "./layout";
import type { ArestaLayout, NoLayout, Posicoes } from "./layout";
import { IconeDesfazer, IconeLayout } from "./icones";
import { CATEGORIA_NOME } from "./categorias";

type Props = {
  modelo: Modelo;
  selecionado: string | null;
  onSelecionar: (id: string) => void;
  onAbrirFluxo: (arn: string) => void;
};

// Flow links are drawn as their own nodes, with ids that start with this prefix.
const PREFIXO_LIGACAO = "ligacao:";
// Zoom used when a flow opens: blocks stay readable and the minimap covers the rest of the graph.
const ZOOM_INICIAL = 0.75;
// Horizontal gap between a block and the flow-link node it hands the contact to, in designer mode.
const FOLGA_LIGACAO = 90;

type Modo = "automatico" | "designer";

type Aresta = {
  id: string;
  origem: string;
  destino: string;
  rotulo: string;
  tipo: "saida" | "ligacao";
  erro: boolean;
};

type LigacaoNo = { ligacao: Ligacao; origem: string };

function rotuloAresta(saida: Saida): string {
  if (saida.rotulo === "Success") return "Success";
  const valor = saida.valor ?? "";
  const curto = valor.length > 36 ? `${valor.slice(0, 36)}...` : valor;
  return saida.rotulo === "Error" ? `Error: ${curto}` : `Condition: ${curto}`;
}

function arestasDe(modelo: Modelo): Aresta[] {
  const ids = new Set(modelo.blocos.map((b) => b.id));
  const saidas: Aresta[] = modelo.blocos.flatMap((b) =>
    b.saidas
      .filter((s) => s.destino !== null && ids.has(s.destino))
      .map((s, i) => ({
        id: `${b.id}>${s.destino}#${i}`,
        origem: b.id,
        destino: s.destino as string,
        rotulo: rotuloAresta(s),
        tipo: "saida" as const,
        erro: s.rotulo === "Error",
      })),
  );
  const ligacoes: Aresta[] = modelo.blocos.flatMap((b) =>
    b.ligacoes.map((l, i) => ({
      id: `${b.id}>>${PREFIXO_LIGACAO}${b.id}:${i}`,
      origem: b.id,
      destino: `${PREFIXO_LIGACAO}${b.id}:${i}`,
      rotulo: l.rotulo,
      tipo: "ligacao" as const,
      erro: false,
    })),
  );
  return [...saidas, ...ligacoes];
}

// Positions moved by hand and the chosen layout are kept in this browser only, per flow. Nothing is written to the flow.
function raizDoFluxo(modelo: Modelo): string {
  return `connect-sim-ver:${modelo.origem.arn ?? modelo.origem.nome}`;
}

function lerTexto(chave: string): string | null {
  try {
    return window.localStorage.getItem(chave);
  } catch {
    return null;
  }
}

function guardarTexto(chave: string, valor: string | null) {
  try {
    if (valor === null) window.localStorage.removeItem(chave);
    else window.localStorage.setItem(chave, valor);
  } catch {
    // Storage blocked or full: the choice lasts until the page reloads.
  }
}

function lerManuais(chave: string): Posicoes {
  const bruto = lerTexto(chave);
  try {
    return bruto ? (JSON.parse(bruto) as Posicoes) : {};
  } catch {
    return {};
  }
}

function NoBloco({ bloco, inicio }: { bloco: Bloco; inicio: boolean }) {
  const temErro = bloco.problemas.some((p) => p.nivel === "error");
  const temAviso = bloco.problemas.some((p) => p.nivel === "warning");
  return (
    <div className={`no cat-${bloco.categoria}`}>
      <div className="no-topo">
        <span className="no-numero">{bloco.numero}</span>
        <span className="no-marcas">
          {inicio && <span className="marca marca-start">start</span>}
          {temErro && <span className="ponto nivel-erro" title="Has errors" />}
          {!temErro && temAviso && <span className="ponto nivel-aviso" title="Has warnings" />}
        </span>
      </div>
      <div className="no-rotulo">{bloco.rotulo}</div>
      {bloco.identificador && <div className="no-nome">{bloco.identificador}</div>}
      <div className="no-tipo">{bloco.tipo}</div>
    </div>
  );
}

// Colors used in this flow, so the reader knows what each block color means.
function Legenda({ modelo }: { modelo: Modelo }) {
  const presentes = [...new Set(modelo.blocos.map((b) => b.categoria))];
  return (
    <div className="grafo-legenda">
      {presentes.map((c) => (
        <span key={c} className="legenda-item">
          <span className={`ponto-cat cat-${c}`} />
          {CATEGORIA_NOME[c] ?? c}
        </span>
      ))}
    </div>
  );
}

// Placeholder shown while ELK places the blocks.
function Esqueleto() {
  return (
    <div className="esqueleto" aria-label="Laying out blocks">
      {Array.from({ length: 9 }).map((_, i) => (
        <div key={i} className="esq-bloco" />
      ))}
    </div>
  );
}

function NoLigacao({ ligacao }: { ligacao: Ligacao }) {
  return (
    <div className={`no no-ligacao ${ligacao.situacao}`}>
      <div className="no-topo">
        <span className="marca ligacao">{ligacao.situacao === "baixado" ? "Flow" : "Flow, not downloaded"}</span>
      </div>
      <div className="no-rotulo">{ligacao.nome ?? "Unknown flow"}</div>
      <div className="no-tipo">{ligacao.arn.slice(-36)}</div>
    </div>
  );
}

// Centers the view on the start block when a flow opens or the layout changes, so the flow reads from the left.
// Without a start block the whole graph is fitted instead. Runs after the canvas has its final size.
function AjustaVista({ chave, alvo }: { chave: string; alvo: { x: number; y: number } | undefined }) {
  const { fitView, setCenter } = useReactFlow();
  const ax = alvo?.x;
  const ay = alvo?.y;
  useEffect(() => {
    const t = setTimeout(() => {
      if (ax !== undefined && ay !== undefined) {
        setCenter(ax + LARGURA / 2 + 420, ay + ALTURA / 2, { zoom: ZOOM_INICIAL, duration: 0 });
      } else {
        fitView({ padding: 0.12, duration: 0 });
      }
    }, 80);
    return () => clearTimeout(t);
  }, [chave, ax, ay, fitView, setCenter]);
  return null;
}

export function Grafo({ modelo, selecionado, onSelecionar, onAbrirFluxo }: Props) {
  const chave = `${modelo.origem.tipo}:${modelo.origem.nome}:${modelo.origem.arquivo}`;
  const raiz = raizDoFluxo(modelo);
  const chaveManuais = `${raiz}:layout`;
  const chaveModo = `${raiz}:modo`;

  // Automatic positions from ELK arrive asynchronously. The canvas mounts only after they arrive.
  const [pos, setPos] = useState<Posicoes | null>(null);
  const [manuais, setManuais] = useState<Posicoes>({});
  const [modo, setModo] = useState<Modo>("automatico");
  // Bumped when the layout changes, so the view re-centers on the start block.
  const [versaoAjuste, setVersaoAjuste] = useState(0);
  // Edge labels show only on the selected block's edges, unless the reader asks for all of them.
  const [mostrarTodos, setMostrarTodos] = useState(false);
  const [nos, setNos, aoMudarNos] = useNodesState<Node>([]);

  const temDesigner = useMemo(() => modelo.blocos.some((b) => b.posicao_designer !== null), [modelo]);
  const arestas = useMemo(() => arestasDe(modelo), [modelo]);
  const ligacoesPorId = useMemo(() => {
    const mapa = new Map<string, LigacaoNo>();
    modelo.blocos.forEach((b) => b.ligacoes.forEach((l, i) => mapa.set(`${PREFIXO_LIGACAO}${b.id}:${i}`, { ligacao: l, origem: b.id })));
    return mapa;
  }, [modelo]);
  const nosLayout = useMemo<NoLayout[]>(
    () => [
      ...modelo.blocos.map((b) => ({ id: b.id, largura: LARGURA, altura: ALTURA })),
      ...Array.from(ligacoesPorId.keys()).map((id) => ({ id, largura: LARGURA_LIGACAO, altura: ALTURA_LIGACAO })),
    ],
    [modelo, ligacoesPorId],
  );

  // New flow: load its hand-moved positions and its chosen layout, then lay out the rest automatically.
  useEffect(() => {
    let vivo = true;
    setPos(null);
    setManuais(lerManuais(chaveManuais));
    // A flow with designer positions opens in the designer layout, unless the reader chose the automatic one before.
    const guardado = lerTexto(chaveModo);
    setModo(guardado === "designer" || guardado === "automatico" ? guardado : temDesigner ? "designer" : "automatico");
    const layoutArestas: ArestaLayout[] = arestas.map(({ id, origem, destino }) => ({ id, origem, destino }));
    posicoes(nosLayout, layoutArestas).then((p) => {
      if (vivo) setPos(p);
    });
    return () => {
      vivo = false;
    };
  }, [nosLayout, arestas, chaveManuais, chaveModo, temDesigner]);

  // Each node takes the hand-moved position if there is one; otherwise the designer position in designer mode,
  // or the automatic one. A flow-link node sits to the right of its block in designer mode.
  useEffect(() => {
    if (!pos) return;
    const modoDesigner = modo === "designer";
    const blocoPorId = new Map(modelo.blocos.map((b) => [b.id, b]));
    const posicaoDoBloco = (bloco: Bloco) => {
      if (manuais[bloco.id]) return manuais[bloco.id];
      if (modoDesigner && bloco.posicao_designer) return bloco.posicao_designer;
      return pos[bloco.id] ?? { x: 0, y: 0 };
    };
    const blocos: Node[] = modelo.blocos.map((bloco) => ({
      id: bloco.id,
      position: posicaoDoBloco(bloco),
      data: { label: <NoBloco bloco={bloco} inicio={bloco.id === modelo.inicio} /> },
      selected: bloco.id === selecionado,
      style: { width: LARGURA, height: ALTURA, padding: 0, border: "none", background: "transparent" },
    }));
    const ligacoes: Node[] = Array.from(ligacoesPorId.entries()).map(([id, { ligacao, origem }]) => {
      const bloco = blocoPorId.get(origem);
      let position = manuais[id] ?? pos[id] ?? { x: 0, y: 0 };
      if (!manuais[id] && modoDesigner && bloco?.posicao_designer) {
        position = { x: bloco.posicao_designer.x + LARGURA + FOLGA_LIGACAO, y: bloco.posicao_designer.y };
      }
      return {
        id,
        position,
        data: { label: <NoLigacao ligacao={ligacao} /> },
        style: { width: LARGURA_LIGACAO, height: ALTURA_LIGACAO, padding: 0, border: "none", background: "transparent" },
      };
    });
    setNos([...blocos, ...ligacoes]);
  }, [pos, manuais, modo, modelo, selecionado, ligacoesPorId, setNos]);

  const edges: Edge[] = useMemo(
    () =>
      arestas.map((a) => ({
        id: a.id,
        source: a.origem,
        target: a.destino,
        label: mostrarTodos || a.origem === selecionado || a.destino === selecionado ? a.rotulo : undefined,
        type: "smoothstep",
        markerEnd: { type: MarkerType.ArrowClosed },
        style: {
          stroke: a.tipo === "ligacao" ? "#3b5bdb" : a.erro ? "#c92a2a" : "#868e96",
          strokeDasharray: a.tipo === "ligacao" ? "6 4" : undefined,
        },
        labelStyle: { fontSize: 11 },
        labelBgStyle: { fill: "#ffffff", fillOpacity: 0.95 },
        labelBgBorderRadius: 3,
        labelBgPadding: [4, 2],
      })),
    [arestas, selecionado, mostrarTodos],
  );

  function aoClicar(_: unknown, nodo: Node) {
    const item = ligacoesPorId.get(nodo.id);
    if (item) {
      if (item.ligacao.situacao === "baixado") onAbrirFluxo(item.ligacao.arn);
      return;
    }
    onSelecionar(nodo.id);
  }

  function aoSoltar(_: unknown, nodo: Node) {
    const novos = { ...manuais, [nodo.id]: { x: nodo.position.x, y: nodo.position.y } };
    setManuais(novos);
    guardarTexto(chaveManuais, JSON.stringify(novos));
  }

  function resetarLayout() {
    guardarTexto(chaveManuais, null);
    setManuais({});
    setVersaoAjuste((v) => v + 1);
  }

  function alternarModo() {
    const proximo: Modo = modo === "designer" ? "automatico" : "designer";
    setModo(proximo);
    guardarTexto(chaveModo, proximo);
    setVersaoAjuste((v) => v + 1);
  }

  if (!pos) {
    return <Esqueleto />;
  }

  const inicio = modelo.inicio ? pos[modelo.inicio] : undefined;

  return (
    <div className="grafo">
      <Legenda modelo={modelo} />
      <ReactFlow
        key={chave}
        nodes={nos}
        edges={edges}
        onNodesChange={aoMudarNos}
        minZoom={0.05}
        maxZoom={1.5}
        nodesDraggable
        nodesConnectable={false}
        onNodeClick={aoClicar}
        onNodeDragStop={aoSoltar}
      >
        <AjustaVista chave={`${chave}#${versaoAjuste}#${modo}`} alvo={inicio} />
        <Background />
        <Controls />
        <MiniMap
          pannable
          zoomable
          nodeStrokeWidth={3}
          nodeColor={(nodo) => (nodo.id.startsWith(PREFIXO_LIGACAO) ? "#3b5bdb" : "#adb5bd")}
          maskColor="rgba(245, 246, 248, 0.7)"
        />
      </ReactFlow>
      <div className="grafo-acoes">
        <button className="btn btn-ghost" onClick={() => setMostrarTodos((v) => !v)} aria-pressed={mostrarTodos}>
          {mostrarTodos ? "Hide labels" : "Show all labels"}
        </button>
        <button
          className="btn btn-secondary"
          onClick={alternarModo}
          disabled={!temDesigner}
          title={temDesigner ? "Show the canvas positions the designer saved" : "This flow has no designer positions"}
        >
          <IconeLayout />
          {modo === "designer" ? "Auto layout" : "Designer layout"}
        </button>
        <button className="btn btn-ghost" onClick={resetarLayout} disabled={Object.keys(manuais).length === 0}>
          <IconeDesfazer />
          Reset layout
        </button>
      </div>
    </div>
  );
}
