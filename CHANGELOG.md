# Histórico de mudanças

Use o [guia de atualização](README.md#atualizar) para acompanhar a branch `main`. As versões abaixo identificam o código do pacote. Os links apontam para os commits correspondentes. O Master Prompt tem versionamento próprio.

## 0.2.10

- [Verificação entre vistas](docs/verification.md) com `vision verify`. O modo compara duas ou três resoluções, separa formas de pontos e confere ciclos em trios de fotos. As métricas de sobreposição aceitam rótulos independentes.
- O resumo HTML funciona offline e não inclui fotos. Cada resolução mantém um relatório de pontos para revisão local. O [exemplo reproduzível](docs/verification.md#exemplo-reproduzível) inclui perspectiva, iluminação diferente, oclusão marcada e um controle negativo.
- [Atualize o ambiente](README.md#atualizar) e confira `rea3d vision verify --help`. Sem novas dependências ou migração. Master Prompt v1.13.

## 0.2.9

- O modo `detail` procura [contornos 2D](docs/contours.md) nas áreas marcadas e compara a posição relativa de elipses e retângulos. A revisão offline mostra as formas e identifica empates, inclusive em pares sem suporte geométrico.
- O [exemplo reproduzível](docs/contours.md#teste-sem-fotos) inclui giro, mudança de tamanho, deslocamento de uma forma e oclusão. As sugestões ficam separadas dos pontos e do grafo.
- [Atualize o ambiente](README.md#atualizar) e repita `match` e `review` em novas saídas para obter os contornos. Regiões e relatórios anteriores continuam aceitos. Sem dependências adicionais. Master Prompt v1.12.

## 0.2.8

- O [modo detail](docs/detail.md) realça variações locais de luminância e filtra pontos perto da borda. Em máscaras v3, compara também a forma em quatro orientações, sem alterar o grafo de correspondências.
- `vision evaluate --detector all` compara SIFT, ORB e detail. O padrão `both` continua usando SIFT e ORB. A revisão HTML permite comparar dois relatórios e mostra a semelhança das silhuetas quando disponível.
- [Atualize o ambiente](README.md#atualizar) e confira `rea3d vision match --help`. Sem novas dependências. Regiões e manifestos continuam válidos. Para abrir os novos relatórios de detail use a CLI 0.2.8 ou superior. O Master Prompt passa à revisão 1.11.

## 0.2.7

- [Segmentação guiada](docs/segmentation.md) por caixa e exclusões. O editor offline permite incluir e apagar pixels, desfazer e confirmar cada vista antes de exportar.
- `vision match` e `vision evaluate` aceitam máscaras revisadas v3. A avaliação identifica o tipo de seleção. O Master Prompt passa à revisão 1.10.
- [Atualize](README.md#atualizar) o ambiente existente. Regiões v1 e v2 seguem válidas. O limite de 32 MiB por arquivo de regiões também se aplica a `match` e `segment`. Não há migração do manifesto ou dependências adicionais.
- [Fluxo de contribuições](CONTRIBUTING.md) e limpeza de branches incorporadas à principal.

## 0.2.6

- O [ensaio local](docs/evaluation.md) compara a posição dos pontos com e sem recorte. Rótulos opcionais permitem avaliar precisão, recall e F1 de sobreposição. Máscaras de referência independentes permitem calcular IoU.
- Inclui dois cenários sintéticos e instruções para avaliar material privado. O Master Prompt v1.9 separa cobertura, localização e qualidade dos pares.
- Para atualizar, siga [Atualizar](README.md#atualizar). O ensaio requer regiões com alvos marcados e aceita rótulos opcionais. Os demais fluxos continuam funcionando sem esses dados.
- `vision scan` exige saída fora da pasta da foto individual, como no modo de diretório. Ao informar um arquivo individual, use o caminho original em vez de um link simbólico.
- Arquivos e pastas novos do Vision têm permissões restritas em sistemas POSIX. Revise manualmente saídas antigas e downloads. Preserve os originais com EXIF em local privado.
- O relatório de comparação acrescenta `coverage`. Gere novamente o HTML para visualizar pares ausentes em relatórios antigos. Não há migração de manifesto.
- O detector de objetos reutiliza o modelo no lote. Os [limites de processamento](docs/vision.md#limites-de-lote) podem exigir separar lotes ou reduzir a janela. Não há novas dependências.

## 0.2.5

- O Vision aceita uma referência visual com `--reference`. A revisão permite usar ou excluir caixas sugeridas em cada foto. Os detectores locais de objetos e mãos são opcionais.
- **Ao atualizar da 0.2.4**, siga [Atualizar](README.md#atualizar) e o [guia dos detectores](docs/recognition.md). O detector de objetos usa Node.js e modelos locais. O extra de mãos usa um ambiente Python separado. Nenhuma migração de manifesto ou marcação é necessária.
- O Master Prompt v1.8 orienta a conferência das sugestões por categoria e referência.

## 0.2.4

- `vision adapt` classifica cada vista, tenta compensar gradientes de fundo e pode propor recortes por GrabCut. O editor exibe a área sugerida e permite ativá-la, recusá-la ou substituí-la por foto. Propostas por GrabCut começam desativadas.
- **Ao atualizar da 0.2.3**, siga [Atualizar](README.md#atualizar). `vision match --regions` lê regiões antigas (v1) e novas (v2). A versão antiga do programa não lê o formato v2. Refaça a triagem em outra pasta para usar o novo editor. Preserve os ajustes manuais anteriores. O manifesto permanece compatível.
- O Master Prompt v1.7 distingue o apoio externo de um componente do objeto e orienta a conferência de lotes heterogêneos.

## 0.2.3

- `vision adapt` aceita texto, fotos ou ambos. O editor privado permite marcar a peça, excluir interferências e separar poses. `vision match --regions` aplica essas escolhas na detecção.
- **Ao atualizar da 0.2.2**, siga [Atualizar](README.md#atualizar). Os comandos existentes seguem disponíveis. Gere um plano novo para usar o [fluxo adaptativo](docs/adaptive-intake.md). Nenhuma migração de manifesto é necessária.
- O Master Prompt v1.6 diferencia pedidos curtos, descrições detalhadas, contradições, oclusões e restrições de recaptura.

## 0.2.2

- `rea3d vision review` cria um HTML offline com fotos lado a lado, pontos, zoom, grade, grafo e comparação de SIFT e ORB. Os pareceres podem ser exportados em JSON.
- **Ao atualizar da 0.2.1**, siga [Atualizar](README.md#atualizar). Reutilize relatórios de correspondências 1.0 com as fotos originais inalteradas. O comando incorpora prévias ao HTML. Mantenha o arquivo privado.
- O Master Prompt v1.5 inclui revisão de pares e limites de interpretação. O contrato do manifesto continua inalterado.

## [0.2.1](https://github.com/TtomaSzx/REA-3D/commit/31d8e470ca2cab50fe92231d103c0238f0e8ace0)

- `rea3d vision match` compara fotos com SIFT ou ORB, filtra pares com RANSAC e gera um grafo de ligações candidatas em `match-report.json`.
- **Ao atualizar da 0.2.0**, execute `python -m pip install -e ".[vision]"` após baixar o código. O extra Vision passou a incluir OpenCV. Confira com `rea3d vision match --help` e rode a [demonstração](README.md#testar-sem-fotos).
- O Master Prompt v1.4 orienta a revisão dos pontos em comum. Os manifestos da 0.2.0 continuam no mesmo formato.

## [0.2.0](https://github.com/TtomaSzx/REA-3D/commit/a9b9ad52ed9740d2fbbc0126d5dcb74e7e25d074)

- `rea3d vision scan` passou a gerar inventário, métricas de qualidade, dados ópticos e máscaras candidatas.
- O processamento de imagens exige o extra `vision`. Os comandos de manifesto continuam disponíveis na instalação mínima.
- O Master Prompt v1.3 incorporou a inspeção local de imagens.

## [0.1.1](https://github.com/TtomaSzx/REA-3D/commit/2d12ea2c1a301038ddce8e8b98317140ca7c7b31)

- Validação mais rigorosa de campos, referências, hierarquias e calibração. O Master Prompt v1.2 incorporou as regras do manifesto.
- **Ao atualizar da 0.1.0**, valide seus manifestos antigos. Cada dimensão exige `value` e `unit`, mesmo quando nulos. Projetos com `calibrated` precisam de um registro de calibração e de controle independente declarado. Consulte o [guia de compatibilidade](docs/manifest-validation.md#compatibilidade).

## 0.1.0

- Primeira versão do protocolo, prompt e CLI com os comandos `init`, `validate` e `report`.
