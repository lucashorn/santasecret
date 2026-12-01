## Why

O sistema de amigo secreto precisa cadastrar participantes (nome + telefone), sortear sem auto-associação e avisar cada participante, por WhatsApp, quem ele tirou — tudo rodando em Docker. O protótipo existente (`app.py`) já cobre cadastro e sorteio, mas o disparo não atende ao objetivo: envia texto genérico ao *sorteado* (e não ao *sorteador*, informando quem ele tirou), usa delay de 20–90 s (o requisito é 30–90 s), localiza o contato só por nome na busca e tem poucas medidas para parecer um usuário humano, o que coloca a conta Meta do usuário em risco de bloqueio.

## What Changes

- Tela única (já existente) para cadastrar/remover participantes com nome e telefone, com validação e normalização de telefone brasileiro.
- Sorteio garantindo que ninguém tire a si mesmo; resultado persistido e **nunca exibido por padrão na tela** (para não estragar a surpresa de quem opera o sistema).
- Disparo via WhatsApp Web com Playwright, onde cada mensagem vai ao **sorteador** e diz quem ele tirou.
- Estratégia de abertura de conversa que simula uso humano, sem usar URL `wa.me`/`send?phone=` diretamente:
  1. Pesquisar o número na busca do WhatsApp Web; se o contato não existir/aparecer,
  2. Fallback: enviar o número do participante na conversa do próprio usuário ("Você"/mensagem para si mesmo) e **clicar no link do número** para abrir a conversa com ele, e então enviar a mensagem.
- **BREAKING**: delay entre mensagens passa de 20–90 s para aleatório entre **30 s e 90 s** (1 min 30), aplicado entre todos os envios.
- Comportamento humanizado: digitação caractere a caractere com pausas variáveis, movimentos/cliques com jitter, perfil persistente de navegador (sessão do QR Code mantida), user-agent/viewport/locale realistas, sem flags de automação óbvias.
- Execução do disparo em segundo plano com acompanhamento de progresso, possibilidade de cancelar e retomar (não reenviar o que já foi enviado).
- Pacote Docker (Dockerfile + docker-compose) com Chromium + Xvfb e volume persistente para dados e perfil do navegador; QR Code de login do WhatsApp acessível ao usuário (noVNC ou screenshot na tela).
- Seletores do WhatsApp Web isolados em um módulo único/configurável, pois mudam com frequência; o usuário poderá fornecer o HTML do WhatsApp Web para calibrá-los.

## Capabilities

### New Capabilities
- `participant-registry`: cadastro, listagem, remoção e validação/normalização de participantes (nome + telefone) com persistência e autenticação simples de acesso à tela.
- `secret-santa-draw`: geração e persistência do sorteio sem auto-associação, com proteção do resultado.
- `whatsapp-dispatch`: disparo das mensagens via WhatsApp Web com Playwright, delay aleatório de 30–90 s, comportamento humanizado, abertura de conversa por pesquisa ou via link do número enviado a si mesmo, log por envio e retomada.
- `docker-runtime`: empacotamento e execução em Docker, persistência de dados/sessão e acesso ao login por QR Code.

### Modified Capabilities
<!-- Nenhuma: openspec/specs/ está vazio. -->

## Impact

- Código: `app.py` (refatorar o fluxo de disparo; separar módulos de WhatsApp/seletores/sorteio), `templates/dashboard.html`, `static/style.css`, `tests/`.
- Infra: `Dockerfile`, `docker-compose.yml` (Xvfb, Chromium, possível noVNC, volumes).
- Dependências: Playwright (já presente); eventual `playwright-stealth`/noVNC opcionais.
- Risco: automação do WhatsApp Web viola os Termos de Uso da Meta e pode resultar em bloqueio mesmo com mitigação; o volume é pequeno (um grupo de amigos) e há delays longos para reduzir o risco, mas ele não é eliminado.
- Entrada pendente do usuário: HTML atual do WhatsApp Web (busca, lista de resultados, composer, mensagem enviada com link) para ajustar seletores.
