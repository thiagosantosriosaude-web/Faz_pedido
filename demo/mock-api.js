/**
 * Adaptador mockado em memória com o mesmo contrato de frontend/api.js.
 * Simula integralmente o fluxo PedeTasty (cardápio, combos montáveis,
 * pedido -> reserva -> aceite com baixa física / recusa com liberação,
 * devolução parcial, entrada, ajuste, abertura de pacote e movimentações)
 * sem precisar de Python ou MySQL.
 */
(function (global) {
  "use strict";

  const ASSET_PREFIX = "../frontend/";

  class ApiError extends Error {
    constructor(message, status, detail) {
      super(message);
      this.name = "ApiError";
      this.status = status || 0;
      this.detail = detail || null;
    }
  }

  function clonar(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function agoraIso(offsetMinutos) {
    const dt = new Date(Date.now() + (offsetMinutos || 0) * 60000);
    return dt.toISOString();
  }

  // ==================== OBSERVAÇÃO ESTRUTURADA ====================

  const ROTULOS_PAGAMENTO = {
    pix: "Pix",
    cartao: "Cartão",
    dinheiro: "Dinheiro",
  };

  function limparCampoObs(valor) {
    return String(valor || "")
      .replace(/[\r\n|]+/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  function montarObservacao(dados) {
    const partes = [];
    const nome = limparCampoObs(dados.nome);
    const telefone = limparCampoObs(dados.telefone);
    const modo = dados.modo === "retirada" ? "Retirada na loja" : "Entrega";
    const pagamento =
      ROTULOS_PAGAMENTO[dados.pagamento] || limparCampoObs(dados.pagamento) || "Pix";
    const rua = limparCampoObs(dados.rua);
    const bairro = limparCampoObs(dados.bairro);
    const complemento = limparCampoObs(dados.complemento);
    const obs = limparCampoObs(dados.obs);

    if (nome) partes.push(`Cliente: ${nome}`);
    if (telefone) partes.push(`Tel: ${telefone}`);
    if (dados.modo === "entrega") {
      const end = [rua, bairro, complemento].filter(Boolean).join(", ");
      partes.push(end ? `Entrega: ${end}` : "Entrega");
    } else {
      partes.push(`Modalidade: ${modo}`);
    }
    partes.push(`Pagto: ${pagamento}`);
    if (obs) partes.push(`Obs: ${obs}`);

    let resultado = partes.join(" | ");
    if (resultado.length > 500) {
      resultado = resultado.slice(0, 497).trimEnd() + "...";
    }
    return resultado;
  }

  function lerObservacao(texto) {
    const bruto = String(texto || "").trim();
    const info = {
      nome: "",
      telefone: "",
      modo: "",
      endereco: "",
      pagamento: "",
      obs: "",
      textoBruto: bruto,
    };
    if (!bruto) return info;

    const segmentos = bruto
      .split("|")
      .map((s) => s.trim())
      .filter(Boolean);
    const extras = [];

    segmentos.forEach((seg) => {
      const idx = seg.indexOf(":");
      if (idx === -1) {
        extras.push(seg);
        return;
      }
      const chave = seg.slice(0, idx).trim().toLowerCase();
      const valor = seg.slice(idx + 1).trim();
      if (chave === "cliente") info.nome = valor;
      else if (chave === "tel" || chave === "telefone" || chave === "whatsapp") {
        info.telefone = valor;
      } else if (chave === "entrega") {
        info.modo = "Entrega";
        info.endereco = valor;
      } else if (chave === "modalidade") {
        info.modo = valor;
      } else if (chave === "pagto" || chave === "pagamento") {
        info.pagamento = valor;
      } else if (chave === "obs" || chave === "observacao" || chave === "observação") {
        info.obs = valor;
      } else {
        extras.push(seg);
      }
    });

    if (!info.obs && extras.length) {
      info.obs = extras.join(" · ");
    }
    return info;
  }

  // ==================== FOTOS DE PRODUTOS ====================

  function normalizarTexto(texto) {
    return String(texto || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  }

  const MAPA_FOTOS_PRODUTO = [
    [["coxinha"], `${ASSET_PREFIX}assets/coxinha.jpg`],
    [["kibe", "quibe"], `${ASSET_PREFIX}assets/kibe.jpg`],
    [["bolinha", "queijo"], `${ASSET_PREFIX}assets/bolinha.jpg`],
    [["pastel"], `${ASSET_PREFIX}assets/pastel.jpg`],
    [["esfiha", "esfirra"], `${ASSET_PREFIX}assets/esfiha.jpg`],
    [["empada", "empadinha"], `${ASSET_PREFIX}assets/empada.jpg`],
    [["enroladinho", "salsicha"], `${ASSET_PREFIX}assets/enroladinho.jpg`],
    [["folhado", "croissant", "joelho"], `${ASSET_PREFIX}assets/folhado.jpg`],
    [
      ["refrigerante", "refri", "coca", "guarana", "suco", "bebida", "agua"],
      `${ASSET_PREFIX}assets/bebida.jpg`,
    ],
  ];

  function resolverFotoProduto(nome, categoria, quantidadeCombo) {
    const n = normalizarTexto(nome);
    const c = normalizarTexto(categoria);

    if (c === "combo" || n.includes("combo") || n.includes("cento") || n.includes("festa")) {
      const qtd = Number(quantidadeCombo) || 0;
      if (n.includes("100") || (n.includes("cento") && !n.includes("meio")) || qtd >= 80) {
        return `${ASSET_PREFIX}assets/cento-misto.jpg`;
      }
      if (n.includes("50") || n.includes("meio") || qtd >= 40) {
        return `${ASSET_PREFIX}assets/meio-cento.jpg`;
      }
      if (n.includes("25") || n.includes("20") || qtd >= 18) {
        return `${ASSET_PREFIX}assets/combo-25.jpg`;
      }
      return `${ASSET_PREFIX}assets/combo-12.jpg`;
    }

    for (let i = 0; i < MAPA_FOTOS_PRODUTO.length; i++) {
      const [termos, caminho] = MAPA_FOTOS_PRODUTO[i];
      if (termos.some((t) => n.includes(t))) {
        return caminho;
      }
    }

    if (c.includes("bebida")) {
      return `${ASSET_PREFIX}assets/bebida.jpg`;
    }
    return null;
  }

  // ==================== ESTADO EM MEMÓRIA ====================

  let db = null;

  function criarEstadoInicial() {
    const categorias = [
      { id: 1, nome: "Fritos", descricao: "Salgados fritos crocantes", ativo: true },
      { id: 2, nome: "Assados", descricao: "Salgados assados na hora", ativo: true },
      { id: 3, nome: "Bebidas", descricao: "Refrigerantes gelados", ativo: true },
    ];

    const produtos = [
      {
        id: 1,
        nome: "Coxinha de Frango",
        descricao: "Massa macia com frango desfiado e temperado.",
        ativo: true,
        categoria_id: 1,
        categoria_nome: "Fritos",
        categoria_ativo: true,
        para_fritura: true,
        disponivel_para_venda: true,
      },
      {
        id: 2,
        nome: "Kibe",
        descricao: "Trigo e carne bovina temperada com hortelã.",
        ativo: true,
        categoria_id: 1,
        categoria_nome: "Fritos",
        categoria_ativo: true,
        para_fritura: true,
        disponivel_para_venda: true,
      },
      {
        id: 3,
        nome: "Bolinha de Queijo",
        descricao: "Queijo derretido por dentro, crocante por fora.",
        ativo: true,
        categoria_id: 1,
        categoria_nome: "Fritos",
        categoria_ativo: true,
        para_fritura: true,
        disponivel_para_venda: true,
      },
      {
        id: 4,
        nome: "Pastel de Carne",
        descricao: "Massa fina e sequinha com carne moída refogada.",
        ativo: true,
        categoria_id: 1,
        categoria_nome: "Fritos",
        categoria_ativo: true,
        para_fritura: true,
        disponivel_para_venda: true,
      },
      {
        id: 5,
        nome: "Esfiha de Carne",
        descricao: "Esfiha aberta com carne temperada e tomate.",
        ativo: true,
        categoria_id: 2,
        categoria_nome: "Assados",
        categoria_ativo: true,
        para_fritura: false,
        disponivel_para_venda: true,
      },
      {
        id: 6,
        nome: "Enroladinho de Salsicha",
        descricao: "Massa fofa assada com salsicha e gergelim.",
        ativo: true,
        categoria_id: 2,
        categoria_nome: "Assados",
        categoria_ativo: true,
        para_fritura: false,
        disponivel_para_venda: true,
      },
      {
        id: 7,
        nome: "Empada de Frango",
        descricao: "Massa amanteigada e recheio cremoso de frango.",
        ativo: true,
        categoria_id: 2,
        categoria_nome: "Assados",
        categoria_ativo: true,
        para_fritura: false,
        disponivel_para_venda: true,
      },
      {
        id: 8,
        nome: "Folhado de Queijo e Presunto",
        descricao: "Massa folhada dourada com queijo e presunto.",
        ativo: true,
        categoria_id: 2,
        categoria_nome: "Assados",
        categoria_ativo: true,
        para_fritura: false,
        disponivel_para_venda: true,
      },
      {
        id: 9,
        nome: "Refrigerante",
        descricao: "Pack gelado com latas de 350 ml (cola e guaraná).",
        ativo: true,
        categoria_id: 3,
        categoria_nome: "Bebidas",
        categoria_ativo: true,
        para_fritura: false,
        disponivel_para_venda: true,
      },
    ];

    const opcoes = [
      {
        id: 1,
        produto_id: 1,
        nome_produto: "Coxinha de Frango",
        descricao_produto: "Massa macia com frango desfiado e temperado.",
        categoria_id: 1,
        categoria_nome: "Fritos",
        unidades_por_pacote: 25,
        preco: 22.5,
        ativo: true,
        disponivel_para_venda: true,
        estoque_total: 7,
        estoque_reservado: 2,
      },
      {
        id: 2,
        produto_id: 2,
        nome_produto: "Kibe",
        descricao_produto: "Trigo e carne bovina temperada com hortelã.",
        categoria_id: 1,
        categoria_nome: "Fritos",
        unidades_por_pacote: 25,
        preco: 25.0,
        ativo: true,
        disponivel_para_venda: true,
        estoque_total: 5,
        estoque_reservado: 1,
      },
      {
        id: 3,
        produto_id: 3,
        nome_produto: "Bolinha de Queijo",
        descricao_produto: "Queijo derretido por dentro, crocante por fora.",
        categoria_id: 1,
        categoria_nome: "Fritos",
        unidades_por_pacote: 25,
        preco: 21.0,
        ativo: true,
        disponivel_para_venda: true,
        estoque_total: 5,
        estoque_reservado: 0,
      },
      {
        id: 4,
        produto_id: 4,
        nome_produto: "Pastel de Carne",
        descricao_produto: "Massa fina e sequinha com carne moída refogada.",
        categoria_id: 1,
        categoria_nome: "Fritos",
        unidades_por_pacote: 20,
        preco: 26.0,
        ativo: true,
        disponivel_para_venda: true,
        estoque_total: 0,
        estoque_reservado: 0,
      },
      {
        id: 5,
        produto_id: 5,
        nome_produto: "Esfiha de Carne",
        descricao_produto: "Esfiha aberta com carne temperada e tomate.",
        categoria_id: 2,
        categoria_nome: "Assados",
        unidades_por_pacote: 20,
        preco: 28.0,
        ativo: true,
        disponivel_para_venda: true,
        estoque_total: 5,
        estoque_reservado: 0,
      },
      {
        id: 6,
        produto_id: 6,
        nome_produto: "Enroladinho de Salsicha",
        descricao_produto: "Massa fofa assada com salsicha e gergelim.",
        categoria_id: 2,
        categoria_nome: "Assados",
        unidades_por_pacote: 20,
        preco: 24.0,
        ativo: true,
        disponivel_para_venda: true,
        estoque_total: 2,
        estoque_reservado: 0,
      },
      {
        id: 7,
        produto_id: 7,
        nome_produto: "Empada de Frango",
        descricao_produto: "Massa amanteigada e recheio cremoso de frango.",
        categoria_id: 2,
        categoria_nome: "Assados",
        unidades_por_pacote: 15,
        preco: 29.0,
        ativo: true,
        disponivel_para_venda: true,
        estoque_total: 4,
        estoque_reservado: 0,
      },
      {
        id: 8,
        produto_id: 8,
        nome_produto: "Folhado de Queijo e Presunto",
        descricao_produto: "Massa folhada dourada com queijo e presunto.",
        categoria_id: 2,
        categoria_nome: "Assados",
        unidades_por_pacote: 15,
        preco: 32.0,
        ativo: true,
        disponivel_para_venda: true,
        estoque_total: 1,
        estoque_reservado: 0,
      },
      {
        id: 9,
        produto_id: 9,
        nome_produto: "Refrigerante",
        descricao_produto: "Pack gelado com latas de 350 ml (cola e guaraná).",
        categoria_id: 3,
        categoria_nome: "Bebidas",
        unidades_por_pacote: 6,
        preco: 28.0,
        ativo: true,
        disponivel_para_venda: true,
        estoque_total: 5,
        estoque_reservado: 0,
      },
    ];

    const unidades = [
      {
        produto_id: 1,
        nome_produto: "Coxinha de Frango",
        categoria_id: 1,
        categoria_nome: "Fritos",
        ativo: true,
        disponivel_para_venda: true,
        quantidade_total: 60,
        quantidade_reservada: 0,
      },
      {
        produto_id: 2,
        nome_produto: "Kibe",
        categoria_id: 1,
        categoria_nome: "Fritos",
        ativo: true,
        disponivel_para_venda: true,
        quantidade_total: 45,
        quantidade_reservada: 0,
      },
      {
        produto_id: 3,
        nome_produto: "Bolinha de Queijo",
        categoria_id: 1,
        categoria_nome: "Fritos",
        ativo: true,
        disponivel_para_venda: true,
        quantidade_total: 50,
        quantidade_reservada: 0,
      },
      {
        produto_id: 4,
        nome_produto: "Pastel de Carne",
        categoria_id: 1,
        categoria_nome: "Fritos",
        ativo: true,
        disponivel_para_venda: true,
        quantidade_total: 30,
        quantidade_reservada: 0,
      },
    ];

    const combos = [
      {
        id: 1,
        nome: "Combo Festa 100",
        quantidade: 100,
        preco: 85.0,
        descricao: "Monte seu cento escolhendo 100 salgados para fritura.",
        ativo: true,
      },
      {
        id: 2,
        nome: "Combo Festa 50",
        quantidade: 50,
        preco: 45.0,
        descricao: "Escolha 50 salgados variados entre os sabores para fritura.",
        ativo: true,
      },
      {
        id: 3,
        nome: "Combo 25 Variados",
        quantidade: 25,
        preco: 24.0,
        descricao: "Ideal para dividir no lanche — escolha 25 salgados fritos.",
        ativo: true,
      },
      {
        id: 4,
        nome: "Combo 12 Lanche",
        quantidade: 12,
        preco: 13.5,
        descricao: "Porção na medida certa com 12 salgados à sua escolha.",
        ativo: true,
      },
    ];

    const pedidos = [
      {
        id: 101,
        data_hora: agoraIso(-6),
        situacao: "aguardando aceite",
        valor_total: 70.0,
        observacao:
          "Cliente: Ana Exemplo | Tel: (21) 99888-1122 | Entrega: Rua das Palmeiras, 45, Centro | Pagto: Pix | Obs: Bem quentinho",
        itens_pacote: [
          {
            id: 1001,
            opcao_pacote_id: 1,
            nome_produto: "Coxinha de Frango",
            unidades_por_pacote: 25,
            quantidade_pacotes: 2,
            preco_unitario: 22.5,
            subtotal: 45.0,
            reserva_situacao: "ativa",
          },
          {
            id: 1002,
            opcao_pacote_id: 2,
            nome_produto: "Kibe",
            unidades_por_pacote: 25,
            quantidade_pacotes: 1,
            preco_unitario: 25.0,
            subtotal: 25.0,
            reserva_situacao: "ativa",
          },
        ],
        itens_combo: [],
      },
      {
        id: 100,
        data_hora: agoraIso(-38),
        situacao: "aceito",
        valor_total: 45.0,
        observacao:
          "Cliente: Carlos Mendes | Tel: (21) 99777-3344 | Modalidade: Retirada na loja | Pagto: Cartão",
        itens_pacote: [],
        itens_combo: [
          {
            id: 2001,
            combo_id: 2,
            nome_combo: "Combo Festa 50",
            quantidade_total: 50,
            preco: 45.0,
            escolhas: [
              {
                id: 3001,
                produto_id: 1,
                nome_produto: "Coxinha de Frango",
                quantidade: 25,
                reserva_situacao: "confirmada",
              },
              {
                id: 3002,
                produto_id: 3,
                nome_produto: "Bolinha de Queijo",
                quantidade: 25,
                reserva_situacao: "confirmada",
              },
            ],
          },
        ],
      },
    ];

    const movimentacoes = [
      {
        id: 2,
        data_hora: agoraIso(-35),
        tipo: "saida_venda_unidades",
        produto_id: 1,
        nome_produto: "Coxinha de Frango",
        opcao_pacote_id: null,
        variacao_pacotes: 0,
        variacao_unidades: -25,
        motivo: "Aceite do pedido #100 (Combo Festa 50)",
        pedido_id: 100,
      },
      {
        id: 1,
        data_hora: agoraIso(-120),
        tipo: "entrada_pacotes",
        produto_id: 1,
        nome_produto: "Coxinha de Frango",
        opcao_pacote_id: 1,
        variacao_pacotes: 7,
        variacao_unidades: 0,
        motivo: "Produção inicial do dia",
        pedido_id: null,
      },
    ];

    return {
      categorias,
      produtos,
      opcoes,
      unidades,
      combos,
      pedidos,
      movimentacoes,
      proxPedidoId: 102,
      proxItemId: 1010,
      proxComboItemId: 2010,
      proxEscolhaId: 3010,
      proxMovId: 3,
    };
  }

  function resetarDb() {
    db = criarEstadoInicial();
  }

  resetarDb();

  // ==================== HELPERS INTERNOS ====================

  function formatarOpcao(op) {
    const disp = Math.max(0, op.estoque_total - op.estoque_reservado);
    return {
      ...op,
      estoque_disponivel: disp,
      disponivel: op.disponivel_para_venda && disp > 0,
    };
  }

  function formatarUnidade(u) {
    return {
      ...u,
      quantidade_disponivel: Math.max(0, u.quantidade_total - u.quantidade_reservada),
    };
  }

  function registrarMov({ tipo, produto_id, nome_produto, opcao_pacote_id, variacao_pacotes, variacao_unidades, motivo, pedido_id }) {
    db.movimentacoes.unshift({
      id: db.proxMovId++,
      data_hora: agoraIso(0),
      tipo,
      produto_id: produto_id || null,
      nome_produto: nome_produto || null,
      opcao_pacote_id: opcao_pacote_id || null,
      variacao_pacotes: variacao_pacotes || 0,
      variacao_unidades: variacao_unidades || 0,
      motivo: motivo || "",
      pedido_id: pedido_id || null,
    });
  }

  function encontrarOpcao(id) {
    const op = db.opcoes.find((o) => o.id === Number(id));
    if (!op) throw new ApiError(`Opção de pacote ${id} não encontrada`, 404);
    return op;
  }

  function encontrarUnidade(produtoId) {
    return db.unidades.find((u) => u.produto_id === Number(produtoId)) || null;
  }

  function atrasar(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms || 120));
  }

  // ==================== API MOCKADA ====================

  const api = {
    ApiError,
    getBaseUrl: () => "demo://memoria-local",
    setBaseUrl: () => "demo://memoria-local",
    montarObservacao,
    lerObservacao,
    resolverFotoProduto,

    async verificarSaude() {
      await atrasar(60);
      return {
        status: "ok",
        api: "online",
        banco: {
          conectado: true,
          nome: "demo (dados mockados)",
          tabelas_ok: true,
          total_tabelas: 13,
          pendencias: [],
          erro: null,
        },
      };
    },

    async obterCardapio(opts) {
      await atrasar(80);
      const somenteAtivos = !opts || opts.somenteAtivos !== false;
      return clonar({
        categorias: db.categorias.filter((c) => !somenteAtivos || c.ativo),
        produtos: db.produtos.filter((p) => !somenteAtivos || p.disponivel_para_venda),
        opcoes_pacote: db.opcoes
          .filter((o) => !somenteAtivos || o.disponivel_para_venda)
          .map(formatarOpcao),
        combos: db.combos.filter((c) => !somenteAtivos || c.ativo),
      });
    },

    async listarOpcoesPacote() {
      await atrasar(60);
      return clonar(db.opcoes.map(formatarOpcao));
    },

    async listarCombos() {
      await atrasar(60);
      return clonar(db.combos);
    },

    async consultarEstoque() {
      await atrasar(60);
      return clonar({
        pacotes: db.opcoes.map((o) => {
          const f = formatarOpcao(o);
          return {
            opcao_pacote_id: f.id,
            produto_id: f.produto_id,
            nome_produto: f.nome_produto,
            categoria_id: f.categoria_id,
            categoria_nome: f.categoria_nome,
            unidades_por_pacote: f.unidades_por_pacote,
            preco: f.preco,
            ativo: f.ativo,
            disponivel_para_venda: f.disponivel_para_venda,
            quantidade_total: f.estoque_total,
            quantidade_reservada: f.estoque_reservado,
            quantidade_disponivel: f.estoque_disponivel,
          };
        }),
        unidades_fritura: db.unidades.map(formatarUnidade),
      });
    },

    async criarPedido(payload) {
      await atrasar(180);
      const itensPacoteReq = (payload && payload.itens_pacote) || [];
      const itensComboReq = (payload && payload.itens_combo) || [];

      if (!itensPacoteReq.length && !itensComboReq.length) {
        throw new ApiError("O pedido precisa ter pelo menos um item", 422);
      }

      // Valida pacotes
      const necPacotes = {};
      itensPacoteReq.forEach((it) => {
        const op = encontrarOpcao(it.opcao_pacote_id);
        if (!op.disponivel_para_venda) {
          throw new ApiError("O produto ou a opção de pacote está desativado", 409);
        }
        necPacotes[op.id] = (necPacotes[op.id] || 0) + Number(it.quantidade);
      });

      Object.entries(necPacotes).forEach(([opId, qtd]) => {
        const op = encontrarOpcao(opId);
        const disp = op.estoque_total - op.estoque_reservado;
        if (qtd > disp) {
          throw new ApiError(
            `Pacotes disponíveis insuficientes para ${op.nome_produto} (disponível: ${disp}).`,
            409
          );
        }
      });

      // Valida combos
      const necUnidades = {};
      const combosValidados = itensComboReq.map((cbReq) => {
        const combo = db.combos.find((c) => c.id === Number(cbReq.combo_id));
        if (!combo || !combo.ativo) {
          throw new ApiError(`Combo ${cbReq.combo_id} não encontrado ou inativo`, 404);
        }
        const soma = (cbReq.escolhas || []).reduce((s, e) => s + Number(e.quantidade), 0);
        if (soma !== combo.quantidade) {
          throw new ApiError(
            `${combo.nome} exige exatamente ${combo.quantidade} unidades escolhidas.`,
            400
          );
        }
        cbReq.escolhas.forEach((esc) => {
          necUnidades[esc.produto_id] = (necUnidades[esc.produto_id] || 0) + Number(esc.quantidade);
        });
        return { combo, escolhas: cbReq.escolhas };
      });

      Object.entries(necUnidades).forEach(([prodId, qtd]) => {
        const un = encontrarUnidade(prodId);
        const disp = un ? un.quantidade_total - un.quantidade_reservada : 0;
        if (qtd > disp) {
          throw new ApiError(
            `Unidades para fritura insuficientes para ${un ? un.nome_produto : "produto #" + prodId}.`,
            409
          );
        }
      });

      // Aplica reservas (sem descontar estoque físico ainda!)
      Object.entries(necPacotes).forEach(([opId, qtd]) => {
        encontrarOpcao(opId).estoque_reservado += qtd;
      });
      Object.entries(necUnidades).forEach(([prodId, qtd]) => {
        encontrarUnidade(prodId).quantidade_reservada += qtd;
      });

      let valorTotal = 0;
      const itens_pacote = itensPacoteReq.map((it) => {
        const op = encontrarOpcao(it.opcao_pacote_id);
        const subtotal = Number((op.preco * it.quantidade).toFixed(2));
        valorTotal += subtotal;
        return {
          id: db.proxItemId++,
          opcao_pacote_id: op.id,
          nome_produto: op.nome_produto,
          unidades_por_pacote: op.unidades_por_pacote,
          quantidade_pacotes: Number(it.quantidade),
          preco_unitario: op.preco,
          subtotal,
          reserva_situacao: "ativa",
        };
      });

      const itens_combo = combosValidados.map(({ combo, escolhas }) => {
        valorTotal += combo.preco;
        return {
          id: db.proxComboItemId++,
          combo_id: combo.id,
          nome_combo: combo.nome,
          quantidade_total: combo.quantidade,
          preco: combo.preco,
          escolhas: escolhas.map((e) => {
            const prod = db.produtos.find((p) => p.id === Number(e.produto_id));
            return {
              id: db.proxEscolhaId++,
              produto_id: Number(e.produto_id),
              nome_produto: prod ? prod.nome : `Produto #${e.produto_id}`,
              quantidade: Number(e.quantidade),
              reserva_situacao: "ativa",
            };
          }),
        };
      });

      const pedido = {
        id: db.proxPedidoId++,
        data_hora: agoraIso(0),
        situacao: "aguardando aceite",
        valor_total: Number(valorTotal.toFixed(2)),
        observacao: String((payload && payload.observacao) || "").trim(),
        itens_pacote,
        itens_combo,
      };

      db.pedidos.unshift(pedido);
      return clonar(pedido);
    },

    async listarPedidos(opts) {
      await atrasar(60);
      const sit = opts && opts.situacao;
      const lista = sit ? db.pedidos.filter((p) => p.situacao === sit) : db.pedidos;
      return clonar(lista);
    },

    async consultarPedido(id) {
      await atrasar(40);
      const ped = db.pedidos.find((p) => p.id === Number(id));
      if (!ped) throw new ApiError(`Pedido ${id} não encontrado`, 404);
      return clonar(ped);
    },

    async aceitarPedido(id) {
      await atrasar(140);
      const ped = db.pedidos.find((p) => p.id === Number(id));
      if (!ped) throw new ApiError(`Pedido ${id} não encontrado`, 404);
      if (ped.situacao !== "aguardando aceite") {
        throw new ApiError("O pedido não está aguardando aceite", 409);
      }

      ped.itens_pacote.forEach((it) => {
        const op = encontrarOpcao(it.opcao_pacote_id);
        op.estoque_reservado = Math.max(0, op.estoque_reservado - it.quantidade_pacotes);
        op.estoque_total = Math.max(0, op.estoque_total - it.quantidade_pacotes);
        it.reserva_situacao = "confirmada";
        registrarMov({
          tipo: "saida_venda_pacotes",
          produto_id: op.produto_id,
          nome_produto: op.nome_produto,
          opcao_pacote_id: op.id,
          variacao_pacotes: -it.quantidade_pacotes,
          motivo: `Aceite do pedido #${ped.id}`,
          pedido_id: ped.id,
        });
      });

      ped.itens_combo.forEach((cb) => {
        cb.escolhas.forEach((esc) => {
          const un = encontrarUnidade(esc.produto_id);
          if (un) {
            un.quantidade_reservada = Math.max(0, un.quantidade_reservada - esc.quantidade);
            un.quantidade_total = Math.max(0, un.quantidade_total - esc.quantidade);
          }
          esc.reserva_situacao = "confirmada";
          registrarMov({
            tipo: "saida_venda_unidades",
            produto_id: esc.produto_id,
            nome_produto: esc.nome_produto,
            variacao_unidades: -esc.quantidade,
            motivo: `Aceite do pedido #${ped.id} (${cb.nome_combo})`,
            pedido_id: ped.id,
          });
        });
      });

      ped.situacao = "aceito";
      return clonar(ped);
    },

    async cancelarPedido(id, payload) {
      await atrasar(140);
      const ped = db.pedidos.find((p) => p.id === Number(id));
      if (!ped) throw new ApiError(`Pedido ${id} não encontrado`, 404);
      if (ped.situacao === "cancelado") {
        throw new ApiError("O pedido já está cancelado", 409);
      }

      if (ped.situacao === "aguardando aceite") {
        ped.itens_pacote.forEach((it) => {
          const op = encontrarOpcao(it.opcao_pacote_id);
          op.estoque_reservado = Math.max(0, op.estoque_reservado - it.quantidade_pacotes);
          it.reserva_situacao = "liberada";
        });
        ped.itens_combo.forEach((cb) => {
          cb.escolhas.forEach((esc) => {
            const un = encontrarUnidade(esc.produto_id);
            if (un) {
              un.quantidade_reservada = Math.max(0, un.quantidade_reservada - esc.quantidade);
            }
            esc.reserva_situacao = "liberada";
          });
        });
        ped.situacao = "cancelado";
        return clonar(ped);
      }

      // Cancelamento de pedido já aceito com devolução seletiva
      const retPacIds = (payload && payload.retornar_itens_pacote_ids) || [];
      const retComboIds = (payload && payload.retornar_itens_combo_ids) || [];

      retPacIds.forEach((itemId) => {
        const it = ped.itens_pacote.find((x) => x.id === Number(itemId));
        if (!it) throw new ApiError(`Item de pacote ${itemId} não pertence ao pedido`, 400);
        const op = encontrarOpcao(it.opcao_pacote_id);
        op.estoque_total += it.quantidade_pacotes;
        registrarMov({
          tipo: "devolucao_pacotes",
          produto_id: op.produto_id,
          nome_produto: op.nome_produto,
          opcao_pacote_id: op.id,
          variacao_pacotes: it.quantidade_pacotes,
          motivo: `Devolução no cancelamento do pedido #${ped.id}`,
          pedido_id: ped.id,
        });
      });

      retComboIds.forEach((comboItemId) => {
        const cb = ped.itens_combo.find((x) => x.id === Number(comboItemId));
        if (!cb) throw new ApiError(`Item de combo ${comboItemId} não pertence ao pedido`, 400);
        cb.escolhas.forEach((esc) => {
          const un = encontrarUnidade(esc.produto_id);
          if (un) un.quantidade_total += esc.quantidade;
          registrarMov({
            tipo: "devolucao_unidades",
            produto_id: esc.produto_id,
            nome_produto: esc.nome_produto,
            variacao_unidades: esc.quantidade,
            motivo: `Devolução no cancelamento do pedido #${ped.id}`,
            pedido_id: ped.id,
          });
        });
      });

      ped.situacao = "cancelado";
      return clonar(ped);
    },

    async registrarEntradaEstoque({ opcao_pacote_id, quantidade, motivo }) {
      await atrasar(100);
      const op = encontrarOpcao(opcao_pacote_id);
      const qtd = Number(quantidade);
      if (!Number.isInteger(qtd) || qtd <= 0) {
        throw new ApiError("Quantidade deve ser um inteiro positivo", 400);
      }
      op.estoque_total += qtd;
      const motivoFinal = String(motivo || "").trim() || "Entrada de pacotes";
      registrarMov({
        tipo: "entrada_pacotes",
        produto_id: op.produto_id,
        nome_produto: op.nome_produto,
        opcao_pacote_id: op.id,
        variacao_pacotes: qtd,
        motivo: motivoFinal,
      });
      return clonar({
        opcao_pacote_id: op.id,
        produto_id: op.produto_id,
        nome_produto: op.nome_produto,
        unidades_por_pacote: op.unidades_por_pacote,
        quantidade_adicionada: qtd,
        quantidade_total: op.estoque_total,
        quantidade_reservada: op.estoque_reservado,
        quantidade_disponivel: op.estoque_total - op.estoque_reservado,
        motivo: motivoFinal,
      });
    },

    async ajustarEstoque({ opcao_pacote_id, quantidade, motivo }) {
      await atrasar(100);
      const op = encontrarOpcao(opcao_pacote_id);
      const qtd = Number(quantidade);
      const motivoFinal = String(motivo || "").trim();
      if (!Number.isInteger(qtd) || qtd === 0) {
        throw new ApiError("O ajuste deve ser um número inteiro diferente de zero", 400);
      }
      if (!motivoFinal) {
        throw new ApiError("O motivo do ajuste é obrigatório", 400);
      }
      const novo = op.estoque_total + qtd;
      if (novo < 0) {
        throw new ApiError("O ajuste não pode deixar o estoque negativo", 409);
      }
      if (novo < op.estoque_reservado) {
        throw new ApiError(
          "O ajuste não pode reduzir o estoque abaixo dos pacotes reservados",
          409
        );
      }
      op.estoque_total = novo;
      registrarMov({
        tipo: "ajuste_manual",
        produto_id: op.produto_id,
        nome_produto: op.nome_produto,
        opcao_pacote_id: op.id,
        variacao_pacotes: qtd,
        motivo: motivoFinal,
      });
      return clonar({
        opcao_pacote_id: op.id,
        produto_id: op.produto_id,
        nome_produto: op.nome_produto,
        unidades_por_pacote: op.unidades_por_pacote,
        variacao_pacotes: qtd,
        quantidade_total: novo,
        quantidade_reservada: op.estoque_reservado,
        quantidade_disponivel: novo - op.estoque_reservado,
        motivo: motivoFinal,
      });
    },

    async abrirPacoteEstoque(opcaoPacoteId) {
      await atrasar(100);
      const op = encontrarOpcao(opcaoPacoteId);
      const prod = db.produtos.find((p) => p.id === op.produto_id);
      if (!prod || !prod.para_fritura) {
        throw new ApiError(
          "Apenas pacotes de produtos marcados para fritura podem ser abertos em unidades.",
          409
        );
      }
      if (op.estoque_total - op.estoque_reservado < 1) {
        throw new ApiError("Não há pacote fechado disponível para abertura", 409);
      }
      op.estoque_total -= 1;
      let un = encontrarUnidade(op.produto_id);
      if (!un) {
        un = {
          produto_id: op.produto_id,
          nome_produto: op.nome_produto,
          categoria_id: op.categoria_id,
          categoria_nome: op.categoria_nome,
          ativo: true,
          disponivel_para_venda: true,
          quantidade_total: 0,
          quantidade_reservada: 0,
        };
        db.unidades.push(un);
      }
      un.quantidade_total += op.unidades_por_pacote;
      registrarMov({
        tipo: "abertura_pacote",
        produto_id: op.produto_id,
        nome_produto: op.nome_produto,
        opcao_pacote_id: op.id,
        variacao_pacotes: -1,
        variacao_unidades: op.unidades_por_pacote,
        motivo: "Abertura de pacote fechado para fritura",
      });
      return clonar({
        opcao_pacote_id: op.id,
        produto_id: op.produto_id,
        nome_produto: op.nome_produto,
        unidades_adicionadas: op.unidades_por_pacote,
        pacotes_restantes: op.estoque_total,
        unidades_fritura_total: un.quantidade_total,
      });
    },

    async listarMovimentacoesEstoque(opts) {
      await atrasar(50);
      const limite = (opts && opts.limite) || 50;
      return clonar(db.movimentacoes.slice(0, limite));
    },
  };

  // Controles extras exclusivos da barra de demonstração
  global.PedeTastyDemo = {
    resetar() {
      resetarDb();
    },
    async simularPedidoChegando() {
      const clientes = [
        {
          nome: "Mariana Costa",
          tel: "(21) 99654-8811",
          modo: "entrega",
          rua: "Av. Central, 310",
          bairro: "Jardim América",
          pagamento: "pix",
          obs: "Tocar interfone 202",
        },
        {
          nome: "Lucas Ferreira",
          tel: "(21) 98812-4400",
          modo: "retirada",
          pagamento: "cartao",
          obs: "Retiro em 20 minutos",
        },
        {
          nome: "Fernanda Lima",
          tel: "(21) 99123-7765",
          modo: "entrega",
          rua: "Rua do Sol, 88",
          bairro: "Centro",
          pagamento: "dinheiro",
          obs: "Troco para R$ 100",
        },
      ];
      const cli = clientes[db.proxPedidoId % clientes.length];
      const candidatos = db.opcoes.filter(
        (o) => o.disponivel_para_venda && o.estoque_total - o.estoque_reservado >= 1
      );
      if (!candidatos.length) {
        throw new ApiError(
          "Todos os pacotes estão sem saldo disponível — clique em Reiniciar demo ou adicione entrada no estoque.",
          409
        );
      }
      const escolhido = candidatos[db.proxPedidoId % candidatos.length];
      return api.criarPedido({
        observacao: montarObservacao(cli),
        itens_pacote: [{ opcao_pacote_id: escolhido.id, quantidade: 1 }],
        itens_combo: [],
      });
    },
  };

  global.PedeTastyAPI = api;
})(window);
