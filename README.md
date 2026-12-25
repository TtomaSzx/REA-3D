# REA-3D

**Reverse Engineering Architecture 3D** — metodologia aberta para reconstrução de objetos físicos a partir de evidências visuais e documentais, assistida por inteligência artificial.

O REA-3D organiza o processo de engenharia reversa desde a aquisição de fotografias até a reconstrução geométrica, a análise de montagem e a avaliação do modelo tridimensional. Sua proposta combina investigação técnica, visão computacional, fotogrametria e modelagem paramétrica, de acordo com a qualidade das referências disponíveis.

![Fluxo conceitual REA-3D: fotografias, reconstrução, malha 3D e modelo de engenharia reversa](docs/images/rea3d-overview.webp)

*Visão conceitual do projeto: as fotografias alimentam a reconstrução; a geometria resultante é organizada e validada conforme a finalidade técnica do objeto.*

## Estado do projeto — v0.2.1

A v0.2.1 entrega o protocolo, o prompt, a CLI de manifestos e o primeiro módulo funcional REA Vision: inventário de imagens, metadados, métricas de qualidade, máscaras candidatas e comparação de vistas por SIFT ou ORB. **Fotogrametria, reconstrução 3D, CAD, cinemática e renderização ainda são planejados.** Os diagramas representam a arquitetura de destino, não uma execução automática disponível hoje.

## O que é a metodologia REA-3D?

A metodologia reconstrói objetos com base em evidências. O processo pode começar com uma única imagem, mas a confiabilidade das partes reconstruídas depende dos dados disponíveis, da perspectiva, da escala e do método empregado.

O objetivo é produzir um modelo adequado ao seu uso: visualização, estudo estrutural, simulação de montagem, desenvolvimento de acessórios ou, quando validado dimensionalmente, fabricação. Uma malha visualmente semelhante ao objeto não comprova sua compatibilidade mecânica.

Três princípios orientam todas as etapas:

- **Fidelidade:** preservar silhueta, proporções, cavidades, articulações, encaixes e características realmente observáveis.
- **Rastreabilidade:** associar afirmações e dimensões às fontes de evidência, registrar hipóteses e manter o histórico de correções.
- **Validação:** comparar o resultado com referências e declarar os testes e limitações efetivamente verificados.

## Arquitetura da metodologia REA-3D

![Arquitetura proposta do REA-3D: aquisição, Vision, Research, Reconstruction Core, Assembly, Kinematics, Validation e Export Engine](docs/images/rea3d-architecture.webp)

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

### 1. Aquisição de evidências

Esta camada reúne imagens, vídeos, manuais, desenhos, especificações e medições físicas. Cada referência deve ser identificada e relacionada à variante correta do objeto.

**Entradas:** fotografias externas e internas, componentes desmontados, referências dimensionais e documentação.

**Saídas:** inventário de fontes, classificação de vistas, informações de escala e lacunas de evidência.

### 2. REA Vision — análise computacional

Transforma fotografias em informações úteis à reconstrução. A v0.2.1 calcula métricas de luminosidade e nitidez, metadados ópticos, hashes, orientação EXIF e máscaras candidatas por fundo uniforme ou canal alfa. O comando `vision match` compara características locais com OpenCV e filtra os pares por consistência geométrica usando RANSAC. Correção de distorção e segmentação semântica permanecem planejadas.

**Saídas atuais:** relatório JSON de imagens e máscaras PNG candidatas, quando solicitadas. Veja [REA Vision](docs/vision.md). A comparação produz um grafo de ligações candidatas e coordenadas correspondentes. A estimação de poses permanece planejada.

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

A v0.1 gera manifestos JSON. Os demais formatos são objetivos de desenvolvimento.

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

O REA-3D adapta a reconstrução aos recursos que cada usuário tem no momento. O **Master Prompt v1.4** inclui captura com régua, trena, paquímetro, medidas escritas, referências padronizadas, alvos calibrados, sensores e combinações de escalas.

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

## Use o prompt em um agente externo

1. Abra o [REA-3D Master Prompt](prompts/REA-3D-MASTER.md).
2. Copie seu conteúdo para o chat ou agente de IA.
3. Envie as fotografias e explique a finalidade da reconstrução.
4. Peça a análise das evidências e a seleção do método adequado.
5. Solicite um inventário de evidências, hipóteses e um manifesto JSON; revise os dados e forneça novas referências. Se o agente tiver ferramentas 3D, peça a reconstrução como etapa separada.

**O REA-3D v0.2.1 não gera modelos 3D nem exporta malhas.** Um agente externo com ferramentas pode executar as etapas disponíveis; um chat sem ferramentas deve limitar suas afirmações à análise que realmente consegue realizar. Nenhum dos dois deve declarar uma reconstrução ou teste que não executou.

## CLI — manifestos

Python 3.10+; nenhuma dependência externa para os comandos de manifesto. Vision é um extra opcional.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
rea3d init meu-projeto --name "Meu objeto"
rea3d validate meu-projeto/project.json
rea3d report meu-projeto/project.json
rea3d validate examples/nimbo-110/project.json
```

No Windows, use `.venv\Scripts\activate` para ativar o ambiente.

O manifesto registra evidências, componentes, dimensões, nível de confiança e relações de montagem. O JSON Schema define o contrato estrutural; a CLI verifica também IDs únicos, referências, ciclos e consistência da calibração declarada. Veja o [contrato de validação](docs/manifest-validation.md). A CLI não executa visão computacional ou comparação de superfícies.

Exemplo mínimo de manifesto válido (sem escala absoluta):

```json
{"schema_version":"1.0","name":"Meu objeto","scale":"relative",
 "evidence":[],"components":[],"dimensions":[]}
```

A validação desse exemplo comprova apenas consistência dos metadados; não demonstra que exista geometria reconstruída.

## REA Vision — processamento local de imagens

```sh
python -m pip install -e ".[vision]"
rea3d vision scan captures/ --output artifacts/vision-01 --mask border
```

A saída contém `vision-report.json` e, quando produzidas, máscaras candidatas PNG. O procedimento não altera nem envia as fotos. Use uma pasta de saída nova; o fundo uniforme é uma condição da heurística de borda, não uma garantia de segmentação.

Para comparar diferentes vistas da mesma peça, execute o comando abaixo.

```sh
rea3d vision match captures/ --output artifacts/match-01 --detector sift
```

Abra `match-report.json` e consulte `graph.edges` para os pares candidatos e `graph.isolated` para fotos sem ligação. Confira se os pontos correspondem à peça. Um fundo estampado pode gerar ligações indevidas.

Para uma demonstração sintética reproduzível, métricas, limitações e parâmetros, consulte [REA Vision v0.2.1](docs/vision.md).

## Estudo de caso: Nimbo 110

O primeiro estudo de caso surgiu da reconstrução de um suporte articulado para monitor. Ele demonstrou a necessidade de modelar a carcaça, a morsa, os braços, os encaixes e a placa de fixação como partes independentes, além de separar a hipótese de instalação de portas USB das características observadas.

O [manifesto de exemplo](examples/nimbo-110/project.json) registra essa interpretação histórica sem medidas inventadas, com componentes inferidos e retrofit hipotético. As fotografias privadas e a geometria experimental não são distribuídas neste repositório.

## Documentação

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

```sh
python -m pip install -e ".[test,vision]"
python -m unittest discover -s tests -v
```

A licença [MIT](LICENSE) aplica-se ao código e documentação original do projeto. Recursos de terceiros mantêm suas próprias licenças. Fotografias privadas e modelos de terceiros não estão incluídos.
