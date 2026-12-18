# GRIN

```
  (o)_(o)
 (  \_/  )     o sapinho que ajuda
 /|     |\     quem edita vídeo e as suas IAs
(_/'---'\_)
```

[English](README.md) · [Site](https://meunomenaoemarcelo.github.io/grin-buddy/pt.html) · [Ver o vídeo (1 min)](https://meunomenaoemarcelo.github.io/grin-buddy/media/grin-pt.mp4)

O GRIN é um sapinho que fica no canto da tela. Ele faz quatro coisas:

- **Vigia os seus exports.** Avisa quando um arquivo estabiliza e mostra o progresso informado por comandos.
- **Lembra dos seus projetos.** Solte a pasta do projeto no sapo e ela vira um *cartucho*. Quando você ejeta, ele pergunta onde você parou. Na próxima vez, ele te conta.
- **Transforma a sua fala em marcador.** Assista ao corte, diga "esse plano tá longo" e exporte as notas com os tempos em EDL, XML ou CSV.
- **Dá à sua IA um lugar para falar com você.** Claude Code, Codex ou outro agente pode mostrar o que está fazendo, perguntar antes de continuar e ler as suas notas.

Ele roda no seu computador. Não tem conta, telemetria nem chave de API.

![O GRIN com dois trabalhos, um projeto, a aba de revisão e uma pergunta de um agente](docs/media/window.png)

![Falar "esse plano está longo" enquanto assiste o corte põe um marcador na timeline](docs/media/grin-markers.gif)

## Instalar

**Windows, sem Python.** Baixe o `GRIN-windows.zip` da [última versão](https://github.com/meunomenaoemarcelo/grin-buddy/releases/latest), descompacte onde quiser e abra o `grin.exe`. As notas de voz já vêm junto. Para agentes e linha de comando, use o caminho completo do `grin.exe` onde esta página diz `grin`.

Se a versão incluir o arquivo `SHA256SUMS`, baixe-o junto com o ZIP. Antes de descompactar, rode os comandos abaixo no PowerShell com o GitHub CLI instalado. Compare o hash com o valor em `SHA256SUMS` e verifique a origem da compilação. Se os valores forem diferentes ou a verificação falhar, não abra o ZIP.

```powershell
Get-FileHash .\GRIN-windows.zip -Algorithm SHA256
gh attestation verify GRIN-windows.zip --repo meunomenaoemarcelo/grin-buddy --source-ref refs/tags/v0.2.2
```

**Com Python.** Você precisa do [Python 3.10 ou mais novo](https://www.python.org/downloads/). No terminal:

```
pip install "grin-buddy[voice] @ https://github.com/meunomenaoemarcelo/grin-buddy/archive/refs/tags/v0.2.2.zip"
grin
```

O `[voice]` instala o reconhecimento de fala, [faster-whisper](https://github.com/SYSTRAN/faster-whisper). Tire se você só quer digitar as notas. O modelo de voz é baixado no primeiro uso e depois funciona sem internet.

Se o terminal não achar o `grin`, use `python -m grin`.

O [ffmpeg](https://ffmpeg.org/download.html) é opcional. Com ele, o GRIN sabe o FPS do vídeo e guarda uma imagem de cada nota.

## O que funciona hoje

Isto descreve a versão 0.2.2, a última publicada. Prefiro dizer o que falta a deixar você descobrir.

| | Situação |
|---|---|
| Windows 11 | Feito e testado aqui |
| macOS e Linux | Escrito para funcionar lá, mas ninguém testou ainda. Sem atalho, arrastar ou notificação |
| ffmpeg, Blender e scripts, com `grin run` | Andamento em % |
| Render no Resolve Free 21.1.1 | A pasta vigiada indicou andamento e conclusão de um MP4. O GRIN Watch Renders não conseguiu gravar a porcentagem |
| Exportação no Premiere Pro 2022 | A pasta vigiada indicou andamento e conclusão de um AVI, sem porcentagem. Fila do Media Encoder sem teste real |
| Marcadores no Resolve Free 21.1.1 | O EDL importou os dois textos nos quadros 60 e 246 a 24 fps. O GRIN Import Markers não conseguiu ler a revisão |
| Marcadores no Premiere Pro 2022 | O XML criou uma sequência com os dois textos nos quadros 60 e 246 a 24 fps |

Se você testar algo da tabela que diz "ainda não", [abra uma issue](https://github.com/meunomenaoemarcelo/grin-buddy/issues) e conte como foi.

## Adaptadores opcionais

Estes adaptadores vêm nas versões publicadas desde a 0.2.0, incluindo a 0.2.2.

Em `/apps` → **Pastas de saída e notas**, escolha o app. **Escolher pasta** guarda uma pasta local por app em `watches.json`. O sapo vigia essa pasta sempre que estiver aberto. **Parar de vigiar** revoga essa escolha. **Exportar última revisão** cria uma cópia das notas em uma subpasta nova de `exports` do GRIN. O XML do Premiere inclui o caminho local do vídeo. Exportar notas não ativa a vigilância.

O nível básico reúne detecção manual, filtro de arquivos e notas legíveis de uma revisão de vídeo. Os campos de documento, camada, prancheta, foto e classificação ficam para preenchimento manual. Confira o início da sessão antes de usar o timecode sem drop-frame. O GRIN não converte segundos em compassos.

**Testado de verdade** indica um ensaio anterior no Windows da função descrita. **Testado com arquivo de exemplo** cobre os testes locais do GRIN sem validar o aplicativo. Final Cut Pro e Logic Pro exigem Mac. Para Avid, CapCut e Pro Tools, as APIs restritas limitam a integração à pasta e à leitura externa.

| Aplicativo | Validação | O que foi conferido |
|---|---|---|
| Premiere Pro | testado de verdade | XML e AVI, Premiere 2022 |
| After Effects | testado com arquivo de exemplo | EXR, quadros e log simulado de aerender |
| Media Encoder | testado com arquivo de exemplo | MP4 e notas em segundos |
| DaVinci Resolve | testado de verdade | EDL e MP4, Free 21.1.1 |
| Final Cut Pro | testado com arquivo de exemplo | MP4 e quadros desde zero |
| Avid Media Composer | testado com arquivo de exemplo | MP4 e TC inicial da revisão |
| CapCut | testado com arquivo de exemplo | Detecção local, MP4 e segundos |
| Photoshop | testado com arquivo de exemplo | PNG e lista por camada |
| Lightroom Classic | testado com arquivo de exemplo | Detecção local, JPEG e campos de ID e classificação |
| Illustrator | testado com arquivo de exemplo | SVG e lista por prancheta |
| Audition | testado com arquivo de exemplo | WAV e segundos |
| Pro Tools | testado com arquivo de exemplo | WAV e TC inicial da revisão |
| Logic Pro | testado com arquivo de exemplo | WAV e segundos |
| Ableton Live | testado com arquivo de exemplo | WAV e segundos |
| REAPER | testado com arquivo de exemplo | WAV e segundos |
| Audacity | testado de verdade | TXT importado e reexportado em 3.7.9 |
| Blender | testado de verdade | Quadro, animação e cancelamento em 5.2.3 LTS |
| Cinema 4D | testado com arquivo de exemplo | EXR e quadros desde zero |
| OBS Studio | testado com arquivo de exemplo | MP4 e eventos simulados de gravação |
| HandBrake | testado de verdade | CLI 1.11.2, duas passagens, falha e cancelamento |

```powershell
python -m grin apps --catalog
python -m grin apps --watch reaper "D:\Exports"
python -m grin apps --notes reaper
python -m grin apps --unwatch reaper
```

Use apenas pastas locais, sem montagens de rede. O GRIN ignora arquivos antigos até mudarem. Após 20 s sem mudanças e um teste de abertura, **Arquivo estável** vale para um único arquivo. Uma pausa pode gerar um falso aviso. A pasta não identifica quem gravou, nem garante sucesso ou fim de uma sequência. Evite combinar uma ponte e a pasta para a mesma saída. A pasta geral de `/watch` é independente.

- **After Effects** — Ao iniciar `aerender` por `grin run --`, o leitor experimental usa contadores explícitos de quadros e duração. O código de saída determina o resultado do processo.
- **OBS Studio** — Ative a função extra, consulte `python -m grin apps --obs` e adicione esse arquivo manualmente em *Tools > Scripts* com Python configurado. Ele comunica início, pausa, retomada e parada localmente. A parada não comprova a integridade da gravação. Para remover, retire o script nessa janela e desative a função no GRIN.
- **Resolve** — Só use `/resolve` se quiser instalar os dois scripts. Para remover, feche o Resolve e retire `GRIN Import Markers.lua` e `GRIN Watch Renders.lua` da pasta `Fusion/Scripts/Utility` do usuário. Veja o aviso sobre o `latest-markers.tsv` mais abaixo.

No sapo, abra `/apps`. Procure aplicativos ou escolha à mão, marque as funções desejadas e clique em **Ativar selecionados**. Use **Desativar** na mesma tela para interromper os avisos. Os trabalhos em andamento continuam no programa. A busca consulta nomes locais, pastas convencionais e PATH. `python -m grin apps` só lista pistas, sem guardar o inventário nem executar programas.

- **Audacity** — Salve uma revisão nova. Em *File > Import > Labels*, abra `labels-audacity.txt` com o áudio alinhado ao início do vídeo. Não precisa de mod-script-pipe.
- **HandBrakeCLI** — Instale a CLI separadamente e informe o caminho completo se estiver fora do PATH. Confira entrada, opções e saída nova antes de executar. O GRIN pede JSON e estima o percentual dando o mesmo peso a cada passagem. A fila gráfica não é monitorada.
- **Blender** — O script opcional `grin/blender_bridge.py` lê eventos de render e grava o progresso local sem nomes de cenas. Carregue-o com `-P` só na sessão desejada. Para remover, reinicie sem `-P`. Use uma saída nova e evite combinar a ponte com `grin run` para o mesmo render.

Exemplos em PowerShell, com os executáveis no PATH e arquivos de entrada próprios.

```powershell
python -m grin run -- HandBrakeCLI -i input.mp4 -o new.mp4 -e x264 -b 700 --multi-pass
$bridge = python -m grin apps --blender
blender -b scene.blend -P "$bridge" -o "//new-render/frame_####" -f 1
```

## Usar

**O sapo.** `Win+Shift+G` chama o GRIN. Digite `/` para ver os comandos. Arraste para onde quiser. Para trocar o atalho, use `grin set hotkey ctrl+alt+g` e abra o GRIN de novo.

**Exports.** Na primeira vez, o GRIN pergunta em que pasta eles caem. Para ver a porcentagem, rode o comando por ele:

```
grin run -- ffmpeg -i corte.mov -c:v libx264 corte.mp4
grin run --name "Render do título" -- blender -b titulo.blend -s 1 -e 240 -a
```

**DaVinci Resolve.** Use `/watch` antes de exportar. No Resolve Free 21.1.1, os scripts instalados por `/resolve` não têm acesso a arquivos via Lua. Para os marcadores, use o EDL.

**Aviso sobre o `latest-markers.tsv`.** Cada revisão salva sobrescreve um único arquivo global, `latest-markers.tsv`, na pasta do GRIN. Ele não pertence a um projeto. O script antigo `GRIN Import Markers.lua` lê esse arquivo e, por isso, importa a última revisão salva, que pode ser de outro projeto. O arquivo também guarda o texto das notas em texto puro. Confira qual revisão você salvou por último antes de rodar o script.

**Modo Visão.** Digite `/review` e escolha um mp4. Fale enquanto assiste. Pode pausar, voltar e mudar a velocidade: cada nota fica no tempo certo. Confira o texto e salve. Você recebe:

| Arquivo | Para |
|---|---|
| `markers-premiere.xml` | Inclui o caminho local do vídeo. Confira antes de compartilhar. Premiere: *Arquivo > Importar* |
| `markers-resolve.edl` | No Media Pool, clique com o botão direito na timeline e escolha *Timelines > Import > Timeline Markers from EDL* |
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
- O GRIN exporta os marcadores em arquivos separados. Rodar um script de importação no editor pode adicionar marcadores ao projeto aberto.
- Não envia nada para lugar nenhum. Só o modelo de voz é baixado, uma vez. Um agente que você conectar consegue ler as suas notas e pode enviá-las para a empresa dele.
- Nada pisca.

Os arquivos do GRIN ficam em `%LOCALAPPDATA%\GRIN` (Windows), `~/Library/Application Support/GRIN` (macOS) ou `~/.local/share/grin` (Linux). Apague a pasta e ele esquece tudo.

## Em desenvolvimento (0.3.0.dev1, não publicado)

Os downloads da 0.2.2 acima ainda não incluem estas funções experimentais. Rode `python -m grin` na pasta do código em desenvolvimento ou veja [como usar a janela e montar a versão portátil](docs/UX.md) no Windows.

Clique em **Ligar Modo Visão** e escolha um vídeo local. O [Modo Visão](docs/VISION.md) aceita notas digitadas, prévias de fala ao vivo e transcrição ao parar. O [player do Windows](docs/PLAYER.md) usa WebView2 quando disponível. Clique em **Abrir no navegador** antes de [gravar a tela](docs/CAPTURE.md). A primeira transcrição pode baixar um modelo.

- [Histórico de revisões](docs/HISTORY.md). Use `/history` para resolver ou reabrir notas de diferentes cortes do mesmo projeto.
- [Conferência antes da entrega](docs/PREFLIGHT.md). Rode `grin preflight VIDEO` com o FFmpeg local para conferir possíveis trechos de tela preta, silêncio e imagem congelada.
- [Tour](docs/ONBOARDING.md). Experimente uma revisão simulada sem precisar de um vídeo seu.

Em **Mais ações → Painéis de edição**, escolha o [painel CEP sem assinatura para Premiere Pro 2022](docs/PREMIERE.md) ou a [janela Lua do Resolve](docs/RESOLVE.md). O Premiere pode exigir um ambiente de desenvolvimento CEP. No Resolve, o suporte varia conforme a edição. Os dois ainda precisam de testes nos editores reais. Os scripts avulsos continuam disponíveis em `/export`. Trabalhe numa cópia da sequência. Se a importação for interrompida após a confirmação, alguns marcadores podem já ter entrado.

O `latest-markers.tsv` antigo continua global. Leia o aviso em [Usar](#usar).

## Ajudar

As [issues](https://github.com/meunomenaoemarcelo/grin-buddy/issues) têm boas primeiras contribuições. O [CONTRIBUTING.md](CONTRIBUTING.md) explica como rodar os testes. Pode escrever em português.

Feito por [meunomenaoemarcelo](https://github.com/meunomenaoemarcelo) com Claude e Codex. [Licença MIT](LICENSE). Sem vínculo com Adobe, Blackmagic Design, Anthropic ou OpenAI.
