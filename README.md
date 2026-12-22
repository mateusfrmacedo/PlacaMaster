# PlacaMaster

Monitor para Windows x64 com câmeras Intelbras via RTSP, reconhecimento local de placas brasileiras pelo [FastALPR](https://github.com/ankandrew/fast-alpr) e histórico exportável. Versão piloto para validação no local.

## Instalação

1. Baixe **PlacaMaster-Windows.zip** em [Releases](https://github.com/mateusfrmacedo/PlacaMaster/releases/latest). Extraia a pasta inteira e mantenha a subpasta `_internal` junto do executável.
2. Abra **PlacaMaster.exe** com acesso à internet na primeira execução para baixar os modelos. Aguarde **IA ativa**. O pacote não tem assinatura digital.
3. No computador conectado à rede das câmeras, clique em **+ Câmera**. Use uma conta de visualização. Nomeie a câmera conforme a posição, por exemplo *Bomba 3*.
4. Informe IP ou IP com porta, usuário, senha, canal e fluxo. Exemplo de endereço fictício `192.168.1.20:554`. Para um DVR/NVR repita o endereço e varie o canal de 1 em diante. Para câmeras IP individuais use o endereço de cada uma e normalmente o canal 1. Confirme o RTSP e a porta no aparelho. [Padrão de URL Intelbras](https://forum.intelbras.com.br/viewtopic.php?t=56068).
5. Comece com fluxo 0 (principal). O fluxo 1 (extra) reduz a carga, mas pode perder detalhes da placa. Verifique os dois se necessário. Use **•••** para recadastrar ou remover uma câmera. A remoção preserva o histórico.

Dê dois cliques no vídeo para ampliar uma câmera em tela cheia com a lista lateral. Volte com **Esc** ou **Grade**. Todas continuam em análise. Mantenha o programa aberto e o computador ligado, sem suspensão. A aplicação não grava vídeos e não recupera passagens durante interrupções.

## Leitura e histórico

* A IA analisa a imagem mais recente de cada câmera em rodízio. A quantidade de quadros analisados depende da máquina. Não há limite fixo de canais. Verifique o uso de CPU e memória ao adicionar câmeras.
* O filtro inicial de 90% usa a média da confiança dos caracteres. Ajuste entre 80 e 100%. Só entram formatos ABC1234 e ABC1D23. Mesmo 100% pode conter erro. Leituras da mesma placa na mesma câmera só geram nova passagem após 30 segundos sem uma leitura aceita.
* A lista exibe até 500 resultados recentes. Digite parte da placa para filtrar. Selecione a linha para ver os dados opcionais. **Excel** exporta todo o histórico correspondente ao filtro. Limpe o campo para incluir todas as placas. Data e hora são as do computador.
* O SQLite fica em `%LOCALAPPDATA%\PlacaMaster\placas.db`. A limpeza diária e na abertura exclui eventos com mais de 100 dias. Para backup feche o aplicativo e copie a pasta de dados. As conexões ficam no cofre de credenciais do usuário do Windows.
* Restrinja o acesso ao computador, banco e planilhas. Mantenha o RTSP na rede privada. Não publique imagens de clientes, placas, senhas ou tokens em issues.

## Consulta opcional de veículos

Desativada por padrão. Para habilitar, configure a variável de ambiente de usuário `API_PLACAS_TOKEN` no Windows com sua chave da [API Placas](https://apiplacas.com.br/documentacao) e reabra o programa. Isso autoriza o envio automático das novas placas aceitas à rota `basico-fipe`. Consulte os preços e as condições de tratamento de dados antes de ativar. Para desligar, remova a variável e reinicie o aplicativo.

A aplicação reaproveita os dados encontrados no mesmo mês. Pode haver novas cobranças após falhas ou respostas vazias. Modelo, cor, tipo, espécie, ano e FIPE dependem do retorno. Havendo múltiplas versões na lista FIPE o valor fica em branco. A cotação salva é a da consulta, sem atualização retroativa. O sistema não infere uso profissional pela imagem. Integração experimental sem validação com chave comercial.

## Validação no posto

Comece com uma câmera da entrada. Confira manualmente passagens de dia e à noite, incluindo motos. Compare placas corretas, incorretas e ausentes com as passagens reais. Verifique reflexos, ângulo, foco e movimento antes de reduzir a confiança. Repita com todos os canais ativos e confira horários e registros no Excel.

## Desenvolvimento

Use Python 3.13 com Tk. No PowerShell execute na pasta do projeto

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m unittest
.venv\Scripts\python app.py --test
.venv\Scripts\python app.py
```

O teste do aplicativo usa imagens sintéticas e banco temporário. O fluxo Windows empacota com PyInstaller e testa o executável antes de publicar tags de versão. Confira as licenças das dependências e dos pesos dos modelos antes de distribuir ou implantar comercialmente.
