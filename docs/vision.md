# REA Vision — v0.2.10

Primeira implementação computacional do REA-3D. Este módulo trabalha localmente sobre arquivos de imagem, sem enviar fotografias para serviços externos. Não produz malhas, nuvens de pontos, poses, medidas reais ou probabilidades de sucesso.

Para adaptar a análise ao texto, à iluminação e às regiões visíveis da peça, consulte [entrada adaptativa e editor offline](adaptive-intake.md).

O [reconhecimento local](recognition.md) acrescenta propostas de caixas de objetos, mãos e faces de peças por referência. O fluxo padrão continua independente dos modelos opcionais.

## Instalação e execução

Python 3.10+. A CLI de manifestos continua sem dependências externas; Vision usa o extra opcional com Pillow, NumPy e OpenCV.

```sh
python -m pip install -e ".[vision]"
rea3d vision scan captures/ --output artifacts/vision-01
rea3d vision scan captures/ --output artifacts/vision-02 --mask border
```

Aceita um arquivo ou uma pasta (busca recursiva, extensões JPEG, PNG, WebP, TIFF e BMP). A pasta de saída deve ser nova e ficar fora da pasta de entrada. Para um arquivo individual, vale a pasta que o contém. Use o caminho da foto original em vez de um link simbólico. Exemplo válido com um arquivo individual em `captures/a.jpg` e saída em `artifacts/lote-01`. Não altera fotos nem sobrescreve resultados. Os diretórios convencionais `captures/` e `artifacts/` são ignorados pelo Git. Revise outros caminhos e arquivos antes de publicar.

| Opção | Função |
| --- | --- |
| `--mask none` | Padrão; somente inventário e métricas |
| `--mask border` | Candidata por diferença de cor em relação ao fundo da borda |
| `--mask alpha` | Candidata a partir da transparência já existente |
| `--threshold 35` | Diferença máxima por canal RGB, de 1 a 255 |
| `--max-side 1024` | Maior lado da amostra, de 64 a 2048 px, sem ampliar a imagem |

Limites de entrada: 100 MiB e 50 milhões de pixels por arquivo; imagens com múltiplos quadros são rejeitadas. O relatório mantém os erros por imagem e continua nos demais arquivos. Código de saída 0 quando todos foram processados; 1 se alguma imagem falhou ou a configuração é inválida. Máscara rejeitada não é falha de leitura: significa que a heurística não produziu candidata.

## Pipeline

1. Inventariar caminhos relativos e calcular SHA-256 do arquivo original.
2. Decodificar com Pillow; aplicar orientação EXIF e registrar dimensões antes e depois.
3. Ler somente valores ópticos presentes: exposição, abertura, ISO e distância focal.
4. Reduzir a imagem para a resolução de análise; transparência é composta sobre branco para métricas.
5. Calcular estatísticas de luminância e variância do Laplaciano com NumPy.
6. Se solicitada, testar uma máscara candidata e salvar PNG binário.
7. Emitir `vision-report.json` com versões de software, parâmetros, resultados, limitações e duplicatas exatas.

## Métricas e interpretação

| Métrica | Interpretação |
| --- | --- |
| Média e desvio padrão de luminância | Distribuição tonal da amostra de 0 a 255 |
| Frações de pixels escuros (≤5) e claros (≥250) | Indicadores descritivos, não prova de exposição inadequada |
| Variância do Laplaciano | Indicador de conteúdo de altas frequências; pode ajudar a comparar fotos da mesma cena em resolução semelhante |
| SHA-256 | Identidade dos bytes; duplicatas exatas são marcadas, não tratadas como observações independentes |

A variância do Laplaciano também depende da textura, ruído, iluminação e redimensionamento. Não há limiar universal de nitidez, classificação automática de foto adequada ou percentual de precisão. Valores EXIF são declarações da câmera/arquivo, não uma calibração validada.

## Segmentação guiada por caixas

Com [`vision segment`](segmentation.md), refine a seleção por pixels, confira cada proposta e aplique o JSON v3 revisado em `match` ou `evaluate`. O HTML de pixels também contém prévias privadas.

## Segmentação candidata

O modo `border` supõe fundo aproximadamente uniforme e objeto separado das bordas. Usa a mediana RGB da faixa periférica como fundo e a distância máxima por canal para distinguir pixels. Verifica dispersão na borda, proporção de borda classificada como primeiro plano e área estimada de primeiro plano. Essas regras são heurísticas, não testes de verdade geométrica.

No fluxo `vision adapt`, cada foto recebe uma decisão própria. Quando as bordas variam, o algoritmo tenta modelar a mudança suave de cor no fundo. Se o fundo continuar complexo, tenta um recorte com GrabCut. O editor exibe a proposta. O modo `scan --mask border` continua exigindo bordas uniformes. Consulte os [critérios por imagem](adaptive-intake.md#decisão-por-foto).

O modo `alpha` utiliza canal alfa acima de 127, quando existe transparência. Não identifica semanticamente o objeto.

As máscaras resultantes têm a resolução da amostra orientada, não a resolução original, e são PNG em escala de cinza (0 fundo, 255 candidato). Estados: `not_requested`, `candidate`, `rejected`. Uma candidata precisa de revisão visual. Fundos complexos, sombras, superfícies reflexivas e objetos da cor do fundo podem produzir erros ou rejeições. O sistema ainda não inclui segmentação por IA, classificação de vistas ou calibração de câmera.

## Contrato de saída e privacidade

`vision-report.json` é um relatório distinto do manifesto de projeto. Contém `report_version`, `pipeline`, `software`, `settings`, `limitations`, `images` e `summary`. Cada imagem recebe um ID local de inventário, caminho relativo, hash, dimensões, métricas, metadados ópticos e estado da máscara quando processada. IDs são determinísticos para a ordenação de uma execução, mas podem mudar se arquivos forem adicionados; use o hash para rastrear arquivos idênticos.

O relatório não contém imagens originais, EXIF bruto, GPS, data de captura ou identificadores da câmera. Os nomes relativos dos arquivos, hashes e as máscaras ainda podem ser sensíveis. Não publique sem autorização. O relatório não é automaticamente incorporado ao manifesto: o usuário ou agente deve relacionar evidências revisadas e não promover candidatas a observações confirmadas sem inspeção.

Em sistemas POSIX, o Vision solicita no máximo `0700` para novas pastas e `0600` para arquivos gerados, inclusive HTML, JSON e máscaras. Permissões de pastas existentes e resultados anteriores ficam inalteradas. Confira o acesso local, as permissões herdadas no Windows, a sincronização em nuvem e a pasta de downloads do navegador. Os editores HTML contêm prévias. Veja [como preparar uma cópia para compartilhar](photography-guide.md#originais-e-compartilhamento).

## Limites de lote

| Operação | Limite |
| --- | --- |
| `adapt`, `segment` e `match` | 128 arquivos de imagem por lote, antes da leitura e da deduplicação |
| `match` | 1.024 pares potenciais e 200.000 correspondências geométricas aceitas no total |
| `review` | 64 MiB por relatório, 128 vistas válidas, 1.024 pares e 200.000 correspondências por relatório |
| `adapt`, `segment` e `review` | 48 MiB de prévias codificadas por HTML, incluindo sobreposições e máscaras do editor |

Os limites são escolhas preventivas. O uso total de memória inclui também a decodificação, os descritores e a serialização. Para `n` arquivos e janela `w` limitada a `n−1`, o teto de comparações é `n × w − w × (w+1)/2`. Por exemplo, 50 fotos podem gerar 1.225 pares. Com `--window 4`, o teto cai para 190. A estimativa ignora duplicatas e grupos até que eles sejam verificados. O limite por pontos ou prévias pode interromper a operação depois de criar uma pasta vazia. Use outra saída para repetir o processamento. Divida coleções grandes em lotes com algumas vistas em comum. Pares de lotes separados não são comparados automaticamente.

## Demonstração reproduzível

```sh
python examples/vision-synthetic/generate.py captures/vision-demo
rea3d vision scan captures/vision-demo --output artifacts/vision-demo --mask border
python -m pip install -e ".[test,vision]"
python -m unittest discover -s tests -v
```

As imagens da demonstração são geradas deterministicamente (retângulo nítido e versão suavizada), não fotos de objetos reais. Os testes verificam operações e casos negativos; não constituem benchmark de acurácia em fotografias de campo.

## Comparação de vistas

Para encontrar fotos que podem mostrar uma mesma região, instale o extra atualizado e execute um dos detectores. Cada execução usa uma pasta de saída nova.

```sh
python -m pip install -e ".[vision]"
rea3d vision match captures/ --output artifacts/match-sift
rea3d vision match captures/ --detector orb --output artifacts/match-orb
```

O comando lê diretamente as imagens e usa a mesma orientação e resolução de análise de `scan`. Dispensa um relatório prévio. Examina o quadro inteiro, inclusive o fundo. Em fotografias de uma peça sobre um tecido estampado, uma ligação pode ser sustentada pelo tecido. Antes de usar a ligação, confira onde os pontos caíram em ambas as imagens.

Em superfícies de baixo contraste, experimente o [modo detail](detail.md). Ele usa normalização local e uma margem para excluir pontos nas bordas. Nas regiões marcadas, também procura [contornos internos e disposições semelhantes](contours.md). O modo padrão continua sendo SIFT.

### Como interpretar match-report.json

- Em `images`, localize os IDs, caminhos relativos, hashes, resoluções e quantidades de pontos. Arquivos idênticos ficam registrados como duplicados. Apenas a primeira ocorrência válida entra no grafo.
- Em `graph.edges`, cada ligação indica suporte geométrico candidato. `components` agrupa vistas conectadas. Uma vista em `isolated` não tem aresta candidata nos resultados disponíveis. Confira primeiro a cobertura das comparações. Se dois grupos mostram a mesma peça, tente fotografar uma vista intermediária que mostre detalhes dos dois.
- Em `coverage`, `upper_bound` é o teto antes da leitura. Entre vistas válidas e únicas, `possible = evaluated + errors + not_evaluated`. Somente candidaturas e rejeições contam como avaliações concluídas. `not_evaluated` soma pares fora da janela e pares dentro dela separados por grupo. O JSON omite esses pares de `pairs` para evitar materializar todas as combinações. Se nenhum par foi tentado, consulte o JSON diretamente.
- Em `pairs`, consulte `reason` nos pares rejeitados. Para candidatos, `inlier_xyxy` guarda linhas [x1, y1, x2, y2] em pixels das amostras orientadas. A origem está no canto superior esquerdo. A ordem é a de `images` no par. Para converter à resolução orientada, aplique por eixo a razão entre `oriented_size_px` e `analysis_size_px`, levando em conta os centros dos pixels.
- A homografia transforma pontos da primeira vista na segunda. `planar_frame_overlap_fraction` fornece duas frações de área dos quadros sob essa transformação, uma por vista. A estimativa depende da validade do modelo plano em todo o enquadramento. Evite extrapolar uma face para a peça inteira.
- A matriz fundamental descreve a restrição epipolar x2ᵀ F x1 ≈ 0. Nesse caso a sobreposição de área fica nula no JSON (`null`). `support_area_fraction` mede a área relativa do fecho convexo dos pontos aceitos em cada imagem. `inlier_fraction` mede a fração de correspondências únicas que apoiam o modelo. Nenhum desses indicadores fornece precisão dimensional ou probabilidade de reconstrução.

### Critérios experimentais

Até 1.500 descritores por imagem. SIFT usa distância L2 e ORB usa Hamming. Exigimos que a melhor distância seja menor que 0,75 vezes a segunda nos dois sentidos e que os vizinhos sejam recíprocos. O algoritmo remove pontos repetidos no mesmo pixel arredondado. RANSAC tenta primeiro homografia (3 px, mínimo de 12 correspondências consistentes), depois matriz fundamental (1,5 px, mínimo de 20). Cada modelo precisa de pelo menos 35% de suporte entre os pares únicos e de 2% de cobertura espacial em cada quadro. Esses limites são heurísticos. Simetrias, padrões repetitivos, paralaxe, reflexos e movimentos de articulações podem invalidar a interpretação. O comando ainda não calcula poses, profundidade ou escala.

Por padrão, n fotos únicas geram n(n−1)/2 comparações. Para uma sequência ordenada pelo nome, use `--window 4` para comparar cada foto com até quatro anteriores válidas e únicas. Pares fora da janela ficam sem avaliação. A janela limita a memória dos descritores, mas o relatório cresce com a quantidade de pares e pontos. Com menos de duas imagens únicas utilizáveis ou falhas de leitura/processamento, a CLI sinaliza erro. A ausência de ligações em uma análise concluída é um resultado válido. O relatório contém caminhos e coordenadas potencialmente sensíveis.

### Experimento reproduzível

```sh
python examples/vision-synthetic/matching.py captures/pair-demo
rea3d vision match captures/pair-demo --output artifacts/pair-demo
```

O gerador cria uma textura A, uma transformação em perspectiva B e uma textura independente C. O resultado esperado é um par candidato A–B e C isolada. Contagens exatas podem variar entre versões. Este exemplo verifica a operação em condições controladas. A avaliação com capturas independentes de objetos físicos permanece pendente.

## Verificação entre resoluções

[`vision verify`](verification.md) aplica o modo `detail` em duas ou três resoluções e compara a localização dos pontos, as formas visíveis e os ciclos entre três imagens. Aceita de 2 a 16 arquivos, antes de excluir duplicatas.

## Avaliação por lote

O comando [`vision evaluate`](evaluation.md) compara quadro inteiro e regiões marcadas, separa pontos externos e permite medir sobreposição entre vistas com anotações independentes.

## Revisão visual offline

O comando `vision review` lê o relatório de `vision match` e a pasta original das fotos. Aceita o formato de relatório 1.0 gerado desde a v0.2.1. Funciona sem servidor e sem acesso à rede depois de gerar o HTML.

```sh
python examples/vision-synthetic/matching.py captures/review-demo
rea3d vision match captures/review-demo --detector sift --output artifacts/review-sift
rea3d vision match captures/review-demo --detector orb --output artifacts/review-orb
rea3d vision review captures/review-demo --report artifacts/review-sift/match-report.json --compare artifacts/review-orb/match-report.json --output artifacts/review.html
```

Abra `artifacts/review.html` no navegador. Para um único detector, omita `--compare` e o segundo caminho. Os relatórios precisam identificar os mesmos arquivos válidos pelos mesmos IDs, caminhos, hashes e tamanhos de análise. Use a mesma pasta e o mesmo `--max-side`. A comparação preserva a seleção do par quando este existe em ambos os relatórios. Um aviso informa se o par mudou. Duplicatas e imagens com erro ficam fora do mapa.

### Como revisar

1. Selecione um par. O mapa mostra as ligações candidatas do detector ativo. Verde indica ligação candidata. Laranja indica que todos os pares daquela vista foram avaliados sem ligação candidata. Azul indica ausência de ligação com cobertura incompleta. Filtre por foto para listar os pares não avaliados. O editor recalcula a cobertura pelos IDs presentes, inclusive em relatórios antigos.
2. Alterne linhas e pontos, amplie a vista e role o painel. O limite controla a amostra exibida. O seletor de ponto percorre a lista inteira de correspondências fornecida pelo RANSAC. Toque em uma extremidade visível para selecioná-la.
3. Ative **Áreas sem pontos** para ver as células de uma grade 4 × 4 sem correspondências em cada imagem. O cálculo considera todos os pontos candidatos do par, mesmo com o limite reduzido. Uma área lisa, o fundo ou uma região ocluída podem explicar células vazias. A grade não mede cobertura 3D.
4. Marque pontos suspeitos e registre o parecer sobre o par. Se os pontos acompanham uma estampa atrás da peça, escolha **Fundo predominante**. Se faltam detalhes comuns, tente uma vista intermediária com iluminação uniforme.
5. Exporte o parecer antes de fechar ou recarregar. O navegador guarda as marcações em memória durante a sessão. A exportação é separada das evidências e não recalcula o grafo.

### Formato e privacidade

O arquivo `rea-review.json` contém `review_version`, `index_base` e `reviews`. Cada registro inclui o detector, o SHA-256 dos bytes do relatório, os dois IDs de imagem, o parecer (`pending`, `object`, `background` ou `recapture`) e `suspects`. Os índices de `suspects` começam em zero e apontam para `inlier_xyxy` do par original. O ponto 1 na tela corresponde ao índice 0. Pares pendentes sem marcação ficam fora da exportação. A versão atual não reimporta pareceres.

**O HTML contém prévias JPEG incorporadas e nomes dos arquivos.** Mantenha-o em uma pasta privada, fora da pasta de fotos. A CLI confere SHA-256 e resolução contra o relatório e recusa fotos alteradas, referências externas à pasta e arquivos de saída existentes. As imagens são reprocessadas na orientação e resolução usadas na análise. O tamanho e o consumo de memória crescem com a quantidade de imagens e pontos. Para lotes grandes, divida as capturas em grupos antes de executar o casamento de imagens. O relatório de revisão JSON não inclui fotos.
