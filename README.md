# REA-3D

**[Instalar](#instalar) · [Atualizar](#atualizar) · [Testar sem fotos](#testar-sem-fotos) · [Avaliar resultados](docs/evaluation.md) · [Adaptar ao pedido](docs/adaptive-intake.md) · [Reconhecimento local](docs/recognition.md) · [Usar suas fotos](#usar-suas-fotos) · [Histórico de versões](CHANGELOG.md) · [Contribuir](CONTRIBUTING.md)**

O **REA-3D** (Reverse Engineering Architecture 3D) ajuda a documentar objetos físicos e comparar fotografias para projetos de engenharia reversa. A **v0.2.10** combina o pedido em português com a inspeção de fotos, valida manifestos e permite revisar os pontos em comum entre imagens em um HTML interativo local. A reconstrução automática de malhas 3D ainda está no [roadmap](docs/roadmap.md).

Quer usar apenas as instruções em um chat de IA? Abra o [Master Prompt v1.13](prompts/REA-3D-MASTER.md) e siga o [guia de uso do prompt](#use-o-prompt-em-um-agente-externo). Essa opção dispensa a instalação local.

**Novo na v0.2.10.** O comando [`vision verify`](docs/verification.md) compara resoluções e verifica se o mesmo ponto pode ser seguido por três fotos. O relatório separa os contornos 2D das correspondências geométricas e mostra o que ficou sem avaliação. [Experimente sem fotos próprias](docs/verification.md#exemplo-reproduzível).

O Vision permite [localizar uma peça por referência, procurar objetos comuns e sinalizar mãos](docs/recognition.md). Cada caixa pode ser aceita, corrigida ou ignorada. Os detectores são opcionais.

## Instalar

Tenha **Git e Python 3.10 ou superior** com suporte a ambientes virtuais. Os comandos abaixo instalam a ferramenta de linha de comando (CLI) com o módulo de análise de imagens (Vision).

**Linux, macOS e GitHub Codespaces** · Em um Codespace já aberto na raiz do REA-3D, comece em `python3 -m venv .venv`.

```bash
git clone https://github.com/TtomaSzx/REA-3D.git
cd REA-3D
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[vision]"
rea3d --help
rea3d validate examples/nimbo-110/project.json
```

<details>
<summary><strong>Windows — PowerShell</strong></summary>

```powershell
git clone https://github.com/TtomaSzx/REA-3D.git
cd REA-3D
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[vision]"
rea3d --help
rea3d validate examples/nimbo-110/project.json
```

Se o PowerShell bloquear a ativação, use `.\.venv\Scripts\python.exe` e `.\.venv\Scripts\rea3d.exe` no lugar de `python` e `rea3d`. Isso dispensa alterações na política de execução.

</details>

A ajuda deve listar `init`, `validate`, `report` e `vision`. A validação do exemplo deve imprimir `Manifest valid`. Para conferir também o processamento de imagens, [rode a demonstração](#testar-sem-fotos).

Para trabalhar apenas com manifestos JSON, substitua a instalação acima por `python -m pip install -e .`. Ao abrir outro terminal, entre na pasta do repositório e repita somente a ativação do ambiente.

## Atualizar

Se você já clonou o projeto, reutilize a pasta e o ambiente virtual. A branch `main` recebe melhorias entre versões. Confira o [histórico de mudanças](CHANGELOG.md) antes de atualizar.

**1. Confira a cópia local.** Na raiz do REA-3D, ative o ambiente com `source .venv/bin/activate` no Bash ou `.\.venv\Scripts\Activate.ps1` no PowerShell. Execute os comandos abaixo em qualquer um dos dois terminais.

```sh
git status --short --branch
git remote -v
git rev-parse --short HEAD
```

O fluxo abaixo pressupõe que você esteja em `main` e que `origin` aponte para este repositório. Se editou arquivos do código, salve as alterações em um commit próprio ou guarde uma cópia antes de prosseguir. Faça backup dos seus dados privados, inclusive arquivos ignorados pelo Git.

**2. Atualize o código e as dependências.** Execute uma linha por vez. Se o Git recusar a atualização, pare e consulte a [solução de problemas](#problemas-comuns).

```sh
git pull --ff-only origin main
python -m pip install -e ".[vision]"
python -m pip check
```

O Git baixa as mudanças e só avança quando o histórico permite atualização direta. O comando do pip reaplica os requisitos do projeto no ambiente ativo. Para a instalação mínima, use `python -m pip install -e .` nessa etapa.

**3. Confira o resultado.** Verifique a versão do pacote e o commit instalado. Uma revisão de documentação pode mudar apenas o commit.

```sh
python -c "import rea3d; print(rea3d.__version__)"
git log -1 --oneline
rea3d validate examples/nimbo-110/project.json
```

**Atualizando da v0.2.9?** Confira `rea3d vision verify --help`. Reutilize o JSON de caixas marcadas ou de pixels revisados. A verificação precisa das fotos originais e de uma pasta de saída nova. Sem dependências novas ou migração.

**Atualizando da v0.2.8?** Reutilize suas caixas ou máscaras revisadas. Rode `vision match` novamente com `--detector detail --regions` e o caminho do JSON, em uma saída nova. Gere outro HTML com `vision review` para ver **Contornos 2D**. Relatórios antigos continuam legíveis. Não há novas dependências.

**Atualizando da v0.2.7?** Confira `rea3d vision match --help` e procure `detail`. Use `vision evaluate --detector all` para comparar os três modos. Não há dependências novas nem migração. Reutilize suas regiões e escolha uma nova pasta de saída.

**Atualizando da v0.2.6?** Confira `rea3d vision segment --help`. Não há novas dependências. Reaproveite as caixas verdes já revisadas. O JSON de pixels v3 requer a CLI 0.2.7 ou superior. Os arquivos de regiões v1 e v2 continuam aceitos.

**Atualizando da v0.2.5?** Rode `rea3d vision evaluate --help`. Não há dependências novas. O ensaio usa um alvo verde por vista única. Confira os [limites por lote](docs/vision.md#limites-de-lote) e mantenha a saída fora da pasta de capturas, mesmo ao analisar um único arquivo. As novas permissões de saída não alteram arquivos anteriores.

**Atualizando da v0.2.4?** O Vision já permite usar `--reference`. Veja a [instalação opcional dos detectores](docs/recognition.md) para `--semantic` e `--hands`. Mantenha o ambiente de mãos separado e atualize-o com `python -m pip install -e ".[hands]"` em vez do extra Vision. As marcações anteriores continuam válidas.

**Atualizando da v0.2.3?** Os arquivos de regiões antigos continuam válidos. Execute `vision adapt` com uma saída nova para obter sugestões por foto no editor. Consulte o [guia de revisão](docs/adaptive-intake.md#decisão-por-foto).

**Atualizando da v0.2.2?** Confira `rea3d vision adapt --help`. A [seleção de regiões](docs/adaptive-intake.md) é opcional e requer uma nova execução para filtrar os pontos.

**Atualizando da v0.2.1?** Reaproveite o arquivo `match-report.json` com a pasta original de fotos. Confira o novo comando com `rea3d vision review --help`.

Se você já tem um manifesto, rode também `rea3d validate caminho/do/projeto/project.json` com o caminho real. A atualização do código não migra seus projetos nem recalcula relatórios antigos.

**Instalou por ZIP?** Extraia a nova versão em outra pasta e siga [Instalar](#instalar) a partir da criação do ambiente virtual. Mantenha a cópia anterior até conferir seus projetos. Para receber futuras atualizações com Git, faça a clonagem uma vez.

## Testar sem fotos

Com Vision instalado, rode na raiz do repositório. A demonstração cria duas vistas sintéticas relacionadas e uma imagem independente.

```sh
python examples/vision-synthetic/matching.py captures/demo-01
rea3d vision scan captures/demo-01 --output artifacts/scan-demo-01
rea3d vision match captures/demo-01 --output artifacts/match-demo-01
rea3d vision review captures/demo-01 --report artifacts/match-demo-01/match-report.json --output artifacts/match-demo-01/review.html
```

Abra **`artifacts/match-demo-01/review.html`** no navegador para inspecionar as linhas entre as imagens. O resultado esperado é **3 imagens processadas, 3 pares comparados e 1 ligação candidata**. Confira as métricas em `artifacts/scan-demo-01/vision-report.json` e o grafo em `artifacts/match-demo-01/match-report.json`. Ao repetir, troque `01` por `02` nos caminhos de entrada e saída para preservar a execução anterior.

## Usar suas fotos

**Tem fotos com mãos, estampas, iluminação variável ou peças desmontadas?** Comece com o material disponível. O [guia de adaptação](docs/adaptive-intake.md) também cobre pedidos apenas por escrito ou apenas com fotos.

```sh
rea3d vision adapt captures/meu-objeto --request "Quero ver o encaixe. Há mãos ao fundo." --no-recapture --output artifacts/plano-01
```

Abra `artifacts/plano-01/regions.html`. Confira o recorte azul de cada foto e habilite as sugestões úteis. Se necessário, marque a peça em verde e exclua interferências em vermelho. Salve o JSON baixado dentro de `artifacts/plano-01/` como `regions-edited.json`. Para aplicar as marcações, rode

```sh
rea3d vision match captures/meu-objeto --regions artifacts/plano-01/regions-edited.json --output artifacts/alvo-01
```

O editor contém prévias privadas. A CLI usa palavras-chave e métricas de imagem. O usuário delimita a peça quando a máscara automática falha.

### Recortar a peça por pixels

Se a caixa incluir dedos, apoio ou fundo, use uma caixa verde por vista única e execute o comando abaixo.

```sh
rea3d vision segment captures/meu-objeto --regions artifacts/plano-01/regions-edited.json --output artifacts/recorte-01
```

Abra `artifacts/recorte-01/pixels.html`, corrija o verde com os pincéis e confirme cada foto. Salve `pixels-reviewed.json` em `artifacts/recorte-01/`. Use esse arquivo em `--regions` de `match` e `evaluate` para limitar os pontos à seleção final. O [guia do editor](docs/segmentation.md) cobre propostas incompletas e fotos sem proposta.

### Comparar detalhes fracos

Com os pixels revisados da etapa anterior, teste o modo opcional para peças com pouca textura.

```sh
rea3d vision match captures/meu-objeto --regions artifacts/recorte-01/pixels-reviewed.json --detector detail --output artifacts/detalhes-01
rea3d vision review captures/meu-objeto --report artifacts/detalhes-01/match-report.json --output artifacts/detalhes-01/revisao.html
```

Para conferir se os resultados se repetem, use de 2 a 16 fotos e uma seleção por vista. Com três ou mais fotos, o programa também procura ciclos entre as vistas.

```sh
rea3d vision verify captures/meu-objeto --regions artifacts/recorte-01/pixels-reviewed.json --output artifacts/verificacao-01
```

Abra `artifacts/verificacao-01/verification.html` para comparar os tamanhos. Consulte [como interpretar o relatório](docs/verification.md). Para conferir as fotos da análise anterior, abra `revisao.html` e verifique se as linhas seguem detalhes da peça. A semelhança entre silhuetas pode ajudar na inspeção mesmo quando não há correspondências suficientes. Ative **Contornos 2D** para conferir quais formas têm posições compatíveis. Compare os números nas duas imagens e procure possíveis reflexos ou padrões do fundo. Consulte os [limites do modo detail](docs/detail.md).

### Verificar se os pontos pertencem à peça

Com uma caixa verde revisada para cada foto única, rode na mesma pasta do exemplo anterior.

```sh
rea3d vision evaluate captures/meu-objeto --regions artifacts/plano-01/regions-edited.json --output artifacts/avaliacao-01
```

Consulte `artifacts/avaliacao-01/evaluation-report.json`. Uma ligação com todos os pontos fora do alvo indica interferência. A ausência de ligações depois do recorte ainda deixa a reconstrução sem suporte. O [guia de avaliação](docs/evaluation.md) explica como fornecer anotações independentes para medir precisão, recall, F1 e IoU.

### Comparar o quadro inteiro

Crie `captures/meu-objeto/` e coloque as fotografias da mesma peça nessa pasta. Use uma imagem para inspecionar a qualidade e pelo menos duas imagens diferentes para comparar vistas. Trabalhe com a peça na mesma posição de montagem e fotografe ângulos com detalhes em comum.

```sh
rea3d vision scan captures/meu-objeto --output artifacts/scan-01
rea3d vision match captures/meu-objeto --output artifacts/match-01 --detector sift
rea3d vision review captures/meu-objeto --report artifacts/match-01/match-report.json --output artifacts/match-01/review.html
```

Abra `artifacts/match-01/review.html` no navegador. Use o mapa para selecionar vistas e confira as linhas sobre a peça. Exporte o parecer antes de fechar. **O HTML inclui prévias das fotos** e deve permanecer privado. Veja [como comparar SIFT e ORB](docs/vision.md#revisão-visual-offline).

| Onde olhar | O que conferir |
| --- | --- |
| `vision-report.json` | Resolução, luminosidade, nitidez e arquivos duplicados |
| `match-report.json` → `graph.edges` | Pares com correspondências candidatas. Confira se os pontos pertencem à peça ou ao fundo. |
| `match-report.json` → `graph.isolated` | Vistas sem ligação. Experimente fotografar um ângulo intermediário. |

**Antes de analisar um lote**, confira os [limites de tamanho e número de pares](docs/vision.md#limites-de-lote) e [como preservar os originais e preparar cópias](docs/photography-guide.md#originais-e-compartilhamento). Para uma foto individual, escolha uma saída fora da pasta que contém a foto. Os dois editores HTML incluem prévias.

O processamento da CLI é local. O Git ignora `captures/` e `artifacts/` por padrão. Guarde uma cópia de segurança das fotos e dos resultados. Use uma pasta de saída nova a cada execução. Consulte o [guia do Vision](docs/vision.md) para máscaras, ORB, limites e interpretação das métricas.

## Registrar um projeto

O manifesto é um arquivo JSON que relaciona evidências, componentes, dimensões e hipóteses. Este exemplo cria o projeto ao lado da pasta do repositório.

```sh
rea3d init ../meu-projeto --name "Meu objeto"
rea3d validate ../meu-projeto/project.json
rea3d report ../meu-projeto/project.json
```

Execute `init` uma vez. Edite `project.json` com os dados revisados e repita `validate` e `report`. Os relatórios de imagem ficam separados do manifesto. A validação verifica a consistência dos registros e das referências. Consulte o [exemplo Nimbo 110](examples/nimbo-110/project.json) e as [regras de calibração](docs/manifest-validation.md).

## Problemas comuns

| Sintoma | Como resolver |
| --- | --- |
| `rea3d` não encontrado | Reative o ambiente da pasta correta e confira `python -m pip show rea3d`. |
| Vision pede dependências ou falta `cv2` | Com o ambiente ativo, execute `python -m pip install -e ".[vision]"`. |
| `File exists` | Escolha outro diretório para a saída. Para um projeto existente, use `validate` ou `report`. |
| `Not possible to fast-forward` | Confira `git status` e `git log --oneline --left-right HEAD...origin/main`. Preserve os commits locais em uma branch antes de reconciliar os históricos. |
| `not a git repository` | Entre na pasta clonada. Se baixou um ZIP, siga as instruções de [atualização](#atualizar). |

## Use o prompt em um agente externo

1. Abra o [REA-3D Master Prompt](prompts/REA-3D-MASTER.md).
2. Copie seu conteúdo para o chat ou agente de IA.
3. Envie as fotografias e explique a finalidade da reconstrução.
4. Peça a análise das evidências e a seleção do método adequado.
5. Solicite um inventário de evidências, hipóteses e um manifesto JSON; revise os dados e forneça novas referências. Se o agente tiver ferramentas 3D, peça a reconstrução como etapa separada.

**O REA-3D v0.2.10 não gera modelos 3D nem exporta malhas.** Um agente externo com ferramentas pode executar as etapas disponíveis; um chat sem ferramentas deve limitar suas afirmações à análise que realmente consegue realizar. Nenhum dos dois deve declarar uma reconstrução ou teste que não executou.

![Fluxo conceitual REA-3D: fotografias, reconstrução, malha 3D e modelo de engenharia reversa](docs/images/rea3d-overview.webp)

*Visão conceitual do projeto: as fotografias alimentam a reconstrução; a geometria resultante é organizada e validada conforme a finalidade técnica do objeto.*

## O que é a metodologia REA-3D?

A metodologia reconstrói objetos com base em evidências. O processo pode começar com uma única imagem, mas a confiabilidade das partes reconstruídas depende dos dados disponíveis, da perspectiva, da escala e do método empregado.

O objetivo é produzir um modelo adequado ao seu uso: visualização, estudo estrutural, simulação de montagem, desenvolvimento de acessórios ou, quando validado dimensionalmente, fabricação. Uma malha visualmente semelhante ao objeto não comprova sua compatibilidade mecânica.

Três princípios orientam todas as etapas:

- **Fidelidade:** preservar silhueta, proporções, cavidades, articulações, encaixes e características realmente observáveis.
- **Rastreabilidade:** associar afirmações e dimensões às fontes de evidência, registrar hipóteses e manter o histórico de correções.
- **Validação:** comparar o resultado com referências e declarar os testes e limitações efetivamente verificados.

## Arquitetura da metodologia REA-3D

O prompt é o núcleo de instruções do framework. As camadas abaixo organizam a implementação futura em módulos independentes, conectados por contratos de dados.

```mermaid
flowchart TD
    A["Aquisição de evidências"] --> V["REA Vision"]
    A --> R["REA Research"]
    V --> C["REA Reconstruction Core"]
    R --> C
    C --> S["REA Assembly"]
    C --> K["REA Kinematics"]
    S --> Q["REA Validation"]
    K --> Q
    Q --> E["REA Export Engine"]
    Q -. "Corrigir e revisar" .-> C
```

<details>
<summary>Ver as oito etapas, entradas e saídas previstas</summary>

### 1. Aquisição de evidências

Esta camada reúne imagens, vídeos, manuais, desenhos, especificações e medições físicas. Cada referência deve ser identificada e relacionada à variante correta do objeto.

**Entradas:** fotografias externas e internas, componentes desmontados, referências dimensionais e documentação.

**Saídas:** inventário de fontes, classificação de vistas, informações de escala e lacunas de evidência.

### 2. REA Vision — análise computacional

Transforma fotografias em informações úteis à reconstrução. A v0.2.10 calcula métricas de luminosidade e nitidez, metadados ópticos, hashes, orientação EXIF e máscaras candidatas. O fluxo adaptativo também trata variações suaves de luz no fundo e sugere recortes por GrabCut em cenas complexas. O comando `vision match` compara características locais com OpenCV e filtra os pares por consistência geométrica usando RANSAC. Correção de distorção e segmentação semântica permanecem planejadas.

**Saídas atuais:** relatório JSON de imagens e máscaras PNG candidatas, quando solicitadas. Veja [REA Vision](docs/vision.md). A comparação produz um grafo de ligações candidatas e coordenadas correspondentes. O comando `vision review` gera um HTML local para revisar os pares e exportar um parecer em JSON. A estimação de poses permanece planejada.

### 3. REA Research — investigação técnica

Busca informações complementares para interpretar o objeto: manuais, documentação de fabricante, desenhos e repositórios abertos. Cada dado deve ser associado à fonte e à versão correspondente, sem confundir dimensões de embalagem com o produto.

**Saídas esperadas:** referências verificadas, especificações relevantes e hipóteses documentadas. O motor de pesquisa automatizado é planejado; o protocolo já orienta agentes de IA.

### 4. REA Reconstruction Core — reconstrução geométrica

Seleciona a técnica conforme as evidências: fotogrametria, Structure from Motion (SfM), Multi-View Stereo (MVS), reconstrução de malhas ou modelagem paramétrica orientada por imagens.

Com referência dimensional verificável, o modelo pode ser calibrado. Quando não há escala confiável, a reconstrução trabalha com proporções relativas.

**Saídas esperadas:** nuvens de pontos, malhas, geometria paramétrica, transformações e registro de escala.

### 5. REA Assembly — estrutura e montagem

Decompõe o objeto em peças independentes: carcaças, fixações, placas, articulações, conectores e outros componentes. Define relações de montagem para que sejam possíveis a inspeção individual e a vista explodida.

**Saídas esperadas:** hierarquia de componentes, interfaces, posições e parâmetros. A v0.1 já registra relações de componentes no manifesto; a montagem geométrica ainda é planejada.

### 6. REA Kinematics — movimentos e articulações

Representa pivôs, eixos, graus de liberdade e relações entre componentes móveis. Os limites de movimento devem ser documentados ou identificados como ilustrativos. A movimentação visual não constitui teste de resistência.

**Saídas esperadas:** juntas, transformações hierárquicas, poses e controles de movimento.

### 7. REA Validation — verificação

Confronta a reconstrução com fotografias e documentação. Avalia silhuetas, proporções, posições, cavidades, encaixes, oclusões, topologia e possíveis interferências, conforme a finalidade do modelo.

Se forem encontradas divergências, a geometria retorna à etapa de reconstrução para revisão. A v0.1 verifica a estrutura do manifesto e suas referências, mas não a exatidão geométrica.

**Saídas esperadas:** relatório de validação, limitações, divergências registradas e dados que precisam ser confirmados.

### 8. REA Export Engine — distribuição

Converte o resultado efetivamente produzido para o formato adequado à aplicação. A exportação depende da natureza e qualidade do modelo.

| Formato | Finalidade prevista |
| --- | --- |
| HTML | Visualização interativa no navegador |
| GLB / glTF | Geometria, materiais e compartilhamento 3D |
| OBJ / PLY | Malhas e nuvens de pontos |
| STEP | Sólidos CAD e interoperabilidade |
| STL | Prototipagem quando a malha e a escala forem verificadas |
| JSON | Parâmetros, evidências e relações de montagem |

A v0.2.10 gera manifestos e relatórios JSON, máscaras PNG e HTML para revisão de fotos. A exportação de geometria 3D permanece planejada.

</details>

## Confiança e escala

A metodologia classifica as características do objeto para evitar que estimativas sejam confundidas com medidas ou observações confirmadas.

| Classificação | Interpretação |
| --- | --- |
| `observed` | Diretamente observada na fonte |
| `documented` | Confirmada por documentação correspondente |
| `inferred` | Inferida a partir de relações visuais ou geométricas |
| `hypothetical` | Hipótese de reconstrução ou proposta de montagem |
| `unknown` | Ainda não determinada |

### Captura com e sem referência dimensional

O REA-3D adapta a reconstrução aos recursos que cada usuário tem no momento. O **Master Prompt v1.13** inclui captura com régua, trena, paquímetro, medidas escritas, referências padronizadas, alvos calibrados, sensores e combinações de escalas.

| Situação | Estratégia |
| --- | --- |
| Sem referência verificável | Reconstrução relativa; lacunas declaradas |
| Régua na mesma face | Razão pixel/mm em plano retificado e verificado |
| Trena ou escala longa | Calibração de conjunto, se a geometria e os pontos forem adequados |
| Paquímetro ou micrômetro | Medidas críticas de detalhes, espessuras e encaixes |
| Alvo impresso ou objeto conhecido | Conferir dimensões físicas e posição antes de usar |
| Referências em múltiplas fotos | Registrar escalas locais e global e pontos comuns |
| Sensor ou fotogrametria calibrada | Calibrar a geometria e validar com medidas independentes |

A ausência de uma régua não impede a reconstrução visual. A presença de um instrumento também não garante, por si só, precisão de fabricação.

### REA Capture Profiles

O protocolo combina **10 classes de referência × 6 padrões de captura × 4 níveis de acesso × 4 portes de objeto × 4 finalidades = 3.840 perfis teóricos**. Essas combinações servem para orientar a aquisição, e não representam frequências reais ou 3.840 cenários necessariamente realizáveis. O agente seleciona a rota adequada e avalia cobertura, qualidade, escala e observabilidade. Probabilidades numéricas de sucesso exigem casos comparáveis efetivamente testados.

Veja o [guia de captura](docs/photography-guide.md), a [matriz de perfis e avaliação](docs/capture-profiles.md) e [confiança e escala](docs/confidence-system.md).

## Estudo de caso: Nimbo 110

O primeiro estudo de caso surgiu da reconstrução de um suporte articulado para monitor. Ele demonstrou a necessidade de modelar a carcaça, a morsa, os braços, os encaixes e a placa de fixação como partes independentes, além de separar a hipótese de instalação de portas USB das características observadas.

O [manifesto de exemplo](examples/nimbo-110/project.json) registra essa interpretação histórica sem medidas inventadas, com componentes inferidos e retrofit hipotético. As fotografias privadas e a geometria experimental não são distribuídas neste repositório.

## Documentação

- [Histórico de versões e mudanças de compatibilidade](CHANGELOG.md)
- [Metodologia e arquitetura](docs/methodology.md)
- [Guia de captura](docs/photography-guide.md)
- [Perfis de captura e avaliação de viabilidade](docs/capture-profiles.md)
- [Confiança e escala](docs/confidence-system.md)
- [Roadmap](docs/roadmap.md)
- [Estudo de caso Nimbo 110](examples/nimbo-110/README.md)
- [Contrato de dados](schemas/project.schema.json)
- [Regras de validação e calibração declarada](docs/manifest-validation.md)
- [REA Vision — guia técnico](docs/vision.md)

## Testes

Para contribuir ou verificar uma atualização completa, execute a suíte na raiz do repositório com o ambiente virtual ativo.

```sh
python -m pip install -e ".[test,vision]"
python -m unittest discover -s tests -v
```

O extra `test` instala `jsonschema`. Se a importação falhar, confirme o ambiente com `python -m pip show jsonschema` e reinstale os extras acima antes de considerar a suíte completa.

O [teste de navegador](tests/browser_review.py) verifica os controles, o alinhamento e a exportação em duas larguras de tela. Para executá-lo localmente, instale o Playwright no ambiente de desenvolvimento.

```sh
python -m pip install "playwright>=1.45,<2"
python -m playwright install chromium
python tests/browser_review.py -v
```

Se já tiver Chrome ou Chromium instalado, defina a variável de ambiente `REA_CHROME` com o caminho do executável e pule o download do navegador.

## Licença

A licença [MIT](LICENSE) aplica-se ao código e documentação original do projeto. Recursos de terceiros mantêm suas próprias licenças. Fotografias privadas e modelos de terceiros não estão incluídos.
