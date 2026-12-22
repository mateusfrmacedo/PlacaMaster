# PlacaMaster

Monitor para Windows x64 com câmeras Intelbras via RTSP, reconhecimento local de placas brasileiras pelo [FastALPR](https://github.com/ankandrew/fast-alpr) e histórico exportável. Versão piloto para validação no local.

[**Baixar instalador para Windows x64**](https://github.com/mateusfrmacedo/PlacaMaster/releases/latest/download/PlacaMaster-Setup.exe) · [Versões e ZIP portátil](https://github.com/mateusfrmacedo/PlacaMaster/releases)

![Grade de câmeras e placas brasileiras](docs/grade.png)

Capturas feitas no macOS com o aplicativo em modo de demonstração, dados fictícios e câmeras desconectadas. Os controles do Windows podem ter aparência diferente.

## Instalação e configuração do DVR

1. Execute **PlacaMaster-Setup.exe**. A instalação é por usuário. Se preferir o ZIP, extraia a pasta inteira e mantenha a subpasta `_internal` junto do executável. Os arquivos não têm assinatura digital.
2. Abra **PlacaMaster** com internet na primeira execução para baixar os modelos. Aguarde **IA ativa**.
3. No computador conectado à rede das câmeras, clique em **+ Câmera**. Use uma conta de visualização. Nomeie a câmera conforme a posição, por exemplo *Bomba 3*.
4. Informe IP ou IP com porta, usuário, senha, canal e fluxo. Exemplo de endereço fictício `192.168.1.20:554`. Para um DVR/NVR repita o endereço e varie o canal de 1 em diante. Para câmeras IP individuais use o endereço de cada uma e normalmente o canal 1. Confirme o RTSP e a porta no aparelho. [Padrão de URL Intelbras](https://forum.intelbras.com.br/viewtopic.php?t=56068).
5. Comece com fluxo 0 (principal). O fluxo 1 (extra) reduz a carga, mas pode perder detalhes da placa. Verifique os dois se necessário. Clique no nome acima do vídeo ou use **••• → Renomear** para mudar o nome sem alterar a conexão. Os nomes dos prints são exemplos. Passagens anteriores conservam o nome da época. Use **••• → Configurar** para recadastrar ou remover uma câmera. A remoção preserva o histórico.

Dê dois cliques no vídeo para ampliar uma câmera em tela cheia com a lista lateral. Volte com **Esc** ou **Grade**. Todas continuam em análise. Mantenha o programa aberto e o computador ligado, sem suspensão. A aplicação não grava vídeos e não recupera passagens durante interrupções.

![Configuração da câmera](docs/camera.png)

Se aparecer **Sem sinal**, confira no menu de rede do gravador o endereço local, a porta RTSP (geralmente 554), a disponibilidade do serviço e a permissão de visualização do canal. Os menus variam por modelo. Teste primeiro um único canal. Se o fluxo principal estiver pesado, teste o extra em H.264, mantendo a gravação principal do DVR. Não é necessário abrir portas no roteador para uso na mesma rede local.

## Passagens e abastecimentos

* A leitura é automática. A mesma câmera precisa reconhecer a placa em dois quadros diferentes em até oito segundos. O filtro aceita os formatos brasileiros ABC1234 e ABC1D23, exige média de pelo menos 90% e nenhum caractere abaixo de 75%. Isso reduz erros, mas não garante acerto. O modelo é global e o filtro brasileiro atua depois do OCR.
* Leituras da mesma placa em qualquer câmera são agrupadas até passar cinco minutos sem detecção. A hora e a câmera exibidas são as da primeira confirmação. Retornos rápidos podem ser agrupados e períodos longos fora de vista podem gerar outra passagem. Registros anteriores à versão 0.2 mantêm a contagem original.
* Selecione a placa e clique em **Proprietário** para associar um nome. Apague o texto e confirme para remover o cadastro. O nome atual vale para todo o histórico da placa e permanece salvo até ser removido.
* Clique em **Abasteceu** para confirmar a passagem selecionada. O símbolo ✓ indica confirmação manual. **Desmarcar** desfaz a marcação.
* Clique duas vezes na placa ou busque por nome. Escolha hoje, mês atual, um dia, um mês ou todo o histórico. Os totais incluem todas as páginas. Use as setas para navegar a cada 100 registros. **Excel** exporta o filtro completo, incluindo nome, data, hora local e confirmação.
* A IA analisa a imagem mais recente de cada câmera em rodízio. O desempenho depende da máquina. Não há limite fixo de canais.

![Histórico de uma placa com três passagens e dois abastecimentos](docs/historico.png)

* O SQLite fica em `%LOCALAPPDATA%\PlacaMaster\placas.db`. A limpeza diária e na abertura exclui eventos com mais de 100 dias. Para backup feche o aplicativo e copie a pasta de dados. As conexões ficam no cofre de credenciais do usuário do Windows.
* Restrinja o acesso ao computador, banco e planilhas. Mantenha o RTSP na rede privada. Não publique imagens de clientes, placas, senhas ou tokens em issues.

## Consulta opcional de veículos

Desativada por padrão. Para habilitar, configure a variável de ambiente de usuário `API_PLACAS_TOKEN` no Windows com sua chave da [API Placas](https://apiplacas.com.br/documentacao) e reabra o programa. Isso autoriza o envio automático das novas placas aceitas à rota `basico-fipe`. Consulte os preços e as condições de tratamento de dados antes de ativar. Para desligar, remova a variável e reinicie o aplicativo.

A aplicação reaproveita os dados encontrados no mesmo mês. Pode haver novas cobranças após falhas ou respostas vazias. Modelo, cor, tipo, espécie, ano e FIPE dependem do retorno. Havendo múltiplas versões na lista FIPE o valor fica em branco. A cotação salva é a da consulta, sem atualização retroativa. O sistema não infere uso profissional pela imagem. Integração experimental sem validação com chave comercial.

## Validação no posto

Comece com uma câmera da entrada. Confira manualmente passagens de dia e à noite, incluindo motos. Compare placas corretas, incorretas e ausentes com as passagens reais. Verifique reflexos, ângulo, foco e movimento se houver falhas de leitura. Repita com todos os canais ativos e confira horários e registros no Excel.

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
