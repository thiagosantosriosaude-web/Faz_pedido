-- Faz Pedido: estrutura inicial reconstruída a partir das etapas do Workbench.
-- Este arquivo é para estudar ou criar uma estrutura nova e vazia.
-- O banco e as tabelas já existentes não precisam ser recriados.
-- Não contém os produtos, saldos ou movimentações cadastrados manualmente.

CREATE DATABASE faz_pedido;
USE faz_pedido;

CREATE TABLE produtos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(150) NOT NULL,
    descricao VARCHAR(500) NOT NULL DEFAULT '',
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (nome)
);

CREATE TABLE opcoes_pacote (
    id INT AUTO_INCREMENT PRIMARY KEY,
    produto_id INT NOT NULL,
    unidades_por_pacote INT NOT NULL,
    preco DECIMAL(10, 2) NOT NULL,
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    FOREIGN KEY (produto_id) REFERENCES produtos(id)
);

CREATE TABLE combos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(150) NOT NULL,
    quantidade INT NOT NULL,
    preco DECIMAL(10, 2) NOT NULL,
    descricao VARCHAR(500) NOT NULL DEFAULT '',
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (nome)
);

CREATE TABLE estoque_pacotes (
    opcao_pacote_id INT PRIMARY KEY,
    quantidade INT NOT NULL DEFAULT 0,
    FOREIGN KEY (opcao_pacote_id) REFERENCES opcoes_pacote(id)
);

CREATE TABLE estoque_unidades (
    produto_id INT PRIMARY KEY,
    quantidade INT NOT NULL DEFAULT 0,
    FOREIGN KEY (produto_id) REFERENCES produtos(id)
);

CREATE TABLE movimentacoes_estoque (
    id INT AUTO_INCREMENT PRIMARY KEY,
    data_hora DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    tipo VARCHAR(50) NOT NULL,
    produto_id INT,
    opcao_pacote_id INT,
    variacao_pacotes INT NOT NULL DEFAULT 0,
    variacao_unidades INT NOT NULL DEFAULT 0,
    motivo VARCHAR(500) NOT NULL DEFAULT '',
    FOREIGN KEY (produto_id) REFERENCES produtos(id),
    FOREIGN KEY (opcao_pacote_id) REFERENCES opcoes_pacote(id)
);

CREATE TABLE pedidos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    data_hora DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    situacao VARCHAR(30) NOT NULL DEFAULT 'aguardando aceite',
    valor_total DECIMAL(10, 2) NOT NULL,
    observacao VARCHAR(500) NOT NULL DEFAULT ''
);

CREATE TABLE itens_pacote_pedido (
    id INT AUTO_INCREMENT PRIMARY KEY,
    pedido_id INT NOT NULL,
    opcao_pacote_id INT NOT NULL,
    nome_produto VARCHAR(150) NOT NULL,
    unidades_por_pacote INT NOT NULL,
    quantidade_pacotes INT NOT NULL,
    preco_unitario DECIMAL(10, 2) NOT NULL,
    FOREIGN KEY (pedido_id) REFERENCES pedidos(id),
    FOREIGN KEY (opcao_pacote_id) REFERENCES opcoes_pacote(id)
);

CREATE TABLE itens_combo_pedido (
    id INT AUTO_INCREMENT PRIMARY KEY,
    pedido_id INT NOT NULL,
    combo_id INT NOT NULL,
    nome_combo VARCHAR(150) NOT NULL,
    quantidade_total INT NOT NULL,
    preco DECIMAL(10, 2) NOT NULL,
    FOREIGN KEY (pedido_id) REFERENCES pedidos(id),
    FOREIGN KEY (combo_id) REFERENCES combos(id)
);

CREATE TABLE escolhas_combo (
    id INT AUTO_INCREMENT PRIMARY KEY,
    item_combo_id INT NOT NULL,
    produto_id INT NOT NULL,
    nome_produto VARCHAR(150) NOT NULL,
    quantidade INT NOT NULL,
    FOREIGN KEY (item_combo_id) REFERENCES itens_combo_pedido(id),
    FOREIGN KEY (produto_id) REFERENCES produtos(id)
);

CREATE TABLE reservas_pacotes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    item_pacote_id INT NOT NULL,
    quantidade INT NOT NULL,
    situacao VARCHAR(20) NOT NULL DEFAULT 'ativa',
    UNIQUE (item_pacote_id),
    FOREIGN KEY (item_pacote_id) REFERENCES itens_pacote_pedido(id)
);

CREATE TABLE reservas_unidades (
    id INT AUTO_INCREMENT PRIMARY KEY,
    escolha_combo_id INT NOT NULL,
    quantidade INT NOT NULL,
    situacao VARCHAR(20) NOT NULL DEFAULT 'ativa',
    UNIQUE (escolha_combo_id),
    FOREIGN KEY (escolha_combo_id) REFERENCES escolhas_combo(id)
);

ALTER TABLE movimentacoes_estoque
ADD COLUMN pedido_id INT,
ADD FOREIGN KEY (pedido_id) REFERENCES pedidos(id);
