# PlacaMaster

Monitor para Windows x64 e macOS Apple Silicon com Intelbras, RTSP personalizado, webcam USB e Câmera de Continuidade no Mac, reconhecimento local de placas brasileiras pelo [FastALPR](https://github.com/ankandrew/fast-alpr) e histórico exportável. Versão piloto para validação no local.

[**Baixar para Mac com Apple Silicon**](https://github.com/mateusfrmacedo/PlacaMaster/releases/latest/download/PlacaMaster-Apple-Silicon.dmg) · [**Baixar instalador para Windows x64**](https://github.com/mateusfrmacedo/PlacaMaster/releases/latest/download/PlacaMaster-Setup.exe) · [Versões e ZIP portátil](https://github.com/mateusfrmacedo/PlacaMaster/releases)

### Windows 7 SP1 de 64 bits

[Instalador Win7](https://github.com/mateusfrmacedo/PlacaMaster/releases/download/win7-0.11.0/PlacaMaster-Win7-x64-Setup.exe) · [ZIP portátil Win7](https://github.com/mateusfrmacedo/PlacaMaster/releases/download/win7-0.11.0/PlacaMaster-Win7-x64.zip)

Esta edição experimental evita o erro de inicialização referente a `api-ms-win-core-path-l1-1-0.dll`. Confira **Win + Pause → Tipo de sistema** e o Service Pack. Instale e abra **PlacaMaster-Win7-x64**. O atalho antigo abre a edição moderna. Para usar o ZIP, extraia a pasta inteira. Não execute as duas edições ao mesmo tempo, pois compartilham o banco e o cofre local.

A compilação usa Python 3.8, Qt 5 e ONNX Runtime com os dois modelos padrão do FastALPR. O código de inferência adaptado está em [win7/engine.py](win7/engine.py). O [fluxo de compilação](.github/workflows/win7.yml) cria uma cópia temporária do código, verifica os modelos e examina as dependências dos binários. O instalador foi testado no Windows Server 2022. A execução no Windows 7 real ainda precisa ser confirmada. Esta edição requer 64 bits e não instala atualizações da edição moderna.

O [Windows 7 está fora de suporte](https://learn.microsoft.com/en-us/lifecycle/products/windows-7). Use o SP1 com as atualizações disponíveis e mantenha a rede das câmeras isolada. Não baixe DLLs avulsas.

![Grade de câmeras e placas brasileiras](docs/grade.png)

Capturas da interface PySide6 no macOS com cenas geradas por IA e registros fictícios. As placas dos cartões são exemplos independentes das imagens. A aparência pode variar no Windows.

Passe o ponteiro sobre o vídeo para revelar os controles. Na barra superior, abra **Configurações** (engrenagem) para verificar atualizações ou exportar as passagens filtradas para Excel. Use o sino para silenciar os avisos comuns. O botão ao lado do sino oculta o histórico sem interromper as leituras.

## Buscar câmeras na rede

1. Conecte o computador à mesma rede local das câmeras ou do DVR. No Windows, permita o acesso do aplicativo à rede privada do posto caso o sistema solicite.
2. Abra **+ Câmera → Intelbras → Buscar na rede**. Aguarde cerca de quatro segundos e selecione um dispositivo na lista.
3. Confira o IP e a porta RTSP (normalmente 554). Digite o usuário e a senha de visualização. Se o DVR aparecer uma vez, repita o cadastro para cada canal, mudando o número e o nome da câmera.
4. Use **Testar conexão** e confira a imagem antes de salvar. A descoberta não envia credenciais. Ao selecionar um IP diferente, o formulário limpa os dados de acesso anteriores.

A busca usa ONVIF via WS-Discovery na interface IPv4 padrão. Dispositivos com descoberta desativada, em redes isoladas ou atrás de um DVR podem não aparecer. Confira a configuração ONVIF e o RTSP no equipamento. Se necessário, informe o IP manualmente. Para servidores RTSP sem ONVIF, use **RTSP personalizado**. O resultado da descoberta não garante compatibilidade com a URL Intelbras.

## Alertas de placas e Telegram

Abra **Configurações → Alertas de placas e Telegram**. Digite uma placa brasileira por linha ou use o botão **+** com a placa selecionada no histórico. Salve a lista. Para remover um alerta, apague a linha e salve novamente.

![Lista de placas e conexão opcional ao Telegram](docs/alertas.png)

Cada nova passagem confirmada de uma placa da lista gera um aviso de nove segundos e solicita um som ao sistema. Mantenha o aplicativo aberto e o som habilitado. O sino da barra silencia somente avisos comuns. A regra de agrupamento de cinco minutos continua valendo. A lista é local, independente da busca e do período do histórico.

### Conectar um canal

1. Crie um bot no [BotFather](https://t.me/BotFather) com `/newbot`. Guarde o token em segredo.
2. Crie um canal privado com acesso restrito. Adicione o bot como administrador com permissão para publicar mensagens.
3. Marque **Enviar alertas ao Telegram**. Informe o ID do canal privado (começa com `-100`) ou o identificador público `@canal`. Em canais públicos qualquer pessoa poderá ver os alertas. Cole o token no campo protegido.
4. Clique em **Enviar teste**. Esse botão envia uma mensagem sem dados de veículos ao destino indicado, mesmo antes de salvar. Confira o recebimento e clique em **Salvar**.
5. Para interromper novos envios, desmarque a opção e salve. O token permanece no cofre do sistema. Para invalidá-lo, use o BotFather. Um token novo substitui o anterior ao salvar.

### Fotos dos alertas

Em **Configurações → Alertas de placas e Telegram**, escolha as opções e clique em **Salvar**. Se o canal já estava ativo na v0.9.0, habilite o envio de fotos manualmente. Para novas configurações, o envio de foto e o destaque vêm marcados. É preciso ativar o Telegram e cadastrar uma placa para enviar alertas. **Enviar teste** envia apenas texto.

| Opção | Efeito |
|---|---|
| Enviar foto completa ao Telegram | Envia o quadro que confirmou a placa, inclusive a área fora do zoom. O enquadramento depende da posição da câmera. |
| Destacar a placa em verde | Desenha um retângulo na cópia enviada ou salva, sem alterar o vídeo. |
| Salvar fotos dos alertas no histórico | Guarda localmente os JPEGs das placas da lista, mesmo sem Telegram. Vem desligada. Selecione a passagem e clique em **Ver foto**. |
| Excluir fotos locais após 90 dias | Ligada por padrão. A limpeza ocorre na abertura e na virada do dia. Desmarcada, cada imagem é removida junto com a passagem aos 100 dias. |

Cada foto corresponde a uma nova passagem confirmada. Não há fotos retroativas. Desativar o salvamento interrompe novas gravações. As fotos ficam no banco local e não entram no Excel. O SQLite pode reutilizar o espaço excluído sem reduzir o tamanho do arquivo.

O aplicativo usa [sendPhoto](https://core.telegram.org/bots/api#sendphoto) ou [sendMessage](https://core.telegram.org/bots/api#sendmessage). A legenda inclui placa, câmera, data, hora e confiança da leitura. Proprietário e FIPE não são enviados. Se a foto falhar, o app tenta enviar o texto uma vez. O quadro completo pode incluir outras placas e pessoas. Restrinja o acesso ao canal e à pasta local. A limpeza local não apaga mensagens nem fotos no Telegram.

O envio ocorre em segundo plano. Se falhar, confira a rede, o token, o ID e a permissão de publicação. A fila é temporária e se perde ao fechar o programa. A lista e o canal ficam em `interface.ini` junto ao banco local. Proteja essa pasta.

## Aparência e ajustes

Em **Configurações**, marque **Tema cinza-claro**. Desmarque para voltar ao tema escuro. A escolha fica salva neste computador. A grade não tem divisórias. Câmeras com proporções diferentes podem exibir faixas para preservar o quadro inteiro.

![Grade em cinza-claro](docs/claro.png)

Selecione uma passagem e abra a engrenagem. Confira a placa ao lado de **Proprietário** ou **Veículo e FIPE** antes de editar.

![Menu de configurações](docs/ajustes.png)

## Zoom e área de leitura

![Seleção da região para leitura de placas](docs/zoom.png)

Passe o ponteiro sobre o vídeo e clique no ícone de enquadramento. Em tela cheia, clique com o botão direito no vídeo e escolha **Zoom e área de leitura**. O editor mostra um quadro congelado da imagem inteira. Arraste para marcar um retângulo e clique em **Aplicar**. O vídeo ao vivo passa a mostrar o recorte e o FastALPR só recebe os pixels dessa área na resolução original. As outras câmeras continuam funcionando normalmente.

- Deixe espaço para a placa inteira aparecer em pelo menos dois quadros. O zoom digital não recupera detalhes perdidos por desfoque ou baixa resolução.
- **Zoom** indica uma área ativa. Clique de novo para refazer a seleção. **Cancelar** ou **Esc** mantém o recorte anterior.
- Para remover o recorte, escolha **••• → Remover zoom**. Essa opção funciona mesmo sem sinal.
- A seleção fica salva por câmera neste computador. A posição acompanha mudanças de resolução. Se mover a câmera ou girar o celular, confira a área novamente. Ao alterar a fonte da câmera, o programa restaura a imagem inteira.

## Teste com iPhone 12 via RTSP

1. Conecte o iPhone e o computador à mesma rede local. Se o computador estiver no cabo, confira se ele alcança os aparelhos do Wi-Fi.
2. No iPhone, permita o acesso à câmera e à rede local. Abra o app que oferece **RTSP Camera Server**, selecione a câmera traseira e inicie a transmissão. Para o primeiro teste, use H.264 a 720p ou 1080p e mantenha o app aberto.
3. No PlacaMaster, clique em **+ Câmera**. Digite um nome e escolha **RTSP personalizado** em **Fonte**.
4. Cole ou digite a URL completa que o iPhone mostra. Preserve a porta, o caminho, os parâmetros e, se for o caso, as credenciais. A URL do print é fictícia. Use **Mostrar** para conferir.
5. Clique em **Testar conexão**. A prévia exibe o primeiro quadro e sua resolução sem registrar passagens. Clique em **Salvar** para iniciar o vídeo e o reconhecimento na grade.

![Cadastro de uma câmera RTSP no iPhone](docs/rtsp.png)

Se não houver vídeo, confira se o servidor continua ativo, se o IP mudou e se a rede permite comunicação entre os aparelhos. Redes para visitantes podem isolar os clientes. Teste a mesma URL no VLC. Se a imagem falhar ao salvar, verifique se o servidor aceita mais de um cliente e feche o VLC. Não exponha o servidor RTSP à internet. A URL fica no cofre de credenciais do sistema.

### Qual fonte escolher?

| Fonte | Onde usar | Cadastro |
| --- | --- | --- |
| Intelbras | Windows e Mac | IP, usuário, senha, canal e fluxo do DVR |
| RTSP personalizado | Windows e Mac | URL completa do celular ou de outra câmera IP |
| Webcam USB | Windows e Mac | Conecte a câmera, permita o acesso e selecione o dispositivo. A lista também pode incluir câmeras integradas ou virtuais |
| Câmera de Continuidade | Apenas Mac | Selecione o iPhone que o macOS identifica como câmera. Confira os [requisitos da Apple](https://support.apple.com/pt-br/102546) |

Ao conectar um dispositivo local depois de abrir o cadastro, clique em **Atualizar lista**. A aplicação procura o identificador salvo ao reconectar para evitar trocar de câmera quando a ordem dos dispositivos mudar. Se o dispositivo estiver em uso, feche os outros aplicativos que acessam a câmera antes de testar. Para o RTSP Camera Server use apenas a opção RTSP personalizado.

## Instalação no Mac com Apple Silicon

O pacote é nativo ARM64 para Macs com chip da Apple. Não inclui binários para Mac Intel. Não é necessário instalar Python ou Rosetta.

1. Baixe **PlacaMaster-Apple-Silicon.dmg** pela página de versões do projeto. Abra o arquivo e arraste **PlacaMaster** para **Aplicativos**. Ejete a imagem de disco.
2. Abra o programa pela pasta Aplicativos. O pacote tem assinatura ad hoc local, sem certificado Developer ID ou notarização da Apple. O macOS pode bloquear a primeira abertura. Confira a origem do arquivo e siga as [orientações da Apple para abrir apps com segurança](https://support.apple.com/pt-br/102445).
3. Use internet no primeiro acesso para carregar os modelos. Permita o acesso à rede local para alcançar o DVR. As credenciais são armazenadas nas Chaves do macOS. Para adicionar a câmera, siga os passos 3 a 5 abaixo.
4. O histórico fica em `~/Library/Application Support/PlacaMaster/placas.db`. Cada computador usa o próprio banco. Não há sincronização com o Windows. Use **⌘V** ao colar a placa no navegador.
5. Para atualizar, use **Atualizações**. O aplicativo verifica o DMG e abre a imagem de disco. Substitua a cópia em Aplicativos e reabra o programa. Os dados ficam fora do pacote. Os downloads ficam em `~/Library/Application Support/PlacaMaster/updates`.

Para as integrações pagas, as variáveis de ambiente descritas abaixo precisam estar disponíveis no processo do aplicativo. Variáveis definidas apenas no Terminal não são herdadas ao abrir pelo Finder. A consulta manual com o token digitado no aplicativo continua disponível.

## Instalação no Windows e configuração do DVR

1. Execute **PlacaMaster-Setup.exe**. A instalação é por usuário. Se preferir o ZIP, extraia a pasta inteira e mantenha a subpasta `_internal` junto do executável. Os arquivos não têm assinatura digital.
2. Abra **PlacaMaster** com internet na primeira execução para baixar os modelos. Aguarde o aviso de inicialização desaparecer.
3. No computador conectado à rede das câmeras, clique em **+ Câmera**. Use uma conta de visualização. Nomeie a câmera conforme a posição, por exemplo *Bomba 3*.
4. Em **Fonte**, escolha **Intelbras**. Informe IP ou IP com porta, usuário, senha, canal e fluxo. Exemplo de endereço fictício `192.168.1.20:554`. Para um DVR/NVR repita o endereço e varie o canal de 1 em diante. Para câmeras IP individuais use o endereço de cada uma e normalmente o canal 1. Confirme o RTSP e a porta no aparelho. [Padrão de URL Intelbras](https://forum.intelbras.com.br/viewtopic.php?t=56068).
5. Comece com fluxo 0 (principal). O fluxo 1 (extra) reduz a carga, mas pode perder detalhes da placa. Verifique os dois se necessário. Clique no nome acima do vídeo ou use **••• → Renomear** para mudar o nome sem alterar a conexão. Os nomes dos prints são exemplos. Passagens anteriores conservam o nome da época. Use **••• → Configurar câmera** para recadastrar ou remover uma câmera. A remoção preserva o histórico.

Clique no ícone de expandir ao lado de **Zoom** ou dê dois cliques no vídeo para ocupar a tela inteira. O painel e a barra superior ficam ocultos. Mova o ponteiro para mostrar o botão de saída, pressione **Esc** ou dê outro duplo clique para voltar. Na grade, use **Ocultar painel** para dar mais espaço a todas as câmeras. Todas continuam em análise. Mantenha o programa aberto e o computador ligado, sem suspensão. A aplicação não grava vídeos e não recupera passagens durante interrupções.

![Configuração da câmera](docs/camera.png)

Se aparecer **Sem sinal**, confira no menu de rede do gravador o endereço local, a porta RTSP (geralmente 554), a disponibilidade do serviço e a permissão de visualização do canal. Os menus variam por modelo. Teste primeiro um único canal. Se o fluxo principal estiver pesado, teste o extra em H.264, mantendo a gravação principal do DVR. Não é necessário abrir portas no roteador para uso na mesma rede local.

## Passagens

* A leitura é automática. A mesma câmera precisa reconhecer a placa em dois quadros diferentes em até oito segundos. O filtro aceita os formatos brasileiros ABC1234 e ABC1D23, exige média de pelo menos 90% e nenhum caractere abaixo de 75%. Isso reduz erros, mas não garante acerto. O modelo é global e o filtro brasileiro atua depois do OCR.
* Leituras da mesma placa em qualquer câmera são agrupadas até passar cinco minutos sem detecção. A hora e a câmera exibidas são as da primeira confirmação. Retornos rápidos podem ser agrupados e períodos longos fora de vista podem gerar outra passagem. Registros anteriores à versão 0.2 mantêm a contagem original.
* Selecione a placa e abra **Configurações → Proprietário** para associar um nome. Apague o texto e confirme para remover o cadastro. O nome atual vale para todo o histórico da placa e permanece salvo até ser removido.
* Clique duas vezes na placa ou busque por nome. Escolha hoje, mês atual, um dia, um mês ou todo o histórico. Os totais incluem todas as páginas. Use as setas para navegar a cada 100 registros. **Configurações → Exportar passagens filtradas** exporta o filtro completo, incluindo nome, data e hora local.
* A IA analisa a imagem mais recente de cada câmera em rodízio. O desempenho depende da máquina. Não há limite fixo de canais.

![Histórico de uma placa com três passagens](docs/historico.png)

* O SQLite fica em `%LOCALAPPDATA%\PlacaMaster\placas.db`. A limpeza diária e na abertura exclui eventos com mais de 100 dias. Para backup feche o aplicativo e copie a pasta de dados. As conexões ficam no cofre de credenciais do usuário do Windows.
* Restrinja o acesso ao computador, banco e planilhas. Mantenha o RTSP na rede privada. Não publique imagens de clientes, placas, senhas ou tokens em issues.

## Consultar uma vez e salvar por placa

A partir da v0.4.0, o PlacaMaster mantém um cadastro local por placa, separado do histórico de 100 dias. Ao reconhecer um veículo cadastrado, ele reutiliza modelo, ano, tipo, espécie e cor, mesmo após reiniciar o computador. A FIPE e a referência são copiadas para novas passagens somente no mês em que os dados foram salvos. A mudança de mês não dispara uma consulta paga. Confira sempre o mês de referência indicado pelo fornecedor.

### Consulta gratuita assistida pelo PlacaFipe.com

1. Selecione uma passagem e abra **Configurações → Veículo e FIPE**. O cadastro local funciona sem chave.
2. Clique em **Copiar placa e abrir PlacaFipe.com**. O botão copia a placa para a área de transferência e abre a página inicial do [PlacaFipe.com](https://placafipe.com/) no navegador.
3. Cole com **Ctrl+V**, faça a pesquisa e confira os dados. Transcreva os campos desejados na janela do aplicativo. Para incluir o preço, informe também a referência.
4. Clique em **Salvar veículo**. O registro selecionado, as passagens sem dados e as futuras leituras aproveitam o cadastro. Para corrigir, edite os campos e salve novamente.

O site gratuito recusou o acesso automatizado no teste (HTTP 403). Não foi encontrada uma API pública dele. Esta opção não extrai o resultado do navegador.

![Cadastro de veículo com dados fictícios](docs/veiculo.png)

### Consulta automática com PlacaFipe.com.br

**Serviço comercial separado.** A [API do domínio .com.br](https://doc.placafipe.com.br/api/getplacafipe.html) exige uma assinatura. Confira os [preços e limites diários](https://placafipe.com.br/solucoes/planos-api) antes de contratar. O aplicativo não inclui assinatura e não contrata serviços.

1. Se optar pelo serviço, obtenha o token do fornecedor. No Windows, procure **Editar as variáveis de ambiente da sua conta** e crie uma variável de usuário chamada `PLACAFIPE_BR_TOKEN` com esse token.
2. Feche e reabra o PlacaMaster em uma sessão que tenha recebido a variável. Essa configuração ativa o envio automático das placas confirmadas ainda sem cadastro. A chamada usa HTTPS POST para `https://api.placafipe.com.br/getplacafipe` com a placa e o token no corpo JSON. As imagens não são enviadas.
3. Confira com um veículo conhecido antes de cadastrar todos os canais. Em caso de versões ambíguas, o preço fica vazio. A integração foi testada com respostas simuladas, sem assinatura real.
4. Para desativar, exclua a variável e reinicie a sessão. Se também existir `API_PLACAS_TOKEN`, o modo automático continuará ativo pelo outro provedor. Remova ambas para desativar as duas integrações. A chave do PlacaFipe.com.br tem prioridade e não há troca automática de fornecedor quando ocorre erro.

Após uma consulta bem-sucedida, mesmo parcial, a placa não volta à fila automática. Para complementar o cadastro, use os campos manuais ou **Configurações → Veículo e FIPE → API paga**. Se já houver um preço salvo neste mês, o botão evita repetir a chamada. A seção seguinte descreve a outra integração.

## Modelo, ano e FIPE pela API Placas

**Opcional e desativada na instalação padrão.** O FastALPR lê os caracteres da placa no computador. A [API Placas](https://apiplacas.com.br/documentacao) é um serviço comercial externo que oferece uma consulta cadastral com FIPE. O PlacaMaster não tem acesso direto ao cadastro oficial de veículos. O proprietário exibido no programa é o nome que o operador digitou.

| Operação | Internet e custo |
| --- | --- |
| Monitorar o DVR, reconhecer a placa, contar e exportar | Rede local após o download dos modelos. Sem cobrança da API |
| Selecionar uma linha | Mostra os dados já salvos. A seleção não dispara consulta |
| Clicar em **Configurações → Veículo e FIPE → API paga** e confirmar | Pode enviar a placa selecionada e gerar cobrança |
| Habilitar consultas automáticas | Pode gerar cobranças para cada placa diferente reconhecida, inclusive leituras incorretas |

### Primeira consulta manual

1. Abra o [site da API Placas](https://apiplacas.com.br/), crie sua conta e confira no painel a disponibilidade dos produtos básico e FIPE, os preços, o saldo e as condições de uso. Obtenha o token da sua conta. A assinatura do serviço não acompanha o instalador.
2. Selecione uma passagem conhecida. Confira os sete caracteres antes de prosseguir.
3. Clique em **Configurações → Veículo e FIPE → API paga**. Na primeira vez, informe o token no campo oculto. O programa tenta guardá-lo no cofre do usuário do Windows. A chave é salva antes da confirmação da consulta. Não envie o token em mensagens, prints ou issues.
4. Confirme a consulta. Compare a resposta com um veículo conhecido. Verifique no painel do fornecedor o consumo e os blocos retornados.
5. Para trocar ou excluir a chave manual, abra **Configurações → Excluir chave da API Placas**. Na próxima consulta, informe a nova chave. Isso não revoga o token no fornecedor nem remove a configuração automática.

### Modo automático

Ative apenas se desejar consultar automaticamente placas ainda sem cadastro. No Windows, procure **Editar as variáveis de ambiente da sua conta**, escolha **Nova** em variáveis de usuário e use o nome `API_PLACAS_TOKEN`. Preencha o valor com o token e reabra o programa em uma sessão que tenha recebido a variável. O modo automático usa essa chave também no botão FIPE e tem prioridade sobre a chave manual.

Para desligar, exclua a variável e reinicie a sessão do Windows. Variáveis de ambiente podem ser lidas por outros processos do usuário. Prefira o modo manual em computadores compartilhados. O aplicativo não impõe teto de consumo. Defina limites com o fornecedor, se disponíveis.

### O que é enviado e como é cobrado

A integração usa `GET https://wdapi2.com.br/v3/basico-fipe/{placa}` por HTTPS com `Authorization: Bearer <token>`. O aplicativo envia a placa normalizada e a autenticação. As imagens, o nome cadastrado, os horários e as credenciais do DVR ficam fora da requisição.

Segundo a [documentação de cobrança e erros](https://apiplacas.com.br/documentacao), a rota combinada pode consumir **dois blocos**. O custo da parte FIPE depende da configuração da chave. Confira os valores no painel antes de habilitar a consulta automática. Para estimar o orçamento mensal, multiplique o número esperado de placas distintas pelo custo combinado informado pelo fornecedor e considere tentativas adicionais. A aplicação não consulta o saldo nem mostra preços.

### Quanto reservar por mês

A [tabela pública da API Placas](https://apiplacas.com.br/valores) indica R$ 0,03 pela consulta simples (inclui modelo e ano quando disponíveis) e R$ 0,05 pela FIPE. Se os dois blocos forem cobrados por esses valores, a estimativa é **R$ 0,08 por consulta combinada**. O aplicativo usa a rota combinada. O valor efetivo depende do produto associado à chave e dos blocos retornados. Confirme os preços antes de comprar créditos.

| Consultas combinadas cobradas no mês | Custo estimado |
| ---: | ---: |
| 100 | R$ 8,00 |
| 1.000 | R$ 80,00 |
| 3.000 | R$ 240,00 |
| 10.000 | R$ 800,00 |

Esses números se referem a consultas, não ao total de passagens. Se um cliente passar 20 vezes no mês e a primeira consulta tiver retorno utilizável, a aplicação reutiliza esse resultado. Para controlar o gasto, faça consultas manuais apenas quando precisar dos dados.

### Alternativas gratuitas para avaliação

- A [FIPE API](https://fipe.api.br/blog/precificacao-fipe-api-seguradoras) oferece 10 consultas por placa bem-sucedidas por mês no token gratuito. A [cota específica de placas](https://fipe.api.br/mcp) é separada da cota de consultas gerais da tabela. A rota está em fase Alpha e pode retornar várias versões. É um fornecedor diferente, sem integração nesta versão. Sua chave não funciona no botão FIPE do PlacaMaster.
- Para conferir modelo e ano manualmente, o [site Placadata](https://placadata.com/) oferece consulta gratuita pelo navegador. A oferta do site não implica acesso gratuito à API para automação.
- Avalie as condições de uso de cada serviço antes de enviar placas de clientes. Não foi confirmada uma opção gratuita ilimitada para consultas automáticas por placa com preço FIPE.

### Como interpretar o resultado

- O painel mostra modelo, cor, tipo, espécie, ano, valor e referência quando disponíveis. O campo de ano prioriza o ano-modelo e pode usar o campo genérico de ano quando for o único retornado. Não se deduz a finalidade profissional de um veículo pela câmera.
- Se a resposta trouxer várias versões na lista FIPE, o aplicativo deixa o valor vazio para evitar uma escolha arbitrária. Um traço indica dado ausente. Confirme a versão, o ano-modelo e o mês de referência antes de usar a cotação.
- Os dados cadastrais são reaproveitados mesmo depois de mudar o mês. Falhas ou respostas vazias não entram nesse cache. Após falha automática, há uma pausa de uma hora para aquela placa. Uma consulta manual permite tentar novamente.
- O resultado preenche registros da placa que ainda não tinham dados, inclusive passagens antigas. Registros preenchidos mantêm a informação anterior, exceto a passagem selecionada ao salvar. O botão **FIPE** abre o cadastro local, que pode diferir do histórico e do Excel. Confira a referência da cotação, pois ela pode ser diferente da data da passagem.
- O programa salva os campos interpretados, sem arquivar a resposta completa. A integração foi testada com respostas simuladas. Ainda falta confirmar os campos com uma conta comercial e um veículo conhecido.

### Diagnóstico

| Sintoma | Verificação |
| --- | --- |
| A IA não inicia | Na primeira execução, confira internet e permissão para baixar os modelos. O aplicativo tenta novamente em 60 segundos |
| Grade sem sinal | Confira IP, porta, canal, usuário, senha, fluxo, rede local e permissões do DVR |
| Vídeo funciona, mas não há registros | Confira se a placa está legível em dois quadros, se há alertas de leitura e se o filtro de data está correto |
| Contagem inesperada | Verifique o agrupamento de cinco minutos, o filtro e o relógio do computador |
| Consulta indisponível | Confira internet, token, saldo e produtos habilitados. Consulte os logs do fornecedor. HTTP 401 indica problema de autenticação e 402 indica saldo insuficiente |
| FIPE vazia | Confira se o produto está habilitado, se faltam dados ou se há mais de uma versão. Complete o cadastro manualmente ou solicite nova consulta quando não houver cotação salva no mês |
| Excel não salva | Confira se o filtro tem resultados, se a planilha está fechada e se há permissão de escrita na pasta escolhida |

## Atualizações e recuperação

### Atualizar pelo próprio aplicativo

Desde a **v0.3.0** no Windows e a **v0.5.0** no Mac, o programa verifica o GitHub ao iniciar e a cada 24 horas enquanto estiver aberta. A verificação envia ao GitHub uma requisição de versão, sem placas nem credenciais do DVR. Quando houver uma versão estável mais recente, a engrenagem fica verde. Abra **Configurações → Atualizar para vX.Y.Z**. Para consultar manualmente, use **Configurações → Verificar atualizações**.

1. Para migrar de versões anteriores à v0.3.0, baixe uma vez o [instalador atual](https://github.com/mateusfrmacedo/PlacaMaster/releases/latest/download/PlacaMaster-Setup.exe).
2. Nas atualizações seguintes, clique no botão do aplicativo. Confira a versão e as notas disponíveis. Se preferir adiar, escolha **Não**. O programa não instala nada sozinho.
3. Conclua as exportações pendentes e feche outras instâncias. Confirme para baixar. A grade continua ativa durante o download.
4. O aplicativo confere o tamanho e o SHA-256 publicados na [API de releases do GitHub](https://docs.github.com/en/rest/releases/releases#get-the-latest-release). Se a verificação falhar, a instalação não é iniciada. A validação depende da integridade do repositório e não equivale a uma assinatura digital do fabricante.
5. Quando o instalador abrir, o aplicativo fecha. Conclua o assistente e reabra o PlacaMaster. **Durante a instalação não há registros de novas passagens.** Se cancelar no assistente, reabra a versão anterior.

No Windows, o botão usa o instalador mesmo quando o aplicativo foi aberto pelo ZIP. Para continuar no modo portátil, baixe manualmente o ZIP da nova versão. Se a rede bloquear o GitHub, o monitoramento local permanece disponível. O instalador baixado fica em `%LOCALAPPDATA%\PlacaMaster\updates` e pode ser apagado após concluir a instalação.

### Publicar uma versão

Use uma tag estável crescente no formato `vX.Y.Z`. Para exibir notas no aplicativo, inclua no mesmo commit um arquivo `docs/releases/vX.Y.Z.md` com as novidades mais importantes nos primeiros 600 caracteres. Atualize também `version.py` e `setup.iss` para manter as compilações locais alinhadas. O GitHub Actions usa a tag para definir a versão do executável e do instalador. Ao enviar a tag ao GitHub, o fluxo testa o aplicativo e publica a release com o ZIP e o instalador. Confirme que a release correta aparece como **Latest** e preserve os nomes `PlacaMaster-Setup.exe` e `PlacaMaster-Apple-Silicon.dmg`. Alterações apenas na branch principal não acionam atualizações nos computadores do posto.

### Backup e recuperação

Feche todas as instâncias antes de fazer um backup. Faça uma cópia da pasta de dados e execute o novo instalador com a mesma conta do Windows. A instalação fica em `%LOCALAPPDATA%\Programs\PlacaMaster`. Os dados e as credenciais são separados dos arquivos do programa. O backup do SQLite não inclui senhas. Em outro computador, cadastre novamente as conexões.

O histórico local não é criptografado pelo aplicativo. Proteja a pasta, as cópias de segurança e os arquivos Excel. A limpeza automática do banco não remove planilhas exportadas, backups nem nomes cadastrados. Revise a necessidade e as permissões de acesso a esses dados antes de operar no posto.

## Validação no posto

Comece com uma câmera da entrada. Confira manualmente passagens de dia e à noite, incluindo motos. Compare placas corretas, incorretas e ausentes com as passagens reais. Verifique reflexos, ângulo, foco e movimento se houver falhas de leitura. Repita com todos os canais ativos e confira horários e registros no Excel.

## Desenvolvimento

No Mac ARM64, use Python 3.13. Para compilar e testar o DMG execute

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt pyinstaller
python -m unittest
./build-macos.sh
```

O script também aceita `--sample caminho-da-imagem.png` para validar OCR em uma imagem de teste. A publicação por tag exige que as duas plataformas concluam seus testes.

Use Python 3.13. No PowerShell execute na pasta do projeto

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m unittest
.venv\Scripts\python app.py --test
.venv\Scripts\python app.py
```

O teste do aplicativo usa imagens sintéticas e banco temporário. O fluxo Windows empacota com PyInstaller e testa o executável antes de publicar tags de versão. Confira as licenças das dependências e dos pesos dos modelos antes de distribuir ou implantar comercialmente.

## Estrutura do projeto

| Arquivo | Responsabilidade |
| --- | --- |
| [cameras.py](cameras.py) | Descoberta de dispositivos, RTSP, captura e prévia |
| [app.py](app.py) | Interface PySide6, conexões RTSP, processamento em segundo plano e consultas |
| [core.py](core.py) | Validação brasileira, visitas, banco SQLite, Excel e interpretação da API |
| [badges.py](badges.py) | Composição das miniaturas com os dois PNGs da raiz |
| [test_core.py](test_core.py) e [test_api.py](test_api.py) | Testes de regras e respostas simuladas sem usar créditos |
| [setup.iss](setup.iss) | Instalador Inno Setup por usuário |
| [Windows e macOS](.github/workflows/windows.yml) | Compilação, teste do executável, instalação silenciosa, teste após instalação e publicação |

Veja os [testes no GitHub Actions](https://github.com/mateusfrmacedo/PlacaMaster/actions) e as [versões publicadas](https://github.com/mateusfrmacedo/PlacaMaster/releases). Para relatar um problema, informe versão do Windows, versão do aplicativo, modelo do DVR, canal, fluxo e o sintoma. Oculte dados de clientes e credenciais.


## Interface e créditos

A janela usa [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/) e ícones [Lucide](https://lucide.dev/) com [licença incluída](assets/icons/LICENSE). Consulte [monitor.py](monitor.py) para vídeo, cartões e zoom, [dialogs.py](dialogs.py) para os cadastros e [theme.py](theme.py) para o tema. Os testes de interface em [test_interface.py](test_interface.py) usam um banco temporário.
