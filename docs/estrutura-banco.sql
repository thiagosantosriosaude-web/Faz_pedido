-- Passo 7. Estrutura das 13 tabelas encontradas no MySQL local.
-- Para reconstruir uma base vazia, sem os dados nem os contadores atuais.
-- Em uma base com dados, faça backup e confira verificar-banco.sql primeiro.
-- IF NOT EXISTS não altera as tabelas existentes nem corrige diferenças.
CREATE DATABASE IF NOT EXISTS faz_pedido
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE faz_pedido;

CREATE TABLE IF NOT EXISTS categorias (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(150) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_as_ci NOT NULL UNIQUE,
    descricao VARCHAR(500) NOT NULL DEFAULT '',
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT ck_categoria_ativo CHECK (ativo IN (0, 1)),
    CONSTRAINT ck_categoria_nome CHECK (
        CHAR_LENGTH(nome) > 0 AND CHAR_LENGTH(nome) = CHAR_LENGTH(TRIM(nome))
    )
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS produtos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(150) NOT NULL UNIQUE,
    descricao VARCHAR(500) NOT NULL DEFAULT '',
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    categoria_id INT NOT NULL,
    para_fritura BOOLEAN NOT NULL,
    CONSTRAINT fk_produto_categoria FOREIGN KEY (categoria_id) REFERENCES categorias(id),
    CONSTRAINT ck_produto_fritura CHECK (para_fritura IN (0, 1))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS opcoes_pacote (
    id INT AUTO_INCREMENT PRIMARY KEY,
    produto_id INT NOT NULL,
    unidades_por_pacote INT NOT NULL,
    preco DECIMAL(10, 2) NOT NULL,
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    FOREIGN KEY (produto_id) REFERENCES produtos(id),
    CONSTRAINT ck_pacote_unidades CHECK (unidades_por_pacote > 0),
    CONSTRAINT ck_pacote_preco CHECK (preco >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS estoque_pacotes (
    opcao_pacote_id INT PRIMARY KEY,
    quantidade INT NOT NULL DEFAULT 0,
    FOREIGN KEY (opcao_pacote_id) REFERENCES opcoes_pacote(id),
    CONSTRAINT ck_estoque_pacotes CHECK (quantidade >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS pedidos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    data_hora DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    situacao VARCHAR(30) NOT NULL DEFAULT 'aguardando aceite',
    valor_total DECIMAL(10, 2) NOT NULL,
    observacao VARCHAR(500) NOT NULL DEFAULT ''
) ENGINE=InnoDB;

-- Nome, tamanho e preço no momento da compra ficam independentes do cardápio.
CREATE TABLE IF NOT EXISTS itens_pacote_pedido (
    id INT AUTO_INCREMENT PRIMARY KEY,
    pedido_id INT NOT NULL,
    opcao_pacote_id INT NOT NULL,
    nome_produto VARCHAR(150) NOT NULL,
    unidades_por_pacote INT NOT NULL,
    quantidade_pacotes INT NOT NULL,
    preco_unitario DECIMAL(10, 2) NOT NULL,
    FOREIGN KEY (pedido_id) REFERENCES pedidos(id),
    FOREIGN KEY (opcao_pacote_id) REFERENCES opcoes_pacote(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS reservas_pacotes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    item_pacote_id INT NOT NULL UNIQUE,
    quantidade INT NOT NULL,
    situacao VARCHAR(20) NOT NULL DEFAULT 'ativa',
    FOREIGN KEY (item_pacote_id) REFERENCES itens_pacote_pedido(id)
) ENGINE=InnoDB;

-- Combos usam unidades avulsas, separadas dos pacotes fechados.
CREATE TABLE IF NOT EXISTS combos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(150) NOT NULL UNIQUE,
    quantidade INT NOT NULL,
    preco DECIMAL(10, 2) NOT NULL,
    descricao VARCHAR(500) NOT NULL DEFAULT '',
    ativo BOOLEAN NOT NULL DEFAULT TRUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS estoque_unidades (
    produto_id INT PRIMARY KEY,
    quantidade INT NOT NULL DEFAULT 0,
    FOREIGN KEY (produto_id) REFERENCES produtos(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS itens_combo_pedido (
    id INT AUTO_INCREMENT PRIMARY KEY,
    pedido_id INT NOT NULL,
    combo_id INT NOT NULL,
    nome_combo VARCHAR(150) NOT NULL,
    quantidade_total INT NOT NULL,
    preco DECIMAL(10, 2) NOT NULL,
    FOREIGN KEY (pedido_id) REFERENCES pedidos(id),
    FOREIGN KEY (combo_id) REFERENCES combos(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS escolhas_combo (
    id INT AUTO_INCREMENT PRIMARY KEY,
    item_combo_id INT NOT NULL,
    produto_id INT NOT NULL,
    nome_produto VARCHAR(150) NOT NULL,
    quantidade INT NOT NULL,
    FOREIGN KEY (item_combo_id) REFERENCES itens_combo_pedido(id),
    FOREIGN KEY (produto_id) REFERENCES produtos(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS reservas_unidades (
    id INT AUTO_INCREMENT PRIMARY KEY,
    escolha_combo_id INT NOT NULL UNIQUE,
    quantidade INT NOT NULL,
    situacao VARCHAR(20) NOT NULL DEFAULT 'ativa',
    FOREIGN KEY (escolha_combo_id) REFERENCES escolhas_combo(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS movimentacoes_estoque (
    id INT AUTO_INCREMENT PRIMARY KEY,
    data_hora DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    tipo VARCHAR(50) NOT NULL,
    produto_id INT,
    opcao_pacote_id INT,
    variacao_pacotes INT NOT NULL DEFAULT 0,
    variacao_unidades INT NOT NULL DEFAULT 0,
    motivo VARCHAR(500) NOT NULL DEFAULT '',
    pedido_id INT,
    FOREIGN KEY (produto_id) REFERENCES produtos(id),
    FOREIGN KEY (opcao_pacote_id) REFERENCES opcoes_pacote(id),
    FOREIGN KEY (pedido_id) REFERENCES pedidos(id)
) ENGINE=InnoDB;
