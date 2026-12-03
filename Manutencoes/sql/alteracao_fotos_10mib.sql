-- Ajuste manual para instalações que aplicaram schema.sql antes do Passo 6.
-- Aplicar uma única vez no banco condominio_manutencoes via phpMyAdmin/MySQL 8+.

USE condominio_manutencoes;

ALTER TABLE foto_chamado
    DROP CHECK chk_foto_tamanho,
    ADD CONSTRAINT chk_foto_tamanho
        CHECK (tamanho_bytes > 0 AND tamanho_bytes <= 10485760);



 