## 1. Estrutura e armazenamento

- [x] 1.1 Criar pacote `santa/` e mover helpers de JSON para `storage.py` com escrita atômica e lock
- [x] 1.2 Extrair cadastro/validação/normalização de telefone para `participants.py` (rejeitar duplicados e nome vazio)
- [x] 1.3 Extrair sorteio para `draw.py` (mín. 3 participantes, sem auto-associação) e invalidar sorteio ao remover participante
- [x] 1.4 Adicionar configuração por env (`santa/config.py`): credenciais, SECRET_KEY, `DISPATCH_DELAY_MIN=30`, `DISPATCH_DELAY_MAX=90`

## 2. Interface web

- [x] 2.1 Ajustar `dashboard.html`: não exibir pares do sorteio; mostrar data do sorteio e status por participante
- [x] 2.2 Confirmação para refazer o sorteio (zera status de envio)
- [x] 2.3 Adicionar CSRF, cookie SameSite e comparação de senha em tempo constante; recusar credenciais/secret padrão fora de dev
- [x] 2.4 Botões Iniciar/Cancelar/Retomar disparo e polling de `GET /dispatch/status` com mensagem de QR Code necessário

## 3. Cliente WhatsApp (Playwright)

- [x] 3.1 Criar `whatsapp/selectors.py` com candidatos por papel (busca, resultado, composer, link de número, menu conversar, diálogo sem WhatsApp, cabeçalho)
- [x] 3.2 Criar `whatsapp/human.py`: digitação com atraso variável, movimento de mouse com jitter, pausas
- [x] 3.3 Criar `whatsapp/client.py`: contexto persistente não-headless (viewport, locale, timezone, UA, flags), detecção de login/QR
- [x] 3.4 (substituída) Abertura de conversa somente via link do número enviado para si mesmo, conforme decisão do usuário
- [x] 3.5 Implementar fallback: enviar número na conversa própria, clicar no link e em "Conversar", tratar "número sem WhatsApp"
- [x] 3.6 Validar cabeçalho da conversa antes de enviar; screenshot em `data/debug/` em caso de falha
- [x] 3.7 Calibrar seletores com o HTML real do WhatsApp Web fornecido pelo usuário

## 4. Disparo

- [x] 4.1 Implementar `dispatch.py`: worker em thread única, estado persistido (`pending/sending/sent/failed/no_whatsapp`), lock contra disparo concorrente
- [x] 4.2 Montar mensagem ao sorteador citando o amigo sorteado; log sem o nome do sorteado
- [x] 4.3 Aplicar delay aleatório 30–90 s em fatias de 1 s, com cancelamento
- [x] 4.4 Retomada sem duplicidade e tratamento de estado `sending` incerto
- [x] 4.5 Parar após 3 falhas consecutivas, perda de sessão ou aviso de bloqueio
- [x] 4.6 Endpoints `POST /dispatch/start`, `POST /dispatch/cancel`, `GET /dispatch/status`

## 5. Docker

- [ ] 5.1 Reescrever `Dockerfile` com imagem Playwright Python, Xvfb, x11vnc e noVNC
- [ ] 5.2 Atualizar `docker-compose.yml`: portas (app e noVNC), volume de dados/perfil, variáveis de ambiente, `shm_size`; remover bind mount do código em produção
- [x] 5.3 Expor acesso ao QR Code (link na tela para noVNC)
- [x] 5.4 Atualizar `README.md` com uso, variáveis e aviso de risco

## 6. Testes

- [x] 6.1 Testes de sorteio (permutação sem pontos fixos, mínimo de participantes)
- [x] 6.2 Testes de telefone/duplicidade e persistência
- [x] 6.3 Teste de delay: valores dentro de [30, 90] e cancelável (com sleep simulado)
- [x] 6.4 Testes do worker com cliente WhatsApp falso: idempotência, retomada, concorrência, parada por falhas
- [x] 6.5 Testes dos seletores/fluxo com fixtures HTML estáticas (`page.set_content`)
- [ ] 6.6 Teste manual ponta a ponta no Docker com 2 números reais

## 7. Exclusão pós-envio

- [x] 7.1 Apagar a mensagem enviada com "Apagar para mim" logo após a confirmação do envio (nunca "para todos")
- [x] 7.2 Registrar resultado da exclusão no estado, no log e no boletim (txt, csv e PDF)
- [ ] 7.3 Calibrar seletores do menu/diálogo de exclusão com o HTML real do WhatsApp Web (capturas salvas em data/debug/ quando falhar)
