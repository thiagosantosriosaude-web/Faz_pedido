# Revisão do banco Faz Pedido

este documento não é uma leitura direta do banco.

O arquivo `estrutura-banco.sql` reúne os comandos de criação, na ordem das dependências. Ele descreve uma estrutura inicial vazia, sem os dados usados nos exercícios. O banco de estudo já existe: não é necessário executar o arquivo nele novamente.

## Tabelas e responsabilidades

| Grupo | Tabela | Responsabilidade |
|---|---|---|
| Cadastro | `produtos` | Nome, descrição e situação do produto. |
| Cadastro | `opcoes_pacote` | Produto, unidades e preço de cada opção de pacote. |
| Cadastro | `combos` | Nome, quantidade, preço, descrição e situação do combo. |
| Estoque | `estoque_pacotes` | Saldo físico por opção de pacote fechado. |
| Estoque | `estoque_unidades` | Saldo físico por produto para fritura. |
| Estoque | `movimentacoes_estoque` | Entradas, saídas, ajustes e devoluções. |
| Pedido | `pedidos` | Data, situação, total e observação do pedido. |
| Pedido | `itens_pacote_pedido` | Pacotes escolhidos, quantidades e valores registrados. |
| Pedido | `itens_combo_pedido` | Combos escolhidos e dados registrados no pedido. |
| Pedido | `escolhas_combo` | Produtos e quantidades de cada item de combo. |
| Reserva | `reservas_pacotes` | Reserva ligada a um item de pacote. |
| Reserva | `reservas_unidades` | Reserva ligada a uma escolha de produto no combo. |

## Como as informações se relacionam

```text
produtos ──→ opcoes_pacote ──→ estoque_pacotes
   └──────────────────────────→ estoque_unidades

pedidos ──→ itens_pacote_pedido ──→ reservas_pacotes
   └──────→ itens_combo_pedido ──→ escolhas_combo ──→ reservas_unidades

movimentacoes_estoque → produto e/ou opção de pacote; pedido quando houver
```

Os itens de pacote apontam também para a opção cadastrada; os itens de combo apontam para o combo; e as escolhas apontam para os produtos. Os nomes e preços guardados nos itens preservam as informações do momento da escolha.

## Disponibilidade e histórico

- Saldo físico é guardado nas tabelas de estoque.
- A disponibilidade planejada é o saldo físico menos as reservas **ativas** relacionadas àquele produto ou opção.
- `movimentacoes_estoque` guarda variações assinadas: por exemplo, abrir um pacote de 25 representa `-1` pacote e `+25` unidades.
- As alterações de saldo e do histórico precisam ser feitas juntas, usando uma transação. A criação das tabelas, por si só, não automatiza essas operações.
- Movimentações realizadas antes da criação da tabela de histórico não foram registradas automaticamente.

## Pontos a revisar antes da integração

1. **Estado real do banco:** conferir tabelas e definições pelo Workbench. A configuração de comparação de textos (collation) pode afetar a regra de nomes únicos; `UNIQUE` no MySQL e `casefold()` no Python não são necessariamente idênticos.
2. **Validações:** as tabelas não garantem sozinhas todas as regras: nomes não vazios, quantidades positivas, preços não negativos, valores de situação e soma dos produtos do combo precisam ser validados. Vamos decidir o que ficará na aplicação e o que reforçar no banco.
3. **Reservas:** verificar a quantidade em relação ao item e evitar reservas duplicadas ou concorrentes. Aceite e cancelamento devem atualizar pedido, reservas, saldos e histórico de forma consistente.
4. **Linhas iniciais de saldo:** `DEFAULT 0` fornece um valor quando a linha é inserida, mas não cria automaticamente as linhas de estoque ao cadastrar produto ou opção.
5. **Código do pedido:** o plano é formar `AAAAMM-NÚMERO` com a data e o `id` gerado pelo banco. O protótipo Python ainda usa uma sequência em memória e precisa ser adaptado.
6. **Nome de combo único:** a tabela tem `UNIQUE (nome)`, mas o `ComboService` em memória ainda precisa ser alinhado à regra decidida.
7. **Python e banco ainda não estão ligados:** os testes e o menu usam estruturas em memória. O SQL usa nomes e formatos próprios, como as variações no histórico; precisaremos definir como fazer a integração.

## Consultas de conferência no Workbench

Selecione o banco e liste as tabelas:

```sql
USE faz_pedido;
SHOW TABLES;
```

Para conferir a definição completa de uma tabela, incluindo chaves e configurações geradas pelo MySQL:

```sql
SHOW CREATE TABLE movimentacoes_estoque;
```

Também é possível usar `DESCRIBE produtos;` ou substituir o nome pelo de outra tabela. Consultas de conferência não criam nem alteram as tabelas.
