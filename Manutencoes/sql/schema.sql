-- Schema manual do MVP de Gestão de Manutenções
-- Aplicação: phpMyAdmin / MySQL 8+
-- Este arquivo não é executado automaticamente pela aplicação.

CREATE DATABASE IF NOT EXISTS condominio_manutencoes
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE condominio_manutencoes;

SET NAMES utf8mb4;
SET time_zone = '+00:00';

CREATE TABLE IF NOT EXISTS usuario (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    nome VARCHAR(120) NOT NULL,
    papel ENUM('MORADOR', 'SINDICO', 'ADMINISTRADOR') NOT NULL,
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_em DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    INDEX idx_usuario_papel_ativo (papel, ativo)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS manutencao (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    titulo VARCHAR(160) NOT NULL,
    tipo VARCHAR(80) NOT NULL,
    data_prevista DATE NOT NULL,
    descricao TEXT NOT NULL,
    status ENUM(
        'AGENDADA',
        'EM_ANDAMENTO',
        'ATRASADA',
        'CONCLUIDA',
        'CANCELADA'
    ) NOT NULL DEFAULT 'AGENDADA',
    prazo_estimado DATE NOT NULL,
    criado_por BIGINT UNSIGNED NOT NULL,
    criado_em DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_manutencao_criado_por
        FOREIGN KEY (criado_por) REFERENCES usuario (id),
    CONSTRAINT chk_manutencao_prazo
        CHECK (prazo_estimado >= data_prevista),
    INDEX idx_manutencao_acompanhamento
        (status, data_prevista, prazo_estimado)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS documento_manutencao (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    manutencao_id BIGINT UNSIGNED NOT NULL,
    tipo_documento ENUM('ORCAMENTO', 'NOTA_FISCAL') NOT NULL,
    nome_original VARCHAR(255) NOT NULL,
    nome_armazenado VARCHAR(255) NOT NULL,
    mime_type ENUM('application/pdf', 'image/jpeg', 'image/png') NOT NULL,
    extensao ENUM('.pdf', '.jpg', '.jpeg', '.png') NOT NULL,
    tamanho_bytes INT UNSIGNED NOT NULL,
    publico BOOLEAN NOT NULL DEFAULT TRUE,
    criado_em DATETIME(6) NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT fk_documento_manutencao
        FOREIGN KEY (manutencao_id) REFERENCES manutencao (id)
        ON DELETE CASCADE,
    CONSTRAINT uq_documento_nome_armazenado UNIQUE (nome_armazenado),
    CONSTRAINT chk_documento_tamanho
        CHECK (tamanho_bytes > 0 AND tamanho_bytes <= 10485760),
    CONSTRAINT chk_documento_formato_coerente CHECK (
        (mime_type = 'application/pdf' AND extensao = '.pdf') OR
        (mime_type = 'image/jpeg' AND extensao IN ('.jpg', '.jpeg')) OR
        (mime_type = 'image/png' AND extensao = '.png')
    ),
    INDEX idx_documento_manutencao_publico (manutencao_id, publico)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS chamado_mudanca (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    morador_id BIGINT UNSIGNED NOT NULL,
    protocolo VARCHAR(40) NOT NULL,
    localizacao VARCHAR(200) NOT NULL,
    descricao TEXT NOT NULL,
    status ENUM('ABERTO') NOT NULL DEFAULT 'ABERTO',
    criado_em DATETIME(6) NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT fk_chamado_morador
        FOREIGN KEY (morador_id) REFERENCES usuario (id),
    CONSTRAINT uq_chamado_protocolo UNIQUE (protocolo),
    CONSTRAINT chk_chamado_descricao
        CHECK (CHAR_LENGTH(TRIM(descricao)) >= 20),
    INDEX idx_chamado_morador_criado (morador_id, criado_em)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS foto_chamado (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    chamado_id BIGINT UNSIGNED NOT NULL,
    nome_original VARCHAR(255) NOT NULL,
    nome_armazenado VARCHAR(255) NOT NULL,
    mime_type ENUM('image/jpeg', 'image/png', 'image/webp') NOT NULL,
    extensao ENUM('.jpg', '.jpeg', '.png', '.webp') NOT NULL,
    tamanho_bytes INT UNSIGNED NOT NULL,
    criado_em DATETIME(6) NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT fk_foto_chamado
        FOREIGN KEY (chamado_id) REFERENCES chamado_mudanca (id)
        ON DELETE CASCADE,
    CONSTRAINT uq_foto_nome_armazenado UNIQUE (nome_armazenado),
    CONSTRAINT chk_foto_tamanho
        CHECK (tamanho_bytes > 0 AND tamanho_bytes <= 10485760),
    CONSTRAINT chk_foto_formato_coerente CHECK (
        (mime_type = 'image/jpeg' AND extensao IN ('.jpg', '.jpeg')) OR
        (mime_type = 'image/png' AND extensao = '.png') OR
        (mime_type = 'image/webp' AND extensao = '.webp')
    ),
    INDEX idx_foto_chamado (chamado_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS votacao (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    data_inicio DATETIME(6) NOT NULL,
    data_fim DATETIME(6) NOT NULL,
    criado_por BIGINT UNSIGNED NOT NULL,
    criado_em DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    CONSTRAINT fk_votacao_criado_por
        FOREIGN KEY (criado_por) REFERENCES usuario (id),
    CONSTRAINT chk_votacao_periodo CHECK (data_fim > data_inicio),
    INDEX idx_votacao_periodo (data_inicio, data_fim)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS opcao_votacao (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    votacao_id BIGINT UNSIGNED NOT NULL,
    manutencao_id BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT fk_opcao_votacao
        FOREIGN KEY (votacao_id) REFERENCES votacao (id)
        ON DELETE CASCADE,
    CONSTRAINT fk_opcao_manutencao
        FOREIGN KEY (manutencao_id) REFERENCES manutencao (id),
    CONSTRAINT uq_opcao_votacao_manutencao
        UNIQUE (votacao_id, manutencao_id),
    CONSTRAINT uq_opcao_id_votacao UNIQUE (id, votacao_id),
    INDEX idx_opcao_votacao (votacao_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS voto (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    votacao_id BIGINT UNSIGNED NOT NULL,
    opcao_id BIGINT UNSIGNED NOT NULL,
    morador_id BIGINT UNSIGNED NOT NULL,
    votado_em DATETIME(6) NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT fk_voto_opcao_da_votacao
        FOREIGN KEY (opcao_id, votacao_id)
        REFERENCES opcao_votacao (id, votacao_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_voto_morador
        FOREIGN KEY (morador_id) REFERENCES usuario (id),
    CONSTRAINT uq_voto_por_morador
        UNIQUE (votacao_id, morador_id),
    INDEX idx_voto_resultado (votacao_id, opcao_id)
) ENGINE=InnoDB;

-- Usuários fictícios do MVP demonstrativo. INSERT IGNORE torna a carga repetível.
INSERT IGNORE INTO usuario (id, nome, papel, ativo) VALUES
    (1, 'Ana Souza', 'MORADOR', TRUE),
    (2, 'Bruno Lima', 'MORADOR', TRUE),
    (3, 'Carla Mendes', 'MORADOR', TRUE),
    (4, 'Daniel Oliveira', 'MORADOR', TRUE),
    (5, 'Sílvia Administradora', 'SINDICO', TRUE),
    (6, 'Administrador do Sistema', 'ADMINISTRADOR', TRUE);


ALTER TABLE foto_chamado
    DROP CONSTRAINT chk_foto_tamanho,
    ADD CONSTRAINT chk_foto_tamanho
        CHECK (tamanho_bytes > 0 AND tamanho_bytes <= 10485760);
