# Como o GRIN funciona por dentro

Um guia para quem quer consertar o GRIN sem depender de uma IA. Leia na ordem: cada parte usa a anterior.
Leva uns 40 minutos com o código aberto ao lado.

## A ideia central: tudo é arquivo

O GRIN não tem servidor nem banco de dados. Cada coisa que ele sabe é um arquivo JSON pequeno numa pasta
(`%LOCALAPPDATA%\GRIN` no Windows):

| Pasta ou arquivo | O que guarda | Quem escreve | Quem lê |
|---|---|---|---|
| `progress/<id>.json` | um trabalho em andamento (render, export, tarefa de IA) | `grin run`, `grin mark`, adaptadores, agentes | o sapo |
| `asks/<id>.json` | uma pergunta de um agente e a resposta | o agente pergunta, o sapo responde | os dois |
| `cartridges/*.grin` | a memória de um projeto (onde parou, próximo passo, decisões) | o sapo e `grin note` | o sapo e `grin state` |
| `reviews/<data>/` | uma revisão por voz: áudio, notas, marcadores, imagens | a página de revisão | `grin notes` e agentes |
| `config.json`, `adapters.json`, `watches.json` | suas escolhas | o sapo e `grin set` | todo mundo |

Por isso qualquer programa, em qualquer linguagem, conversa com o GRIN: basta escrever um arquivo.
E se o sapo fechar, nada se perde.

## 1. `store.py`: ler e gravar sem estragar nada (comece aqui)

- `read(path)` devolve um dicionário, ou `{}` se o arquivo não existe, está quebrado ou é grande demais. Nunca dá erro.
- `write_text` grava num arquivo temporário e depois troca de uma vez (`os.replace`). Quem estiver lendo
  nunca vê metade de um arquivo. No Windows, se outro programa estiver segurando o arquivo, ele tenta de novo algumas vezes.
- `locked(path)` é uma trava entre processos: cria `<arquivo>.lock` e só um processo por vez entra.
  Use sempre que for **ler, mudar e gravar** o mesmo arquivo que outro processo também muda (configuração,
  decisões de um cartucho). Sem ela, o último a gravar apaga a mudança do outro. Uma trava com mais de 15 s
  é sobra de um programa que caiu e é tomada de volta.

## 2. `progress.py`: o protocolo de progresso

- `mark(id, nome, pct, ...)` publica ou atualiza um trabalho. Ele também calcula o tempo restante (`eta`)
  a partir de quanto o % andou desde o começo.
- `items()` é o que o sapo mostra: valida cada arquivo, esconde os terminados há mais de 30 min e
  marca como "parado" o que ficou 10 min sem notícia.
- O formato está documentado em `AGENTS.md`. Mudar esse formato quebra scripts de outras pessoas: só acrescente campos.

## 3. `run.py` e os adaptadores: de onde vem o %

- `grin run -- ffmpeg ...` roda o comando, lê a saída dele e transforma em `progress.mark`. O `Reader` de `run.py`
  entende ffmpeg e Blender.
- `adapters/` tem um arquivo por app (Resolve, Premiere, Audacity, HandBrake, Blender...). Cada um diz como
  detectar o app, que tipo de arquivo ele exporta e em que formato as notas viram marcadores.
  `adapters/__init__.py` tem o registro (`REGISTRY`) e as escolhas da pessoa (`choices()`): **nada funciona sem ela aceitar**.
- `watch.py` vigia as pastas de export. Um arquivo novo vira um trabalho; quando ele passa 20 s sem mudar e
  dá para abrir, vira "pronto". É uma suposição: uma pausa longa no meio do export engana.

## 4. `review.py`: a revisão por voz (a parte mais delicada)

1. `serve(video)` sobe um servidor só em `127.0.0.1`, numa porta aleatória, com uma chave secreta na URL.
   `allowed()` recusa qualquer pedido sem a chave ou vindo de outro site.
2. A página (`grin/web/`) toca o vídeo, grava o microfone e manda o áudio em pedaços (`/audio`). Ela também
   manda a "trilha" (`track`): em que ponto do vídeo você estava a cada momento, mesmo pausando ou voltando.
3. Em `/stop`, uma thread separada (`listen`) transcreve com o faster-whisper. `video_time` usa a trilha para
   transformar "segundo 12 da gravação" em "segundo 47 do vídeo".
4. Em `/save`, `markers.export` grava as notas em todos os formatos (Premiere XML, Resolve EDL, CSV, Markdown, JSON).

Se a transcrição falhar, o áudio fica salvo na pasta da revisão. Nada se perde.

## 5. `mcp.py`: como as IAs falam com o GRIN

Um servidor MCP que conversa por entrada e saída padrão (stdio). São só 5 ferramentas, e nenhuma apaga,
move ou executa nada: ler o estado, ler as notas, mostrar progresso, perguntar e ler a resposta.
Se um dia alguém propuser uma ferramenta que mexe nos seus arquivos, a resposta é não.

## 6. `cli.py`: o comando `grin`

`parser()` define os comandos. `COMMANDS` liga cada um a uma função `cmd_*`. Para criar um comando novo:
acrescente no `parser()`, escreva `cmd_novo(a)` e ponha na tabela. Cada função importa só o que usa, para o
`grin mark` continuar instantâneo.

## 7. `ui/`: o sapo

Uma janela Tk sem moldura, dividida em partes que viram uma classe só (`Window`):

- `rows.py`: **o que** mostrar. Cada aba vira uma lista de linhas `(tipo, dados)`. Não desenha nada.
- `drawing.py`: **como** desenhar essas linhas no canvas.
- `actions.py`: o que cada clique e cada comando `/...` faz.
- `mouse.py`: arrastar, clicar e o menu do botão direito.
- `theme.py`: cores e tamanhos.
- `__init__.py`: monta tudo e tem o relógio (`timer`), que a cada 0,8 s relê os arquivos e redesenha.

Regra de ouro da tela: **nada pisca**. Cada quadro do sapo fica pelo menos 0,8 s.

## Como mexer com segurança

1. `python -m unittest discover tests`: os testes usam pastas temporárias e nunca tocam o seu GRIN de verdade.
2. `ruff check grin tests`: acha imports esquecidos, erros bobos e funções complicadas demais.
3. Para testar a janela sem bagunçar a sua: `$env:GRIN_HOME="C:\temp\grin-teste"; python -m grin`.
4. Na dúvida sobre um arquivo, comece pelo topo: cada módulo abre com uma frase dizendo para que serve.

## Onde um bug costuma estar

| Sintoma | Olhe primeiro |
|---|---|
| Um render não aparece | `run.py` (`Reader`) ou o adaptador do app |
| "Pronto" cedo ou tarde demais | `watch.py` (`QUIET`, `finished`) |
| A voz não vira texto | `review.py` (`decode`, `transcribe`) e o `faster-whisper` instalado |
| Marcador no tempo errado | `review.video_time` e `timing.py` (FPS, timecode inicial) |
| O sapo não abre ou fecha sozinho | `ui/__init__.py` (`timer`) e o arquivo de erro do Windows |
| Configuração "volta" sozinha | alguém gravou sem `store.locked` |
