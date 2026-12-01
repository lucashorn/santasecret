## Context

Já existe um protótipo Flask monolítico (`app.py`, ~630 linhas) com cadastro, sorteio, login `admin/admin`, dados em JSON e um disparo síncrono com Playwright. Problemas: o disparo é uma requisição HTTP bloqueante (minutos), envia texto genérico ao *sorteado*, busca por nome, delay 20–90 s, mostra os pares na tela e `_send` usa `fill` (inserção instantânea). Ver proposal.md. O WhatsApp Web não tem API estável: seletores mudam, por isso devem ficar isolados.

## Goals / Non-Goals

**Goals:**
- Reaproveitar Flask/JSON/Playwright existentes; refatorar em módulos pequenos e testáveis.
- Disparo assíncrono, retomável, idempotente e com comportamento humano.
- Fluxo de abertura de conversa: busca → fallback por link do número na conversa própria.

**Non-Goals:**
- Usar API oficial (WhatsApp Business Cloud) ou bibliotecas não oficiais (Baileys etc.).
- Multiusuário, múltiplos grupos/eventos, banco de dados relacional.
- Garantia absoluta contra bloqueio.

## Decisions

1. **Estrutura em módulos** (`santa/` ): `storage.py` (JSON com escrita atômica + lock), `participants.py`, `draw.py`, `whatsapp/selectors.py`, `whatsapp/human.py`, `whatsapp/client.py`, `dispatch.py`; `app.py` só rotas. *Alternativa*: manter monólito — rejeitada por dificultar testes e ajuste de seletores.

2. **Disparo em thread de segundo plano** com estado em `dispatch_state.json` (status por participante) e endpoints `POST /dispatch/start`, `POST /dispatch/cancel`, `GET /dispatch/status` (JSON, polling a cada poucos segundos na tela). Uma única thread por processo (lock); Flask roda com 1 worker. *Alternativa*: Celery/Redis — exagero para ~10 mensagens. Playwright sync API deve ser usado sempre na mesma thread: o worker é dono do browser.

3. **Idempotência**: antes de cada envio, status do participante é gravado como `sending`; só `pending`/`failed` são elegíveis; `sent` nunca é reenviado sem ação explícita. Se o processo cair em `sending`, na retomada é tratado como "incerto" e exige confirmação do usuário (evita duplicar).

4. **Delay**: `random.uniform(MIN, MAX)` com MIN=30, MAX=90 (env `DISPATCH_DELAY_MIN/MAX`), dormindo em fatias de 1 s para permitir cancelamento. Delay aplicado após cada envio (incluindo falhas), antes do próximo.

5. **Abertura de conversa** (decisão do usuário: a busca por número não é usada): buscar "Você", abrir a conversa própria, digitar e enviar `https://api.whatsapp.com/send/?phone=<n>&text&type=phone_number&app_absent=0`, clicar no `<a>` cujo href contém o número, clicar na opção "Conversar" se aparecer, e validar pelo aria-label do campo de mensagem ("Digite uma mensagem para …") e pelo título do cabeçalho (não pode ser "(você)" nem outro número) antes de enviar. *Alternativa*: `web.whatsapp.com/send?phone=` direto no navegador — rejeitada por ser padrão típico de bot.

6. **Humanização** (`human.py`): `type_text` com `keyboard.type` por caractere e `delay` aleatório 60–220 ms com pausas ocasionais; movimento do mouse em passos até o elemento (`mouse.move(steps=n)`) com offset aleatório dentro do bounding box; pequenas pausas "de leitura" entre passos. Contexto persistente (`launch_persistent_context`) com `headless=False` sob Xvfb, viewport 1366×768, `locale=pt-BR`, `timezone_id=America/Sao_Paulo`, UA do Chrome atual real, `ignore_default_args=["--enable-automation"]` e `--disable-blink-features=AutomationControlled`. Usar Chrome (channel) quando disponível no Docker, senão Chromium do Playwright. Sem `playwright-stealth` inicialmente (YAGNI); avaliar se necessário.

7. **Seletores isolados** em `whatsapp/selectors.py` como listas ordenadas de candidatos por papel (preferindo `aria-label`/`role`/`data-testid`/texto em pt-BR e en), nunca `div[contenteditable]` genérico. O HTML fornecido pelo usuário calibra esses valores; testes usam fixtures HTML estáticas via `page.set_content`.

8. **Sigilo**: o dashboard não renderiza pares; o log não grava o sorteado; a mensagem contém o sorteado apenas no envio. Arquivo `draw_result.json` continua contendo os pares (necessário), com permissão restrita ao volume.

9. **Docker**: imagem baseada em `mcr.microsoft.com/playwright/python` (já traz dependências do navegador), Xvfb + x11vnc + noVNC (porta 6080) para ver o WhatsApp/QR Code; volume `/app/data`. Flask na 5000. Credenciais/SECRET_KEY via env; recusar iniciar em produção com `admin/admin` e secret padrão.

10. **Segurança web**: CSRF token nos POSTs, comparação de senha em tempo constante, cookie de sessão HttpOnly/SameSite=Lax, escapar saída (Jinja autoescape).

## Risks / Trade-offs

- [Meta bloquear a conta por automação] → delays 30–90 s, volume baixo, perfil persistente, comportamento humano, parada após falhas/avisos; usuário informado de que o risco existe (recomendar usar número secundário).
- [Mudança do DOM do WhatsApp quebra seletores] → módulo único, fixtures de teste, erro claro "seletor X não encontrado" com screenshot salvo em `data/debug/`.
- [Enviar para pessoa errada] → validar cabeçalho da conversa antes de enviar; na dúvida, falha.
- [Mensagens duplicadas por queda no meio do envio] → estado `sending` tratado como incerto (decisão 3).
- [Processo reiniciado perde a thread] → estado persistido; usuário retoma manualmente.
- [Link do número na conversa própria depende de formatação reconhecida pelo WhatsApp] → formatos candidatos (`+55 11 91234-5678`, `5511912345678`) testados com o HTML real.
