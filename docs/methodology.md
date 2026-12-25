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

A v0.2.2 implementa inventário, hierarquia e controles de metadados via CLI, além da inspeção de imagens, máscaras candidatas, comparação entre vistas e revisão interativa do [REA Vision](vision.md). Os demais motores são contratos conceituais; não há promessa de reconstrução automática.

Fluxo sugerido: quando fotos têm sobreposição e textura, testar SfM/MVS; se a peça é lisa, reflexiva, desmontada em poses incompatíveis ou tem poucos ângulos, preferir modelagem paramétrica orientada por referências. Uma malha fotogramétrica pode orientar CAD sem representar diretamente tolerâncias ou encaixes.

A aquisição segue o [guia de captura](photography-guide.md) e a [matriz de perfis](capture-profiles.md): identificar recursos do usuário, escolher a estratégia de fotografia, combinar escalas globais/locais quando necessário e avaliar viabilidade por finalidade. A classificação de confiança, os cálculos de referência e a necessidade de verificação independente estão em [confiança e escala](confidence-system.md). A metodologia v1.1 é uma instrução de trabalho; a CLI v0.1 não automatiza esses cálculos.

Cada etapa deverá declarar entradas, configuração, ferramenta e outputs. Nunca confundir documentação da ferramenta com execução.
