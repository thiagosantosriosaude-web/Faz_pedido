/* Página inicial: cardápio, escolha de quantidades e envio do pedido. */

const S = {
  dados: { categorias: [], produtos: [], pacotes: [], combos: [] },
  fritura: null,      // Map produtoId -> unidades de fritura disponíveis (null = não carregou)
  pacotes: new Map(), // opcaoId -> quantidade de pacotes
  combos: [],         // [{ uid, combo, escolhas: [{ produtoId, nome, quantidade }] }]
  filtro: 'todos',    // 'todos' | 'combos' | id da categoria
  modo: 'entrega',
  enviando: false,
  enviado: null,
  erroEnvio: '',
  carregado: false,
};
let proximoUid = 1;

const elArea = document.getElementById('area-cardapio');
const elFiltros = document.getElementById('filtros');
const elPainel = document.getElementById('painel-resumo');
const elForm = document.getElementById('form-pedido');
const elDialogo = document.getElementById('dialogo-combo');

montarMoldura('cardapio');

/* ---------- dados derivados ---------- */

const produtoPorId = (id) => S.dados.produtos.find((p) => p.id === id);
const pacotePorId = (id) => S.dados.pacotes.find((p) => p.id === id);

const maxPacote = (pacote) => (pacote.vendavel ? Math.max(0, pacote.disponivel) : 0);
const statusPacote = (pacote) => (pacote.vendavel ? statusEstoque(pacote.disponivel) : 'esgotado');

/** Sabores que podem entrar num combo: produtos de fritura à venda e, se o saldo é conhecido, com unidades. */
function saboresDoCombo() {
  return S.dados.produtos.filter((p) => p.paraFritura && p.vendavel && (!S.fritura || (S.fritura.get(p.id) || 0) > 0));
}
const unidadesFritura = (produtoId) => (S.fritura ? S.fritura.get(produtoId) || 0 : Infinity);
const comboDisponivel = (combo) =>
  !S.fritura || saboresDoCombo().reduce((s, p) => s + unidadesFritura(p.id), 0) >= combo.quantidade;

function linhasPedido() {
  const linhas = [];
  for (const [id, qtd] of S.pacotes) {
    const pacote = pacotePorId(id);
    if (!pacote || qtd <= 0) continue;
    linhas.push({
      tipo: 'pacote', chave: 'p' + id, pacote,
      titulo: pacote.nome,
      detalhe: `Pacote com ${pacote.unidades} un`,
      preco: pacote.preco, quantidade: qtd, max: maxPacote(pacote),
    });
  }
  for (const c of S.combos) {
    linhas.push({
      tipo: 'combo', chave: 'c' + c.uid, linha: c,
      titulo: c.combo.nome,
      detalhe: c.escolhas.filter((e) => e.quantidade > 0).map((e) => `${e.quantidade} ${e.nome}`).join(', '),
      preco: c.combo.preco, quantidade: 1, max: 1,
    });
  }
  return linhas;
}
const totalItens = () => linhasPedido().reduce((s, l) => s + l.quantidade, 0);

/* ---------- carregamento ---------- */

async function carregar(silencioso = false) {
  if (!silencioso) mostrarEstado(elArea, { titulo: 'Carregando o cardápio…', carregando: true });
  try {
    S.dados = await Api.cardapio();
    // Saldo de unidades de fritura (para combos). Se falhar, o servidor ainda valida no envio.
    try { S.fritura = new Map((await Api.estoque()).fritura.map((u) => [u.produtoId, u.disponivel])); } catch (e) { S.fritura = null; }
  } catch (e) {
    if (silencioso) { avisar('Não foi possível atualizar o cardápio.', 'erro'); return; }
    elFiltros.hidden = true;
    mostrarEstado(elArea, { titulo: 'Não deu para carregar o cardápio', texto: e.message, aoTentar: () => carregar() });
    desenharResumo();
    return;
  }
  S.carregado = true;
  // Tira do pedido o que esgotou ou saiu do cardápio.
  for (const [id, qtd] of S.pacotes) {
    const p = pacotePorId(id);
    if (!p || maxPacote(p) <= 0) S.pacotes.delete(id);
    else if (qtd > maxPacote(p)) S.pacotes.set(id, maxPacote(p));
  }
  S.combos = S.combos.filter((l) => S.dados.combos.some((c) => c.id === l.combo.id));
  desenharFiltros();
  desenharCardapio();
  desenharResumo();
}

/* ---------- cardápio ---------- */

function desenharFiltros() {
  const grupos = [['todos', 'Todos'], ...S.dados.categorias.map((c) => [c.id, c.nome])];
  if (S.dados.combos.length) grupos.push(['combos', 'Combos']);
  elFiltros.hidden = grupos.length < 3;
  elFiltros.replaceChildren(...grupos.map(([valor, texto]) =>
    criar('button', { type: 'button', class: 'rotulo', 'aria-pressed': String(S.filtro === valor), text: texto,
      onclick: () => { S.filtro = valor; desenharFiltros(); desenharCardapio(); } })));
}

function fotoOuAviso(nome) {
  const arquivo = fotoPara(nome);
  return criar('div', { class: 'pt-card__imagem' },
    arquivo
      ? criar('img', { src: arquivo, alt: '', loading: 'lazy' })
      : criar('span', {}, 'Foto em breve'));
}

function cartaoPacote(pacote) {
  const status = statusPacote(pacote);
  const fora = status === 'esgotado';
  const qtd = S.pacotes.get(pacote.id) || 0;
  const max = maxPacote(pacote);
  const noLimite = !fora && qtd > 0 && qtd >= max;
  const seloInfo = fora ? ['esgotado', 'Esgotado'] : noLimite ? ['baixo', 'No limite'] : status === 'baixo' ? ['baixo', 'Últimas'] : null;

  let acao;
  if (fora) acao = botao('Indisponível', { variante: 'fora', total: true, disabled: true });
  else if (qtd > 0) acao = quantidade({ valor: qtd, max, rotulo: `${pacote.nome} (pacote de ${pacote.unidades})`, aoMudar: (q) => mudarPacote(pacote.id, q) });
  else acao = botao('Adicionar', { variante: 'laranja', total: true, icone: 'mais', 'aria-label': `Adicionar ${pacote.nome}, pacote com ${pacote.unidades} unidades`, onclick: () => mudarPacote(pacote.id, 1) });

  return criar('article', { class: `pt-card${fora ? ' is-indisponivel' : ''}` },
    fotoOuAviso(pacote.nome),
    criar('div', { class: 'pt-card__corpo' },
      criar('p', { class: 'pt-card__cat', text: pacote.categoria }),
      criar('h3', { text: pacote.nome }),
      criar('span', { class: 'pt-card__tamanho', text: `Pacote com ${pacote.unidades} unidades` }),
      criar('p', { class: 'pt-card__desc', text: pacote.descricao }),
      criar('div', { class: 'pt-card__preco' },
        criar('p', {}, criar('span', { text: reais(pacote.preco) }), ' ', criar('small', { text: 'o pacote' })),
        seloInfo && selo(seloInfo[0], seloInfo[1])),
      acao));
}

function cartaoCombo(combo) {
  const noPedido = S.combos.filter((l) => l.combo.id === combo.id).length;
  const fora = !comboDisponivel(combo);
  return criar('article', { class: `pt-card pt-card--combo${fora ? ' is-indisponivel' : ''}` },
    fotoOuAviso(combo.nome),
    criar('div', { class: 'pt-card__corpo' },
      criar('p', { class: 'pt-card__cat', text: 'Combos para festa' }),
      criar('h3', { text: combo.nome }),
      criar('span', { class: 'pt-card__tamanho', text: `${combo.quantidade} salgados à sua escolha` }),
      criar('p', { class: 'pt-card__desc', text: combo.descricao }),
      criar('div', { class: 'pt-card__preco' },
        criar('p', {}, criar('span', { text: reais(combo.preco) }), ' ', criar('small', { text: 'a caixa' })),
        fora ? selo('esgotado', 'Indisponível') : noPedido ? selo('ok', `${noPedido} no pedido`) : null),
      fora
        ? botao('Indisponível', { variante: 'fora', total: true, disabled: true })
        : botao('Escolher sabores', { variante: 'laranja', total: true, icone: 'mais', onclick: () => abrirDialogoCombo(combo) })));
}

function desenharCardapio() {
  const f = S.filtro;
  const pacotes = S.dados.pacotes.filter((p) => {
    if (f === 'combos') return false;
    if (f === 'todos') return true;
    return p.categoriaId === f;
  });
  const combos = f === 'todos' || f === 'combos' ? S.dados.combos : [];
  const cartoes = [...pacotes.map(cartaoPacote), ...combos.map(cartaoCombo)].filter(Boolean);

  if (!cartoes.length) {
    mostrarEstado(elArea, { titulo: 'Nenhum item por aqui', texto: 'O cardápio ainda não tem itens nesta opção. Volte mais tarde.' });
    return;
  }
  const todosEsgotados = S.dados.pacotes.length > 0 && S.dados.pacotes.every((p) => statusPacote(p) === 'esgotado') && !S.dados.combos.some(comboDisponivel);
  const aviso = todosEsgotados
    ? [criar('p', { class: 'pt-aviso corpo', style: 'grid-column:1/-1', text: 'Os salgados de hoje acabaram. O cardápio volta quando a loja repuser o estoque.' })]
    : [];
  elArea.replaceChildren(...aviso, ...cartoes);
}

/* ---------- alterações no pedido ---------- */

function mudarPacote(id, q) {
  const pacote = pacotePorId(id);
  const n = Math.max(0, Math.min(q, pacote ? maxPacote(pacote) : 0));
  if (n > 0) S.pacotes.set(id, n); else S.pacotes.delete(id);
  S.enviado = null;
  S.erroEnvio = '';
  desenharCardapio();
  desenharResumo();
}

function removerCombo(uid) {
  S.combos = S.combos.filter((l) => l.uid !== uid);
  desenharCardapio();
  desenharResumo();
}

/* ---------- escolha de sabores do combo ---------- */

function abrirDialogoCombo(combo) {
  const lista = saboresDoCombo();
  const qtds = new Map(lista.map((p) => [p.id, 0]));
  const soma = () => [...qtds.values()].reduce((a, b) => a + b, 0);

  const contagem = criar('p', { class: 'pt-dialogo__contagem', role: 'status' });
  const confirmar = botao('Adicionar ao pedido', { variante: 'primario', type: 'submit' });
  const pintores = [];
  const linhas = lista.map((p) => {
    const celula = criar('div');
    pintores.push(() => {
      celula.replaceChildren(quantidade({
        valor: qtds.get(p.id), max: Math.min(unidadesFritura(p.id), qtds.get(p.id) + (combo.quantidade - soma())), rotulo: p.nome,
        aoMudar: (q) => { qtds.set(p.id, q); atualizar(); },
      }));
    });
    return criar('li', {}, criar('span', { class: 'rotulo', text: p.nome }, S.fritura ? criar('small', { class: 'corpo-sm', text: ` · ${unidadesFritura(p.id)} disp.` }) : null), celula);
  });
  function atualizar() {
    pintores.forEach((pintar) => pintar());
    const falta = combo.quantidade - soma();
    contagem.textContent = falta === 0 ? `Pronto: ${combo.quantidade} de ${combo.quantidade} salgados.` : `${soma()} de ${combo.quantidade} salgados. Faltam ${falta}.`;
    contagem.classList.toggle('is-ok', falta === 0);
    confirmar.disabled = falta !== 0;
  }

  elDialogo.replaceChildren(
    criar('form', { method: 'dialog', onsubmit: (e) => {
      e.preventDefault();
      if (soma() !== combo.quantidade) return;
      S.combos.push({
        uid: proximoUid++, combo,
        escolhas: lista.filter((p) => qtds.get(p.id) > 0).map((p) => ({ produtoId: p.id, nome: p.nome, quantidade: qtds.get(p.id) })),
      });
      S.enviado = null;
      elDialogo.close();
      desenharCardapio();
      desenharResumo();
    } },
      criar('h2', { id: 'dialogo-titulo', class: 'titulo-2', text: combo.nome }),
      criar('p', { class: 'corpo', text: `Escolha ${combo.quantidade} salgados para montar a caixa. ${reais(combo.preco)}.` }),
      criar('ul', { class: 'pt-dialogo__lista' }, linhas),
      contagem,
      criar('div', { class: 'pt-dialogo__acoes' },
        botao('Cancelar', { variante: 'contorno', onclick: () => elDialogo.close() }),
        confirmar))
  );
  atualizar();
  elDialogo.showModal();
}

/* ---------- resumo do pedido ---------- */

function desenharResumo() {
  const linhas = linhasPedido();
  atualizarBotaoPedido(totalItens());

  if (S.enviado) {
    const e = S.enviado;
    elPainel.replaceChildren(criar('section', { class: 'pt-resumo pt-resumo--vazio', role: 'status' },
      criar('span', { class: 'pt-resumo__feito' }, icone('ok', 28)),
      criar('h2', { class: 'titulo-2', text: `Pedido ${e.id ? '#' + e.id + ' ' : ''}enviado` }),
      criar('p', { class: 'corpo', text: `${e.modo === 'entrega' ? 'Entrega no endereço informado.' : 'Retirada na loja.'} Total de ${reais(e.total)}, ${e.pagamento}. Avisaremos pelo WhatsApp quando a loja aceitar.` }),
      criar('div', { class: 'pt-resumo__acoes' },
        botao('Fazer outro pedido', { variante: 'claro', onclick: () => { S.enviado = null; desenharResumo(); document.getElementById('cardapio').scrollIntoView(); } }))));
    return;
  }

  if (!linhas.length) {
    elPainel.replaceChildren(criar('section', { class: 'pt-resumo pt-resumo--vazio', 'aria-label': 'Resumo do pedido' },
      criar('span', { class: 'pt-resumo__prato', 'aria-hidden': 'true' }, icone('sacola', 30)),
      criar('h2', { class: 'titulo-2', text: 'Seu pedido está vazio' }),
      criar('p', { class: 'corpo', text: 'Adicione um salgado ou combo e ele aparece aqui.' }),
      botao('Ver cardápio', { variante: 'laranja', href: '#cardapio' })));
    return;
  }

  const subtotal = linhas.reduce((s, l) => s + l.preco * l.quantidade, 0);
  const frete = S.modo === 'entrega' ? TAXA_ENTREGA : 0;
  const n = totalItens();

  elPainel.replaceChildren(criar('section', { class: 'pt-resumo', 'aria-label': 'Resumo do pedido' },
    criar('div', { class: 'pt-resumo__cab' }, criar('h2', { class: 'titulo-2', text: 'Resumo do pedido' }), criar('span', { class: 'corpo-sm', text: `${n} ${n === 1 ? 'item' : 'itens'}` })),
    criar('ul', {}, linhas.map((l) => criar('li', {},
      criar('div', {},
        criar('p', { class: 'rotulo', text: l.titulo }),
        criar('p', { class: 'corpo-sm', text: l.tipo === 'pacote' ? `${l.detalhe} · ${reais(l.preco)} cada` : `${reais(l.preco)} · ${l.detalhe}` }),
        l.tipo === 'pacote' && l.quantidade >= l.max && l.max < 99 ? criar('p', { class: 'corpo-sm pt-resumo__limite', text: 'No limite do estoque' }) : null),
      l.tipo === 'pacote'
        ? quantidade({ valor: l.quantidade, max: l.max, rotulo: l.titulo, sobreBordo: true, aoMudar: (q) => mudarPacote(l.pacote.id, q) })
        : botao('Remover', { variante: 'claro', tamanho: 'sm', 'aria-label': `Remover ${l.titulo}`, onclick: () => removerCombo(l.linha.uid) }),
      criar('span', { class: 'pt-resumo__valor rotulo', text: reais(l.preco * l.quantidade) })))),
    criar('dl', { class: 'corpo' },
      criar('div', {}, criar('dt', { text: 'Subtotal' }), criar('dd', { text: reais(subtotal) })),
      criar('div', {}, criar('dt', { text: 'Taxa de entrega' }), criar('dd', { text: frete ? reais(frete) : 'Sem taxa' })),
      criar('div', { class: 'pt-resumo__total' }, criar('dt', { class: 'titulo-3', text: 'Total' }), criar('dd', { text: reais(subtotal + frete) }))),
    S.erroEnvio ? criar('p', { class: 'pt-resumo__erro', role: 'alert', text: S.erroEnvio }) : null,
    botao(S.enviando ? 'Enviando pedido' : 'Enviar pedido', { variante: 'laranja', tamanho: 'lg', total: true, disabled: S.enviando, onclick: enviar })));
}

/* ---------- formulário ---------- */

const valor = (id) => document.getElementById(id).value.trim();

function marcarOpcoes(grupoId) {
  document.querySelectorAll(`#${grupoId} label`).forEach((l) => l.classList.toggle('is-ativo', l.querySelector('input').checked));
}

elForm.addEventListener('change', (e) => {
  if (e.target.name === 'modo') {
    S.modo = e.target.value;
    marcarOpcoes('seletor-modo');
    ['rua', 'bairro', 'complemento'].forEach((id) => { document.querySelector(`[data-campo="${id}"]`).hidden = S.modo !== 'entrega'; });
    document.getElementById('rotulo-cartao').textContent = S.modo === 'entrega' ? 'Cartão na entrega' : 'Cartão na loja';
    desenharResumo();
  }
  if (e.target.name === 'pagamento') marcarOpcoes('seletor-pagamento');
});
elForm.addEventListener('submit', (e) => { e.preventDefault(); enviar(); });
elForm.addEventListener('input', (e) => {
  const campo = e.target.closest('.pt-campo');
  if (campo && campo.classList.contains('is-erro')) {
    campo.classList.remove('is-erro');
    const msg = campo.querySelector('p');
    if (msg) msg.hidden = true;
  }
});

function validar() {
  const erros = {};
  if (!valor('nome')) erros.nome = 'Diga em nome de quem fica o pedido.';
  if (valor('telefone').replace(/\D/g, '').length < 10) erros.telefone = 'Informe o número com DDD.';
  if (S.modo === 'entrega' && !valor('rua')) erros.rua = 'Informe rua e número.';
  if (S.modo === 'entrega' && !valor('bairro')) erros.bairro = 'Informe o bairro.';
  document.querySelectorAll('.pt-campo[data-campo]').forEach((c) => {
    const msg = erros[c.dataset.campo];
    c.classList.toggle('is-erro', !!msg);
    const p = c.querySelector('p');
    if (p) { p.hidden = !msg; p.textContent = msg || ''; }
  });
  return erros;
}

/** A API guarda só uma observação de até 500 caracteres. Os dados do cliente vão nela. */
function montarObservacao() {
  const partes = [`Cliente: ${valor('nome')}`, `Tel: ${valor('telefone')}`];
  if (S.modo === 'entrega') {
    const end = [valor('rua'), valor('bairro'), valor('complemento')].filter(Boolean).join(', ');
    partes.push(`Entrega: ${end} (taxa ${reais(TAXA_ENTREGA)})`);
  } else {
    partes.push('Retirada na loja');
  }
  partes.push(`Pagamento: ${document.querySelector('input[name="pagamento"]:checked').value}`);
  const fixo = partes.join(' | ');
  const obs = valor('obs');
  const completo = obs ? `${fixo} | Obs: ${obs}` : fixo;
  return completo.length <= 500 ? completo : completo.slice(0, 497) + '...';
}

async function enviar() {
  if (S.enviando || !linhasPedido().length) return;
  S.erroEnvio = '';
  const erros = validar();
  if (Object.keys(erros).length) {
    document.getElementById('pedido').scrollIntoView();
    const primeiroErro = document.querySelector('.pt-campo.is-erro input');
    if (primeiroErro) primeiroErro.focus({ preventScroll: true });
    return;
  }

  const linhas = linhasPedido();
  const subtotal = linhas.reduce((s, l) => s + l.preco * l.quantidade, 0);
  const pagamento = document.querySelector('input[name="pagamento"]:checked').value;
  S.enviando = true;
  desenharResumo();
  try {
    const criado = await Api.enviarPedido({
      itensPacote: linhas.filter((l) => l.tipo === 'pacote').map((l) => ({ opcaoId: l.pacote.id, quantidade: l.quantidade })),
      itensCombo: linhas.filter((l) => l.tipo === 'combo').map((l) => ({
        comboId: l.linha.combo.id,
        escolhas: l.linha.escolhas.map((e) => ({ produtoId: e.produtoId, quantidade: e.quantidade })),
      })),
      observacao: montarObservacao(),
    });
    S.enviado = { id: criado.id, modo: S.modo, pagamento, total: (criado.total || subtotal) + (S.modo === 'entrega' ? TAXA_ENTREGA : 0) };
    S.pacotes.clear();
    S.combos = [];
    avisar('Pedido enviado!', 'ok');
    await carregar(true); // atualiza os saldos
  } catch (e) {
    S.erroEnvio = e.message;
    avisar('Não foi possível enviar o pedido.', 'erro');
    if (e.status === 409) await carregar(true); // estoque mudou
  } finally {
    S.enviando = false;
    desenharResumo();
  }
}

carregar();
