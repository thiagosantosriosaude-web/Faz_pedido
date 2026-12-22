/*
 * API de mentira com as MESMAS rotas e campos da API FastAPI (api/main.py + api/schemas.py),
 * só para desenvolver o frontend sem MySQL. Uso: node mock-api/server.js  (porta 8000)
 */
const http = require('http');

const categorias = [{ id: 1, nome: 'Fritos', descricao: '', ativo: true }, { id: 2, nome: 'Assados', descricao: '', ativo: true }];
const produtos = [
  { id: 1, nome: 'Coxinha de frango', descricao: 'Massa macia com frango desfiado e temperado.', categoria_id: 1, para_fritura: true },
  { id: 2, nome: 'Kibe', descricao: 'Trigo e carne bovina, recheado com queijo.', categoria_id: 1, para_fritura: true },
  { id: 3, nome: 'Bolinha de queijo', descricao: 'Queijo derretido por dentro, crocante por fora.', categoria_id: 1, para_fritura: true },
  { id: 4, nome: 'Pastel de carne', descricao: 'Massa fina e sequinha, carne moída refogada.', categoria_id: 1, para_fritura: true },
  { id: 5, nome: 'Esfiha de carne', descricao: 'Aberta, com carne temperada e tomate.', categoria_id: 2, para_fritura: false },
  { id: 6, nome: 'Empada de frango', descricao: 'Massa amanteigada e recheio cremoso.', categoria_id: 2, para_fritura: false },
];
const opcoes = [
  { id: 1, produto_id: 1, unidades_por_pacote: 25, preco: 140, total: 6, reservado: 0 },
  { id: 2, produto_id: 2, unidades_por_pacote: 25, preco: 140, total: 3, reservado: 0 },
  { id: 3, produto_id: 3, unidades_por_pacote: 25, preco: 120, total: 8, reservado: 0 },
  { id: 4, produto_id: 4, unidades_por_pacote: 20, preco: 150, total: 0, reservado: 0 },
  { id: 5, produto_id: 5, unidades_por_pacote: 12, preco: 68, total: 10, reservado: 0 },
  { id: 6, produto_id: 6, unidades_por_pacote: 12, preco: 72, total: 2, reservado: 0 },
];
// unidades de fritura por produto (vêm de pacotes abertos)
const unidades = { 1: { total: 40, reservado: 0 }, 2: { total: 18, reservado: 0 }, 3: { total: 30, reservado: 0 }, 4: { total: 0, reservado: 0 } };
const combos = [
  { id: 1, nome: 'Combo 25 variados', quantidade: 25, preco: 138, descricao: '25 salgados fritos à sua escolha.', ativo: true },
  { id: 2, nome: 'Combo 12 variados', quantidade: 12, preco: 69, descricao: '12 salgados fritos à sua escolha.', ativo: true },
];
const pedidos = [];
let proximoPedido = 1, proximoItem = 1;

const prod = (id) => produtos.find((p) => p.id === id);
const cat = (id) => categorias.find((c) => c.id === id);
const disp = (o) => o.total - o.reservado;
const vendavel = () => true;

const visaoOpcao = (o) => {
  const p = prod(o.produto_id);
  return {
    id: o.id, produto_id: p.id, nome_produto: p.nome, descricao_produto: p.descricao, categoria_id: p.categoria_id,
    categoria_nome: cat(p.categoria_id).nome, unidades_por_pacote: o.unidades_por_pacote, preco: o.preco, ativo: true,
    disponivel_para_venda: vendavel(), estoque_total: o.total, estoque_reservado: o.reservado, estoque_disponivel: disp(o), disponivel: disp(o) > 0,
  };
};
const visaoProduto = (p) => ({ ...p, ativo: true, categoria_nome: cat(p.categoria_id).nome, categoria_ativo: true, disponivel_para_venda: true });
const visaoPacoteEstoque = (o) => {
  const p = prod(o.produto_id);
  return {
    opcao_pacote_id: o.id, produto_id: p.id, nome_produto: p.nome, categoria_id: p.categoria_id, categoria_nome: cat(p.categoria_id).nome,
    unidades_por_pacote: o.unidades_por_pacote, preco: o.preco, ativo: true, disponivel_para_venda: true,
    quantidade_total: o.total, quantidade_reservada: o.reservado, quantidade_disponivel: disp(o),
  };
};
const visaoFritura = () => produtos.filter((p) => p.para_fritura).map((p) => {
  const u = unidades[p.id] || { total: 0, reservado: 0 };
  return { produto_id: p.id, nome_produto: p.nome, categoria_id: p.categoria_id, categoria_nome: cat(p.categoria_id).nome, ativo: true,
    disponivel_para_venda: true, quantidade_total: u.total, quantidade_reservada: u.reservado, quantidade_disponivel: u.total - u.reservado };
});

function enviar(res, status, corpo) {
  res.writeHead(status, {
    'Content-Type': 'application/json',
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET,POST,PATCH,OPTIONS',
    'Access-Control-Allow-Headers': '*',
  });
  res.end(corpo === undefined ? '' : JSON.stringify(corpo));
}
const lerCorpo = (req) => new Promise((ok) => {
  let t = '';
  req.on('data', (c) => (t += c));
  req.on('end', () => { try { ok(JSON.parse(t || '{}')); } catch (e) { ok(null); } });
});

// semeia um pedido aguardando aceite para a tela de gestão não abrir vazia
(function semear() {
  opcoes[0].reservado += 2;
  pedidos.push({
    id: proximoPedido++, data_hora: new Date(Date.now() - 6 * 60000).toISOString().slice(0, 19), situacao: 'aguardando aceite',
    valor_total: 280, observacao: 'Cliente: Marina Souza | Tel: (21) 98888-1234 | Entrega: Rua das Flores 120, Tijuca (taxa R$ 7,00) | Pagamento: Pix | Obs: sem pimenta',
    itens_pacote: [{ id: proximoItem++, opcao_pacote_id: 1, nome_produto: 'Coxinha de frango', unidades_por_pacote: 25, quantidade_pacotes: 2, preco_unitario: 140, subtotal: 280, reserva_situacao: 'reservado' }],
    itens_combo: [],
  });
})();

function liberarCombo(i, baixar) {
  i.escolhas.forEach((e) => {
    unidades[e.produto_id].reservado -= e.quantidade;
    if (baixar) unidades[e.produto_id].total -= e.quantidade;
  });
}

http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://x');
  const rota = url.pathname;
  if (req.method === 'OPTIONS') return enviar(res, 204);

  if (req.method === 'GET' && rota === '/api/cardapio') {
    return enviar(res, 200, { categorias, produtos: produtos.map(visaoProduto), opcoes_pacote: opcoes.map(visaoOpcao), combos });
  }

  if (req.method === 'GET' && rota === '/api/estoque') {
    return enviar(res, 200, { pacotes: opcoes.map(visaoPacoteEstoque), unidades_fritura: visaoFritura() });
  }

  if (req.method === 'POST' && rota === '/api/estoque/entrada') {
    const b = await lerCorpo(req);
    const o = opcoes.find((x) => x.id === b.opcao_pacote_id);
    if (!o) return enviar(res, 404, { detail: 'Opção de pacote não encontrada.' });
    if (!Number.isInteger(b.quantidade) || b.quantidade < 1) return enviar(res, 400, { detail: 'Quantidade inválida.' });
    o.total += b.quantidade;
    return enviar(res, 201, { opcao_pacote_id: o.id, quantidade_adicionada: b.quantidade, quantidade_total: o.total, quantidade_disponivel: disp(o), motivo: b.motivo || '' });
  }

  if (req.method === 'POST' && rota === '/api/estoque/ajuste') {
    const b = await lerCorpo(req);
    const o = opcoes.find((x) => x.id === b.opcao_pacote_id);
    if (!o) return enviar(res, 404, { detail: 'Opção de pacote não encontrada.' });
    if (!b.motivo || !String(b.motivo).trim()) return enviar(res, 422, { detail: [{ loc: ['body', 'motivo'], msg: 'O motivo do ajuste é obrigatório' }] });
    if (o.total + b.quantidade < o.reservado) return enviar(res, 409, { detail: 'O ajuste deixaria o saldo abaixo do reservado.' });
    if (o.total + b.quantidade < 0) return enviar(res, 400, { detail: 'Saldo não pode ficar negativo.' });
    o.total += b.quantidade;
    return enviar(res, 200, { opcao_pacote_id: o.id, variacao_pacotes: b.quantidade, quantidade_total: o.total, quantidade_disponivel: disp(o), motivo: b.motivo });
  }

  if (req.method === 'POST' && rota === '/api/estoque/abrir-pacote') {
    const b = await lerCorpo(req);
    const o = opcoes.find((x) => x.id === b.opcao_pacote_id);
    if (!o) return enviar(res, 404, { detail: 'Opção de pacote não encontrada.' });
    if (disp(o) < 1) return enviar(res, 409, { detail: 'Não há pacote disponível para abrir.' });
    o.total -= 1;
    const u = (unidades[o.produto_id] = unidades[o.produto_id] || { total: 0, reservado: 0 });
    u.total += o.unidades_por_pacote;
    return enviar(res, 200, { opcao_pacote_id: o.id, produto_id: o.produto_id, nome_produto: prod(o.produto_id).nome, unidades_adicionadas: o.unidades_por_pacote, pacotes_restantes: o.total, unidades_fritura_total: u.total });
  }

  if (req.method === 'GET' && rota === '/api/pedidos') {
    const s = url.searchParams.get('situacao');
    return enviar(res, 200, pedidos.filter((p) => !s || p.situacao === s));
  }

  if (req.method === 'POST' && rota === '/api/pedidos') {
    const b = await lerCorpo(req);
    const ip = (b && b.itens_pacote) || [];
    const ic = (b && b.itens_combo) || [];
    if (!ip.length && !ic.length) return enviar(res, 422, { detail: [{ loc: ['body'], msg: 'O pedido precisa ter pelo menos um item' }] });
    for (const i of ip) {
      const o = opcoes.find((x) => x.id === i.opcao_pacote_id);
      if (!o) return enviar(res, 404, { detail: 'Opção de pacote não encontrada.' });
      if (!(i.quantidade > 0)) return enviar(res, 422, { detail: [{ loc: ['body', 'itens_pacote', 'quantidade'], msg: 'Input should be greater than 0' }] });
      if (disp(o) < i.quantidade) return enviar(res, 409, { detail: `Estoque insuficiente: restam ${disp(o)} pacote(s) de ${prod(o.produto_id).nome}.` });
    }
    const pedidoUnid = {};
    for (const i of ic) {
      const c = combos.find((x) => x.id === i.combo_id);
      if (!c) return enviar(res, 404, { detail: 'Combo não encontrado.' });
      const soma = (i.escolhas || []).reduce((s, e) => s + e.quantidade, 0);
      if (soma !== c.quantidade) return enviar(res, 400, { detail: `O combo ${c.nome} precisa de ${c.quantidade} salgados.` });
      for (const e of i.escolhas) pedidoUnid[e.produto_id] = (pedidoUnid[e.produto_id] || 0) + e.quantidade;
    }
    for (const [pid, q] of Object.entries(pedidoUnid)) {
      const u = unidades[pid] || { total: 0, reservado: 0 };
      if (u.total - u.reservado < q) return enviar(res, 409, { detail: `Unidades insuficientes de ${prod(Number(pid)).nome} para o combo (restam ${u.total - u.reservado}).` });
    }
    let total = 0;
    const itens_pacote = ip.map((i) => {
      const o = opcoes.find((x) => x.id === i.opcao_pacote_id);
      o.reservado += i.quantidade;
      total += o.preco * i.quantidade;
      return { id: proximoItem++, opcao_pacote_id: o.id, nome_produto: prod(o.produto_id).nome, unidades_por_pacote: o.unidades_por_pacote, quantidade_pacotes: i.quantidade, preco_unitario: o.preco, subtotal: o.preco * i.quantidade, reserva_situacao: 'reservado' };
    });
    const itens_combo = ic.map((i) => {
      const c = combos.find((x) => x.id === i.combo_id);
      total += c.preco;
      i.escolhas.forEach((e) => { unidades[e.produto_id].reservado += e.quantidade; });
      return { id: proximoItem++, combo_id: c.id, nome_combo: c.nome, quantidade_total: c.quantidade, preco: c.preco,
        escolhas: i.escolhas.map((e) => ({ id: proximoItem++, produto_id: e.produto_id, nome_produto: prod(e.produto_id).nome, quantidade: e.quantidade, reserva_situacao: 'reservado' })) };
    });
    const novo = { id: proximoPedido++, data_hora: new Date().toISOString().slice(0, 19), situacao: 'aguardando aceite', valor_total: total, observacao: b.observacao || '', itens_pacote, itens_combo };
    pedidos.push(novo);
    return enviar(res, 201, novo);
  }

  const m = rota.match(/^\/api\/pedidos\/(\d+)\/(aceitar|cancelar)$/);
  if (req.method === 'PATCH' && m) {
    const p = pedidos.find((x) => x.id === Number(m[1]));
    if (!p) return enviar(res, 404, { detail: 'Pedido não encontrado.' });
    const b = (await lerCorpo(req)) || {};
    if (m[2] === 'aceitar') {
      if (p.situacao !== 'aguardando aceite') return enviar(res, 409, { detail: 'O pedido não está aguardando aceite.' });
      p.itens_pacote.forEach((i) => { const o = opcoes.find((x) => x.id === i.opcao_pacote_id); o.reservado -= i.quantidade_pacotes; o.total -= i.quantidade_pacotes; });
      p.itens_combo.forEach((i) => liberarCombo(i, true));
      p.situacao = 'aceito';
    } else {
      if (p.situacao === 'cancelado') return enviar(res, 409, { detail: 'O pedido já foi cancelado.' });
      if (p.situacao === 'aguardando aceite') {
        p.itens_pacote.forEach((i) => { opcoes.find((x) => x.id === i.opcao_pacote_id).reservado -= i.quantidade_pacotes; });
        p.itens_combo.forEach((i) => liberarCombo(i, false));
      } else {
        (b.retornar_itens_pacote_ids || []).forEach((id) => { const i = p.itens_pacote.find((x) => x.id === id); if (i) opcoes.find((x) => x.id === i.opcao_pacote_id).total += i.quantidade_pacotes; });
        (b.retornar_itens_combo_ids || []).forEach((id) => { const i = p.itens_combo.find((x) => x.id === id); if (i) i.escolhas.forEach((e) => { unidades[e.produto_id].total += e.quantidade; }); });
      }
      p.situacao = 'cancelado';
    }
    return enviar(res, 200, p);
  }

  enviar(res, 404, { detail: 'Rota não encontrada.' });
}).listen(8000, () => console.log('API simulada em http://localhost:8000'));
