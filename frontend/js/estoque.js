/* Estoque: pacotes, unidades de fritura (usadas nos combos), entradas e esgotados. */

let pacotes = [];
let fritura = [];
const ocupados = new Set();      // opcaoId com uma chamada em andamento
const confirmandoAbrir = new Set(); // opcaoId aguardando confirmação de "abrir pacote"

const elTabela = document.getElementById('tabela');
const elFritura = document.getElementById('tabela-fritura');
const elMetricas = document.getElementById('metricas');
const elForm = document.getElementById('form-entrada');
const elSelect = document.getElementById('entrada-pacote');
const elQtd = document.getElementById('entrada-qtd');
const elMotivo = document.getElementById('entrada-motivo');
const elErro = document.getElementById('erro-entrada');
const elBtn = document.getElementById('btn-entrada');
const elNota = document.getElementById('nota-estoque');

montarMoldura('estoque');

const nomePacote = (i) => `${i.nome}${i.unidades ? ` · pacote com ${i.unidades} un` : ''}`;

function esconderTudo() {
  elMetricas.hidden = elForm.hidden = elNota.hidden = true;
  elFritura.replaceChildren();
}

async function carregar(comCarga = true) {
  if (comCarga) mostrarEstado(elTabela, { titulo: 'Carregando o estoque…', carregando: true });
  try {
    ({ pacotes, fritura } = await Api.estoque());
  } catch (e) {
    esconderTudo();
    mostrarEstado(elTabela, { titulo: 'Não deu para carregar o estoque', texto: e.message, aoTentar: () => carregar() });
    return;
  }
  if (!pacotes.length) {
    esconderTudo();
    mostrarEstado(elTabela, { titulo: 'Nenhum pacote cadastrado', texto: 'Cadastre os produtos e as opções de pacote na API para controlar o estoque.' });
    return;
  }
  desenharMetricas();
  desenharFormulario();
  desenharTabelaPacotes();
  desenharTabelaFritura();
  elNota.hidden = false;
}

function metrica(rotulo, valor, detalhe, status) {
  return criar('article', { class: `pt-metrica${status ? ' pt-metrica--' + status : ''}` },
    criar('h3', { class: 'rotulo', text: rotulo }), criar('p', { class: 'numero', text: valor }), criar('p', { class: 'corpo-sm', text: detalhe }));
}

function desenharMetricas() {
  const por = (s) => pacotes.filter((i) => statusEstoque(i.disponivel) === s);
  const nomes = (l, vazio) => (l.length === pacotes.length ? 'Todos os pacotes' : l.length ? l.map((i) => `${i.nome} (${i.unidades})`).join(', ') : vazio);
  elMetricas.replaceChildren(
    metrica('Pacotes disponíveis', pacotes.reduce((s, i) => s + Math.max(0, i.disponivel), 0), `${pacotes.reduce((s, i) => s + i.reservado, 0)} reservados em pedidos`),
    metrica('Estoque baixo', por('baixo').length, nomes(por('baixo'), 'Nenhum pacote em falta'), 'baixo'),
    metrica('Esgotados', por('esgotado').length, nomes(por('esgotado'), 'Nenhum pacote zerado'), 'esgotado'));
  elMetricas.hidden = false;
}

function desenharFormulario() {
  const atual = elSelect.value;
  elSelect.replaceChildren(...pacotes.map((i) => criar('option', { value: i.opcaoId, text: nomePacote(i) })));
  if (atual && pacotes.some((i) => String(i.opcaoId) === atual)) elSelect.value = atual;
  elForm.hidden = false;
}

const th = (t, c = '') => criar('th', { scope: 'col', class: c, text: t });

function nivel(disponivel, meta, status) {
  return criar('span', { class: `pt-nivel pt-nivel--${status}`, 'aria-hidden': 'true' },
    criar('i', { style: `width:${Math.min(100, (Math.max(0, disponivel) / meta) * 100)}%` }));
}

function celulaAbrir(i) {
  if (confirmandoAbrir.has(i.opcaoId)) {
    return criar('div', { class: 'pt-confirma-linha', role: 'group', 'aria-label': `Abrir um pacote de ${i.nome}` },
      criar('span', { class: 'corpo-sm', text: `Abrir 1 pacote (+${i.unidades} un)?` }),
      botao('Sim', { variante: 'bordo', tamanho: 'sm', disabled: ocupados.has(i.opcaoId), onclick: () => abrir(i) }),
      botao('Não', { variante: 'contorno', tamanho: 'sm', onclick: () => { confirmandoAbrir.delete(i.opcaoId); desenharTabelaPacotes(); } }));
  }
  return botao('Abrir pacote', {
    variante: 'contorno', tamanho: 'sm', disabled: i.disponivel < 1 || ocupados.has(i.opcaoId),
    'aria-label': `Abrir um pacote de ${i.nome} com ${i.unidades} unidades para fritura`,
    onclick: () => { confirmandoAbrir.add(i.opcaoId); desenharTabelaPacotes(); },
  });
}

function desenharTabelaPacotes() {
  const ordem = { esgotado: 0, baixo: 1, ok: 2 };
  const ordenados = [...pacotes].sort((a, b) =>
    ordem[statusEstoque(a.disponivel)] - ordem[statusEstoque(b.disponivel)] || a.nome.localeCompare(b.nome) || a.unidades - b.unidades);
  const meta = Math.max(LIMITE_ESTOQUE_BAIXO * 2, 1);

  elTabela.replaceChildren(
    criar('h3', { class: 'titulo-3 pt-subtitulo', text: 'Pacotes fechados' }),
    criar('div', { class: 'pt-tabela' }, criar('table', {},
      criar('caption', { class: 'pt-oculto', text: 'Saldo por pacote' }),
      criar('thead', {}, criar('tr', { class: 'corpo-sm' },
        th('Item'), th('Pacote'), th('Físico', 'pt-num'), th('Reservado', 'pt-num'), th('Disponível', 'pt-centro'), th('Nível', 'pt-tabela__nivel'), th('Status'), th('Fritura'))),
      criar('tbody', {}, ordenados.map((i) => {
        const s = statusEstoque(i.disponivel);
        return criar('tr', { class: `corpo${s === 'esgotado' ? ' is-esgotado' : ''}` },
          criar('th', { scope: 'row', text: i.nome }),
          criar('td', { text: i.unidades ? `${i.unidades} un` : '' }),
          criar('td', { class: 'pt-num', text: i.total }),
          criar('td', { class: 'pt-num pt-tabela__min', text: i.reservado }),
          criar('td', { class: 'pt-centro' }, quantidade({
            valor: Math.max(0, i.disponivel), min: 0, rotulo: nomePacote(i),
            aoMudar: (q) => ajustar(i, q - i.disponivel),
            max: ocupados.has(i.opcaoId) ? i.disponivel : 9999, // trava + enquanto salva
          })),
          criar('td', { class: 'pt-tabela__nivel' }, nivel(i.disponivel, meta, s)),
          criar('td', {}, selo(s, ROTULO_ESTOQUE[s])),
          criar('td', {}, celulaAbrir(i)));
      })))));
}

function desenharTabelaFritura() {
  if (!fritura.length) { elFritura.replaceChildren(); return; }
  const ordem = { esgotado: 0, baixo: 1, ok: 2 };
  const st = (u) => statusEstoque(u.disponivel, LIMITE_FRITURA_BAIXO);
  const ordenados = [...fritura].sort((a, b) => ordem[st(a)] - ordem[st(b)] || a.nome.localeCompare(b.nome));
  const meta = LIMITE_FRITURA_BAIXO * 2;

  elFritura.replaceChildren(
    criar('h3', { class: 'titulo-3 pt-subtitulo', text: 'Unidades para fritura (sabores dos combos)' }),
    criar('p', { class: 'corpo-sm pt-subtitulo__nota', text: 'Estas unidades vêm dos pacotes abertos. Sem elas, os combos ficam indisponíveis no cardápio.' }),
    criar('div', { class: 'pt-tabela' }, criar('table', {},
      criar('caption', { class: 'pt-oculto', text: 'Saldo de unidades para fritura' }),
      criar('thead', {}, criar('tr', { class: 'corpo-sm' },
        th('Produto'), th('Total', 'pt-num'), th('Reservado', 'pt-num'), th('Disponível', 'pt-num'), th('Nível', 'pt-tabela__nivel'), th('Status'))),
      criar('tbody', {}, ordenados.map((u) => {
        const s = st(u);
        return criar('tr', { class: `corpo${s === 'esgotado' ? ' is-esgotado' : ''}` },
          criar('th', { scope: 'row', text: u.nome }),
          criar('td', { class: 'pt-num', text: u.total }),
          criar('td', { class: 'pt-num pt-tabela__min', text: u.reservado }),
          criar('td', { class: 'pt-num', text: u.disponivel }),
          criar('td', { class: 'pt-tabela__nivel' }, nivel(u.disponivel, meta, s)),
          criar('td', {}, selo(s, ROTULO_ESTOQUE[s])));
      })))));
}

async function ajustar(item, variacao) {
  if (!variacao || ocupados.has(item.opcaoId)) return;
  ocupados.add(item.opcaoId);
  desenharTabelaPacotes();
  try {
    await Api.ajustarEstoque(item.opcaoId, variacao, 'Ajuste manual pela tela de estoque');
  } catch (e) {
    avisar(e.message, 'erro');
  } finally {
    ocupados.delete(item.opcaoId);
    await carregar(false);
  }
}

async function abrir(item) {
  ocupados.add(item.opcaoId);
  desenharTabelaPacotes();
  try {
    const r = await Api.abrirPacote(item.opcaoId);
    avisar(`Pacote aberto: +${r.unidades_adicionadas} unidades de ${item.nome} para fritura.`, 'ok');
    confirmandoAbrir.delete(item.opcaoId);
  } catch (e) {
    avisar(e.message, 'erro');
  } finally {
    ocupados.delete(item.opcaoId);
    await carregar(false);
  }
}

elForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  elErro.textContent = '';
  const qtd = Number(elQtd.value);
  if (!elSelect.value) { elErro.textContent = 'Escolha um pacote.'; return; }
  if (!Number.isInteger(qtd) || qtd < 1) { elErro.textContent = 'Informe uma quantidade inteira maior que zero.'; elQtd.focus(); return; }
  elBtn.disabled = true;
  elBtn.textContent = 'Registrando…';
  try {
    const item = pacotes.find((i) => String(i.opcaoId) === elSelect.value);
    await Api.registrarEntrada(elSelect.value, qtd, elMotivo.value.trim() || 'Entrada de produção');
    avisar(`Entrada registrada: ${qtd} pacote${qtd > 1 ? 's' : ''} de ${item ? item.nome : 'produto'}.`, 'ok');
    elQtd.value = '';
    elMotivo.value = '';
    await carregar(false);
  } catch (err) {
    elErro.textContent = err.message;
    avisar('Não foi possível registrar a entrada.', 'erro');
  } finally {
    elBtn.disabled = false;
    elBtn.textContent = 'Registrar entrada';
  }
});

carregar();
