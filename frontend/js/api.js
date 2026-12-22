/*
 * Camada de acesso à API FastAPI do Faz Pedido (branch API: api/main.py e api/schemas.py).
 *
 * Endereço do servidor: defina antes dos scripts
 *   <script>window.API_BASE = 'https://meu-servidor.com';</script>
 * ou mude o valor abaixo. Padrão do uvicorn: http://localhost:8000
 *
 * ROTAS
 *   GET   /api/cardapio                  categorias, produtos, opcoes_pacote, combos
 *   POST  /api/pedidos                   cria pedido (reserva estoque)
 *   GET   /api/pedidos?situacao=...      'aguardando aceite' | 'aceito' | 'cancelado'
 *   PATCH /api/pedidos/{id}/aceitar
 *   PATCH /api/pedidos/{id}/cancelar     corpo opcional: retornar_itens_pacote_ids, retornar_itens_combo_ids
 *   GET   /api/estoque                   { pacotes: [...], unidades_fritura: [...] }
 *   POST  /api/estoque/entrada           { opcao_pacote_id, quantidade, motivo }
 *   POST  /api/estoque/ajuste            { opcao_pacote_id, quantidade (variação), motivo }
 *   POST  /api/estoque/abrir-pacote      { opcao_pacote_id }
 *
 * Os nomes dos campos seguem o api/schemas.py. Se o schemas.py mudar, ajuste só as
 * funções "ler..." e "montarPedido" abaixo.
 */
const API_BASE = (window.API_BASE || 'http://localhost:8000').replace(/\/$/, '');

class ApiError extends Error {
  constructor(mensagem, status) {
    super(mensagem);
    this.status = status;
  }
}

/** Erros vêm como { detail: "texto" } ou, na validação (422), { detail: [{ msg, loc }] }. */
function mensagemDeErro(corpo, status) {
  const d = corpo && corpo.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d) && d.length) {
    return d.map((e) => (e.loc ? e.loc.filter((x) => x !== 'body').join('.') + ': ' : '') + e.msg).join('; ');
  }
  if (status === 503) return 'O servidor está sem acesso ao banco de dados. Tente de novo em instantes.';
  return `Erro ${status} no servidor.`;
}

async function requisitar(caminho, opcoes = {}) {
  let resposta;
  try {
    resposta = await fetch(API_BASE + caminho, {
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      ...opcoes,
    });
  } catch (e) {
    throw new ApiError('Não foi possível falar com o servidor. Confira se a API está rodando e tente de novo.', 0);
  }
  const texto = await resposta.text();
  let corpo = null;
  if (texto) {
    try { corpo = JSON.parse(texto); } catch (e) { corpo = null; }
  }
  if (!resposta.ok) throw new ApiError(mensagemDeErro(corpo, resposta.status), resposta.status);
  return corpo;
}

const lista = (valor) => (Array.isArray(valor) ? valor : []);
const numero = (valor, padrao = 0) => (valor === null || valor === undefined || valor === '' || isNaN(Number(valor)) ? padrao : Number(valor));

/* ===================== LEITURA (resposta -> formato do site) ===================== */

function lerCardapio(bruto) {
  const b = bruto || {};
  return {
    categorias: lista(b.categorias).map((c) => ({ id: c.id, nome: c.nome })),
    produtos: lista(b.produtos).map((p) => ({
      id: p.id,
      nome: p.nome,
      descricao: p.descricao || '',
      categoriaId: p.categoria_id,
      paraFritura: !!p.para_fritura,
      vendavel: !!p.disponivel_para_venda,
    })),
    pacotes: lista(b.opcoes_pacote).map((o) => ({
      id: o.id,
      produtoId: o.produto_id,
      nome: o.nome_produto,
      descricao: o.descricao_produto || '',
      categoriaId: o.categoria_id,
      categoria: o.categoria_nome,
      unidades: numero(o.unidades_por_pacote),
      preco: numero(o.preco),
      disponivel: numero(o.estoque_disponivel),
      vendavel: !!o.disponivel_para_venda && o.disponivel !== false,
    })),
    combos: lista(b.combos).map((c) => ({
      id: c.id,
      nome: c.nome,
      descricao: c.descricao || '',
      quantidade: numero(c.quantidade),
      preco: numero(c.preco),
    })),
  };
}

function lerPedido(p) {
  return {
    id: p.id,
    dataHora: p.data_hora,
    situacao: p.situacao || '',
    total: numero(p.valor_total),
    observacao: p.observacao || '',
    itensPacote: lista(p.itens_pacote).map((i) => ({
      id: i.id,
      nome: i.nome_produto,
      unidades: numero(i.unidades_por_pacote),
      quantidade: numero(i.quantidade_pacotes),
      preco: numero(i.preco_unitario),
      subtotal: numero(i.subtotal),
    })),
    itensCombo: lista(p.itens_combo).map((i) => ({
      id: i.id,
      nome: i.nome_combo,
      unidades: numero(i.quantidade_total),
      preco: numero(i.preco),
      escolhas: lista(i.escolhas).map((e) => ({ nome: e.nome_produto, quantidade: numero(e.quantidade) })),
    })),
  };
}

function lerEstoque(bruto) {
  const b = bruto || {};
  return {
    pacotes: lista(b.pacotes).map((i) => ({
      opcaoId: i.opcao_pacote_id,
      produtoId: i.produto_id,
      nome: i.nome_produto,
      categoria: i.categoria_nome,
      unidades: numero(i.unidades_por_pacote),
      total: numero(i.quantidade_total),
      reservado: numero(i.quantidade_reservada),
      disponivel: numero(i.quantidade_disponivel),
      vendavel: !!i.disponivel_para_venda,
    })),
    fritura: lista(b.unidades_fritura).map((i) => ({
      produtoId: i.produto_id,
      nome: i.nome_produto,
      categoria: i.categoria_nome,
      total: numero(i.quantidade_total),
      reservado: numero(i.quantidade_reservada),
      disponivel: numero(i.quantidade_disponivel),
    })),
  };
}

/* ===================== ENVIO (formato do site -> corpo da requisição) ===================== */

function montarPedido({ itensPacote, itensCombo, observacao }) {
  return {
    observacao,
    itens_pacote: itensPacote.map((i) => ({ opcao_pacote_id: i.opcaoId, quantidade: i.quantidade })),
    itens_combo: itensCombo.map((c) => ({
      combo_id: c.comboId,
      escolhas: c.escolhas.map((e) => ({ produto_id: e.produtoId, quantidade: e.quantidade })),
    })),
  };
}

/* ===================== CHAMADAS ===================== */

const post = (caminho, corpo) => requisitar(caminho, { method: 'POST', body: JSON.stringify(corpo) });

const Api = {
  cardapio: async () => lerCardapio(await requisitar('/api/cardapio')),

  enviarPedido: async (pedido) => lerPedido(await post('/api/pedidos', montarPedido(pedido))),

  listarPedidos: async (situacao) => {
    const consulta = situacao ? `?situacao=${encodeURIComponent(situacao)}` : '';
    return lista(await requisitar('/api/pedidos' + consulta)).map(lerPedido);
  },

  aceitarPedido: async (id) => lerPedido(await requisitar(`/api/pedidos/${id}/aceitar`, { method: 'PATCH' })),

  /** devolver: { pacoteIds: [...], comboIds: [...] } ou null para só cancelar. */
  cancelarPedido: async (id, devolver = null) =>
    lerPedido(await requisitar(`/api/pedidos/${id}/cancelar`, {
      method: 'PATCH',
      body: devolver
        ? JSON.stringify({ retornar_itens_pacote_ids: devolver.pacoteIds, retornar_itens_combo_ids: devolver.comboIds })
        : undefined,
    })),

  estoque: async () => lerEstoque(await requisitar('/api/estoque')),

  registrarEntrada: (opcaoId, quantidade, motivo) =>
    post('/api/estoque/entrada', { opcao_pacote_id: Number(opcaoId), quantidade, motivo }),

  ajustarEstoque: (opcaoId, variacao, motivo) =>
    post('/api/estoque/ajuste', { opcao_pacote_id: Number(opcaoId), quantidade: variacao, motivo }),

  abrirPacote: (opcaoId) => post('/api/estoque/abrir-pacote', { opcao_pacote_id: Number(opcaoId) }),
};
