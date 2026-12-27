# Metodologia e arquitetura

REA-3D trata cada reconstrução como uma hipótese verificável, ligada a evidências.

| Etapa | Entrada | Saída |
|---|---|---|
| Aquisição | fotos, vídeo, documentos | inventário de fontes |
| Vision | imagens e metadados | máscaras, correspondências, poses |
| Reconstruction | vistas calibradas ou proporções | nuvem/mesh ou CAD |
| Assembly | componentes | hierarquia e interfaces |
| Kinematics | juntas, pivôs | movimentos |
| Validation | referências e modelo | relatório de diferenças |
| Export | modelo validado para finalidade | artefatos |

A tabela descreve a arquitetura planejada. Hoje, `rea3d validate` confere o manifesto e `rea3d vision` inspeciona fotos, sugere máscaras e regiões, compara vistas e gera uma revisão interativa. Veja o [guia do Vision](vision.md) e o [histórico de versões](../CHANGELOG.md). Pose de câmera, geometria 3D e validação física continuam fora da CLI.

Fluxo sugerido: quando fotos têm sobreposição e textura, testar SfM/MVS; se a peça é lisa, reflexiva, desmontada em poses incompatíveis ou tem poucos ângulos, preferir modelagem paramétrica orientada por referências. Uma malha fotogramétrica pode orientar CAD sem representar diretamente tolerâncias ou encaixes.

A aquisição segue o [guia de captura](photography-guide.md) e a [matriz de perfis](capture-profiles.md): identificar recursos do usuário, escolher a estratégia de fotografia, combinar escalas globais/locais quando necessário e avaliar viabilidade por finalidade. A classificação de confiança, os cálculos de referência e a necessidade de verificação independente estão em [confiança e escala](confidence-system.md). O protocolo orienta os cálculos de escala. A CLI verifica a consistência dos dados declarados e deixa a medição física a cargo do responsável pelo projeto.

Cada etapa deverá declarar entradas, configuração, ferramenta e outputs. Nunca confundir documentação da ferramenta com execução.
