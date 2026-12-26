# Como adaptar a análise ao pedido e às fotos

O primeiro passo é decidir o que cada evidência permite concluir. Uma foto com a mão sobre uma dobradiça pode mostrar o contorno do braço e ainda deixar desconhecido o eixo da junta. Preserve as duas informações.

## Fluxo local

Após [instalar o Vision](../README.md#instalar), execute na raiz do repositório. Use uma saída nova em cada tentativa. Cada linha abaixo é uma alternativa de entrada.

```sh
rea3d vision adapt --request "Quero visualizar o encaixe. Sem novas fotos." --output artifacts/texto-01
rea3d vision adapt captures/peca --output artifacts/fotos-01
rea3d vision adapt captures/peca --request-file captures/pedido.txt --no-recapture --output artifacts/misto-01
rea3d vision adapt captures/peca --request "Mão sobre a base" --goal assembly --output artifacts/base-01
```

O arquivo de pedido é texto UTF-8. Prefira essa opção para descrições longas ou privadas, pois argumentos podem ficar no histórico do terminal. O relatório guarda indicadores e menções numéricas, sem copiar o pedido inteiro. A entrada pode ser uma pasta ou uma única foto. Para comparar vistas, use a mesma pasta em todas as etapas.

1. Leia o plano em `adapt-report.json`. A execução com texto puro termina aqui. A CLI usa regras em português, reúne objetivos e faz no máximo uma pergunta. Verifique os objetivos sugeridos, especialmente em frases negativas, condicionais ou com erros de digitação. Use `--goal` para priorizar um objetivo entre `visual`, `assembly`, `dimensions`, `modification` e `fabrication`. Use `--no-recapture` para registrar a restrição explicitamente.
2. Com fotos legíveis, abra `regions.html` localmente. Marque um retângulo verde sobre a peça e use **Excluir área** para cobrir dedos, etiquetas irrelevantes ou fundo dentro da seleção. A exclusão prevalece. Mantenha um detalhe funcional visível, como um parafuso da própria peça. Para alvos diferentes na mesma foto, salve seleções em arquivos separados.
3. Dê o mesmo grupo às vistas da mesma peça rígida na mesma configuração, por exemplo `base-vazia`. Separe conjuntos montados, peças desmontadas e poses diferentes. Campos vazios formam um grupo comum. Confira a sugestão de contraste em cada imagem. Salve as regiões antes de fechar. O editor não modifica os originais nem persiste alterações automaticamente.
4. Guarde o JSON exportado como `artifacts/base-01/regions-edited.json`. Use esse caminho no comando abaixo. Para testar as máscaras automáticas sem ajustes, use o arquivo inicial `regions.json` no lugar do editado.

```sh
rea3d vision match captures/peca --regions artifacts/base-01/regions-edited.json --output artifacts/restrito-01
rea3d vision review captures/peca --report artifacts/restrito-01/match-report.json --output artifacts/restrito-01/review.html
```

A revisão exige pelo menos um par avaliado. Se todos os grupos tiverem apenas uma vista, conserve-as para análise visual. Para comparar o efeito das marcações, rode `match` sem `--regions` em outra pasta e abra as revisões separadamente. O comparador lado a lado exige detectores diferentes.

**Privacidade.** Os dois HTML contêm prévias das fotos. Relatórios e marcações podem identificar arquivos e expor dados do pedido. Mantenha-os fora do Git, inclusive o arquivo baixado pelo navegador.

## Como escolher a próxima ação

| Situação | Ação da CLI ou do editor | Tarefa do agente ou da pessoa |
| --- | --- | --- |
| Só texto, com ou sem medidas | Propõe objetivos e registra valores com unidades reconhecidas | Distinguir relato, exemplo, medida com fonte e proposta. Sem atribuir observação visual. |
| Fotos sem instrução ou “faz em 3D” | Começa pela visualização, com pergunta se o objetivo estiver indefinido | Identificar o alvo entre vários objetos e esclarecer só o que muda o resultado. |
| Descrição detalhada, correções ou objetivos combinados | Mostra indícios textuais e aceita prioridade explícita | Preservar correções e confrontar cada alegação com a vista correspondente. |
| Imagem única, fotos repetidas ou corrompidas | Conta fotos distintas pelo conteúdo e informa arquivos com erro | Não deduzir profundidade pela repetição. Conservar as vistas válidas. |
| Tecido, parede, mãos ou objetos sobrepostos | Pede seleção se a máscara falhar ou houver alerta textual de interferência | Marcar regiões visíveis. Área oculta continua desconhecida. |
| Reflexos, sombras ou pouca textura | Sinaliza extremos e baixa definição. Sugere ajuste local em alguns casos | Conferir o original e outras vistas. Descobrir se os pontos estão sobre reflexos móveis. |
| Montagem e desmontagem em ambientes diferentes | Compara dentro dos grupos definidos | Conferir a posição relativa e evitar impor rigidez a articulações móveis. |
| Fotografias sem escala ou sem possibilidade de repetição | Permite análise relativa e registro da restrição | Explicar as lacunas. Para fabricação, exigir evidência dimensional independente. |

## Contrato e critérios da v0.2.3

- A inspeção usa imagens orientadas por EXIF com lado máximo de 1024 px. Aplique as caixas normalizadas `[esquerda, topo, direita, base]` entre 0 e 1 nessa orientação. O relatório associa as seleções a caminho relativo e SHA-256. Refazer a seleção se as fotos mudarem. Duplicatas exatas ficam fora da comparação.
- O modo com regiões prefere a caixa manual. Sem ela, usa alfa ou a [heurística de bordas](vision.md#segmentação-candidata) apenas quando admitida no plano e disponível na resolução utilizada. Uma menção reconhecida de mão, estampa ou oclusão exige delimitação manual no lote. Um alvo ausente ou totalmente excluído gera zero pontos. Não há detecção semântica de mãos ou materiais. Sem `--regions`, o comportamento anterior é preservado.
- A sugestão de contraste usa a foto inteira. Média de luminância abaixo de 80 ou desvio padrão abaixo de 32 ativa CLAHE no canal L do espaço Lab, com limite 2 e grade 8 × 8, se a variância do Laplaciano for de pelo menos 20. A aplicação requer lado mínimo de 32 px. Mais de 5% dos pixels em um dos extremos (até 5 ou a partir de 250) gera alerta. São heurísticas sensíveis à resolução, à cor do objeto e ao fundo. A opção é reversível no editor antes da exportação.
- O detector restringe os centros dos pontos. Descritores podem incluir pixels vizinhos fora da seleção. Cobertura geométrica continua relativa ao quadro completo, o que pode eliminar detalhes pequenos. Com `--window`, a janela é global antes do filtro de grupos.
- Um processo concluído indica que os arquivos foram processados. Examine `unlocalized`, `images[].region`, `graph.edges` e as coordenadas. Nenhuma ligação pode indicar pouca textura, seleção restritiva ou vistas incompatíveis. Mantenha os parâmetros desconhecidos em aberto.
- A CLI não interpreta livremente qualquer idioma, nome de objeto ou contradição. Ela não altera o manifesto. Para raciocínio contextual, use o [Master Prompt](../prompts/REA-3D-MASTER.md) em um agente que tenha acesso autorizado às evidências.

## Como testar

O [teste controlado](../tests/test_adaptive.py) desloca um alvo texturizado 25 px para a direita e 20 px para baixo, com fundo fixo, oclusão e redução de luminosidade. Exige que mais de 90% dos pontos aceitos por cada detector tenham erro de deslocamento inferior a 3 px nesse cenário. Este critério só vale para a cena sintética.

No ensaio exploratório com 26 fotos distintas do Nimbo 110, a máscara por bordas não produziu candidatos. Com OpenCV 5.1.0 e lado máximo de 1024 px, os 325 pares renderam 21 ligações candidatas com SIFT e 6 com ORB. Após delimitação manual das áreas de interesse, exclusões e ajuste de contraste sugerido, ambos retornaram zero ligações. As seleções foram feitas depois de examinar o primeiro resultado. Esse ensaio privado não mede acurácia, nem permite atribuir a diferença a um único ajuste. As imagens continuam úteis como referências visuais para modelagem paramétrica.

Para avaliar precisão em outros objetos, reserve cenas independentes, anote previamente alvos visíveis e oclusões, registre pares com e sem sobreposição e separe treino e avaliação por objeto e ambiente. Compare quadro inteiro, máscara e máscara com contraste. Relate falsos vínculos, vínculos perdidos e abstenções por condição de luz e fundo. Não transforme uma contagem de ligações em probabilidade de sucesso.
