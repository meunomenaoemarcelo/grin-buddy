# GRIN

```
  (o)_(o)
 (  \_/  )     o sapinho que ajuda
 /|     |\     quem edita vídeo e as suas IAs
(_/'---'\_)
```

[English](README.md) · [Site](https://meunomenaoemarcelo.github.io/grin-buddy/pt.html) · [Ver o vídeo (1 min)](https://meunomenaoemarcelo.github.io/grin-buddy/media/grin-pt.mp4)

O GRIN é um sapinho que fica no canto da tela. Ele faz quatro coisas:

- **Vigia os seus exports.** Mostra o andamento e avisa quando o vídeo acaba ou dá erro.
- **Lembra dos seus projetos.** Solte a pasta do projeto no sapo e ela vira um *cartucho*. Quando você ejeta, ele pergunta onde você parou. Na próxima vez, ele te conta.
- **Transforma a sua fala em marcador.** Assista ao corte, diga "esse plano tá longo" e exporte as notas com os tempos em EDL, XML ou CSV.
- **Dá à sua IA um lugar para falar com você.** Claude Code, Codex ou outro agente pode mostrar o que está fazendo, perguntar antes de continuar e ler as suas notas.

Ele roda no seu computador. Não tem conta, telemetria nem chave de API.

![O GRIN com dois trabalhos, um projeto, a aba de revisão e uma pergunta de um agente](docs/media/window.png)

![Falar "esse plano está longo" enquanto assiste o corte põe um marcador na timeline](docs/media/grin-markers.gif)

## Instalar

**Windows, sem Python.** Baixe o `GRIN-windows.zip` da [última versão](https://github.com/meunomenaoemarcelo/grin-buddy/releases/latest), descompacte onde quiser e abra o `grin.exe`. As notas de voz já vêm junto. Para agentes e linha de comando, use o caminho completo do `grin.exe` onde esta página diz `grin`.

**Com Python.** Você precisa do [Python 3.10 ou mais novo](https://www.python.org/downloads/). No terminal:

```
pip install "grin-buddy[voice] @ https://github.com/meunomenaoemarcelo/grin-buddy/archive/refs/tags/v0.1.1.zip"
grin
```

O `[voice]` instala o reconhecimento de fala, [faster-whisper](https://github.com/SYSTRAN/faster-whisper). Tire se você só quer digitar as notas. O modelo de voz é baixado no primeiro uso e depois funciona sem internet.

Se o terminal não achar o `grin`, use `python -m grin`.

O [ffmpeg](https://ffmpeg.org/download.html) é opcional. Com ele, o GRIN sabe o FPS do vídeo e guarda uma imagem de cada nota.

## O que funciona hoje

Esta é a versão 0.1. Prefiro dizer o que falta a deixar você descobrir.

| | Situação |
|---|---|
| Windows 11 | Feito e testado aqui |
| macOS e Linux | Escrito para funcionar lá, mas ninguém testou ainda. Sem atalho, arrastar ou notificação |
| ffmpeg, Blender e scripts, com `grin run` | Andamento em % |
| Andamento do render no DaVinci Resolve | O GRIN Watch Renders indicou 40% e conclusão numa fila simulada no interpretador Lua do Resolve 21.1.1. Falta testar um render real |
| Premiere, Media Encoder e outros editores | "Exportando" e "pronto", vigiando a pasta de exports. Sem %, porque eles não informam |
| Marcadores no Resolve | Exportação EDL testada a 24 fps. O GRIN Import Markers evitou duplicatas numa timeline simulada. Falta testar as duas formas de importação dentro do Resolve |
| Marcadores no Premiere | Por XML, que abre como uma sequência nova. Ainda não testado dentro do Premiere |

Se você testar algo da tabela que diz "ainda não", [abra uma issue](https://github.com/meunomenaoemarcelo/grin-buddy/issues) e conte como foi.

## Usar

**O sapo.** `Win+Shift+G` chama o GRIN. Digite `/` para ver os comandos. Arraste para onde quiser. Para trocar o atalho, use `grin set hotkey ctrl+alt+g` e abra o GRIN de novo.

**Exports.** Na primeira vez, o GRIN pergunta em que pasta eles caem. Para ver a porcentagem, rode o comando por ele:

```
grin run -- ffmpeg -i corte.mov -c:v libx264 corte.mp4
grin run --name "Render do título" -- blender -b titulo.blend -s 1 -e 240 -a
```

**DaVinci Resolve.** Digite `/resolve` uma vez e reinicie o Resolve. Depois escolha *Workspace > Scripts > GRIN Watch Renders*. Ele só lê a fila de render.

**Modo Visão.** Digite `/review` e escolha um mp4. Fale enquanto assiste. Pode pausar, voltar e mudar a velocidade: cada nota fica no tempo certo. Confira o texto e salve. Você recebe:

| Arquivo | Para |
|---|---|
| `markers-premiere.xml` | Premiere: *Arquivo > Importar* |
| `markers-resolve.edl` | Resolve: *Timeline > Import > Timeline Markers from EDL*. Outra opção é o *GRIN Import Markers*, que lê diretamente a última revisão salva |
| `markers.csv` | Planilhas e outros editores |
| `notes.md`, `review.json`, `frames/` | Você e a sua IA |

O tempo conta do primeiro quadro do vídeo. Por isso, exporte a timeline inteira.

## Para as IAs

O GRIN é um servidor [MCP](https://modelcontextprotocol.io):

```
claude mcp add grin -- grin mcp
codex mcp add grin -- grin mcp
```

| Ferramenta | O que faz |
|---|---|
| `grin_state` | Trabalhos rodando, projeto, onde você parou, decisões |
| `grin_notes` | A última revisão, com tempos e imagens |
| `grin_progress` | Mostra uma tarefa na tela |
| `grin_ask`, `grin_answer` | Faz uma pergunta com botões |

Experimente: *"Leia as minhas notas do GRIN e faça uma lista de cortes."* Agentes sem MCP usam a linha de comando. Veja o [AGENTS.md](AGENTS.md).

## O que o GRIN não faz

- Não apaga, move nem renomeia os seus arquivos.
- Não muda os seus projetos. Os marcadores vão para arquivos novos, ou para o Resolve quando você roda o script.
- Não envia nada para lugar nenhum. Só o modelo de voz é baixado, uma vez. Um agente que você conectar consegue ler as suas notas e pode enviá-las para a empresa dele.
- Nada pisca.

Os arquivos do GRIN ficam em `%LOCALAPPDATA%\GRIN` (Windows), `~/Library/Application Support/GRIN` (macOS) ou `~/.local/share/grin` (Linux). Apague a pasta e ele esquece tudo.

## Ajudar

As [issues](https://github.com/meunomenaoemarcelo/grin-buddy/issues) têm boas primeiras contribuições. O [CONTRIBUTING.md](CONTRIBUTING.md) explica como rodar os testes. Pode escrever em português.

Feito por [meunomenaoemarcelo](https://github.com/meunomenaoemarcelo) com Claude e Codex. [Licença MIT](LICENSE). Sem vínculo com Adobe, Blackmagic Design, Anthropic ou OpenAI.
