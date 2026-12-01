// Types and fetch helpers for the local viewer API (connect_sim/visual_servidor.py).
// Every call reads local files on the server. Nothing here reaches AWS.

export type Situacao = "config" | "baixado" | "nao_baixado" | "nao_mapeado" | "sem_config";

export type Referencia = {
  id: string;
  tipo: string | null;
  nome: string | null;
  situacao: Situacao;
};

export type Campo = {
  chave: string;
  rotulo: string;
  grupo: string;
  presente: boolean;
  valor: unknown;
  referencias: Referencia[];
  revisar: boolean;
};

export type Saida = {
  rotulo: string;
  valor: string | null;
  destino: string | null;
};

export type Problema = {
  nivel: "error" | "warning" | "info";
  codigo: string;
  texto: string;
};

// Another flow the block hands the contact to: an event hook or a transfer to flow.
export type Ligacao = {
  rotulo: string;
  arn: string;
  nome: string | null;
  situacao: "baixado" | "nao_baixado";
};

export type Bloco = {
  id: string;
  numero: number;
  tipo: string;
  rotulo: string;
  // The name the designer gave the block, when the flow has one. Null when the Identifier is only a UUID.
  identificador: string | null;
  // What this block type does, from the Connect block catalog. Null for types without a profile.
  descricao: string | null;
  // Color group of the block type: interacao, logica, integracao, fluxo, fim or outro.
  categoria: string;
  // Canvas position the designer saved for this block. Null when the flow has none.
  posicao_designer: { x: number; y: number } | null;
  campos: Campo[];
  saidas: Saida[];
  ligacoes: Ligacao[];
  problemas: Problema[];
};

// A resource the flow uses, with whether it is available locally.
export type Uso = {
  tipo: string;
  nome: string;
  situacao: Situacao;
};

export type Modelo = {
  origem: {
    tipo: "flow" | "module";
    nome: string;
    arn?: string;
    arquivo: string;
    // Status, State, Type, LastModifiedTime and the other describe fields. Flows only.
    metadados?: Record<string, string | null>;
    // Config name of the environment the flow belongs to (dev, stg), or null when no config matches.
    ambiente?: string | null;
  };
  inicio: string | null;
  blocos: Bloco[];
  usos: Uso[];
  problemas: Problema[];
};

export type ItemFluxo = {
  arn: string;
  nome: string;
  conteudo: boolean;
  arquivo: string;
};

async function pedir<T>(url: string): Promise<T> {
  const resposta = await fetch(url);
  const corpo = await resposta.json();
  if (!resposta.ok) {
    throw new Error(typeof corpo?.erro === "string" ? corpo.erro : `HTTP ${resposta.status}`);
  }
  return corpo as T;
}

export const listarFluxos = () => pedir<ItemFluxo[]>("/api/flows");

export const abrirFluxo = (arn: string) =>
  pedir<Modelo>(`/api/flow?arn=${encodeURIComponent(arn)}`);

export const abrirModulo = (arn: string, nome: string) =>
  pedir<Modelo>(`/api/modulo?arn=${encodeURIComponent(arn)}&nome=${encodeURIComponent(nome)}`);

export const recarregar = () => pedir<ItemFluxo[]>("/api/recarregar");
