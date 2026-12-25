# REA Capture Profiles — possibilidades e viabilidade

O protocolo trabalha com perfis para adaptar a captura à realidade do usuário. Uma combinação é um cenário de análise, não uma obrigação de fotografar de uma maneira específica.

## Matriz de possibilidades

| Eixo | Categorias |
| --- | --- |
| Referência dimensional (10) | nenhuma; régua; trena/fita; paquímetro/micrômetro; medida escrita/documentada; objeto conhecido; alvo plano impresso conferido; alvo 3D/barra de escala; sensor/escâner calibrado; combinação de métodos |
| Padrão de captura (6) | foto única; conjunto esparso; vistas ortogonais; órbita multivista; multiescala (geral/detalhe); vídeo ou combinação foto/vídeo |
| Acesso (4) | somente acervo remoto; acesso parcial; objeto integral acessível; desmontagem/poses separadas |
| Porte (4) | micro/detalhe; pequeno; médio; grande/estrutura |
| Finalidade (4) | visual; geométrica/dimensional; montagem/funcional; prototipagem/fabricação |

Considerando uma categoria principal de cada eixo, pelo princípio multiplicativo:

**10 × 6 × 4 × 4 × 4 = 3.840 perfis teóricos.**

O produto cartesiano inclui combinações inviáveis ou redundantes, e vários usuários podem combinar categorias. Não é uma enumeração exaustiva das fotografias possíveis; ângulo, distância, instrumento, tipo de objeto e quantidade de fotos podem variar continuamente. Categorias novas podem ser adicionadas. Não atribua uma chance de ocorrência igual a 1/3840: não há distribuição de usuários medida.

## Exemplos de adaptação

| Perfil | Reconstrução viável | Limitação principal |
| --- | --- | --- |
| Foto única sem escala | silhueta e forma parcial | regiões ocultas, profundidade, escala |
| Seis vistas com régua | proporções e estimativas de superfícies coplanares | profundidade/retificação e escala por face |
| Órbita sem escala | reconstrução multivista relativa quando suficiente | sem unidades físicas validadas |
| Órbita com alvos/barra | candidato a geometria calibrada | resíduos e controles independentes necessários |
| Fotos gerais + macro + paquímetro | estudo de conjunto e detalhes dimensionais | registro de subconjuntos e medidas críticas |
| Vídeo de produto sem acesso físico | referências visuais se acessíveis | variante e escala incertas |
| Peça desmontada com medidas | análise de montagem e encaixes | validar pose, folgas e tolerâncias |
| Objeto grande com trena e fotos por setor | reconstrução por regiões | registro entre setores e verificação global |

## Avaliação de viabilidade

Avalie cada finalidade separadamente, usando a matriz abaixo e justifique a indicação (adequado, parcial, ausente ou não aplicável).

| Dimensão | Questão |
| --- | --- |
| Cobertura | As superfícies e ângulos exigidos pela finalidade estão visíveis? |
| Qualidade | As imagens são suficientemente nítidas e úteis? |
| Escala | Existem referências verificadas aplicáveis à geometria desejada? |
| Observabilidade | Interfaces, superfícies internas e componentes críticos estão documentados? |

Bloqueios têm prioridade sobre qualquer índice: a falta de escala bloqueia a validação dimensional, mas não uma reconstrução visual relativa; a falta de uma dimensão crítica impede confirmar um encaixe. Não some avaliações como se constituíssem probabilidade.

Exemplo de **cobertura**, não de fidelidade: 8 de 10 vistas necessárias são utilizáveis → C = 8/10 × 100 = 80%. As duas vistas faltantes ainda podem ser críticas.

## Quando calcular probabilidade de sucesso

É necessário definir o perfil e o evento de sucesso antes da avaliação (por exemplo, modelo visual aprovado em critérios previamente determinados; ou dimensões críticas dentro de uma tolerância previamente definida, comparadas com medidas independentes). Registre casos independentes comparáveis, número n, sucessos k e condições de execução.

Estimativa empírica: p̂ = k/n.

Exemplo **exclusivamente hipotético**, sem dados do REA-3D: 32 de 40 casos comparáveis passam no critério visual → 80% observados. O intervalo de Wilson de 95% seria aproximadamente 65% a 90% sob um modelo binomial independente. Isso não permite inferir sucesso dimensional nem generalizar para novos perfis. Registre seleção de casos, tamanho amostral e incerteza; não declare probabilidade quando n = 0, critérios variam ou amostra não é comparável.

Para prever o uso dos perfis pelos usuários seria necessário coletar, com consentimento, frequências reais de cada perfil (de forma que a privacidade seja preservada), sem presumir independência entre os eixos: P(perfil) = n_perfil / N quando sessões comparáveis estiverem disponíveis. A v0.1 não inclui telemetria, dados históricos nem motor probabilístico.

## Saída esperada do agente

- Perfil identificado, fontes e limitações.
- Plano de fotos/medidas adaptado à disponibilidade do usuário.
- Cobertura por finalidade e bloqueios.
- Estratégia de reconstrução e escala adequada.
- Probabilidade apenas quando empiricamente sustentada; caso contrário, avaliação qualitativa.
