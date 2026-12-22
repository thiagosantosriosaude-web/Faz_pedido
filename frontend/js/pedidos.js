/* Gestão de pedidos: consultar, aceitar e cancelar. */

const INTERVALO_ATUALIZACAO = 20000;

const U = {
  situacao: SITUACAO.PENDENTE,
  ocupados: new Set(),   // ids com uma ação em andamento
  cancelando: new Map(), // id -> { devolver: boolean } (painel de confirmação aberto)
  pedidos: [],
};

const elLista = document.getElementById('lista');
const elFiltros = document.getElementById('filtros');

montarMoldura('pedidos');

elFiltros.addEventListener('click', (e) => {
  const b = e.target.closest('button[data-situacao]');
  if (!b) return;
  U.situacao = b.dataset.situacao;
  elFiltros.querySelectorAll('button').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
  carregar(true);
});

const rotuloSituacao = (s) => ({ [SITUACAO.PENDENTE]: 'Aguardando aceite', [SITUACAO.ACEITO]: 'Aceito', [SITUACAO.CANCELADO]: 'Cancelado' }[s] || s);
const seloSituacao = (s) => ({ [SITUACAO.PENDENTE]: 'pendente', [SITUACAO.ACEITO]: 'aceito', [SITUACAO.CANCELADO]: 'cancelado' }[s] || 'pendente');

async function carregar(comCarga = false) {
  if (comCarga) mostrarEstado(elLista, { titulo: 'Buscando pedidos…', carregando: true });
  try {
    U.pedidos = await Api.listarPedidos(U.situacao);
  } catch (e) {
    if (comCarga || !elLista.querySelector('.pt-lista-pedidos')) {
      mostrarEstado(elLista, { titulo: 'Não deu para carregar os pedidos', texto: e.message, aoTentar: () => carregar(true) });
    }
    return;
  }
  desenhar();
}

function desenhar() {
  if (!U.pedidos.length) {
    mostrarEstado(elLista, {
      titulo: U.situacao === SITUACAO.PENDENTE ? 'Nenhum pedido esperando' : 'Nenhum pedido aqui',
      texto: 'Quando chegar um pedido novo, ele aparece nesta lista.',
    });
    return;
  }
  const ordenados = [...U.pedidos].sort((a, b) => b.id - a.id);
  elLista.replaceChildren(criar('div', { class: 'pt-lista-pedidos' }, ordenados.map(cartao)));
}

function cartao(p) {
  const ocupado = U.ocupados.has(p.id);
  const pendente = p.situacao === SITUACAO.PENDENTE;
  const aceito = p.situacao === SITUACAO.ACEITO;
  // A observação traz os dados do cliente separados por " | ".
  const trechos = p.observacao.split(' | ').filter(Boolean);

  return criar('article', { class: `pt-pedido-card${pendente ? ' pt-pedido-card--pendente' : ''}` },
    criar('header', {},
      criar('div', {},
        criar('h3', { text: `Pedido #${p.id}` }),
        criar('p', { class: 'meta', text: formatarDataHora(p.dataHora) })),
      selo(seloSituacao(p.situacao), rotuloSituacao(p.situacao))),
    trechos.length ? criar('p', { class: 'obs' }, trechos.map((t, i) => [i ? criar('br') : null, t])) : null,
    criar('ul', {},
      p.itensPacote.map((i) => criar('li', {},
        criar('span', {}, `${i.quantidade}x ${i.nome}`, i.unidades ? criar('small', { text: `Pacote com ${i.unidades} un` }) : null),
        criar('span', { text: reais(i.quantidade * i.preco) }))),
      p.itensCombo.map((i) => criar('li', {},
        criar('span', {}, `1x ${i.nome}`, i.escolhas.length ? criar('small', { text: i.escolhas.map((e) => `${e.quantidade} ${e.nome}`).join(', ') }) : null),
        criar('span', { text: reais(i.preco) })))),
    criar('div', { class: 'total' }, criar('span', { text: 'Total dos itens' }), criar('span', { text: reais(p.total) })),
    U.cancelando.has(p.id) ? painelCancelar(p, aceito, ocupado)
      : (pendente || aceito) ? criar('div', { class: 'acoes' },
          pendente ? botao('Aceitar', { variante: 'primario', disabled: ocupado, onclick: () => aceitar(p) }) : null,
          botao('Cancelar', { variante: 'contorno', disabled: ocupado, onclick: () => { U.cancelando.set(p.id, { devolver: true }); desenhar(); } }))
      : null);
}

function painelCancelar(p, aceito, ocupado) {
  const estado = U.cancelando.get(p.id);
  return criar('div', { class: 'pt-confirma', role: 'group', 'aria-label': `Cancelar pedido ${p.id}` },
    criar('p', { text: `Cancelar o pedido #${p.id}?` }),
    aceito ? criar('label', {},
      criar('input', { type: 'checkbox', checked: estado.devolver, onchange: (e) => { estado.devolver = e.target.checked; } }),
      'Devolver os itens ao estoque') : criar('p', { class: 'corpo-sm', text: 'As reservas do estoque serão liberadas.' }),
    criar('div', { class: 'acoes' },
      botao('Sim, cancelar', { variante: 'bordo', disabled: ocupado, onclick: () => cancelar(p, aceito && estado.devolver) }),
      botao('Voltar', { variante: 'contorno', disabled: ocupado, onclick: () => { U.cancelando.delete(p.id); desenhar(); } })));
}

async function executar(p, acao, mensagem) {
  U.ocupados.add(p.id);
  desenhar();
  try {
    await acao();
    avisar(mensagem, 'ok');
    U.cancelando.delete(p.id);
  } catch (e) {
    avisar(e.message, 'erro');
  } finally {
    U.ocupados.delete(p.id);
    await carregar();
  }
}

const aceitar = (p) => executar(p, () => Api.aceitarPedido(p.id), `Pedido #${p.id} aceito. O estoque foi baixado.`);

const cancelar = (p, devolver) =>
  executar(p, () => Api.cancelarPedido(p.id, devolver
    ? { pacoteIds: p.itensPacote.map((i) => i.id), comboIds: p.itensCombo.map((i) => i.id) }
    : null), `Pedido #${p.id} cancelado.`);

carregar(true);
setInterval(() => { if (!document.hidden && !U.ocupados.size && !U.cancelando.size) carregar(); }, INTERVALO_ATUALIZACAO);
