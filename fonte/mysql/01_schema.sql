-- ERP escolar fictício: a FONTE do pipeline.
-- Imita um sistema legado de verdade: sem FK em pagamentos, CPF livre, datas "padrão".
-- Todas as tabelas têm atualizado_em para permitir carga incremental por mês.

SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS erp_escolar CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE erp_escolar;

CREATE TABLE unidades (
  id          INT PRIMARY KEY,
  nome        VARCHAR(80)  NOT NULL,
  cidade      VARCHAR(60)  NOT NULL
);

CREATE TABLE cursos (
  id          INT PRIMARY KEY,
  nome        VARCHAR(60)  NOT NULL,
  nivel       VARCHAR(30)  NOT NULL          -- Infantil, Fundamental I, Fundamental II, Médio
);

CREATE TABLE turmas (
  id          INT PRIMARY KEY,
  id_unidade  INT          NOT NULL,
  id_curso    INT          NOT NULL,
  ano_letivo  SMALLINT     NOT NULL,
  nome        VARCHAR(30)  NOT NULL,
  FOREIGN KEY (id_unidade) REFERENCES unidades(id),
  FOREIGN KEY (id_curso)   REFERENCES cursos(id)
);

CREATE TABLE alunos (
  id              INT PRIMARY KEY,
  nome            VARCHAR(120) NOT NULL,
  cpf             VARCHAR(14),               -- às vezes com máscara, às vezes inválido
  data_nascimento DATE,                      -- às vezes 1900-01-01 ("data padrão")
  email           VARCHAR(120),
  atualizado_em   DATETIME     NOT NULL
);

CREATE TABLE matriculas (
  id              INT PRIMARY KEY,
  id_aluno        INT          NOT NULL,
  id_turma        INT          NOT NULL,
  data_matricula  DATE         NOT NULL,
  situacao        VARCHAR(20)  NOT NULL,     -- ATIVA, CANCELADA, TRANSFERIDA
  atualizado_em   DATETIME     NOT NULL,
  FOREIGN KEY (id_aluno) REFERENCES alunos(id),
  FOREIGN KEY (id_turma) REFERENCES turmas(id)
);

CREATE TABLE parcelas (
  id              INT PRIMARY KEY,           -- também é o "nosso número" do boleto
  id_matricula    INT           NOT NULL,
  numero          TINYINT       NOT NULL,
  vencimento      DATE          NOT NULL,
  valor           DECIMAL(10,2) NOT NULL,
  desconto        DECIMAL(10,2) NOT NULL DEFAULT 0,
  situacao        VARCHAR(20)   NOT NULL,    -- ABERTA, PAGA, CANCELADA
  atualizado_em   DATETIME      NOT NULL,
  FOREIGN KEY (id_matricula) REFERENCES matriculas(id)
);

-- Sem FK de propósito: sistemas legados costumam ter pagamento órfão.
CREATE TABLE pagamentos (
  id              INT PRIMARY KEY,
  id_parcela      INT           NOT NULL,
  data_pagamento  DATE          NOT NULL,
  valor_pago      DECIMAL(10,2) NOT NULL,
  forma           VARCHAR(20)   NOT NULL,    -- BOLETO, PIX, CARTAO
  atualizado_em   DATETIME      NOT NULL
);

CREATE INDEX ix_alunos_atualizado     ON alunos(atualizado_em);
CREATE INDEX ix_matriculas_atualizado ON matriculas(atualizado_em);
CREATE INDEX ix_parcelas_atualizado   ON parcelas(atualizado_em);
CREATE INDEX ix_pagamentos_atualizado ON pagamentos(atualizado_em);
