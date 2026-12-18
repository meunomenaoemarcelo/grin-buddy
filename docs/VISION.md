# Modo Visão · Vision mode

## Português

1. Clique em **LIGAR MODO VISÃO** na tela inicial ou na aba **Modo Visão** e escolha um vídeo local. Não é preciso configurar um projeto, instalar um assistente de IA ou fornecer uma chave de API.
2. Escolha **Live** para ver a última frase reconhecida enquanto assiste ou **Depois** para transcrever só ao parar. A opção inicial é **Depois**. Também dá para usar apenas notas digitadas.
3. Inicie a revisão com voz e autorize o microfone se quiser falar. Se o player não permitir microfone, captura de tela ou downloads, volte à aba da revisão e clique em **Abrir no navegador** antes de gravar.
4. Pare a revisão. Confira e ajuste o texto antes de salvar os marcadores.

A prévia Live analisa blocos de aproximadamente seis segundos. Pode cortar uma frase ou ignorar uma prévia quando o computador está ocupado. Os dois modos usam a gravação contínua completa do microfone para preparar as notas finais, com os tempos corrigidos pelas pausas e mudanças de posição no vídeo. O texto provisório não gera marcadores duplicados.

O reconhecimento usa o modelo local do Whisper. O primeiro uso pode precisar de internet para baixar o modelo. Se a biblioteca estiver ausente, o Live fica indisponível. Se o modelo falhar, continue digitando. A gravação de voz recebida pelo GRIN fica na pasta da sessão, em `voice.webm`. O arquivo de áudio e as notas podem conter dados privados.

## English

1. Click **START VISION MODE** on Home or Review and select a local video. No project setup, AI assistant or API key is required.
2. Choose **Live** to preview recent speech while watching or **After stopping** to transcribe afterward. The latter is the default. Typed notes work without voice recognition.
3. Start a voice review and allow microphone access if you want to speak. If the player cannot access your microphone, capture the screen or save downloads, choose **Open in browser** on the Review tab before recording.
4. Stop the review and check the text before saving markers.

Live uses approximately six-second previews. A preview may cut off a sentence or be skipped while the model is busy. Both modes transcribe the complete continuous microphone recording after you stop. GRIN accounts for pauses and seeking when placing final notes. Previews never create duplicate markers.

Voice recognition uses a local Whisper model. Its first download may require internet access. Live is disabled without the speech library. If the model fails, keep typing notes. Microphone audio received by GRIN stays in the session folder as `voice.webm`. The recording and notes may contain private information.
