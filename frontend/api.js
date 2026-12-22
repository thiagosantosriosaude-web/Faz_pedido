/**
 * Camada de comunicação com a API PedeTasty (FastAPI + MySQL).
 * Isolada para facilitar testes e futura versão demo com adaptador mockado.
 */
(function (global) {
  "use strict";

  const STORAGE_API_KEY = "pedetasty_api_url";
  const DEFAULT_API_URL = "http://127.0.0.1:8000";

  class ApiError extends Error {
    constructor(message, status, detail) {
      super(message);
      this.name = "ApiError";
      this.status = status || 0;
      this.detail = detail || null;
    }
  }

  function limparUrl(url) {
    return String(url || "").trim().replace(/\/+$/, "");
  }

  function detectarUrlPadrao() {
    try {
      const params = new URLSearchParams(global.location.search);
      const paramApi = limparUrl(params.get("api"));
      if (paramApi && /^https?:\/\//i.test(paramApi)) {
        global.localStorage.setItem(STORAGE_API_KEY, paramApi);
        return paramApi;
      }
    } catch (_) {
      // Ignora ambientes sem query string/localStorage.
    }

    try {
      const salva = limparUrl(global.localStorage.getItem(STORAGE_API_KEY));
      if (salva && /^https?:\/\//i.test(salva)) {
        return salva;
      }
    } catch (_) {
      // Ignora caso localStorage esteja bloqueado.
    }

    const loc = global.location;
    if (
      loc &&
      (loc.protocol === "http:" || loc.protocol === "https:") &&
      loc.pathname.startsWith("/app")
    ) {
      return limparUrl(loc.origin);
    }

    return DEFAULT_API_URL;
  }

  let baseUrl = detectarUrlPadrao();

  function getBaseUrl() {
    return baseUrl;
  }

  function setBaseUrl(novaUrl) {
    const limpa = limparUrl(novaUrl);
    if (!limpa) {
      try {
        global.localStorage.removeItem(STORAGE_API_KEY);
      } catch (_) {}
      baseUrl = detectarUrlPadrao();
      return baseUrl;
    }
    if (!/^https?:\/\//i.test(limpa)) {
      throw new ApiError("Informe uma URL iniciando com http:// ou https://", 0);
    }
    baseUrl = limpa;
    try {
      global.localStorage.setItem(STORAGE_API_KEY, limpa);
    } catch (_) {}
    return baseUrl;
  }

  function extrairMensagemErro(payload, status) {
    if (!payload) {
      return `Erro HTTP ${status} ao comunicar com a API.`;
    }
    if (typeof payload.detail === "string" && payload.detail.trim()) {
      return payload.detail.trim();
    }
    if (Array.isArray(payload.detail) && payload.detail.length) {
      return payload.detail
        .map((item) => {
          if (typeof item === "string") return item;
          const campo = Array.isArray(item.loc)
            ? item.loc.filter((p) => p !== "body").join(".")
            : "";
          return campo ? `${campo}: ${item.msg}` : item.msg || "Dados inválidos";
        })
        .join(" · ");
    }
    return `Erro HTTP ${status} ao comunicar com a API.`;
  }

  async function request(path, options) {
    const opts = options || {};
    const url = `${baseUrl}${path}`;
    const headers = Object.assign({ Accept: "application/json" }, opts.headers || {});
    let body = opts.body;

    if (body !== undefined && body !== null && typeof body !== "string") {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(body);
    }

    let resposta;
    try {
      resposta = await fetch(url, {
        method: opts.method || "GET",
        headers,
        body,
      });
    } catch (_) {
      throw new ApiError(
        `Não foi possível conectar à API em ${baseUrl}. Verifique se o servidor está ativo (python rodar_api.py).`,
        0
      );
    }

    let dados = null;
    const contentType = resposta.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      try {
        dados = await resposta.json();
      } catch (_) {
        dados = null;
      }
    }

    if (!resposta.ok) {
      throw new ApiError(
        extrairMensagemErro(dados, resposta.status),
        resposta.status,
        dados
      );
    }

    return dados;
  }

  function montarQuery(params) {
    const search = new URLSearchParams();
    Object.entries(params || {}).forEach(([chave, valor]) => {
      if (valor !== undefined && valor !== null && valor !== "") {
        search.set(chave, String(valor));
      }
    });
    const qs = search.toString();
    return qs ? `?${qs}` : "";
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
    const pagamento = ROTULOS_PAGAMENTO[dados.pagamento] || limparCampoObs(dados.pagamento) || "Pix";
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

    const segmentos = bruto.split("|").map((s) => s.trim()).filter(Boolean);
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
      else if (chave === "tel" || chave === "telefone" || chave === "whatsapp") info.telefone = valor;
      else if (chave === "entrega") {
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
    [["coxinha"], "assets/coxinha.jpg"],
    [["kibe", "quibe"], "assets/kibe.jpg"],
    [["bolinha", "queijo"], "assets/bolinha.jpg"],
    [["pastel"], "assets/pastel.jpg"],
    [["esfiha", "esfirra"], "assets/esfiha.jpg"],
    [["empada", "empadinha"], "assets/empada.jpg"],
    [["enroladinho", "salsicha"], "assets/enroladinho.jpg"],
    [["folhado", "croissant", "joelho"], "assets/folhado.jpg"],
    [["refrigerante", "refri", "coca", "guarana", "suco", "bebida", "agua"], "assets/bebida.jpg"],
  ];

  function resolverFotoProduto(nome, categoria, quantidadeCombo) {
    const n = normalizarTexto(nome);
    const c = normalizarTexto(categoria);

    if (c === "combo" || n.includes("combo") || n.includes("cento") || n.includes("festa")) {
      const qtd = Number(quantidadeCombo) || 0;
      if (n.includes("100") || (n.includes("cento") && !n.includes("meio")) || qtd >= 80) {
        return "assets/cento-misto.jpg";
      }
      if (n.includes("50") || n.includes("meio") || qtd >= 40) {
        return "assets/meio-cento.jpg";
      }
      if (n.includes("25") || n.includes("20") || qtd >= 18) {
        return "assets/combo-25.jpg";
      }
      return "assets/combo-12.jpg";
    }

    for (let i = 0; i < MAPA_FOTOS_PRODUTO.length; i++) {
      const [termos, caminho] = MAPA_FOTOS_PRODUTO[i];
      if (termos.some((t) => n.includes(t))) {
        return caminho;
      }
    }

    if (c.includes("bebida")) {
      return "assets/bebida.jpg";
    }

    return null;
  }

  // ==================== CONTRATO DA API ====================

  const api = {
    ApiError,
    getBaseUrl,
    setBaseUrl,
    montarObservacao,
    lerObservacao,
    resolverFotoProduto,

    verificarSaude() {
      return request("/api/saude");
    },

    obterCardapio(opts) {
      const somenteAtivos = opts && opts.somenteAtivos !== undefined ? opts.somenteAtivos : true;
      return request(`/api/cardapio${montarQuery({ somente_ativos: somenteAtivos })}`);
    },

    listarOpcoesPacote(params) {
      return request(`/api/opcoes-pacote${montarQuery(params)}`);
    },

    listarCombos(opts) {
      const somenteAtivos = opts && opts.somenteAtivos !== undefined ? opts.somenteAtivos : true;
      return request(`/api/combos${montarQuery({ somente_ativos: somenteAtivos })}`);
    },

    criarPedido(payload) {
      return request("/api/pedidos", {
        method: "POST",
        body: payload,
      });
    },

    listarPedidos(opts) {
      const situacao = opts && opts.situacao ? opts.situacao : undefined;
      return request(`/api/pedidos${montarQuery({ situacao })}`);
    },

    consultarPedido(id) {
      return request(`/api/pedidos/${id}`);
    },

    aceitarPedido(id) {
      return request(`/api/pedidos/${id}/aceitar`, {
        method: "PATCH",
      });
    },

    cancelarPedido(id, payload) {
      const options = { method: "PATCH" };
      if (payload) {
        options.body = payload;
      }
      return request(`/api/pedidos/${id}/cancelar`, options);
    },

    consultarEstoque(opts) {
      const params = {};
      if (opts && opts.produtoId) params.produto_id = opts.produtoId;
      if (opts && opts.somenteAtivos !== undefined) params.somente_ativos = opts.somenteAtivos;
      return request(`/api/estoque${montarQuery(params)}`);
    },

    registrarEntradaEstoque(payload) {
      return request("/api/estoque/entrada", {
        method: "POST",
        body: payload,
      });
    },

    ajustarEstoque(payload) {
      return request("/api/estoque/ajuste", {
        method: "POST",
        body: payload,
      });
    },

    abrirPacoteEstoque(opcaoPacoteId) {
      return request("/api/estoque/abrir-pacote", {
        method: "POST",
        body: { opcao_pacote_id: opcaoPacoteId },
      });
    },

    listarMovimentacoesEstoque(opts) {
      const params = {
        limite: (opts && opts.limite) || 50,
      };
      if (opts && opts.opcaoPacoteId) params.opcao_pacote_id = opts.opcaoPacoteId;
      if (opts && opts.produtoId) params.produto_id = opts.produtoId;
      return request(`/api/estoque/movimentacoes${montarQuery(params)}`);
    },
  };

  global.PedeTastyAPI = api;
})(window);
