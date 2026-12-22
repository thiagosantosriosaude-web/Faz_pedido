/* Funções compartilhadas pelas páginas. */

const NOME_LOJA = 'FazPedido';
const TAXA_ENTREGA = 7; // só para mostrar o total na tela; a API não cobra taxa.
const LIMITE_ESTOQUE_BAIXO = 5;  // pacotes disponíveis (ou menos) marcam o item como "Baixo".
const LIMITE_FRITURA_BAIXO = 10; // o mesmo, para as unidades de fritura.

const SITUACAO = {
  PENDENTE: 'aguardando aceite',
  ACEITO: 'aceito',
  CANCELADO: 'cancelado',
};

const moeda = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });
const reais = (n) => moeda.format(Number(n) || 0);

const formatarDataHora = (iso) => {
  if (!iso) return '';
  const d = new Date(String(iso).replace(' ', 'T'));
  if (isNaN(d)) return String(iso);
  return d.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
};

/** Cria um elemento. Textos entram como texto puro, nunca como HTML. */
function criar(tag, atributos = {}, ...filhos) {
  const el = document.createElement(tag);
  for (const [chave, valor] of Object.entries(atributos)) {
    if (valor === false || valor == null) continue;
    if (chave === 'class') el.className = valor;
    else if (chave === 'text') el.textContent = valor;
    else if (chave.startsWith('on')) el.addEventListener(chave.slice(2), valor);
    else el.setAttribute(chave, valor === true ? '' : valor);
  }
  for (const f of filhos.flat(Infinity)) {
    if (f == null || f === false) continue;
    el.append(f.nodeType ? f : document.createTextNode(String(f)));
  }
  return el;
}

function svg(caminhos, tamanho = 16, extra = {}) {
  const NS = 'http://www.w3.org/2000/svg';
  const el = document.createElementNS(NS, 'svg');
  const attrs = { class: 'pt-icone', width: tamanho, height: tamanho, viewBox: '0 0 16 16', fill: 'none', stroke: 'currentColor', 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true', ...extra };
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  for (const d of [].concat(caminhos)) {
    const p = document.createElementNS(NS, 'path');
    p.setAttribute('d', d);
    el.append(p);
  }
  return el;
}

const TRACOS = {
  ok: 'M3.5 8.5l3 3 6-7',
  mais: 'M8 3v10M3 8h10',
  menos: 'M3 8h10',
  seta: 'M3 8h10M9 4l4 4-4 4',
  sacola: 'M3 5.5h10l-.8 8H3.8zM5.5 5.5V5a2.5 2.5 0 015 0v.5',
};
const icone = (nome, tamanho) => svg(TRACOS[nome], tamanho);

/** Selo de situação com ícone: ok, baixo, esgotado (cores do protótipo). */
function selo(status, texto, classeExtra = '') {
  const tracos = {
    ok: 'M2.5 6.5l2.3 2.3L9.5 3.5',
    baixo: 'M6 2v5M3.5 5L6 7.5 8.5 5M2.5 10.5h7',
    esgotado: 'M3 3l6 6M9 3l-6 6',
  }[status === 'pendente' ? 'baixo' : status === 'aceito' ? 'ok' : status === 'cancelado' ? 'esgotado' : status];
  const el = svg(tracos, 12, { viewBox: '0 0 12 12', class: '' });
  return criar('span', { class: `pt-selo selo pt-selo--${status} ${classeExtra}` }, el, texto);
}

/** Botão no estilo do protótipo. */
function botao(texto, { variante = 'primario', tamanho = 'md', total = false, icone: ic, ...resto } = {}) {
  return criar(
    resto.href ? 'a' : 'button',
    { class: `pt-botao rotulo pt-botao--${variante} pt-botao--${tamanho}${total ? ' pt-botao--total' : ''}`, type: resto.href ? null : 'button', ...resto },
    texto,
    ic ? icone(ic) : null
  );
}

/** Controle de quantidade com − e +. */
function quantidade({ valor, max = 999, min = 0, rotulo, aoMudar, sobreBordo = false }) {
  return criar('div', { class: `pt-qtd${sobreBordo ? ' pt-qtd--bordo' : ''}`, role: 'group', 'aria-label': `Quantidade de ${rotulo}` },
    criar('button', { type: 'button', 'aria-label': `Tirar 1 ${rotulo}`, disabled: valor <= min, onclick: () => aoMudar(valor - 1) }, icone('menos', 14)),
    criar('span', { class: 'rotulo', 'aria-live': 'polite', text: valor }),
    criar('button', { type: 'button', 'aria-label': `Somar 1 ${rotulo}`, disabled: valor >= max, onclick: () => aoMudar(valor + 1) }, icone('mais', 14))
  );
}

/** Mensagem rápida no pé da tela. */
function avisar(texto, tipo = '') {
  let area = document.getElementById('avisos');
  if (!area) {
    area = criar('div', { id: 'avisos', class: 'pt-avisos', role: 'status', 'aria-live': 'polite' });
    document.body.append(area);
  }
  const aviso = criar('div', { class: `pt-aviso-toast ${tipo ? 'pt-aviso-toast--' + tipo : ''}`, text: texto });
  area.append(aviso);
  setTimeout(() => aviso.remove(), tipo === 'erro' ? 7000 : 3500);
}

/** Troca o conteúdo de um contêiner por carregando, erro ou vazio. */
function mostrarEstado(container, { titulo, texto, aoTentar, carregando = false }) {
  container.replaceChildren(
    criar('div', { class: 'pt-estado', role: carregando ? 'status' : null },
      titulo && criar('strong', { text: titulo }),
      texto && criar('p', { class: 'corpo', text: texto }),
      aoTentar && botao('Tentar de novo', { variante: 'bordo', onclick: aoTentar })
    )
  );
}

/** Situação de estoque de um pacote. */
function statusEstoque(disponivel, limite = LIMITE_ESTOQUE_BAIXO) {
  if (disponivel <= 0) return 'esgotado';
  if (disponivel <= limite) return 'baixo';
  return 'ok';
}
const ROTULO_ESTOQUE = { ok: 'OK', baixo: 'Baixo', esgotado: 'Esgotado' };

/** Foto do produto ou do combo, escolhida pelo nome. Sem foto cadastrada, devolve null. */
function fotoPara(nome) {
  const n = String(nome).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const regras = [
    ['meio cento', 'meio-cento'], ['cento', 'cento-misto'], ['25', 'combo-25'], ['12', 'combo-12'],
    ['coxinha', 'coxinha'], ['kibe', 'kibe'], ['bolinha', 'bolinha'], ['pastel', 'pastel'],
    ['esfiha', 'esfiha'], ['empada', 'empada'],
  ];
  for (const [trecho, arquivo] of regras) {
    if (n.includes(trecho)) return `img/${arquivo}.jpg`;
  }
  return null;
}

/** Cabeçalho e rodapé iguais em todas as páginas. */
function montarMoldura(paginaAtual, contagemPedido = 0) {
  const links = [['cardapio', 'Cardápio', 'index.html'], ['pedidos', 'Pedidos', 'pedidos.html'], ['estoque', 'Estoque', 'estoque.html']];
  const chama = svg('M12 2.5c.8 3 4.5 5 4.5 9.5a4.5 4.5 0 0 1-9 0c0-2.2 1.1-3.6 2.3-4.7.1 1.7.9 2.4 1.7 2.6-.4-2.5-.3-4.8.5-7.4z', 30, { viewBox: '0 0 24 24', 'stroke-width': 1.8 });
  const nav = criar('header', { class: 'pt-nav' },
    criar('div', { class: 'pt-nav__dentro' },
      criar('a', { class: 'pt-nav__marca pt-marca-logo', href: 'index.html' }, chama, NOME_LOJA),
      criar('nav', { 'aria-label': 'Principal' }, links.map(([id, texto, href]) =>
        criar('a', { class: 'rotulo', href, 'aria-current': id === paginaAtual ? 'page' : null, text: texto }))),
      botao(contagemPedido ? `Ver pedido (${contagemPedido})` : 'Pedir agora', { variante: 'laranja', tamanho: 'sm', href: 'index.html#pedido', id: 'nav-pedido' })
    )
  );
  const rodape = criar('footer', { class: 'pt-rodape' },
    criar('div', {},
      criar('div', {}, criar('p', { class: 'pt-rodape__marca', text: NOME_LOJA }), criar('p', { text: 'Salgados artesanais, feitos para dividir.' })),
      criar('dl', {},
        criar('div', {}, criar('dt', { text: 'Endereço' }), criar('dd', { text: '[ENDEREÇO DA LOJA]' })),
        criar('div', {}, criar('dt', { text: 'Horário' }), criar('dd', { text: '[HORÁRIO DE FUNCIONAMENTO]' })),
        criar('div', {}, criar('dt', { text: 'WhatsApp' }), criar('dd', { text: '[TELEFONE]' })))
    )
  );
  document.getElementById('moldura-nav').replaceWith(nav);
  document.getElementById('moldura-rodape').replaceWith(rodape);
}

/** Atualiza o botão do topo com a quantidade de itens do pedido. */
function atualizarBotaoPedido(n) {
  const b = document.getElementById('nav-pedido');
  if (b) b.firstChild.textContent = n ? `Ver pedido (${n})` : 'Pedir agora';
}
