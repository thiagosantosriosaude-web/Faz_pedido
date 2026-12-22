/**
 * PedeTasty — Frontend completo integrado à API FastAPI + MySQL.
 * Duas experiências na mesma aplicação:
 *  - Cliente: Cardápio (pacotes + combos montáveis) e Pedido
 *  - Área Interna da Loja: Pedidos (aceitar/recusar/cancelar) e Estoque completo
 */
(function (global) {
  "use strict";

  const API = global.PedeTastyAPI;
  const LIMITE_BAIXO_PACOTE = 2;
  const LIMITE_BAIXO_UNIDADE = 15;

  const estado = {
    visao: "cliente", // "cliente" | "loja"
    secaoCliente: "cardapio",
    carregandoInicial: true,
    saude: null,
    erroApi: null,

    // Dados reais vindos da API
    cardapio: {
      categorias: [],
      produtos: [],
      opcoes_pacote: [],
      combos: [],
    },
    estoque: {
      pacotes: [],
      unidades_fritura: [],
    },
    pedidos: [],
    movimentacoes: [],

    // Filtros
    filtroCardapio: "todos",
    filtroPedidos: "aguardando aceite",
    abaEstoque: "pacotes",

    // Carrinho real
    carrinhoPacotes: {}, // { [opcao_pacote_id]: quantidade }
    carrinhoCombos: [], // [{ uid, combo_id, nome, preco, quantidade_total, escolhas: [{ produto_id, nome_produto, quantidade }] }]
    proxComboUid: 1,

    // Formulário do cliente
    form: {
      modo: "entrega",
      nome: "",
      telefone: "",
      rua: "",
      bairro: "",
      complemento: "",
      pagamento: "pix",
      obs: "",
    },
    errosForm: {},
    enviandoPedido: false,
    ultimoPedidoEnviado: null,
    acoesEmAndamento: {}, // { [chave]: true }
  };

  // ==================== UTILITÁRIOS ====================

  const formatadorReais = new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
  });

  function reais(valor) {
    return formatadorReais.format(Number(valor) || 0);
  }

  function escapeHtml(texto) {
    return String(texto == null ? "" : texto)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatarDataHora(iso) {
    if (!iso) return "—";
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return String(iso);
    return dt.toLocaleString("pt-BR", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function formatarTelefone(valor) {
    const digitos = String(valor || "").replace(/\D/g, "").slice(0, 11);
    if (digitos.length <= 2) return digitos;
    if (digitos.length <= 6) return `(${digitos.slice(0, 2)}) ${digitos.slice(2)}`;
    if (digitos.length <= 10) {
      return `(${digitos.slice(0, 2)}) ${digitos.slice(2, 6)}-${digitos.slice(6)}`;
    }
    return `(${digitos.slice(0, 2)}) ${digitos.slice(2, 7)}-${digitos.slice(7)}`;
  }

  function statusNivel(disponivel, minimo) {
    if (disponivel <= 0) return "esgotado";
    if (disponivel <= minimo) return "baixo";
    return "ok";
  }

  function rotuloStatusEstoque(status) {
    if (status === "esgotado") return "Esgotado";
    if (status === "baixo") return "Baixo";
    return "OK";
  }

  function mostrarToast(mensagem, tipo) {
    const container = document.getElementById("toasts");
    if (!container) return;
    const el = document.createElement("div");
    el.className = `pt-toast${tipo ? ` pt-toast--${tipo}` : ""}`;
    el.textContent = mensagem;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 0.2s";
      setTimeout(() => el.remove(), 220);
    }, 3600);
  }

  function totalItensCarrinho() {
    const qtdPacotes = Object.values(estado.carrinhoPacotes).reduce((s, q) => s + q, 0);
    return qtdPacotes + estado.carrinhoCombos.length;
  }

  function obterOpcaoPorId(id) {
    return estado.cardapio.opcoes_pacote.find((o) => o.id === Number(id)) || null;
  }

  function obterComboPorId(id) {
    return estado.cardapio.combos.find((c) => c.id === Number(id)) || null;
  }

  function unidadesUsadasNosCombosDoCarrinho(ignorarUid) {
    const mapa = {};
    estado.carrinhoCombos.forEach((combo) => {
      if (ignorarUid && combo.uid === ignorarUid) return;
      combo.escolhas.forEach((esc) => {
        mapa[esc.produto_id] = (mapa[esc.produto_id] || 0) + esc.quantidade;
      });
    });
    return mapa;
  }

  function produtosParaFrituraDisponiveis(ignorarComboUid) {
    const usadas = unidadesUsadasNosCombosDoCarrinho(ignorarComboUid);
    const mapaEstoque = {};
    estado.estoque.unidades_fritura.forEach((u) => {
      mapaEstoque[u.produto_id] = u;
    });

    const ativosFritura = estado.cardapio.produtos.filter(
      (p) => p.para_fritura && p.disponivel_para_venda
    );

    return ativosFritura.map((p) => {
      const est = mapaEstoque[p.id];
      const disponivelBanco = est ? Math.max(0, Number(est.quantidade_disponivel) || 0) : 0;
      const jaNoCarrinho = usadas[p.id] || 0;
      return {
        produto_id: p.id,
        nome_produto: p.nome,
        descricao: p.descricao || "",
        disponivel_banco: disponivelBanco,
        disponivel_restante: Math.max(0, disponivelBanco - jaNoCarrinho),
      };
    });
  }

  function totalUnidadesFrituraLivres(ignorarComboUid) {
    return produtosParaFrituraDisponiveis(ignorarComboUid).reduce(
      (soma, item) => soma + item.disponivel_restante,
      0
    );
  }

  function sincronizarCarrinhoComEstoque() {
    let houveAjuste = false;
    Object.keys(estado.carrinhoPacotes).forEach((idStr) => {
      const id = Number(idStr);
      const op = obterOpcaoPorId(id);
      if (!op || !op.disponivel || op.estoque_disponivel <= 0) {
        delete estado.carrinhoPacotes[id];
        houveAjuste = true;
      } else if (estado.carrinhoPacotes[id] > op.estoque_disponivel) {
        estado.carrinhoPacotes[id] = op.estoque_disponivel;
        houveAjuste = true;
      }
    });
    return houveAjuste;
  }

  // ==================== CARREGAMENTO DE DADOS ====================

  async function carregarTudo(silencioso) {
    if (!silencioso) {
      estado.carregandoInicial = true;
      renderizarTudo();
    }

    atualizarLinksApiUi();

    try {
      const saude = await API.verificarSaude();
      estado.saude = saude;
      estado.erroApi = null;
    } catch (err) {
      estado.saude = null;
      estado.erroApi = err.message || "Falha ao conectar à API.";
      estado.carregandoInicial = false;
      renderizarTudo();
      return false;
    }

    try {
      const [cardapio, estoque, pedidos, movimentacoes] = await Promise.all([
        API.obterCardapio({ somenteAtivos: true }),
        API.consultarEstoque({ somenteAtivos: false }),
        API.listarPedidos(),
        API.listarMovimentacoesEstoque({ limite: 60 }),
      ]);

      estado.cardapio = cardapio || {
        categorias: [],
        produtos: [],
        opcoes_pacote: [],
        combos: [],
      };
      estado.estoque = estoque || { pacotes: [], unidades_fritura: [] };
      estado.pedidos = Array.isArray(pedidos) ? pedidos : [];
      estado.movimentacoes = Array.isArray(movimentacoes) ? movimentacoes : [];
      estado.erroApi = null;

      if (sincronizarCarrinhoComEstoque() && !silencioso) {
        mostrarToast("Alguns itens do carrinho foram ajustados ao estoque atual.", "erro");
      }
    } catch (err) {
      estado.erroApi = err.message || "Erro ao carregar dados do servidor.";
    } finally {
      estado.carregandoInicial = false;
      renderizarTudo();
    }
    return !estado.erroApi;
  }

  function atualizarLinksApiUi() {
    const base = API.getBaseUrl();
    if (!/^https?:\/\//i.test(base)) return;
    const rodapeUrl = document.getElementById("rodape-api-url");
    const linkSwagger = document.getElementById("link-swagger");
    if (rodapeUrl) rodapeUrl.textContent = base;
    if (linkSwagger) linkSwagger.href = `${base}/docs`;
  }

  // ==================== NAVEGAÇÃO ====================

  function alternarVisao(novaVisao, secaoAlvo) {
    estado.visao = novaVisao;
    const elCliente = document.getElementById("visao-cliente");
    const elLoja = document.getElementById("visao-loja");
    elCliente.hidden = novaVisao !== "cliente";
    elLoja.hidden = novaVisao !== "loja";

    if (novaVisao === "cliente" && secaoAlvo) {
      estado.secaoCliente = secaoAlvo;
    }

    renderizarNavbar();

    if (novaVisao === "loja") {
      global.scrollTo({ top: 0, behavior: "smooth" });
      carregarTudo(true);
    } else if (secaoAlvo) {
      setTimeout(() => {
        const alvo = document.getElementById(secaoAlvo);
        if (alvo) alvo.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 30);
    } else {
      global.scrollTo({ top: 0, behavior: "smooth" });
    }
  }

  // ==================== RENDERIZAÇÃO GERAL ====================

  function renderizarTudo() {
    renderizarBannerApi();
    renderizarNavbar();
    renderizarCardapio();
    renderizarResumoPedido();
    renderizarAreaLoja();
  }

  function renderizarBannerApi() {
    const banner = document.getElementById("banner-api");
    const texto = document.getElementById("banner-api-texto");
    if (!banner || !texto) return;

    if (estado.erroApi) {
      banner.hidden = false;
      texto.textContent = estado.erroApi;
    } else if (estado.saude && estado.saude.status !== "ok") {
      banner.hidden = false;
      const pend = (estado.saude.banco && estado.saude.banco.pendencias) || [];
      texto.textContent = pend.length
        ? `API online, mas o banco possui pendências: ${pend.join(", ")}`
        : "API online, mas o banco de dados requer atenção.";
    } else {
      banner.hidden = true;
    }
  }

  function renderizarNavbar() {
    const pendentes = estado.pedidos.filter((p) => p.situacao === "aguardando aceite").length;
    const badge = document.getElementById("nav-badge-pendentes");
    if (badge) {
      badge.textContent = String(pendentes);
      badge.hidden = pendentes === 0;
    }

    document.querySelectorAll("[data-nav]").forEach((btn) => {
      const alvo = btn.getAttribute("data-nav");
      const ativo =
        (estado.visao === "loja" && alvo === "loja") ||
        (estado.visao === "cliente" && estado.secaoCliente === alvo);
      btn.classList.toggle("is-ativo", ativo);
      if (ativo) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });

    const cta = document.getElementById("btn-nav-cta");
    if (cta) {
      const qtd = totalItensCarrinho();
      if (estado.visao === "loja") {
        cta.textContent = "Ver cardápio";
      } else {
        cta.textContent = qtd > 0 ? `Ver pedido (${qtd})` : "Pedir agora";
      }
    }
  }

  // ==================== RENDER: CARDÁPIO ====================

  function placeholderFotoHtml() {
    return `
      <span class="pt-card__sem-foto">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true">
          <path d="M4 7h3.5L9 5h6l1.5 2H20v12H4z"></path>
          <circle cx="12" cy="13" r="3.5"></circle>
        </svg>
        Foto em breve
      </span>
    `;
  }

  function imagemCardHtml(fotoUrl, alt, tagTexto) {
    const tag = tagTexto ? `<span class="pt-card__tag-foto">${escapeHtml(tagTexto)}</span>` : "";
    if (!fotoUrl) {
      return `<div class="pt-card__imagem">${placeholderFotoHtml()}${tag}</div>`;
    }
    return `
      <div class="pt-card__imagem">
        <img src="${escapeHtml(fotoUrl)}" alt="${escapeHtml(alt)}" loading="lazy" data-fallback-foto="true">
        ${tag}
      </div>
    `;
  }

  function renderizarCardapio() {
    const filtrosEl = document.getElementById("filtros-cardapio");
    const gridEl = document.getElementById("grid-cardapio");
    const avisoEl = document.getElementById("aviso-cardapio");
    if (!filtrosEl || !gridEl || !avisoEl) return;

    if (estado.carregandoInicial) {
      filtrosEl.innerHTML = "";
      avisoEl.hidden = true;
      gridEl.innerHTML = Array.from({ length: 4 })
        .map(
          () => `
          <div class="pt-card pt-espera" aria-hidden="true">
            <div class="pt-card__imagem"></div>
            <div class="pt-card__corpo"><i></i><i></i><i></i></div>
          </div>`
        )
        .join("");
      return;
    }

    const opcoes = estado.cardapio.opcoes_pacote || [];
    const combos = estado.cardapio.combos || [];

    // Monta filtros dinâmicos a partir das categorias reais que possuem pacotes + Combos
    const categoriasMap = new Map();
    opcoes.forEach((op) => {
      if (!categoriasMap.has(op.categoria_id)) {
        categoriasMap.set(op.categoria_id, op.categoria_nome);
      }
    });

    const botoesFiltro = [["todos", "Todos"]];
    categoriasMap.forEach((nome, id) => {
      botoesFiltro.push([`cat-${id}`, nome]);
    });
    if (combos.length > 0) {
      botoesFiltro.push(["combos", "Combos para festa"]);
    }

    if (!botoesFiltro.some(([v]) => v === estado.filtroCardapio)) {
      estado.filtroCardapio = "todos";
    }

    filtrosEl.innerHTML = botoesFiltro
      .map(
        ([valor, rotulo]) => `
        <button type="button" class="rotulo" data-filtro-cardapio="${escapeHtml(valor)}" aria-pressed="${
          estado.filtroCardapio === valor ? "true" : "false"
        }">${escapeHtml(rotulo)}</button>`
      )
      .join("");

    if (opcoes.length === 0 && combos.length === 0) {
      avisoEl.className = "pt-aviso pt-aviso--creme corpo";
      avisoEl.textContent = estado.erroApi
        ? "Conecte a API para carregar o cardápio real do banco de dados."
        : "Nenhum pacote ou combo ativo cadastrado no banco de dados ainda.";
      avisoEl.hidden = false;
      gridEl.innerHTML = "";
      return;
    }

    const unidadesLivresFritura = totalUnidadesFrituraLivres();
    const todosPacotesEsgotados = opcoes.every((o) => !o.disponivel || o.estoque_disponivel <= 0);
    const todosCombosEsgotados = combos.every((c) => unidadesLivresFritura < c.quantidade);

    if (todosPacotesEsgotados && todosCombosEsgotados) {
      avisoEl.className = "pt-aviso corpo";
      avisoEl.textContent =
        "Os itens disponíveis no momento acabaram. Assim que a loja registrar entrada no estoque, o cardápio volta a aceitar pedidos.";
      avisoEl.hidden = false;
    } else {
      avisoEl.hidden = true;
    }

    const cardsHtml = [];

    // 1) Cards de Opções de Pacote
    const opcoesFiltradas = opcoes.filter((op) => {
      if (estado.filtroCardapio === "todos") return true;
      if (estado.filtroCardapio === "combos") return false;
      return estado.filtroCardapio === `cat-${op.categoria_id}`;
    });

    opcoesFiltradas.forEach((op) => {
      const disp = Math.max(0, Number(op.estoque_disponivel) || 0);
      const qtd = estado.carrinhoPacotes[op.id] || 0;
      const esgotado = !op.disponivel || disp <= 0;
      const noLimite = !esgotado && qtd >= disp;

      let seloHtml = "";
      if (esgotado) {
        seloHtml = `<span class="pt-selo selo pt-selo--esgotado">Esgotado</span>`;
      } else if (noLimite && qtd > 0) {
        seloHtml = `<span class="pt-selo selo pt-selo--baixo">No limite</span>`;
      } else if (disp <= LIMITE_BAIXO_PACOTE) {
        seloHtml = `<span class="pt-selo selo pt-selo--baixo">Últimas</span>`;
      }

      const foto = API.resolverFotoProduto(op.nome_produto, op.categoria_nome);
      const desc = op.descricao_produto || `Pacote fechado com ${op.unidades_por_pacote} unidades.`;

      let controleHtml = "";
      if (esgotado) {
        controleHtml = `<button type="button" class="pt-botao pt-botao--fora pt-botao--total" disabled>Indisponível</button>`;
      } else if (qtd > 0) {
        controleHtml = `
          <div class="pt-qtd" role="group" aria-label="Quantidade de ${escapeHtml(op.nome_produto)}">
            <button type="button" data-pacote-delta="${op.id}" data-delta="-1" aria-label="Remover 1 pacote">−</button>
            <span>${qtd}</span>
            <button type="button" data-pacote-delta="${op.id}" data-delta="1" ${
              qtd >= disp ? "disabled" : ""
            } aria-label="Adicionar 1 pacote">+</button>
          </div>`;
      } else {
        controleHtml = `
          <button type="button" class="pt-botao pt-botao--laranja pt-botao--total" data-pacote-delta="${op.id}" data-delta="1">
            + Adicionar pacote
          </button>`;
      }

      cardsHtml.push(`
        <article class="pt-card${qtd > 0 ? " pt-card--ativo" : ""}${esgotado ? " is-indisponivel" : ""}">
          ${imagemCardHtml(foto, op.nome_produto, `Pacote · ${op.unidades_por_pacote} un.`)}
          <div class="pt-card__corpo">
            <div class="pt-card__meta">
              <p class="pt-card__cat">${escapeHtml(op.categoria_nome)}</p>
              <span class="pt-card__estoque-mini">${
                esgotado ? "0 disp." : `${disp} ${disp === 1 ? "pacote" : "pacotes"}`
              }</span>
            </div>
            <h3>${escapeHtml(op.nome_produto)}</h3>
            <p class="pt-card__desc">${escapeHtml(desc)}</p>
            <div class="pt-card__preco">
              <p><span>${reais(op.preco)}</span> <small>o pacote</small></p>
              ${seloHtml}
            </div>
            ${controleHtml}
          </div>
        </article>
      `);
    });

    // 2) Cards de Combos Montáveis
    const combosFiltrados = combos.filter(
      () => estado.filtroCardapio === "todos" || estado.filtroCardapio === "combos"
    );

    combosFiltrados.forEach((combo) => {
      const noCarrinho = estado.carrinhoCombos.filter((c) => c.combo_id === combo.id).length;
      const podeMontar = unidadesLivresFritura >= combo.quantidade;
      const foto = API.resolverFotoProduto(combo.nome, "Combo", combo.quantidade);

      let seloHtml = "";
      if (!podeMontar && noCarrinho === 0) {
        seloHtml = `<span class="pt-selo selo pt-selo--esgotado">Esgotado</span>`;
      } else if (!podeMontar && noCarrinho > 0) {
        seloHtml = `<span class="pt-selo selo pt-selo--baixo">No limite</span>`;
      } else if (unidadesLivresFritura < combo.quantidade * 2) {
        seloHtml = `<span class="pt-selo selo pt-selo--baixo">Últimas</span>`;
      }

      let botaoHtml = "";
      if (!podeMontar && noCarrinho === 0) {
        botaoHtml = `<button type="button" class="pt-botao pt-botao--fora pt-botao--total" disabled>Sem unidades p/ fritura</button>`;
      } else if (!podeMontar) {
        botaoHtml = `<button type="button" class="pt-botao pt-botao--limite pt-botao--total" disabled>${noCarrinho} no pedido · no limite</button>`;
      } else {
        botaoHtml = `
          <button type="button" class="pt-botao pt-botao--bordo pt-botao--total" data-abrir-combo="${combo.id}">
            ${noCarrinho > 0 ? `+ Montar outro (${noCarrinho} no pedido)` : "Montar sabores"}
          </button>`;
      }

      cardsHtml.push(`
        <article class="pt-card pt-card--combo${noCarrinho > 0 ? " pt-card--ativo" : ""}${
          !podeMontar && noCarrinho === 0 ? " is-indisponivel" : ""
        }">
          ${imagemCardHtml(foto, combo.nome, `Combo · ${combo.quantidade} un.`)}
          <div class="pt-card__corpo">
            <div class="pt-card__meta">
              <p class="pt-card__cat">Combos para festa</p>
              <span class="pt-card__estoque-mini">${unidadesLivresFritura} un. livres</span>
            </div>
            <h3>${escapeHtml(combo.nome)}</h3>
            <p class="pt-card__desc">${escapeHtml(
              combo.descricao || `Escolha ${combo.quantidade} unidades entre os salgados para fritura.`
            )}</p>
            <div class="pt-card__preco">
              <p><span>${reais(combo.preco)}</span> <small>o combo</small></p>
              ${seloHtml}
            </div>
            ${botaoHtml}
          </div>
        </article>
      `);
    });

    gridEl.innerHTML = cardsHtml.join("");

    // Fallback elegante se alguma imagem falhar ao carregar
    gridEl.querySelectorAll('img[data-fallback-foto="true"]').forEach((img) => {
      img.addEventListener("error", () => {
        const parent = img.parentElement;
        if (!parent) return;
        const tag = parent.querySelector(".pt-card__tag-foto");
        parent.innerHTML = placeholderFotoHtml() + (tag ? tag.outerHTML : "");
      });
    });
  }

  // ==================== RENDER: RESUMO DO PEDIDO ====================

  function renderizarResumoPedido() {
    const painel = document.getElementById("resumo-pedido");
    if (!painel) return;

    if (estado.ultimoPedidoEnviado) {
      const ped = estado.ultimoPedidoEnviado;
      const modoTexto =
        ped.modo === "retirada"
          ? "Retirada na loja."
          : "Entrega no endereço informado (frete a combinar).";
      const pagtoTexto = { pix: "no Pix", cartao: "no cartão", dinheiro: "em dinheiro" }[
        ped.pagamento
      ] || "";

      painel.innerHTML = `
        <section class="pt-resumo pt-resumo--vazio" role="status">
          <span class="pt-resumo__feito" aria-hidden="true">
            <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M5 12.5l4.5 4.5L19 7.5"></path>
            </svg>
          </span>
          <span class="pt-resumo__status-tag">Aguardando aceite da loja</span>
          <h2 class="titulo-2">Pedido #${ped.id} enviado</h2>
          <p class="corpo">
            ${escapeHtml(modoTexto)} Total de <strong>${reais(ped.valor_total)}</strong> ${escapeHtml(pagtoTexto)}.
            O estoque foi reservado até a confirmação da loja.
          </p>
          <div class="pt-resumo__acoes">
            <button type="button" class="pt-botao pt-botao--laranja" data-acao="ir-loja">
              Ver na Área da Loja
            </button>
            <button type="button" class="pt-botao pt-botao--claro" data-acao="novo-pedido">
              Fazer outro pedido
            </button>
          </div>
        </section>
      `;
      return;
    }

    const itensPacote = Object.entries(estado.carrinhoPacotes)
      .map(([idStr, qtd]) => {
        const op = obterOpcaoPorId(Number(idStr));
        return op ? { op, qtd } : null;
      })
      .filter(Boolean);

    const totalItens = totalItensCarrinho();
    if (totalItens === 0) {
      painel.innerHTML = `
        <section class="pt-resumo pt-resumo--vazio" aria-label="Resumo do pedido">
          <span class="pt-resumo__prato" aria-hidden="true">
            <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
              <path d="M6 8h12l-1 12H7L6 8z"></path>
              <path d="M9 8V6a3 3 0 016 0v2"></path>
            </svg>
          </span>
          <h2 class="titulo-2">Seu pedido está vazio</h2>
          <p class="corpo">Adicione um pacote ou monte um combo no cardápio e ele aparece aqui.</p>
          <button type="button" class="pt-botao pt-botao--laranja" data-acao="ir-cardapio">
            Ver cardápio
          </button>
        </section>
      `;
      return;
    }

    let subtotal = 0;
    const linhasHtml = [];

    itensPacote.forEach(({ op, qtd }) => {
      const linhaValor = Number(op.preco) * qtd;
      subtotal += linhaValor;
      const noLimite = qtd >= op.estoque_disponivel;

      linhasHtml.push(`
        <li class="pt-resumo__item">
          <div>
            <p class="pt-resumo__item-titulo">${escapeHtml(op.nome_produto)}</p>
            <p class="pt-resumo__sub">Pacote ${op.unidades_por_pacote} un. · ${reais(op.preco)} cada</p>
            ${noLimite ? `<p class="pt-resumo__limite">No limite do estoque disponível</p>` : ""}
          </div>
          <div class="pt-qtd pt-qtd--bordo">
            <button type="button" data-pacote-delta="${op.id}" data-delta="-1" aria-label="Diminuir ${escapeHtml(op.nome_produto)}">−</button>
            <span>${qtd}</span>
            <button type="button" data-pacote-delta="${op.id}" data-delta="1" ${
              noLimite ? "disabled" : ""
            } aria-label="Aumentar ${escapeHtml(op.nome_produto)}">+</button>
          </div>
          <span class="pt-resumo__valor">${reais(linhaValor)}</span>
        </li>
      `);
    });

    estado.carrinhoCombos.forEach((combo) => {
      subtotal += Number(combo.preco);
      const resumoSabores = combo.escolhas
        .map((e) => `${e.quantidade}× ${e.nome_produto}`)
        .join(" · ");

      linhasHtml.push(`
        <li class="pt-resumo__item pt-resumo__item--combo">
          <div>
            <p class="pt-resumo__item-titulo">${escapeHtml(combo.nome)} (${combo.quantidade_total} un.)</p>
            <p class="pt-resumo__sabores">${escapeHtml(resumoSabores)}</p>
            <div class="pt-resumo__combo-acoes">
              <button type="button" class="pt-link-sutil" data-editar-combo="${combo.uid}">Editar sabores</button>
              <button type="button" class="pt-link-sutil" data-remover-combo="${combo.uid}">Remover</button>
            </div>
          </div>
          <span class="pt-resumo__valor">${reais(combo.preco)}</span>
        </li>
      `);
    });

    const textoEntrega =
      estado.form.modo === "retirada" ? "Retirada (sem taxa)" : "A combinar";

    painel.innerHTML = `
      <section class="pt-resumo" aria-label="Resumo do pedido">
        <div class="pt-resumo__cab">
          <h2 class="titulo-2">Resumo do pedido</h2>
          <span class="corpo-sm">${totalItens} ${totalItens === 1 ? "item" : "itens"}</span>
        </div>

        <ul class="pt-resumo__lista">
          ${linhasHtml.join("")}
        </ul>

        <dl class="corpo">
          <div>
            <dt>Subtotal dos itens</dt>
            <dd>${reais(subtotal)}</dd>
          </div>
          <div>
            <dt>Entrega</dt>
            <dd>${escapeHtml(textoEntrega)}</dd>
          </div>
          <div class="pt-resumo__total">
            <dt class="titulo-3">Total</dt>
            <dd>${reais(subtotal)}</dd>
          </div>
        </dl>

        <p class="pt-resumo__nota-entrega">
          ${
            estado.form.modo === "entrega"
              ? "O total acima corresponde exatamente aos itens registrados no sistema. Eventual taxa de entrega é combinada com a loja."
              : "Sem taxa para retirada direta na loja."
          }
        </p>

        <button
          type="button"
          class="pt-botao pt-botao--laranja pt-botao--lg pt-botao--total"
          id="btn-enviar-pedido"
          ${estado.enviandoPedido ? "disabled" : ""}
        >
          ${estado.enviandoPedido ? "Enviando pedido..." : "Enviar pedido"}
        </button>
      </section>
    `;
  }

  // ==================== RENDER: ÁREA DA LOJA ====================

  function renderizarAreaLoja() {
    const badgeSaude = document.getElementById("badge-saude-loja");
    if (badgeSaude) {
      if (estado.erroApi) {
        badgeSaude.className = "pt-selo selo pt-selo--erro";
        badgeSaude.textContent = "API indisponível";
      } else if (estado.saude && estado.saude.status === "ok") {
        badgeSaude.className = "pt-selo selo pt-selo--ok";
        const nomeBanco = estado.saude.banco && estado.saude.banco.nome ? estado.saude.banco.nome : "MySQL";
        badgeSaude.textContent = `Online · ${nomeBanco}`;
      } else {
        badgeSaude.className = "pt-selo selo pt-selo--baixo";
        badgeSaude.textContent = "Verificar banco";
      }
    }

    renderizarPedidosLoja();
    renderizarEstoqueLoja();
  }

  function renderizarPedidosLoja() {
    const filtrosEl = document.getElementById("filtros-pedidos");
    const listaEl = document.getElementById("lista-pedidos-loja");
    if (!filtrosEl || !listaEl) return;

    const contagens = {
      "aguardando aceite": 0,
      aceito: 0,
      cancelado: 0,
      todos: estado.pedidos.length,
    };
    estado.pedidos.forEach((p) => {
      if (contagens[p.situacao] !== undefined) contagens[p.situacao]++;
    });

    const opcoesFiltro = [
      ["aguardando aceite", `Aguardando aceite (${contagens["aguardando aceite"]})`],
      ["aceito", `Aceitos (${contagens.aceito})`],
      ["cancelado", `Cancelados (${contagens.cancelado})`],
      ["todos", `Todos (${contagens.todos})`],
    ];

    filtrosEl.innerHTML = opcoesFiltro
      .map(
        ([valor, rotulo]) => `
        <button type="button" class="rotulo" data-filtro-pedido="${escapeHtml(valor)}" aria-pressed="${
          estado.filtroPedidos === valor ? "true" : "false"
        }">${escapeHtml(rotulo)}</button>`
      )
      .join("");

    const filtrados =
      estado.filtroPedidos === "todos"
        ? estado.pedidos
        : estado.pedidos.filter((p) => p.situacao === estado.filtroPedidos);

    if (filtrados.length === 0) {
      const msg =
        estado.filtroPedidos === "aguardando aceite"
          ? "Nenhum pedido aguardando aceite no momento."
          : "Nenhum pedido encontrado neste filtro.";
      listaEl.innerHTML = `<div class="pt-aviso pt-aviso--creme corpo">${escapeHtml(msg)}</div>`;
      return;
    }

    const cards = filtrados.map((p) => {
      const info = API.lerObservacao(p.observacao);
      const pendente = p.situacao === "aguardando aceite";
      const aceito = p.situacao === "aceito";
      const bloqueado = Boolean(estado.acoesEmAndamento[`pedido-${p.id}`]);

      const badgeStatus = pendente
        ? `<span class="pt-selo selo pt-selo--baixo">Aguardando aceite</span>`
        : aceito
        ? `<span class="pt-selo selo pt-selo--ok">Aceito</span>`
        : `<span class="pt-selo selo pt-selo--esgotado">Cancelado</span>`;

      const itensHtml = [];
      (p.itens_pacote || []).forEach((it) => {
        const statusRes = it.reserva_situacao ? ` · reserva ${it.reserva_situacao}` : "";
        itensHtml.push(`
          <li>
            <span>
              <strong>${it.quantidade_pacotes}×</strong> ${escapeHtml(it.nome_produto)}
              <span class="pt-pedido-card__escolhas">Pacote ${it.unidades_por_pacote} un.${escapeHtml(statusRes)}</span>
            </span>
            <span class="pt-num">${reais(it.subtotal)}</span>
          </li>
        `);
      });

      (p.itens_combo || []).forEach((cb) => {
        const sabores = (cb.escolhas || [])
          .map((e) => `${e.quantidade}× ${e.nome_produto}`)
          .join(", ");
        itensHtml.push(`
          <li>
            <span>
              <strong>1×</strong> ${escapeHtml(cb.nome_combo)} (${cb.quantidade_total} un.)
              <span class="pt-pedido-card__escolhas">${escapeHtml(sabores)}</span>
            </span>
            <span class="pt-num">${reais(cb.preco)}</span>
          </li>
        `);
      });

      const metaPartes = [];
      if (info.telefone) metaPartes.push(`<span><strong>Tel:</strong> ${escapeHtml(info.telefone)}</span>`);
      if (info.modo) {
        const end = info.endereco ? ` — ${info.endereco}` : "";
        metaPartes.push(`<span><strong>Recebimento:</strong> ${escapeHtml(info.modo + end)}</span>`);
      }
      if (info.pagamento) metaPartes.push(`<span><strong>Pagamento:</strong> ${escapeHtml(info.pagamento)}</span>`);

      let acoesHtml = "";
      if (pendente) {
        acoesHtml = `
          <button type="button" class="pt-botao pt-botao--ok pt-botao--sm" data-aceitar-pedido="${p.id}" ${
            bloqueado ? "disabled" : ""
          }>
            ${bloqueado ? "Processando..." : "Aceitar pedido"}
          </button>
          <button type="button" class="pt-botao pt-botao--perigo pt-botao--sm" data-recusar-pedido="${p.id}" ${
            bloqueado ? "disabled" : ""
          }>
            Recusar
          </button>
        `;
      } else if (aceito) {
        acoesHtml = `
          <button type="button" class="pt-botao pt-botao--contorno pt-botao--sm" data-cancelar-aceito="${p.id}" ${
            bloqueado ? "disabled" : ""
          }>
            Cancelar / devolver itens
          </button>
        `;
      }

      return `
        <article class="pt-pedido-card${pendente ? " pt-pedido-card--pendente" : ""}">
          <div class="pt-pedido-card__topo">
            <div>
              <p class="pt-pedido-card__id">Pedido #${p.id}</p>
              <p class="pt-pedido-card__cliente">${escapeHtml(info.nome || "Cliente sem nome informado")}</p>
              <p class="pt-pedido-card__data">${escapeHtml(formatarDataHora(p.data_hora))}</p>
            </div>
            ${badgeStatus}
          </div>

          ${metaPartes.length ? `<div class="pt-pedido-card__meta">${metaPartes.join("")}</div>` : ""}

          <ul class="pt-pedido-card__itens">${itensHtml.join("")}</ul>

          ${info.obs ? `<p class="pt-pedido-card__obs"><strong>Obs.:</strong> ${escapeHtml(info.obs)}</p>` : ""}

          <div class="pt-pedido-card__rodape">
            <span class="pt-pedido-card__total">${reais(p.valor_total)}</span>
            <div class="pt-pedido-card__acoes">${acoesHtml}</div>
          </div>
        </article>
      `;
    });

    listaEl.innerHTML = `<div class="pt-pedidos-grid">${cards.join("")}</div>`;
  }

  function renderizarEstoqueLoja() {
    const metricasEl = document.getElementById("metricas-estoque");
    const conteudoEl = document.getElementById("conteudo-estoque");
    if (!metricasEl || !conteudoEl) return;

    const pacotes = estado.estoque.pacotes || [];
    const unidades = estado.estoque.unidades_fritura || [];

    const totalPacotesFisicos = pacotes.reduce((s, p) => s + Number(p.quantidade_total || 0), 0);
    const totalPacotesRes = pacotes.reduce((s, p) => s + Number(p.quantidade_reservada || 0), 0);
    const totalUnidadesFisicas = unidades.reduce((s, u) => s + Number(u.quantidade_total || 0), 0);
    const totalUnidadesRes = unidades.reduce((s, u) => s + Number(u.quantidade_reservada || 0), 0);

    const baixosPacotes = pacotes.filter(
      (p) => p.disponivel_para_venda && p.quantidade_disponivel > 0 && p.quantidade_disponivel <= LIMITE_BAIXO_PACOTE
    );
    const esgotadosPacotes = pacotes.filter(
      (p) => p.disponivel_para_venda && p.quantidade_disponivel <= 0
    );

    const nomesLista = (lista, vazio) =>
      lista.length ? lista.map((x) => `${x.nome_produto} (${x.unidades_por_pacote} un.)`).join(", ") : vazio;

    metricasEl.innerHTML = `
      <article class="pt-metrica">
        <h3 class="rotulo">Pacotes físicos</h3>
        <p class="numero">${totalPacotesFisicos}</p>
        <p class="corpo-sm">${pacotes.length} ${pacotes.length === 1 ? "opção" : "opções"} de pacote cadastradas</p>
      </article>

      <article class="pt-metrica pt-metrica--reservado">
        <h3 class="rotulo">Em reserva (pendentes)</h3>
        <p class="numero">${totalPacotesRes} <span style="font-size:16px;font-weight:700">pct</span></p>
        <p class="corpo-sm">${
          totalUnidadesRes > 0
            ? `+ ${totalUnidadesRes} un. de fritura reservadas em combos`
            : `${totalUnidadesFisicas} un. físicas livres p/ fritura`
        }</p>
      </article>

      <article class="pt-metrica pt-metrica--baixo">
        <h3 class="rotulo">Estoque baixo</h3>
        <p class="numero">${baixosPacotes.length}</p>
        <p class="corpo-sm">${escapeHtml(nomesLista(baixosPacotes, "Nenhum pacote em nível baixo"))}</p>
      </article>

      <article class="pt-metrica pt-metrica--esgotado">
        <h3 class="rotulo">Esgotados</h3>
        <p class="numero">${esgotadosPacotes.length}</p>
        <p class="corpo-sm">${escapeHtml(nomesLista(esgotadosPacotes, "Nenhum pacote zerado"))}</p>
      </article>
    `;

    // Atualiza estado visual das abas de estoque
    document.querySelectorAll("[data-aba-estoque]").forEach((btn) => {
      const aba = btn.getAttribute("data-aba-estoque");
      btn.setAttribute("aria-pressed", aba === estado.abaEstoque ? "true" : "false");
    });

    if (estado.abaEstoque === "pacotes") {
      renderizarTabelaPacotes(conteudoEl, pacotes);
    } else if (estado.abaEstoque === "unidades") {
      renderizarTabelaUnidades(conteudoEl, unidades);
    } else {
      renderizarTabelaMovimentacoes(conteudoEl, estado.movimentacoes || []);
    }
  }

  function renderizarTabelaPacotes(container, pacotes) {
    if (!pacotes.length) {
      container.innerHTML = `<div class="pt-aviso pt-aviso--creme corpo">Nenhuma opção de pacote encontrada no estoque.</div>`;
      return;
    }

    const ordem = { esgotado: 0, baixo: 1, ok: 2 };
    const ordenados = [...pacotes].sort((a, b) => {
      const sa = statusNivel(a.quantidade_disponivel, LIMITE_BAIXO_PACOTE);
      const sb = statusNivel(b.quantidade_disponivel, LIMITE_BAIXO_PACOTE);
      return (b.quantidade_reservada > 0) - (a.quantidade_reservada > 0) || ordem[sa] - ordem[sb];
    });

    const mapaFritura = new Map();
    (estado.cardapio.produtos || []).forEach((prod) => {
      mapaFritura.set(prod.id, Boolean(prod.para_fritura));
    });
    (estado.estoque.unidades_fritura || []).forEach((u) => {
      mapaFritura.set(u.produto_id, true);
    });

    const linhas = ordenados.map((p) => {
      const st = statusNivel(p.quantidade_disponivel, LIMITE_BAIXO_PACOTE);
      const pctNivel = Math.min(100, Math.round((p.quantidade_disponivel / (LIMITE_BAIXO_PACOTE * 3)) * 100));
      const inativoTag = !p.disponivel_para_venda
        ? `<span class="pt-tabela__sub">Desativado no cardápio</span>`
        : `<span class="pt-tabela__sub">Pacote ${p.unidades_por_pacote} un. · ${reais(p.preco)}</span>`;
      const podeAbrirFritura = mapaFritura.get(p.produto_id) === true;

      return `
        <tr>
          <th scope="row">
            ${escapeHtml(p.nome_produto)}
            ${inativoTag}
          </th>
          <td>${escapeHtml(p.categoria_nome)}</td>
          <td class="pt-num">${p.quantidade_total}</td>
          <td class="pt-num">
            ${
              p.quantidade_reservada > 0
                ? `<span class="pt-reserva-pill">${p.quantidade_reservada}</span>`
                : `<span style="color: var(--carvao-suave)">0</span>`
            }
          </td>
          <td class="pt-num"><strong>${p.quantidade_disponivel}</strong></td>
          <td>
            <span class="pt-nivel pt-nivel--${st}" aria-hidden="true"><i style="width:${pctNivel}%"></i></span>
          </td>
          <td><span class="pt-selo selo pt-selo--${st}">${rotuloStatusEstoque(st)}</span></td>
          <td>
            <div class="pt-tabela__acoes">
              <button type="button" class="pt-botao pt-botao--contorno pt-botao--xs" data-abrir-entrada="${p.opcao_pacote_id}">
                + Entrada
              </button>
              <button type="button" class="pt-botao pt-botao--contorno pt-botao--xs" data-abrir-ajuste="${p.opcao_pacote_id}">
                Ajustar
              </button>
              ${
                podeAbrirFritura
                  ? `<button
                      type="button"
                      class="pt-botao pt-botao--laranja pt-botao--xs"
                      data-abrir-pacote="${p.opcao_pacote_id}"
                      ${p.quantidade_disponivel < 1 ? "disabled" : ""}
                      title="Abre 1 pacote fechado e converte em ${p.unidades_por_pacote} unidades para fritura"
                    >
                      Abrir pct
                    </button>`
                  : ""
              }
            </div>
          </td>
        </tr>
      `;
    });

    container.innerHTML = `
      <div class="pt-tabela-wrap">
        <table class="pt-tabela">
          <caption class="pt-oculto">Estoque de pacotes fechados</caption>
          <thead>
            <tr>
              <th scope="col">Produto / Pacote</th>
              <th scope="col">Categoria</th>
              <th scope="col" class="pt-num">Físico</th>
              <th scope="col" class="pt-num">Reservado</th>
              <th scope="col" class="pt-num">Disponível</th>
              <th scope="col">Nível</th>
              <th scope="col">Status</th>
              <th scope="col" style="text-align:right">Ações</th>
            </tr>
          </thead>
          <tbody>${linhas.join("")}</tbody>
        </table>
      </div>
    `;
  }

  function renderizarTabelaUnidades(container, unidades) {
    if (!unidades.length) {
      container.innerHTML = `<div class="pt-aviso pt-aviso--creme corpo">Nenhuma unidade para fritura cadastrada. Use "Abrir pct" na aba de pacotes para abastecer.</div>`;
      return;
    }

    const linhas = unidades.map((u) => {
      const st = statusNivel(u.quantidade_disponivel, LIMITE_BAIXO_UNIDADE);
      const pctNivel = Math.min(100, Math.round((u.quantidade_disponivel / (LIMITE_BAIXO_UNIDADE * 3)) * 100));

      return `
        <tr>
          <th scope="row">
            ${escapeHtml(u.nome_produto)}
            ${!u.disponivel_para_venda ? `<span class="pt-tabela__sub">Inativo</span>` : ""}
          </th>
          <td>${escapeHtml(u.categoria_nome)}</td>
          <td class="pt-num">${u.quantidade_total} un.</td>
          <td class="pt-num">
            ${
              u.quantidade_reservada > 0
                ? `<span class="pt-reserva-pill">${u.quantidade_reservada} un.</span>`
                : `<span style="color: var(--carvao-suave)">0</span>`
            }
          </td>
          <td class="pt-num"><strong>${u.quantidade_disponivel} un.</strong></td>
          <td>
            <span class="pt-nivel pt-nivel--${st}" aria-hidden="true"><i style="width:${pctNivel}%"></i></span>
          </td>
          <td><span class="pt-selo selo pt-selo--${st}">${rotuloStatusEstoque(st)}</span></td>
        </tr>
      `;
    });

    container.innerHTML = `
      <div class="pt-tabela-wrap">
        <table class="pt-tabela">
          <caption class="pt-oculto">Estoque de unidades para fritura</caption>
          <thead>
            <tr>
              <th scope="col">Produto (para fritura)</th>
              <th scope="col">Categoria</th>
              <th scope="col" class="pt-num">Físico</th>
              <th scope="col" class="pt-num">Reservado</th>
              <th scope="col" class="pt-num">Disponível</th>
              <th scope="col">Nível</th>
              <th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>${linhas.join("")}</tbody>
        </table>
      </div>
      <p class="corpo-sm" style="color: var(--carvao-suave); margin-top: 10px;">
        Os combos montados pelo cliente consomem deste saldo. Para abastecer mais unidades, clique em <strong>Abrir pct</strong> na aba <em>Pacotes fechados</em>.
      </p>
    `;
  }

  function formatarTipoMovimentacao(tipo) {
    const mapa = {
      entrada_pacotes: ["Entrada de pacotes", "ok"],
      saida_venda_pacotes: ["Saída (pedido aceito)", "baixo"],
      saida_venda_unidades: ["Saída fritura (combo)", "baixo"],
      abertura_pacote: ["Abertura p/ fritura", "bordo"],
      ajuste_manual: ["Ajuste manual", "neutro"],
      devolucao_pacotes: ["Devolução (cancel.)", "ok"],
      devolucao_unidades: ["Devolução fritura", "ok"],
    };
    return mapa[tipo] || [tipo, "neutro"];
  }

  function renderizarTabelaMovimentacoes(container, movs) {
    if (!movs.length) {
      container.innerHTML = `<div class="pt-aviso pt-aviso--creme corpo">Nenhuma movimentação registrada no estoque ainda.</div>`;
      return;
    }

    const linhas = movs.map((m) => {
      const [rotuloTipo, tom] = formatarTipoMovimentacao(m.tipo);
      const variacoes = [];
      if (m.variacao_pacotes) {
        const cls = m.variacao_pacotes > 0 ? "pt-var-pos" : "pt-var-neg";
        const sinal = m.variacao_pacotes > 0 ? "+" : "";
        variacoes.push(`<span class="${cls}">${sinal}${m.variacao_pacotes} pct</span>`);
      }
      if (m.variacao_unidades) {
        const cls = m.variacao_unidades > 0 ? "pt-var-pos" : "pt-var-neg";
        const sinal = m.variacao_unidades > 0 ? "+" : "";
        variacoes.push(`<span class="${cls}">${sinal}${m.variacao_unidades} un.</span>`);
      }

      return `
        <tr>
          <td class="pt-num" style="text-align:left">${escapeHtml(formatarDataHora(m.data_hora))}</td>
          <td><span class="pt-selo selo pt-selo--${tom}">${escapeHtml(rotuloTipo)}</span></td>
          <td><strong>${escapeHtml(m.nome_produto || "—")}</strong></td>
          <td class="pt-num">${variacoes.join(" · ") || "—"}</td>
          <td class="pt-num">${m.pedido_id ? `#${m.pedido_id}` : "—"}</td>
          <td>${escapeHtml(m.motivo || "—")}</td>
        </tr>
      `;
    });

    container.innerHTML = `
      <div class="pt-tabela-wrap">
        <table class="pt-tabela">
          <caption class="pt-oculto">Histórico de movimentações de estoque</caption>
          <thead>
            <tr>
              <th scope="col">Data / Hora</th>
              <th scope="col">Tipo</th>
              <th scope="col">Produto</th>
              <th scope="col" class="pt-num">Variação</th>
              <th scope="col" class="pt-num">Pedido</th>
              <th scope="col">Motivo</th>
            </tr>
          </thead>
          <tbody>${linhas.join("")}</tbody>
        </table>
      </div>
    `;
  }

  // ==================== INTERAÇÕES DO CARRINHO E FORMULÁRIO ====================

  function alterarPacoteCarrinho(opcaoId, delta) {
    const op = obterOpcaoPorId(opcaoId);
    if (!op) return;
    const atual = estado.carrinhoPacotes[opcaoId] || 0;
    const novo = Math.max(0, Math.min(op.estoque_disponivel, atual + delta));
    if (novo > 0) estado.carrinhoPacotes[opcaoId] = novo;
    else delete estado.carrinhoPacotes[opcaoId];

    estado.ultimoPedidoEnviado = null;
    renderizarNavbar();
    renderizarCardapio();
    renderizarResumoPedido();
  }

  function atualizarVisibilidadeEntrega() {
    const entrega = estado.form.modo === "entrega";
    document.querySelectorAll("[data-entrega-only]").forEach((el) => {
      el.hidden = !entrega;
    });
    const rotuloCartao = document.getElementById("rotulo-cartao");
    if (rotuloCartao) {
      rotuloCartao.textContent = entrega ? "Cartão na entrega" : "Cartão na loja";
    }
    document.querySelectorAll("#seletor-modo label").forEach((lbl) => {
      const inp = lbl.querySelector("input");
      lbl.classList.toggle("is-ativo", inp && inp.checked);
    });
    document.querySelectorAll("#seletor-pagamento label").forEach((lbl) => {
      const inp = lbl.querySelector("input");
      lbl.classList.toggle("is-ativo", inp && inp.checked);
    });
  }

  function renderizarErrosFormulario() {
    ["nome", "telefone", "rua", "bairro"].forEach((campo) => {
      const wrap = document.querySelector(`[data-campo="${campo}"]`);
      const erroEl = document.getElementById(`erro-${campo}`);
      const msg = estado.errosForm[campo] || "";
      if (wrap) wrap.classList.toggle("is-erro", Boolean(msg));
      if (erroEl) erroEl.textContent = msg;
    });
  }

  function validarFormularioPedido() {
    const erros = {};
    const f = estado.form;
    if (!f.nome.trim()) erros.nome = "Diga em nome de quem fica o pedido.";
    if (f.telefone.replace(/\D/g, "").length < 10) erros.telefone = "Informe o número com DDD.";
    if (f.modo === "entrega") {
      if (!f.rua.trim()) erros.rua = "Informe rua e número.";
      if (!f.bairro.trim()) erros.bairro = "Informe o bairro.";
    }
    estado.errosForm = erros;
    renderizarErrosFormulario();

    const primeiroErro = Object.keys(erros)[0];
    if (primeiroErro) {
      const input = document.getElementById(`campo-${primeiroErro}`);
      if (input) input.focus();
      return false;
    }
    return true;
  }

  async function enviarPedido() {
    if (estado.enviandoPedido) return;
    if (totalItensCarrinho() === 0) {
      mostrarToast("Adicione pelo menos um pacote ou combo antes de enviar.", "erro");
      return;
    }
    if (!validarFormularioPedido()) {
      mostrarToast("Confira os campos destacados do pedido.", "erro");
      return;
    }

    const itens_pacote = Object.entries(estado.carrinhoPacotes).map(([idStr, quantidade]) => ({
      opcao_pacote_id: Number(idStr),
      quantidade,
    }));

    const itens_combo = estado.carrinhoCombos.map((c) => ({
      combo_id: c.combo_id,
      escolhas: c.escolhas.map((e) => ({
        produto_id: e.produto_id,
        quantidade: e.quantidade,
      })),
    }));

    const observacao = API.montarObservacao(estado.form);

    estado.enviandoPedido = true;
    renderizarResumoPedido();

    try {
      const pedidoCriado = await API.criarPedido({
        observacao,
        itens_pacote,
        itens_combo,
      });

      estado.carrinhoPacotes = {};
      estado.carrinhoCombos = [];
      estado.ultimoPedidoEnviado = {
        id: pedidoCriado.id,
        valor_total: pedidoCriado.valor_total,
        situacao: pedidoCriado.situacao,
        modo: estado.form.modo,
        pagamento: estado.form.pagamento,
      };
      mostrarToast(`Pedido #${pedidoCriado.id} enviado! Estoque reservado aguardando aceite.`, "ok");
      await carregarTudo(true);
    } catch (err) {
      mostrarToast(err.message || "Não foi possível enviar o pedido.", "erro");
      await carregarTudo(true);
    } finally {
      estado.enviandoPedido = false;
      renderizarResumoPedido();
    }
  }

  // ==================== AÇÕES DA ÁREA DA LOJA ====================

  async function aceitarPedidoLoja(pedidoId) {
    const chave = `pedido-${pedidoId}`;
    estado.acoesEmAndamento[chave] = true;
    renderizarPedidosLoja();

    try {
      await API.aceitarPedido(pedidoId);
      mostrarToast(`Pedido #${pedidoId} aceito! Baixa física aplicada no estoque.`, "ok");
      await carregarTudo(true);
    } catch (err) {
      mostrarToast(err.message || "Erro ao aceitar pedido.", "erro");
    } finally {
      delete estado.acoesEmAndamento[chave];
      renderizarAreaLoja();
    }
  }

  async function recusarPedidoPendente(pedidoId) {
    const chave = `pedido-${pedidoId}`;
    estado.acoesEmAndamento[chave] = true;
    renderizarPedidosLoja();

    try {
      await API.cancelarPedido(pedidoId);
      mostrarToast(`Pedido #${pedidoId} recusado e reservas liberadas no estoque.`, "ok");
      await carregarTudo(true);
    } catch (err) {
      mostrarToast(err.message || "Erro ao recusar pedido.", "erro");
    } finally {
      delete estado.acoesEmAndamento[chave];
      renderizarAreaLoja();
    }
  }

  async function abrirPacoteParaFritura(opcaoPacoteId) {
    try {
      const res = await API.abrirPacoteEstoque(opcaoPacoteId);
      mostrarToast(
        `Pacote aberto: +${res.unidades_adicionadas} un. de ${res.nome_produto} para fritura.`,
        "ok"
      );
      await carregarTudo(true);
    } catch (err) {
      mostrarToast(err.message || "Não foi possível abrir o pacote.", "erro");
    }
  }

  // ==================== SISTEMA DE MODAIS ====================

  let modalAtualFechar = null;

  function abrirModal({ titulo, subtitulo, corpoHtml, rodapeHtml, onMontar }) {
    const backdrop = document.getElementById("modal-backdrop");
    document.getElementById("modal-titulo").textContent = titulo;
    document.getElementById("modal-subtitulo").textContent = subtitulo || "";
    const corpo = document.getElementById("modal-corpo");
    const rodape = document.getElementById("modal-rodape");
    corpo.innerHTML = corpoHtml;
    rodape.innerHTML = rodapeHtml || "";
    backdrop.hidden = false;
    document.body.style.overflow = "hidden";

    modalAtualFechar = () => {
      backdrop.hidden = true;
      document.body.style.overflow = "";
      corpo.innerHTML = "";
      rodape.innerHTML = "";
      modalAtualFechar = null;
    };

    if (typeof onMontar === "function") {
      onMontar(corpo, rodape, modalAtualFechar);
    }
  }

  function fecharModal() {
    if (modalAtualFechar) modalAtualFechar();
  }

  // ---------- Modal 1: Montador de Combo ----------
  function abrirModalCombo(comboId, uidEdicao) {
    const combo = obterComboPorId(comboId);
    if (!combo) return;

    const existente = uidEdicao
      ? estado.carrinhoCombos.find((c) => c.uid === uidEdicao)
      : null;

    const saboresDisponiveis = produtosParaFrituraDisponiveis(uidEdicao);
    const quantidades = {};
    saboresDisponiveis.forEach((s) => {
      quantidades[s.produto_id] = 0;
    });

    if (existente) {
      existente.escolhas.forEach((e) => {
        if (quantidades[e.produto_id] !== undefined) {
          const sabor = saboresDisponiveis.find((s) => s.produto_id === e.produto_id);
          quantidades[e.produto_id] = Math.min(e.quantidade, sabor ? sabor.disponivel_restante : 0);
        }
      });
    }

    const totalNecessario = combo.quantidade;

    abrirModal({
      titulo: `${combo.nome} · ${reais(combo.preco)}`,
      subtitulo: `Escolha exatamente ${totalNecessario} unidades entre os salgados disponíveis para fritura.`,
      corpoHtml: `<div id="combo-builder-root"></div>`,
      rodapeHtml: `
        <button type="button" class="pt-botao pt-botao--contorno pt-botao--sm" id="btn-combo-distribuir">
          Distribuir automaticamente
        </button>
        <button type="button" class="pt-botao pt-botao--contorno pt-botao--sm" id="btn-combo-cancelar">
          Cancelar
        </button>
        <button type="button" class="pt-botao pt-botao--laranja pt-botao--sm" id="btn-combo-confirmar" disabled>
          ${existente ? "Salvar sabores" : "Adicionar combo ao pedido"}
        </button>
      `,
      onMontar(corpo, rodape, fechar) {
        const root = corpo.querySelector("#combo-builder-root");
        const btnConfirmar = rodape.querySelector("#btn-combo-confirmar");
        const btnDistribuir = rodape.querySelector("#btn-combo-distribuir");
        rodape.querySelector("#btn-combo-cancelar").addEventListener("click", fechar);

        function somaAtual() {
          return Object.values(quantidades).reduce((s, q) => s + q, 0);
        }

        function desenhar() {
          const soma = somaAtual();
          const faltam = totalNecessario - soma;
          const pct = Math.min(100, Math.round((soma / totalNecessario) * 100));
          btnConfirmar.disabled = faltam !== 0;

          if (!saboresDisponiveis.length) {
            root.innerHTML = `<div class="pt-aviso pt-aviso--creme corpo-sm">Não há produtos marcados para fritura disponíveis no momento.</div>`;
            btnDistribuir.disabled = true;
            return;
          }

          const listaHtml = saboresDisponiveis
            .map((s) => {
              const q = quantidades[s.produto_id] || 0;
              const maxSabor = Math.min(s.disponivel_restante, q + faltam);
              return `
                <div class="pt-sabor-item${q > 0 ? " is-escolhido" : ""}">
                  <div>
                    <p class="rotulo">${escapeHtml(s.nome_produto)}</p>
                    <p class="corpo-sm" style="color: var(--carvao-suave)">
                      ${s.disponivel_restante} un. disponíveis para fritura
                    </p>
                  </div>
                  <div class="pt-sabor-item__controles">
                    <button type="button" class="pt-sabor-atalho" data-sb-id="${s.produto_id}" data-sb-delta="-5" ${
                      q < 5 ? "disabled" : ""
                    }>−5</button>
                    <div class="pt-qtd">
                      <button type="button" data-sb-id="${s.produto_id}" data-sb-delta="-1" ${
                        q <= 0 ? "disabled" : ""
                      } aria-label="Menos 1 ${escapeHtml(s.nome_produto)}">−</button>
                      <span>${q}</span>
                      <button type="button" data-sb-id="${s.produto_id}" data-sb-delta="1" ${
                        q >= maxSabor ? "disabled" : ""
                      } aria-label="Mais 1 ${escapeHtml(s.nome_produto)}">+</button>
                    </div>
                    <button type="button" class="pt-sabor-atalho" data-sb-id="${s.produto_id}" data-sb-delta="5" ${
                      q + 5 > maxSabor ? "disabled" : ""
                    }>+5</button>
                    <button type="button" class="pt-sabor-atalho" data-sb-id="${s.produto_id}" data-sb-delta="10" ${
                      q + 10 > maxSabor ? "disabled" : ""
                    }>+10</button>
                  </div>
                </div>
              `;
            })
            .join("");

          root.innerHTML = `
            <div class="pt-combo-progresso">
              <div class="pt-combo-progresso__topo">
                <strong>${soma} de ${totalNecessario} unidades</strong>
                <span style="color: ${faltam === 0 ? "var(--ok)" : "var(--terracota-escuro)"}; font-weight: 650">
                  ${faltam === 0 ? "Combo completo!" : `Faltam ${faltam} un.`}
                </span>
              </div>
              <div class="pt-combo-progresso__barra${faltam === 0 ? " is-completo" : ""}">
                <i style="width:${pct}%"></i>
              </div>
            </div>
            <div class="pt-sabor-lista" style="margin-top: 14px;">${listaHtml}</div>
          `;
        }

        root.addEventListener("click", (ev) => {
          const btn = ev.target.closest("[data-sb-id]");
          if (!btn) return;
          const pid = Number(btn.getAttribute("data-sb-id"));
          const delta = Number(btn.getAttribute("data-sb-delta"));
          const sabor = saboresDisponiveis.find((s) => s.produto_id === pid);
          if (!sabor) return;
          const faltam = totalNecessario - somaAtual();
          const maxPermitido = Math.min(sabor.disponivel_restante, (quantidades[pid] || 0) + faltam);
          quantidades[pid] = Math.max(0, Math.min(maxPermitido, (quantidades[pid] || 0) + delta));
          desenhar();
        });

        btnDistribuir.addEventListener("click", () => {
          saboresDisponiveis.forEach((s) => {
            quantidades[s.produto_id] = 0;
          });
          let restante = totalNecessario;
          let progrediu = true;
          while (restante > 0 && progrediu) {
            progrediu = false;
            const elegiveis = saboresDisponiveis.filter(
              (s) => quantidades[s.produto_id] < s.disponivel_restante
            );
            if (!elegiveis.length) break;
            const cota = Math.max(1, Math.floor(restante / elegiveis.length));
            for (const s of elegiveis) {
              if (restante <= 0) break;
              const cabe = s.disponivel_restante - quantidades[s.produto_id];
              const add = Math.min(cabe, cota, restante);
              if (add > 0) {
                quantidades[s.produto_id] += add;
                restante -= add;
                progrediu = true;
              }
            }
          }
          desenhar();
        });

        btnConfirmar.addEventListener("click", () => {
          if (somaAtual() !== totalNecessario) return;
          const escolhas = saboresDisponiveis
            .filter((s) => quantidades[s.produto_id] > 0)
            .map((s) => ({
              produto_id: s.produto_id,
              nome_produto: s.nome_produto,
              quantidade: quantidades[s.produto_id],
            }));

          if (existente) {
            existente.escolhas = escolhas;
          } else {
            estado.carrinhoCombos.push({
              uid: estado.proxComboUid++,
              combo_id: combo.id,
              nome: combo.nome,
              preco: combo.preco,
              quantidade_total: combo.quantidade,
              escolhas,
            });
          }

          estado.ultimoPedidoEnviado = null;
          fechar();
          renderizarNavbar();
          renderizarCardapio();
          renderizarResumoPedido();
          mostrarToast(`${combo.nome} adicionado ao seu pedido!`, "ok");
        });

        desenhar();
      },
    });
  }

  // ---------- Modal 2: Entrada de Pacotes ----------
  function abrirModalEntradaEstoque(preSelecionadoId) {
    const pacotes = estado.estoque.pacotes || [];
    if (!pacotes.length) {
      mostrarToast("Nenhuma opção de pacote cadastrada no banco.", "erro");
      return;
    }

    const opcoesHtml = pacotes
      .map(
        (p) => `
        <option value="${p.opcao_pacote_id}" ${
          Number(preSelecionadoId) === p.opcao_pacote_id ? "selected" : ""
        }>
          ${escapeHtml(p.nome_produto)} — Pacote ${p.unidades_por_pacote} un. (atual: ${p.quantidade_total})
        </option>`
      )
      .join("");

    abrirModal({
      titulo: "Entrada de pacotes no estoque",
      subtitulo: "Adiciona pacotes fechados ao saldo físico e registra no histórico de movimentações.",
      corpoHtml: `
        <div class="pt-campo">
          <label class="rotulo" for="m-ent-pacote">Opção de pacote</label>
          <select id="m-ent-pacote">${opcoesHtml}</select>
        </div>
        <div class="pt-campo">
          <label class="rotulo" for="m-ent-qtd">Quantidade de pacotes a adicionar</label>
          <input id="m-ent-qtd" type="number" min="1" step="1" value="5">
        </div>
        <div class="pt-campo">
          <label class="rotulo" for="m-ent-motivo">Motivo <span class="corpo-sm">(opcional)</span></label>
          <input id="m-ent-motivo" type="text" placeholder="Ex.: Reposição de produção da manhã">
        </div>
        <p class="pt-campo__erro" id="m-ent-erro"></p>
      `,
      rodapeHtml: `
        <button type="button" class="pt-botao pt-botao--contorno pt-botao--sm" id="m-ent-cancelar">Cancelar</button>
        <button type="button" class="pt-botao pt-botao--primario pt-botao--sm" id="m-ent-salvar">Registrar entrada</button>
      `,
      onMontar(corpo, rodape, fechar) {
        rodape.querySelector("#m-ent-cancelar").addEventListener("click", fechar);
        const btnSalvar = rodape.querySelector("#m-ent-salvar");
        const erroEl = corpo.querySelector("#m-ent-erro");

        btnSalvar.addEventListener("click", async () => {
          const opcao_pacote_id = Number(corpo.querySelector("#m-ent-pacote").value);
          const quantidade = Number(corpo.querySelector("#m-ent-qtd").value);
          const motivo = corpo.querySelector("#m-ent-motivo").value.trim();

          if (!Number.isInteger(quantidade) || quantidade <= 0) {
            erroEl.textContent = "Informe um número inteiro maior que zero.";
            return;
          }

          btnSalvar.disabled = true;
          erroEl.textContent = "";
          try {
            const res = await API.registrarEntradaEstoque({ opcao_pacote_id, quantidade, motivo });
            fechar();
            mostrarToast(
              `+${res.quantidade_adicionada} pacotes de ${res.nome_produto} adicionados ao estoque.`,
              "ok"
            );
            await carregarTudo(true);
          } catch (err) {
            erroEl.textContent = err.message || "Erro ao registrar entrada.";
            btnSalvar.disabled = false;
          }
        });
      },
    });
  }

  // ---------- Modal 3: Ajuste Manual de Estoque ----------
  function abrirModalAjusteEstoque(preSelecionadoId) {
    const pacotes = estado.estoque.pacotes || [];
    if (!pacotes.length) {
      mostrarToast("Nenhuma opção de pacote cadastrada no banco.", "erro");
      return;
    }

    const opcoesHtml = pacotes
      .map(
        (p) => `
        <option value="${p.opcao_pacote_id}" ${
          Number(preSelecionadoId) === p.opcao_pacote_id ? "selected" : ""
        }>
          ${escapeHtml(p.nome_produto)} (${p.unidades_por_pacote} un.) — Físico: ${p.quantidade_total} | Res.: ${p.quantidade_reservada}
        </option>`
      )
      .join("");

    abrirModal({
      titulo: "Ajuste manual de estoque",
      subtitulo: "Use valores positivos (+2) ou negativos (-1) com motivo obrigatório. Não pode ficar abaixo do reservado.",
      corpoHtml: `
        <div class="pt-campo">
          <label class="rotulo" for="m-aj-pacote">Opção de pacote</label>
          <select id="m-aj-pacote">${opcoesHtml}</select>
        </div>
        <div class="pt-campo">
          <label class="rotulo" for="m-aj-qtd">Variação (ex.: +3 ou -1)</label>
          <input id="m-aj-qtd" type="number" step="1" value="-1">
        </div>
        <div class="pt-campo">
          <label class="rotulo" for="m-aj-motivo">Motivo obrigatório</label>
          <input id="m-aj-motivo" type="text" placeholder="Ex.: Conferência de inventário / avaria">
        </div>
        <p class="pt-campo__erro" id="m-aj-erro"></p>
      `,
      rodapeHtml: `
        <button type="button" class="pt-botao pt-botao--contorno pt-botao--sm" id="m-aj-cancelar">Cancelar</button>
        <button type="button" class="pt-botao pt-botao--bordo pt-botao--sm" id="m-aj-salvar">Aplicar ajuste</button>
      `,
      onMontar(corpo, rodape, fechar) {
        rodape.querySelector("#m-aj-cancelar").addEventListener("click", fechar);
        const btnSalvar = rodape.querySelector("#m-aj-salvar");
        const erroEl = corpo.querySelector("#m-aj-erro");

        btnSalvar.addEventListener("click", async () => {
          const opcao_pacote_id = Number(corpo.querySelector("#m-aj-pacote").value);
          const quantidade = Number(corpo.querySelector("#m-aj-qtd").value);
          const motivo = corpo.querySelector("#m-aj-motivo").value.trim();

          if (!Number.isInteger(quantidade) || quantidade === 0) {
            erroEl.textContent = "Informe um número inteiro diferente de zero.";
            return;
          }
          if (!motivo) {
            erroEl.textContent = "Informe o motivo do ajuste.";
            return;
          }

          btnSalvar.disabled = true;
          erroEl.textContent = "";
          try {
            const res = await API.ajustarEstoque({ opcao_pacote_id, quantidade, motivo });
            fechar();
            mostrarToast(
              `Ajuste salvo para ${res.nome_produto}: saldo físico agora é ${res.quantidade_total}.`,
              "ok"
            );
            await carregarTudo(true);
          } catch (err) {
            erroEl.textContent = err.message || "Não foi possível aplicar o ajuste.";
            btnSalvar.disabled = false;
          }
        });
      },
    });
  }

  // ---------- Modal 4: Cancelar Pedido Já Aceito (com devolução opcional) ----------
  function abrirModalCancelarAceito(pedidoId) {
    const pedido = estado.pedidos.find((p) => p.id === Number(pedidoId));
    if (!pedido) return;

    const checksPacote = (pedido.itens_pacote || []).map(
      (it) => `
        <label class="pt-check-item">
          <input type="checkbox" name="ret-pacote" value="${it.id}" checked>
          <span>
            <strong>${it.quantidade_pacotes}× ${escapeHtml(it.nome_produto)}</strong>
            <span class="pt-tabela__sub">Devolver ${it.quantidade_pacotes} pacote(s) de ${it.unidades_por_pacote} un. ao estoque</span>
          </span>
        </label>`
    );

    const checksCombo = (pedido.itens_combo || []).map(
      (cb) => `
        <label class="pt-check-item">
          <input type="checkbox" name="ret-combo" value="${cb.id}">
          <span>
            <strong>1× ${escapeHtml(cb.nome_combo)} (${cb.quantidade_total} un.)</strong>
            <span class="pt-tabela__sub">Devolver unidades para fritura (marque só se ainda não foram fritas)</span>
          </span>
        </label>`
    );

    abrirModal({
      titulo: `Cancelar pedido #${pedido.id} (já aceito)`,
      subtitulo: "Marque os itens que ainda podem retornar ao estoque físico. Itens desmarcados permanecem baixados.",
      corpoHtml: `
        <div class="pt-check-lista">
          ${checksPacote.join("")}
          ${checksCombo.join("")}
        </div>
        <p class="pt-campo__erro" id="m-canc-erro"></p>
      `,
      rodapeHtml: `
        <button type="button" class="pt-botao pt-botao--contorno pt-botao--sm" id="m-canc-voltar">Voltar</button>
        <button type="button" class="pt-botao pt-botao--perigo pt-botao--sm" id="m-canc-confirmar">Confirmar cancelamento</button>
      `,
      onMontar(corpo, rodape, fechar) {
        rodape.querySelector("#m-canc-voltar").addEventListener("click", fechar);
        const btnConf = rodape.querySelector("#m-canc-confirmar");
        const erroEl = corpo.querySelector("#m-canc-erro");

        btnConf.addEventListener("click", async () => {
          const retornar_itens_pacote_ids = Array.from(
            corpo.querySelectorAll('input[name="ret-pacote"]:checked')
          ).map((el) => Number(el.value));
          const retornar_itens_combo_ids = Array.from(
            corpo.querySelectorAll('input[name="ret-combo"]:checked')
          ).map((el) => Number(el.value));

          btnConf.disabled = true;
          erroEl.textContent = "";
          try {
            await API.cancelarPedido(pedido.id, {
              retornar_itens_pacote_ids,
              retornar_itens_combo_ids,
            });
            fechar();
            mostrarToast(`Pedido #${pedido.id} cancelado e estoque atualizado.`, "ok");
            await carregarTudo(true);
          } catch (err) {
            erroEl.textContent = err.message || "Erro ao cancelar pedido.";
            btnConf.disabled = false;
          }
        });
      },
    });
  }

  // ---------- Modal 5: Configurar URL da API ----------
  function abrirModalConfigApi() {
    abrirModal({
      titulo: "Configurar endereço da API",
      subtitulo: "Use caso a API esteja rodando em outra porta (ex.: 8001) ou em outro computador da rede.",
      corpoHtml: `
        <div class="pt-campo">
          <label class="rotulo" for="m-api-url">URL base da API</label>
          <input id="m-api-url" type="url" value="${escapeHtml(API.getBaseUrl())}" placeholder="http://127.0.0.1:8000">
        </div>
        <p class="corpo-sm" style="color: var(--carvao-suave)">
          Deixe vazio para restaurar a detecção automática.
        </p>
        <p class="pt-campo__erro" id="m-api-erro"></p>
      `,
      rodapeHtml: `
        <button type="button" class="pt-botao pt-botao--contorno pt-botao--sm" id="m-api-cancelar">Cancelar</button>
        <button type="button" class="pt-botao pt-botao--laranja pt-botao--sm" id="m-api-salvar">Salvar e reconectar</button>
      `,
      onMontar(corpo, rodape, fechar) {
        rodape.querySelector("#m-api-cancelar").addEventListener("click", fechar);
        const erroEl = corpo.querySelector("#m-api-erro");
        rodape.querySelector("#m-api-salvar").addEventListener("click", async () => {
          const val = corpo.querySelector("#m-api-url").value;
          try {
            const nova = API.setBaseUrl(val);
            fechar();
            mostrarToast(`Conectando em ${nova}...`);
            await carregarTudo(false);
          } catch (err) {
            erroEl.textContent = err.message || "URL inválida.";
          }
        });
      },
    });
  }

  // ==================== EVENTOS ====================

  function configurarEventos() {
    // Navegação topo
    document.querySelectorAll("[data-nav]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const alvo = btn.getAttribute("data-nav");
        if (alvo === "loja") alternarVisao("loja");
        else alternarVisao("cliente", alvo);
      });
    });

    document.querySelector('[data-acao="ir-inicio"]').addEventListener("click", (ev) => {
      ev.preventDefault();
      alternarVisao("cliente", "inicio");
    });

    document.getElementById("btn-nav-cta").addEventListener("click", () => {
      if (estado.visao === "loja") alternarVisao("cliente", "cardapio");
      else alternarVisao("cliente", "pedido");
    });

    document.getElementById("btn-reconectar").addEventListener("click", () => carregarTudo(false));
    document.getElementById("btn-config-api-banner").addEventListener("click", abrirModalConfigApi);
    document.getElementById("btn-config-api-rodape").addEventListener("click", abrirModalConfigApi);
    document.getElementById("btn-rodape-loja").addEventListener("click", () => alternarVisao("loja"));
    document.getElementById("btn-atualizar-loja").addEventListener("click", async () => {
      const ok = await carregarTudo(true);
      if (ok) mostrarToast("Dados da loja atualizados.", "ok");
    });
    document.getElementById("btn-nova-entrada").addEventListener("click", () => abrirModalEntradaEstoque());
    document.getElementById("btn-novo-ajuste").addEventListener("click", () => abrirModalAjusteEstoque());

    // Delegação global de cliques
    document.addEventListener("click", (ev) => {
      const alvo = ev.target.closest("button");
      if (!alvo) return;

      const acao = alvo.getAttribute("data-acao");
      if (acao === "ir-cardapio") return alternarVisao("cliente", "cardapio");
      if (acao === "ir-pedido") return alternarVisao("cliente", "pedido");
      if (acao === "ir-loja") {
        estado.filtroPedidos = "aguardando aceite";
        return alternarVisao("loja");
      }
      if (acao === "novo-pedido") {
        estado.ultimoPedidoEnviado = null;
        renderizarResumoPedido();
        return alternarVisao("cliente", "cardapio");
      }

      if (alvo.id === "btn-enviar-pedido") return enviarPedido();

      const filtroCard = alvo.getAttribute("data-filtro-cardapio");
      if (filtroCard) {
        estado.filtroCardapio = filtroCard;
        return renderizarCardapio();
      }

      const pacoteId = alvo.getAttribute("data-pacote-delta");
      if (pacoteId) {
        return alterarPacoteCarrinho(Number(pacoteId), Number(alvo.getAttribute("data-delta")));
      }

      const abrirComboId = alvo.getAttribute("data-abrir-combo");
      if (abrirComboId) {
        return abrirModalCombo(Number(abrirComboId));
      }

      const editarComboUid = alvo.getAttribute("data-editar-combo");
      if (editarComboUid) {
        const combo = estado.carrinhoCombos.find((c) => c.uid === Number(editarComboUid));
        if (combo) abrirModalCombo(combo.combo_id, combo.uid);
        return;
      }

      const removerComboUid = alvo.getAttribute("data-remover-combo");
      if (removerComboUid) {
        estado.carrinhoCombos = estado.carrinhoCombos.filter(
          (c) => c.uid !== Number(removerComboUid)
        );
        renderizarNavbar();
        renderizarCardapio();
        renderizarResumoPedido();
        return;
      }

      const filtroPed = alvo.getAttribute("data-filtro-pedido");
      if (filtroPed) {
        estado.filtroPedidos = filtroPed;
        return renderizarPedidosLoja();
      }

      const aceitarId = alvo.getAttribute("data-aceitar-pedido");
      if (aceitarId) return aceitarPedidoLoja(Number(aceitarId));

      const recusarId = alvo.getAttribute("data-recusar-pedido");
      if (recusarId) return recusarPedidoPendente(Number(recusarId));

      const cancelarAceitoId = alvo.getAttribute("data-cancelar-aceito");
      if (cancelarAceitoId) return abrirModalCancelarAceito(Number(cancelarAceitoId));

      const abaEst = alvo.getAttribute("data-aba-estoque");
      if (abaEst) {
        estado.abaEstoque = abaEst;
        return renderizarEstoqueLoja();
      }

      const entId = alvo.getAttribute("data-abrir-entrada");
      if (entId) return abrirModalEntradaEstoque(Number(entId));

      const ajId = alvo.getAttribute("data-abrir-ajuste");
      if (ajId) return abrirModalAjusteEstoque(Number(ajId));

      const abrirPctId = alvo.getAttribute("data-abrir-pacote");
      if (abrirPctId) return abrirPacoteParaFritura(Number(abrirPctId));
    });

    // Eventos do formulário do cliente
    const formEl = document.getElementById("form-pedido");
    formEl.addEventListener("change", (ev) => {
      const target = ev.target;
      if (target.name === "modo") {
        estado.form.modo = target.value;
        estado.errosForm = {};
        atualizarVisibilidadeEntrega();
        renderizarErrosFormulario();
        renderizarResumoPedido();
      } else if (target.name === "pagamento") {
        estado.form.pagamento = target.value;
        atualizarVisibilidadeEntrega();
      }
    });

    formEl.addEventListener("input", (ev) => {
      const target = ev.target;
      if (!target.name || !(target.name in estado.form)) return;
      if (target.name === "telefone") {
        target.value = formatarTelefone(target.value);
      }
      estado.form[target.name] = target.value;
      if (estado.errosForm[target.name]) {
        delete estado.errosForm[target.name];
        renderizarErrosFormulario();
      }
    });

    formEl.addEventListener("submit", (ev) => {
      ev.preventDefault();
      enviarPedido();
    });

    // Modal fechar por botão, backdrop ou Esc
    document.getElementById("modal-fechar").addEventListener("click", fecharModal);
    document.getElementById("modal-backdrop").addEventListener("click", (ev) => {
      if (ev.target.id === "modal-backdrop") fecharModal();
    });
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") fecharModal();
    });
  }

  // ==================== BOOT ====================

  document.addEventListener("DOMContentLoaded", () => {
    atualizarVisibilidadeEntrega();
    configurarEventos();
    carregarTudo(false);
  });

  global.addEventListener("pedetasty:recarregar", (ev) => {
    const detalhe = (ev && ev.detail) || {};
    if (detalhe.limparCarrinho) {
      estado.carrinhoPacotes = {};
      estado.carrinhoCombos = [];
      estado.ultimoPedidoEnviado = null;
    }
    carregarTudo(true).then(() => {
      if (detalhe.mensagem) {
        mostrarToast(detalhe.mensagem, detalhe.tipo || "ok");
      }
    });
  });
})(window);
