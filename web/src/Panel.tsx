import { useState } from "react";
import type { ReactNode } from "react";
import type { Bloco, Campo, Referencia, Situacao } from "./api";
import { IconeCopiar, IconeSeta } from "./icones";
import { CATEGORIA_NOME } from "./categorias";

type Props = {
  bloco: Bloco;
  blocos: Bloco[];
  arnRaiz: string;
  onIrPara: (id: string) => void;
  onAbrirModulo: (nome: string) => void;
  onAbrirFluxo: (arn: string) => void;
};

const SITUACAO: Record<Situacao, string> = {
  config: "in config",
  baixado: "local export",
  nao_baixado: "not downloaded",
  nao_mapeado: "not in config",
  sem_config: "no config loaded",
};

// Copies a request for the IDE agent. The viewer never calls AWS; the download runs from the IDE on request.
export function BotaoPedido({ rotulo, texto }: { rotulo: string; texto: string }) {
  const [copiado, setCopiado] = useState(false);
  return (
    <button
      className="btn btn-ghost btn-sm pedido"
      title={texto}
      onClick={async () => {
        await navigator.clipboard.writeText(texto);
        setCopiado(true);
        setTimeout(() => setCopiado(false), 2000);
      }}
    >
      {copiado ? "Copied" : rotulo}
    </button>
  );
}

// Copies a value to the clipboard. Shows a short confirmation after the click.
function Copiar({ valor, rotulo = "" }: { valor: string; rotulo?: string }) {
  const [copiado, setCopiado] = useState(false);
  return (
    <button
      className="btn btn-ghost btn-sm copiar"
      title="Copy to clipboard"
      onClick={async () => {
        await navigator.clipboard.writeText(valor);
        setCopiado(true);
        setTimeout(() => setCopiado(false), 1500);
      }}
    >
      <IconeCopiar />
      {copiado ? "Copied" : rotulo}
    </button>
  );
}

// A collapsible card. Open by default; the reader can fold it.
function Cartao({ titulo, contagem, children }: { titulo: string; contagem?: number; children: ReactNode }) {
  return (
    <details className="cartao" open>
      <summary>
        <span className="cartao-titulo">{titulo}</span>
        {contagem !== undefined && <span className="cartao-contagem">{contagem}</span>}
      </summary>
      <div className="cartao-corpo">{children}</div>
    </details>
  );
}

function agrupa(campos: Campo[]): [string, Campo[]][] {
  const grupos = new Map<string, Campo[]>();
  for (const campo of campos) {
    const nome = campo.grupo || "Fields";
    const lista = grupos.get(nome);
    if (lista) lista.push(campo);
    else grupos.set(nome, [campo]);
  }
  return [...grupos.entries()];
}

function texto(valor: unknown): string {
  return typeof valor === "string" ? valor : JSON.stringify(valor, null, 2);
}

// Colored pill for a branch: green for Success, red for Error, blue for Condition.
function classePilula(rotulo: string): string {
  if (rotulo === "Success") return "ok";
  if (rotulo === "Error") return "err";
  return "cond";
}

function Referencias({
  refs,
  arnRaiz,
  onAbrirModulo,
}: {
  refs: Referencia[];
  arnRaiz: string;
  onAbrirModulo: (nome: string) => void;
}) {
  return (
    <>
      {refs.map((ref) => (
        <div className={`ref ${ref.situacao}`} key={ref.id}>
          <span>
            {ref.tipo ?? "unknown"}: {ref.nome ?? ref.id}
          </span>
          <span className="ref-situacao">{SITUACAO[ref.situacao]}</span>
          {ref.tipo === "module" && ref.situacao === "baixado" && ref.nome && (
            <>
              <button className="btn btn-primary btn-sm" onClick={() => onAbrirModulo(ref.nome as string)}>
                Open module
              </button>
              <BotaoPedido
                rotulo="Copy update request"
                texto={`Atualizar o module "${ref.nome}" (id ${ref.id}) do flow ${arnRaiz}.`}
              />
            </>
          )}
          {ref.tipo === "module" && ref.situacao === "nao_baixado" && ref.nome && (
            <BotaoPedido
              rotulo="Copy download request"
              texto={`Baixar o module "${ref.nome}" (id ${ref.id}) do flow ${arnRaiz}.`}
            />
          )}
        </div>
      ))}
    </>
  );
}

function CampoView({
  campo,
  arnRaiz,
  onAbrirModulo,
}: {
  campo: Campo;
  arnRaiz: string;
  onAbrirModulo: (nome: string) => void;
}) {
  return (
    <div className={`campo${campo.presente ? "" : " ausente"}`}>
      <div className="campo-cabeca">
        <span className="campo-rotulo" title={campo.revisar ? "Label to check against the console" : campo.chave}>
          {campo.rotulo}
          {campo.revisar && <span className="revisar" title="Label to check against the console"> *</span>}
        </span>
        {campo.presente && <Copiar valor={texto(campo.valor)} />}
      </div>
      <div className="campo-valor">{campo.presente ? <pre>{texto(campo.valor)}</pre> : <em>not set</em>}</div>
      <Referencias refs={campo.referencias} arnRaiz={arnRaiz} onAbrirModulo={onAbrirModulo} />
    </div>
  );
}

export function PainelBloco({ bloco, blocos, arnRaiz, onIrPara, onAbrirModulo, onAbrirFluxo }: Props) {
  const porId = new Map(blocos.map((b) => [b.id, b]));
  return (
    <section className="painel">
      <header className="painel-topo">
        <div className="painel-titulo-linha">
          <span className={`cat-chip cat-${bloco.categoria}`}>{CATEGORIA_NOME[bloco.categoria] ?? bloco.categoria}</span>
          <span className="painel-numero">Block {bloco.numero}</span>
        </div>
        <h2>{bloco.rotulo}</h2>
        {bloco.identificador && <p className="nome-designer">{bloco.identificador}</p>}
        {bloco.descricao && <p className="descricao">{bloco.descricao}</p>}
        <div className="painel-meta">
          <span className="tipo">{bloco.tipo}</span>
          <span className="id">{bloco.id}</span>
          <Copiar valor={bloco.id} />
        </div>
      </header>

      {bloco.problemas.length > 0 && (
        <Cartao titulo="Problems" contagem={bloco.problemas.length}>
          <ul className="problemas">
            {bloco.problemas.map((p, i) => (
              <li key={`${p.codigo}-${i}`} className={`problema ${p.nivel}`}>
                <span className="ponto-nivel" />
                {p.texto}
              </li>
            ))}
          </ul>
        </Cartao>
      )}

      {agrupa(bloco.campos).map(([grupo, campos]) => (
        <Cartao key={grupo} titulo={grupo} contagem={campos.length}>
          {campos.map((campo) => (
            <CampoView key={campo.chave} campo={campo} arnRaiz={arnRaiz} onAbrirModulo={onAbrirModulo} />
          ))}
        </Cartao>
      ))}

      {bloco.ligacoes.length > 0 && (
        <Cartao titulo="Flow links" contagem={bloco.ligacoes.length}>
          {bloco.ligacoes.map((ligacao, i) => (
            <div className={`ligacao ${ligacao.situacao}`} key={`${ligacao.rotulo}-${i}`}>
              <span className="pill cond">{ligacao.rotulo}</span>
              <span className="ligacao-nome">{ligacao.nome ?? ligacao.arn}</span>
              {ligacao.situacao === "baixado" ? (
                <button className="btn btn-primary btn-sm" onClick={() => onAbrirFluxo(ligacao.arn)}>
                  Open flow
                </button>
              ) : (
                <BotaoPedido rotulo="Copy download request" texto={`Baixar o flow ${ligacao.arn}.`} />
              )}
            </div>
          ))}
        </Cartao>
      )}

      <Cartao titulo="Branches" contagem={bloco.saidas.length}>
        {bloco.saidas.length === 0 && <p className="vazio">No branches. The block ends the flow.</p>}
        {bloco.saidas.map((saida, i) => {
          const destino = saida.destino ? porId.get(saida.destino) : undefined;
          return (
            <div className="saida" key={`${saida.rotulo}-${i}`}>
              <span className={`pill ${classePilula(saida.rotulo)}`}>{saida.rotulo}</span>
              {saida.valor && <span className="saida-valor">{saida.valor}</span>}
              <span className="seta-direita" aria-hidden="true">
                <IconeSeta tamanho={14} />
              </span>
              {saida.destino === null && <span className="vazio">no target</span>}
              {saida.destino !== null && destino && (
                <button className="btn btn-sm" onClick={() => onIrPara(destino.id)}>
                  {destino.numero}. {destino.rotulo}
                </button>
              )}
              {saida.destino !== null && !destino && <span className="erro-texto">target missing: {saida.destino}</span>}
            </div>
          );
        })}
      </Cartao>
    </section>
  );
}
