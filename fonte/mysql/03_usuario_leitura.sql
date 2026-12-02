-- Usuário que o pipeline usa para ler a fonte: só SELECT (menor privilégio).
-- Senha fixa porque é um banco local e fictício. Em produção ela viria de um cofre de segredos.
CREATE USER IF NOT EXISTS 'pipeline_leitura'@'%' IDENTIFIED BY 'leitura_local_123';
GRANT SELECT ON erp_escolar.* TO 'pipeline_leitura'@'%';
FLUSH PRIVILEGES;
