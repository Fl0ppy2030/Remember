# 🌸 Remember

Agenda para o PC, bonitinha e sincronizada com a agenda do celular Samsung.
Tudo que você marca em um lado aparece no outro.

- Calendário mensal fofo (pastel, cantinhos redondos, estilo apps de Linux)
- Fica **na bandeja do Windows** (perto do relógio e do ícone de som) e **abre sozinha com o PC**
- **Alerta com som + balãozinho** antes do evento e na hora (com botão de soneca)
- Sincroniza nos dois sentidos com o **Google Agenda**, que é o que a agenda da Samsung usa por trás

---

## 1. Como funciona a sincronização

A agenda da Samsung sincroniza com a sua **conta Google**. A Remember conversa com o
Google Agenda dessa mesma conta, e o Google faz a ponte com o celular:

```
 Remember (PC)  <──>  Google Agenda  <──>  Agenda Samsung (celular)
```

Ela sincroniza ao abrir, a cada 2 minutos e poucos segundos depois de você criar/editar/apagar algo.

---

## 2. Rodar / compilar

Precisa do **Python 3.10 ou mais novo** para Windows (https://www.python.org/downloads/ — marque
"Add Python to PATH" ao instalar).

**Para testar direto do código:** dê dois cliques em `run.bat`.

**Para gerar o programa (.exe):** dê dois cliques em `build.bat`.
Ele cria `dist\AgendaFofa\AgendaFofa.exe`. Pode mover a pasta `AgendaFofa` inteira para onde quiser
(ex.: `C:\Programas\AgendaFofa`) e abrir o `.exe`.

**Quer um instalador (Setup.exe)?** Instale o [Inno Setup](https://jrsoftware.org/isinfo.php),
abra `installer.iss` e clique em *Build ▸ Compile*. O instalador sai em `installer_output\`.

Na primeira vez que abrir, a agenda já se registra para iniciar com o Windows. Depois disso ela
abre direto na bandeja (sem janela). Para desligar: clique com o botão direito no ícone da bandeja
e desmarque **Iniciar com o computador**.

> Se o ícone não aparecer na bandeja, clique na setinha ^ perto do relógio e arraste o ícone
> para a barra, ou ligue em *Configurações ▸ Personalização ▸ Barra de tarefas ▸ Outros ícones da bandeja*.

---

## 3. Conectar ao Google (uma vez só, ~5 minutos)

O Google exige que cada app tenha uma "chave" própria. Como o app é só seu, você cria a sua:

1. Entre em https://console.cloud.google.com/ com a **mesma conta Google da agenda do celular**.
2. Crie um projeto (topo da página ▸ *Novo projeto*) — nome: `Remember`.
3. Menu ▸ **APIs e serviços ▸ Biblioteca** ▸ procure **Google Calendar API** ▸ **Ativar**.
4. Menu ▸ **APIs e serviços ▸ Tela de permissão OAuth** (ou *Google Auth Platform*):
   - Tipo de usuário: **Externo**; nome do app: `Remember`; seu e-mail onde pedir.
   - Em **Público-alvo**, adicione o seu e-mail como **usuário de teste**.
   - ⚠️ Depois clique em **Publicar app** (status "Em produção").
     Sem isso o Google desconecta você a cada **7 dias**. Não precisa passar por verificação:
     o app é só seu.
5. **APIs e serviços ▸ Credenciais ▸ Criar credenciais ▸ ID do cliente OAuth** ▸
   tipo de aplicativo **App para computador (Desktop)** ▸ Criar ▸ **Fazer download do JSON**.
6. Renomeie o arquivo baixado para **`credentials.json`** e coloque em:

   ```
   %APPDATA%\AgendaFofa\
   ```
   (cole esse caminho na barra do Explorador de Arquivos; a pasta é criada na primeira execução.
   Se o app reclamar que falta o arquivo, o botão **Abrir a pasta** leva você até lá.)
7. Abra a Remember ▸ **☁ Conectar Google**. O navegador abre: escolha sua conta.
   Vai aparecer *"O Google não verificou este app"* — é normal, é o seu próprio app:
   **Avançado ▸ Acessar Remember (não seguro) ▸ Continuar**.

Pronto. O texto ao lado do botão passa a mostrar "Sincronizado às HH:MM".

### No celular Samsung (confira uma vez)

- **Configurações ▸ Contas e backup ▸ Gerenciar contas ▸ Google ▸ Sincronizar conta** ▸
  deixe **Agenda** ligado.
- No app Agenda da Samsung, ao criar um evento, em **Calendário/Salvar em** escolha a sua
  **conta Google**. Eventos salvos em *"Meu telefone"* ou na *Conta Samsung* ficam só no celular
  e **não aparecem no PC**.

---

## 4. Usando

| Ação | Como |
|---|---|
| Novo compromisso | botão **＋ Novo**, `Ctrl+N` ou duplo clique em um dia |
| Editar | clique no evento (no calendário ou na lista ao lado) |
| Trocar de mês | `‹` `›` ou `Ctrl+←` / `Ctrl+→` |
| Voltar para hoje | botão **Hoje** ou `Ctrl+T` |
| Esconder na bandeja | `Esc` ou fechar a janela (o app **não fecha**, continua avisando) |
| Fechar de verdade | botão direito no ícone da bandeja ▸ **Sair** |
| Modo escuro / claro | botão **🌙 / ☀** no topo (a escolha fica salva) |
| Sons de alerta | botão **🔔** no topo, ou ícone da bandeja ▸ **Sons de alerta…** |

**Menu do ícone da bandeja** (botão direito): abrir, novo compromisso, sincronizar agora,
silenciar sons, iniciar com o computador, **testar alerta** e sair.

### Alertas

Cada compromisso tem um **lembrete** (na hora, 5, 10, 15, 30 min, 1 h ou 1 dia antes).
Você recebe dois avisos: o **"perto"** (sininhos suaves) e o **"na hora"** (arpejo alegre),
cada um com balãozinho no canto da tela. **Soneca** adia 5 minutos.

- O PC precisa estar ligado e com o app rodando (ele fica na bandeja, usando quase nada).
- Se o PC estava desligado/dormindo na hora, ele **não** avisa coisas de horas atrás
  (só até 10 minutos de atraso), para não encher de alertas ao acordar.
- Eventos de dia inteiro avisam às 09:00 do dia.
- **Trocar os sons:** botão **🔔** no topo (ou bandeja ▸ *Sons de alerta…*). Para cada aviso
  ("antes do horário" e "na hora") clique em **Importar…** e escolha um arquivo seu
  (`.wav`, `.mp3`, `.ogg`, `.flac`, `.m4a`…, até 20 MB). Ele toca por até 20 segundos, e
  fecha quando você clica **Ok!** no balãozinho. **Ouvir** testa, **Voltar ao padrão** restaura o sininho.
  Se o Windows não conseguir tocar o formato, o app usa o sininho padrão.
- Seus sons importados são copiados para `%APPDATA%\AgendaFofa\sounds\`, então pode apagar o original.
- Dá para **silenciar** tudo na mesma janela (os balõezinhos continuam aparecendo).

---

## 5. Limitações conhecidas

- Sincroniza só a agenda **principal** da conta Google.
- Eventos **repetidos** (toda semana etc.) aparecem como ocorrências separadas. Editar/apagar
  uma muda só aquela ocorrência. Para criar eventos repetidos, crie no celular.
- Se você mudar o **mesmo** evento no PC e no celular antes de sincronizar, vale a versão do PC.
- Os últimos 90 dias e os próximos 2 anos são sincronizados.
- Se desconectar do Google, os eventos continuam aqui, mas deixam de sincronizar.

## 6. Onde ficam seus dados

`%APPDATA%\AgendaFofa\` → `agenda.db` (seus eventos), `token.json` (login do Google),
`credentials.json` (a chave do passo 3), `sounds\`.
Para **começar do zero**, feche o app e apague essa pasta.

## 7. Estrutura do código

```
main.py              ponto de entrada, bandeja do sistema
app/mainwindow.py    janela principal (mês + painel do dia)
app/widgets.py       células do dia, cartões, janela de criar/editar
app/theme.py         cores, estilo (QSS) e o ícone
app/alerts.py        verificação de horários, balãozinho e soneca
app/sounds.py        gera, importa e toca os sons
app/soundsdialog.py  janela de sons de alerta
app/gcal.py          sincronização com o Google Agenda
app/sync.py          sincronização em segundo plano
app/storage.py       banco SQLite local
app/autostart.py     iniciar com o Windows (registro) / Linux (.desktop)
tools/               ícone e capturas de teste
```

Para mudar as cores, edite `app/theme.py` (topo do arquivo: `LIGHT` é o modo claro, `DARK` o escuro).
